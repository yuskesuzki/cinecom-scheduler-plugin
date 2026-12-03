from datetime import date, timedelta
import re
from typing import Dict, List, Optional, Set, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

_PERIOD_RE = re.compile(
    r"(\d{1,2})\s*[月/]\s*(\d{1,2})\s*日?\s*(?:\([^)]*\))?\s*[~〜～\-⇒→]+\s*"
    r"(\d{1,2})\s*[月/]\s*(\d{1,2})\s*日?"
)
_RUNTIME_CELL_RE = re.compile(r"^(\d{1,3})\s*分$")
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")
_TR_TOKEN_RE = re.compile(r"<(/?)tr\b[^>]*>", re.IGNORECASE)
_TD_TOKEN_RE = re.compile(r"<(/?)td\b([^>]*)>", re.IGNORECASE)


def _calculate_end_time(start_hhmm: str, runtime_minutes: int) -> str:
    hh, mm = (int(x) for x in start_hhmm.split(":"))
    total = hh * 60 + mm + runtime_minutes
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def _iter_leaf_trs(html: str) -> List[str]:
    """外枠テーブルの <tr> に惑わされず、ネストのない最内側 <tr>...</tr> 内部HTMLを順に返す。"""
    results: List[str] = []
    last_open_end: Optional[int] = None
    for m in _TR_TOKEN_RE.finditer(html):
        if m.group(1) == "/":
            if last_open_end is not None:
                results.append(html[last_open_end : m.start()])
                last_open_end = None
        else:
            last_open_end = m.end()
    return results


def _iter_leaf_tds(tr_html: str) -> List[Tuple[str, str]]:
    """<tr> 内の最内側 <td> の (attr_str, body_html) ペアリストを返す。"""
    results: List[Tuple[str, str]] = []
    last_open: Optional[Tuple[str, int]] = None
    for m in _TD_TOKEN_RE.finditer(tr_html):
        if m.group(1) == "/":
            if last_open is not None:
                results.append((last_open[0], tr_html[last_open[1] : m.start()]))
                last_open = None
        else:
            last_open = (m.group(2), m.end())
    return results


def parse_cinemavillage8_period(
    text: str, reference_date: date
) -> Optional[Tuple[date, date]]:
    """
    '１１/２７（金）～１２/３（木）' 等の週間期間表記を (start_date, end_date) に解決する。
    """
    if not text:
        return None
    norm = unicodedata.normalize("NFKC", clean_text(text))
    m = _PERIOD_RE.search(norm)
    if not m:
        return None

    sm, sd, em, ed = (int(x) for x in m.groups())
    candidates: List[Tuple[date, date]] = []
    for year in (reference_date.year - 1, reference_date.year, reference_date.year + 1):
        end_year = year + 1 if (em, ed) < (sm, sd) else year
        try:
            start_d = date(year, sm, sd)
            end_d = date(end_year, em, ed)
        except ValueError:
            continue
        candidates.append((start_d, end_d))

    if not candidates:
        return None

    for start_d, end_d in candidates:
        if start_d <= reference_date <= end_d:
            return start_d, end_d

    return min(
        candidates,
        key=lambda pair: min(
            abs((reference_date - pair[0]).days),
            abs((reference_date - pair[1]).days),
        ),
    )


