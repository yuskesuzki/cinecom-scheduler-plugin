from datetime import date, timedelta
import re
from typing import Dict, List, Optional, Set, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    pad_hhmm,
)

_TIME_RANGE_RE = re.compile(r"(\d{1,2}:\d{2})\s*[~〜～\-]+\s*(\d{1,2}:\d{2})")


def parse_cinemataurus_period(
    text: str, reference_date: date
) -> Optional[Tuple[date, date]]:
    """
    '１１月２８日(土)～１２月４日(金)' や '11/28(土)～12/4(金)' 形式の期間を
    (start_date, end_date) に解決する。
    """
    if not text:
        return None
    norm = unicodedata.normalize("NFKC", clean_text(text))
    m = re.search(
        r"(\d{1,2})\s*[月/]\s*(\d{1,2})\s*日?\s*(?:\([^)]*\))*\s*[~〜～\-⇒→]+\s*(\d{1,2})\s*[月/]\s*(\d{1,2})\s*日?",
        norm,
    )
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


def _resolve_taurus_single_date(
    month: int, day: int, period_start: date, period_end: date
) -> Optional[date]:
    candidates: List[date] = []
    for year in (period_start.year, period_start.year + 1):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if period_start <= d <= period_end:
            return d
        if d >= period_start:
            candidates.append(d)
    if candidates:
        return min(candidates)
    try:
        return date(period_start.year, month, day)
    except ValueError:
        return None


def _expand_taurus_dates(
    spec_text: str, period_start: date, period_end: date
) -> Set[date]:
    """
    '＊１１月２１日(土)～２３日(月・祝))' や '＊(注)今週は１１月３０日(月)が休館日となります。'
    等から [period_start, period_end] 内の date 集合を展開する。
    """
    if not spec_text or period_end < period_start:
        return set()

    norm = unicodedata.normalize("NFKC", clean_text(spec_text))
    norm = _TIME_RANGE_RE.sub(" ", norm)
    norm = re.sub(r"\([^)]*\)+", "", norm)
    norm = re.sub(r"[()]", "", norm)
    norm = re.sub(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日?", r"\1/\2", norm)
    norm = re.sub(r"(\d{1,2})\s*日", r"\1", norm)

    md_to_date: Dict[Tuple[int, int], date] = {}
    cur = period_start
    while cur <= period_end:
        md_to_date[(cur.month, cur.day)] = cur
        cur += timedelta(days=1)

    exprs = re.findall(
        r"(?:(?:\d{1,2}/)?\d{1,2})(?:\s*(?:[~〜～\-⇒→]+|[・、,])\s*(?:\d{1,2}/)?\d{1,2})*",
        norm,
    )

    def resolve_part_md(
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
                d1, cur_month = resolve_part_md(
                    int(m_l.group(1)) if m_l.group(1) else None,
                    int(m_l.group(2)),
                    cur_month,
                )
                d2, cur_month = resolve_part_md(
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
                dt, cur_month = resolve_part_md(
                    int(m_s.group(1)) if m_s.group(1) else None,
                    int(m_s.group(2)),
                    cur_month,
                )
                if dt:
                    result.add(dt)

    return result


def parse_cinemataurus_index(
    html: str, reference_date: date
) -> List[Tuple[date, date, str]]:
    """
    timeiframe.php の HTML から (start_date, end_date, topic_id) の一覧を抽出する。
    """
    if not html:
        return []

    results: List[Tuple[date, date, str]] = []
    seen_ids: Set[str] = set()
    for m in re.finditer(
        r'<a\b[^>]*\bhref\s*=\s*(?:"[^"]*topic_d\.php\?id=(\d+)[^"]*"|\'[^\']*topic_d\.php\?id=(\d+)[^\']*\')[^>]*>(.*?)</a>',
        html,
        re.S | re.I,
    ):
        topic_id = (m.group(1) or m.group(2) or "").strip()
        if not topic_id or topic_id in seen_ids:
            continue
        period = parse_cinemataurus_period(clean_text(m.group(3)), reference_date)
        if not period:
            continue
        seen_ids.add(topic_id)
        results.append((period[0], period[1], topic_id))
    return results


def _extract_taurus_lines(html: str) -> List[str]:
    detail_re = re.compile(
        r'<div\b([^>]*\bclass\s*=\s*(?:"[^"]*\bdetailText\b[^"]*"|\'[^\']*\bdetailText\b[^\']*\')[^>]*)>',
        re.IGNORECASE,
    )
    blocks = extract_balanced_elements(html, "div", detail_re)
    body = blocks[0][1] if blocks else html

    normalized = re.sub(r"<br\s*/?>", "\n", body, flags=re.IGNORECASE)
    normalized = re.sub(r"</?p\b[^>]*>", "\n", normalized, flags=re.IGNORECASE)

    lines: List[str] = []
    for raw_line in normalized.splitlines():
        txt = unicodedata.normalize("NFKC", clean_text(raw_line))
        if txt:
            lines.append(txt)
    return lines


def parse_cinemataurus_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinema_taurus",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """
    シネマトーラス topic_d.php?id=... HTML から target_date の MovieSchedule リストを返す。
    """
    if not html or not html.strip():
        return []

    lines = _extract_taurus_lines(html)
    h2_m = re.search(r"<h2\b[^>]*>(.*?)</h2>", html, re.S | re.I)
    period = (
        parse_cinemataurus_period(clean_text(h2_m.group(1)), target_date)
        if h2_m
        else None
    )
    if not period:
        for line in lines[:3]:
            period = parse_cinemataurus_period(line, target_date)
            if period:
                break

    if not period:
        return []
    period_start, period_end = period
    if not (period_start <= target_date <= period_end):
        return []

    for line in lines:
        if "休館" in line:
            closed_dates = _expand_taurus_dates(line, period_start, period_end)
            if target_date in closed_dates:
                return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0
    current_movie: Optional[str] = None
    current_until: Optional[date] = None

    for line in lines:
        if "タイムスケジュール" in line or "休館" in line:
            continue
        if re.match(r"^(?:[*＊])?\(注\)", line):
            continue

        time_matches = list(_TIME_RANGE_RE.finditer(line))
        if not time_matches:
            if line.startswith(("★", "☆")) or ("「" in line and "」" in line):
                title_m = re.search(r"「([^」]+)」", line)
                if title_m:
                    title = clean_text(title_m.group(1))
                else:
                    title = re.sub(r"^[★☆＊*\s]+", "", line)
                    title = re.sub(
                        r"\s*\d{1,2}\s*[月/]\s*\d{1,2}\s*日?.*まで.*$",
                        "",
                        title,
                    ).strip()
                if not title:
                    continue

                until_m = re.search(
                    r"(\d{1,2})\s*[月/]\s*(\d{1,2})\s*日?(?:\([^)]*\))*\s*まで",
                    line,
                )
                if until_m:
                    until_d = _resolve_taurus_single_date(
                        int(until_m.group(1)),
                        int(until_m.group(2)),
                        period_start,
                        period_end,
                    )
                    current_until = (
                        until_d
                        if (until_d and period_start <= until_d < period_end)
                        else None
                    )
                else:
                    current_until = None
                current_movie = title
            continue

        if not current_movie:
            continue

        prefix = line[: time_matches[0].start()].strip()
        if re.search(r"\d{1,2}\s*[月/]\s*\d{1,2}", prefix):
            row_dates = _expand_taurus_dates(prefix, period_start, period_end)
            if target_date not in row_dates:
                continue
        elif current_until is not None and target_date > current_until:
            continue

        for tm in time_matches:
            start_time = pad_hhmm(tm.group(1))
            end_time = pad_hhmm(tm.group(2))

            bucket = grouped.get(current_movie)
            if bucket is None:
                movie_seq += 1
                movie_id = f"{safe_theater}_{date_compact}_m{movie_seq}"
                bucket = {
                    "movie_id": movie_id,
                    "info_url": info_url,
                    "screenings": [],
                }
                grouped[current_movie] = bucket

            screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
            screen_name = "スクリーン1"
            event_id = (
                f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"
            )
            tags = extract_special_tags(current_movie, screen_name)
            screenings_list.append(
                Screening(
                    event_id=event_id,
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=tags,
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
                info_url=bucket["info_url"],  # type: ignore[arg-type]
            )
        )

    movies.sort(
        key=lambda m: (
            m.screenings[0].start_time if m.screenings else "99:99",
            m.movie_title.lower(),
        )
    )
    return movies


class CinemaTaurusProvider(BaseCinemaProvider):
    """
    苫小牧シネマトーラス向け Provider。
    """

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "cinemataurus"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://cinema-taurus.info"

        index_url = build_safe_url(base_url, path_segments=["timeiframe.php"])
        index_html = self._fetch_html(
            index_url,
            encoding="utf-8",
            context=f"{safe_theater}:index",
            ignore_404=True,
        )
        if not index_html:
            return []

        entries = parse_cinemataurus_index(index_html, target_date)
        topic_id: Optional[str] = None
        for start_d, end_d, tid in entries:
            if start_d <= target_date <= end_d:
                topic_id = tid
                break
        if not topic_id:
            return []

        detail_url = build_safe_url(
            base_url,
            path_segments=["timetable", "topic_d.php"],
            query_params={"id": sanitize_identifier(topic_id)},
        )
        detail_html = self._fetch_html(
            detail_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not detail_html:
            return []

        return parse_cinemataurus_schedule_html(
            html=detail_html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=detail_url,
        )