def _expand_period_dates(
    spec_text: str, period_start: date, period_end: date
) -> Set[date]:
    """注記内の月日 ('12/1(火)・2(水)' 等) を [period_start, period_end] の日付集合へ展開する。"""
    if not spec_text or period_end < period_start:
        return set()

    norm = unicodedata.normalize("NFKC", clean_text(spec_text))
    norm = re.sub(r"\d{1,2}:\d{2}", " ", norm)
    norm = re.sub(r"\([^)]*\)", "", norm)
    norm = re.sub(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日?", r"\1/\2", norm)
    norm = re.sub(r"(\d{1,2})\s*日", r"\1", norm)

    md_to_date: Dict[Tuple[int, int], date] = {}
    cur = period_start
    while cur <= period_end:
        md_to_date[(cur.month, cur.day)] = cur
        cur += timedelta(days=1)

    def resolve_md(
        month_opt: Optional[int], day_val: int, cur_m: int
    ) -> Tuple[Optional[date], int]:
        if month_opt is not None:
            return md_to_date.get((month_opt, day_val)), month_opt
        if (cur_m, day_val) in md_to_date:
            return md_to_date[(cur_m, day_val)], cur_m
        for cand_m in (period_start.month, period_end.month):
            if (cand_m, day_val) in md_to_date:
                return md_to_date[(cand_m, day_val)], cand_m
        return None, cur_m

    exprs = re.findall(
        r"(?:(?:\d{1,2}/)?\d{1,2})(?:\s*(?:[~〜～\-⇒→]+|[・、,])\s*(?:\d{1,2}/)?\d{1,2})*",
        norm,
    )
    result: Set[date] = set()
    cur_month = period_start.month
    for expr in exprs:
        for part in re.split(r"[・、,]", expr):
            part = re.sub(r"\s+", "", part)
            if not part:
                continue
            range_parts = re.split(r"[~〜～\-⇒→]+", part, maxsplit=1)
            if len(range_parts) == 2:
                m_l = re.match(r"^(?:(\d{1,2})/)?(\d{1,2})$", range_parts[0])
                m_r = re.match(r"^(?:(\d{1,2})/)?(\d{1,2})$", range_parts[1])
                if not m_l or not m_r:
                    continue
                d1, cur_month = resolve_md(
                    int(m_l.group(1)) if m_l.group(1) else None,
                    int(m_l.group(2)),
                    cur_month,
                )
                d2, cur_month = resolve_md(
                    int(m_r.group(1)) if m_r.group(1) else None,
                    int(m_r.group(2)),
                    cur_month,
                )
                if d1 and d2 and d1 <= d2:
                    it = d1
                    while it <= d2:
                        result.add(it)
                        it += timedelta(days=1)
            else:
                m_s = re.match(r"^(?:(\d{1,2})/)?(\d{1,2})$", part)
                if not m_s:
                    continue
                dt, cur_month = resolve_md(
                    int(m_s.group(1)) if m_s.group(1) else None,
                    int(m_s.group(2)),
                    cur_month,
                )
                if dt:
                    result.add(dt)
    return result


def _extract_cv8_title(title_td_html: str) -> str:
    """第1セルの HTML から作品名と字幕/吹替アイコンを抽出・正規化する。"""
    is_sub = False
    is_dub = False
    for img_m in re.finditer(r"<img\b([^>]*)>", title_td_html, re.IGNORECASE):
        src = get_attr(img_m.group(1), "src").lower()
        if "ic_jimaku" in src or "jimaku" in src:
            is_sub = True
        if "ic_fukikae" in src or "fukikae" in src:
            is_dub = True

    with_spaces = re.sub(r"<br\b[^>]*>", " ", title_td_html, flags=re.IGNORECASE)
    title = re.sub(r"[\s　]+", " ", clean_text(with_spaces)).strip()
    if not title:
        return ""

    if is_sub and "字幕" not in title:
        title = f"{title}（字幕）"
    elif is_dub and "吹替" not in title:
        title = f"{title}（吹替）"
    return title


def _split_times_and_notes(time_td_html: str) -> Tuple[str, str]:
    """第3セルを上映時刻部分と注記部分 (<p> または sankaku.gif 以降) に分割する。"""
    split_m = re.search(
        r"<p\b[^>]*>|<img\b[^>]*sankaku\.gif",
        time_td_html,
        re.IGNORECASE,
    )
    if not split_m:
        return time_td_html, ""
    return time_td_html[: split_m.start()], time_td_html[split_m.start() :]


def _is_excluded_by_note(
    notes_html: str,
    target_date: date,
    period_start: date,
    period_end: date,
) -> bool:
    if not notes_html:
        return False
    notes_norm = unicodedata.normalize("NFKC", clean_text(notes_html))
    if not notes_norm:
        return False
    if "休映" in notes_norm or "上映なし" in notes_norm:
        excluded = _expand_period_dates(notes_norm, period_start, period_end)
        if excluded and target_date in excluded:
            return True
    if ("のみ上映" in notes_norm or "限定上映" in notes_norm) and re.search(
        r"\d{1,2}\s*[月/(]", notes_norm
    ):
        allowed = _expand_period_dates(notes_norm, period_start, period_end)
        if allowed and target_date not in allowed:
            return True
    return False


def parse_cinemavillage8_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinemavillage8",
    info_url: str = "https://www.cinemavillage8.com/timetable/timetable.html",
) -> List[MovieSchedule]:
    """
    シネマヴィレッジ8・イオン柏のタイムテーブル HTML (timetable.html) から
    target_date の MovieSchedule リストを構築する。
    """
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")

    current_period: Optional[Tuple[date, date]] = None
    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0

    for tr_html in _iter_leaf_trs(html):
        tds = _iter_leaf_tds(tr_html)
        if not tds:
            continue

        is_week_header = any(
            "week-main" in get_attr(attrs, "class").split() for attrs, _ in tds
        )
        if is_week_header:
            header_text = " ".join(clean_text(body) for _, body in tds)
            period = parse_cinemavillage8_period(header_text, target_date)
            if period is not None:
                current_period = period
            continue

        if current_period is None:
            continue
        period_start, period_end = current_period
        if not (period_start <= target_date <= period_end):
            continue

        if len(tds) != 3:
            continue

        runtime_norm = unicodedata.normalize("NFKC", clean_text(tds[1][1])).strip()
        rt_m = _RUNTIME_CELL_RE.fullmatch(runtime_norm)
        if not rt_m:
            continue
        runtime_minutes = int(rt_m.group(1))
        if not (1 <= runtime_minutes <= 600):
            continue

        title = _extract_cv8_title(tds[0][1])
        if not title:
            continue

        times_html, notes_html = _split_times_and_notes(tds[2][1])
        if _is_excluded_by_note(notes_html, target_date, period_start, period_end):
            continue

        times_norm = unicodedata.normalize("NFKC", clean_text(times_html))
        start_times = [pad_hhmm(t) for t in _TIME_RE.findall(times_norm)]
        if not start_times:
            continue

        bucket = grouped.get(title)
        if bucket is None:
            movie_seq += 1
            movie_id = f"{safe_theater}_{date_compact}_m{movie_seq}"
            bucket = {
                "movie_id": movie_id,
                "info_url": info_url,
                "screenings": [],
                "seen_starts": set(),
            }
            grouped[title] = bucket

        screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
        seen_starts: Set[str] = bucket["seen_starts"]  # type: ignore[assignment]
        screen_name = "シアター未定"
        tags = extract_special_tags(title, screen_name)

        for start_time in start_times:
            if start_time in seen_starts:
                continue
            seen_starts.add(start_time)
            end_time = _calculate_end_time(start_time, runtime_minutes)
            event_id = (
                f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"
            )
            screenings_list.append(
                Screening(
                    event_id=event_id,
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=list(tags),
                )
            )

    movies: List[MovieSchedule] = []
    for title, bucket in grouped.items():
        screenings_list = bucket["screenings"]  # type: ignore[assignment]
        if not screenings_list:
            continue
        screenings_list.sort(key=lambda s: (s.start_time, s.end_time))
        movies.append(
            MovieSchedule(
                movie_id=str(bucket["movie_id"]),
                movie_title=title,
                screenings=screenings_list,
                info_url=str(bucket["info_url"]),
            )
        )

    movies.sort(
        key=lambda m: (
            m.screenings[0].start_time if m.screenings else "99:99",
            m.movie_title.lower(),
        )
    )
    return movies


class CinemaVillage8Provider(BaseCinemaProvider):
    """青森県つがる市 シネマヴィレッジ8・イオン柏向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "cinemavillage8"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = str(
            info.get("base_url") or "https://www.cinemavillage8.com"
        ).strip()
        schedule_url = build_safe_url(
            base_url, path_segments=["timetable", "timetable.html"]
        )
        html = self._fetch_html(
            schedule_url,
            encoding="cp932",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_cinemavillage8_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
