from datetime import date, timedelta
import re
from typing import Callable, Dict, List, Optional, Set, Tuple
import unicodedata
import urllib.parse

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    pad_hhmm,
)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_IRIS_HOST = "www.cinemairis.com"
_TIME_RANGE_RE = re.compile(r"(\d{1,2}:\d{2})\s*[~〜～\-]+\s*(\d{1,2}:\d{2})")


def _build_cinemairis_safe_url(
    base_url: str, raw_href: Optional[str], fallback: str = ""
) -> str:
    """
    シネマアイリス（Google Sites）の日本語パスを含むURLを安全に検証・再構築する。
    """
    if not raw_href or not isinstance(raw_href, str) or _CONTROL_CHARS_RE.search(raw_href):
        return fallback

    raw_trimmed = raw_href.strip()
    if ".." in raw_trimmed or ".." in urllib.parse.unquote(raw_trimmed):
        return fallback

    joined = urllib.parse.urljoin(base_url.rstrip("/") + "/", raw_trimmed)
    parsed = urllib.parse.urlparse(joined)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host != _IRIS_HOST:
        return fallback

    unquoted_path = urllib.parse.unquote(parsed.path or "")
    if _CONTROL_CHARS_RE.search(unquoted_path):
        return fallback

    segments = [seg for seg in unquoted_path.split("/") if seg]
    if not segments:
        return fallback

    for seg in segments:
        if len(seg) > 128 or ".." in seg or seg.startswith("."):
            return fallback

    try:
        return build_safe_url(f"https://{host}", path_segments=segments)
    except UnsafeUrlError:
        return fallback


def parse_cinemairis_period(
    text: str, reference_date: date
) -> Optional[Tuple[date, date]]:
    """
    '11/27(金)～12/3(木)' 形式の期間表記を (start_date, end_date) に解決する。
    """
    if not text:
        return None
    norm = unicodedata.normalize("NFKC", clean_text(text))
    m = re.search(
        r"(\d{1,2})/(\d{1,2})\s*(?:\([^)]*\))?\s*[~〜～\-⇒→]+\s*(\d{1,2})/(\d{1,2})",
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


def _expand_iris_day_spec(
    spec_text: str, period_start: date, period_end: date
) -> Set[date]:
    """
    '※29(日)上映なし' や '11/29(日)・30(月)' 等から [period_start, period_end] 内の日付を展開する。
    """
    if not spec_text or period_end < period_start:
        return set()

    norm = unicodedata.normalize("NFKC", clean_text(spec_text))
    norm = _TIME_RANGE_RE.sub(" ", norm)
    norm = re.sub(r"\d+\s*円", " ", norm)

    md_to_date: Dict[Tuple[int, int], date] = {}
    cur = period_start
    while cur <= period_end:
        md_to_date[(cur.month, cur.day)] = cur
        cur += timedelta(days=1)

    tokens = re.findall(
        r"(?:(\d{1,2})/)?(\d{1,2})\s*\([^)]*\)"
        r"|(\d{1,2})/(\d{1,2})",
        norm,
    )
    # Also support ranges like 29(日)～12/1(火)
    range_matches = re.findall(
        r"(?:(\d{1,2})/)?(\d{1,2})\s*(?:\([^)]*\))?\s*[~〜～\-⇒→]+\s*(?:(\d{1,2})/)?(\d{1,2})\s*(?:\([^)]*\))?",
        norm,
    )

    def resolve_day(m_opt: Optional[int], d_val: int, fallback_month: int) -> Optional[date]:
        if m_opt is not None:
            return md_to_date.get((m_opt, d_val))
        if (fallback_month, d_val) in md_to_date:
            return md_to_date[(fallback_month, d_val)]
        for cand_m in (period_start.month, period_end.month):
            if (cand_m, d_val) in md_to_date:
                return md_to_date[(cand_m, d_val)]
        return None

    result: Set[date] = set()
    cur_month = period_start.month

    for m1, d1_s, m2, d2_s in range_matches:
        mo1 = int(m1) if m1 else None
        dt1 = resolve_day(mo1, int(d1_s), cur_month)
        if dt1:
            cur_month = dt1.month
        mo2 = int(m2) if m2 else None
        dt2 = resolve_day(mo2, int(d2_s), cur_month)
        if dt2:
            cur_month = dt2.month
        if dt1 and dt2 and dt1 <= dt2:
            it = dt1
            while it <= dt2:
                result.add(it)
                it += timedelta(days=1)

    cur_month = period_start.month
    for m_a, d_a, m_b, d_b in tokens:
        if d_a:
            mo = int(m_a) if m_a else None
            dt = resolve_day(mo, int(d_a), cur_month)
        else:
            dt = resolve_day(int(m_b), int(d_b), cur_month)
        if dt:
            cur_month = dt.month
            result.add(dt)

    return result


def parse_cinemairis_schedule_index(
    html: str, reference_date: date
) -> List[Tuple[date, date, str]]:
    """
    https://www.cinemairis.com/schedule の HTML から週間スケジュールページ
    (start_date, end_date, href) 一覧を抽出する。
    """
    if not html:
        return []
    main_m = re.search(r'\brole\s*=\s*["\']?main["\']?[^>]*>(.*)', html, re.S | re.I)
    area = main_m.group(1) if main_m else html

    results: List[Tuple[date, date, str]] = []
    seen_hrefs: Set[str] = set()
    for m in re.finditer(
        r'<a\b[^>]*\bhref\s*=\s*(?:"([^"]+)"|\'([^\']+)\')[^>]*>(.*?)</a>',
        area,
        re.S | re.I,
    ):
        raw_href = (m.group(1) or m.group(2) or "").strip()
        if not raw_href or raw_href in seen_hrefs:
            continue
        parsed_path = urllib.parse.unquote(urllib.parse.urlparse(raw_href).path or "")
        if not parsed_path.startswith("/schedule/"):
            continue
        period = parse_cinemairis_period(clean_text(m.group(3)), reference_date)
        if not period:
            continue
        seen_hrefs.add(raw_href)
        results.append((period[0], period[1], raw_href))
    return results


def parse_cinemairis_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinema_iris",
    info_url_builder: Optional[Callable[[str, Optional[str]], str]] = None,
) -> List[MovieSchedule]:
    """
    シネマアイリスの週間スケジュールサブページ HTML から target_date の MovieSchedule を抽出する。
    """
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")

    main_m = re.search(r'\brole\s*=\s*["\']?main["\']?[^>]*>(.*)', html, re.S | re.I)
    area = main_m.group(1) if main_m else html

    section_re = re.compile(r"<section\b([^>]*)>", re.IGNORECASE)
    sections = extract_balanced_elements(area, "section", section_re)
    if not sections:
        return []

    page_period: Optional[Tuple[date, date]] = None
    for _, sec_html in sections:
        for txt_m in re.finditer(
            r"<(?:h[1-6]|p)\b[^>]*>(.*?)</(?:h[1-6]|p)>",
            sec_html,
            re.S | re.I,
        ):
            cand = parse_cinemairis_period(clean_text(txt_m.group(1)), target_date)
            if cand:
                page_period = cand
                break
        if page_period:
            break

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0

    for _, sec_html in sections:
        h_m = re.search(r"<h3\b[^>]*>(.*?)</h3>", sec_html, re.S | re.I)
        if not h_m:
            h_m = re.search(r"<h2\b[^>]*>(.*?)</h2>", sec_html, re.S | re.I)
        if not h_m:
            continue

        title = clean_text(h_m.group(1))
        if not title or title.lower() == "schedule":
            continue
        # 期間見出しのみのセクションは作品ではない
        if parse_cinemairis_period(title, target_date) and not _TIME_RANGE_RE.search(sec_html):
            continue

        movie_href: Optional[str] = None
        for link_m in re.finditer(
            r'<a\b[^>]*\bhref\s*=\s*(?:"([^"]*)"|\'([^\']*)\')[^>]*>',
            sec_html,
            re.I,
        ):
            cand_href = (link_m.group(1) or link_m.group(2) or "").strip()
            unq_path = urllib.parse.unquote(urllib.parse.urlparse(cand_href).path or "")
            if unq_path.startswith("/movie/"):
                movie_href = cand_href
                break

        resolved_info_url = (
            info_url_builder(safe_theater, movie_href) if info_url_builder else None
        )

        active_period = page_period
        p_blocks = re.findall(r"<p\b[^>]*>(.*?)</p>", sec_html, re.S | re.I)
        lines: List[str] = []
        for pb in p_blocks:
            for part in re.split(r"<br\s*/?>", pb, flags=re.IGNORECASE):
                txt = clean_text(part)
                if txt:
                    lines.append(txt)

        for raw_line in lines:
            norm_line = unicodedata.normalize("NFKC", raw_line)
            tm = _TIME_RANGE_RE.search(norm_line)
            if not tm:
                p_cand = parse_cinemairis_period(norm_line, target_date)
                if p_cand:
                    active_period = p_cand
                continue

            eff_period = active_period
            if eff_period and not (eff_period[0] <= target_date <= eff_period[1]):
                continue

            note_text = norm_line[tm.end() :].strip()
            if "上映なし" in norm_line or "休映" in norm_line:
                if eff_period:
                    excluded = _expand_iris_day_spec(norm_line, eff_period[0], eff_period[1])
                    if target_date in excluded:
                        continue
            if ("のみ" in note_text or "限定" in note_text) and re.search(
                r"\d{1,2}\s*(?:/|\()", note_text
            ):
                if eff_period:
                    only_dates = _expand_iris_day_spec(
                        note_text, eff_period[0], eff_period[1]
                    )
                    if only_dates and target_date not in only_dates:
                        continue

            start_time = pad_hhmm(tm.group(1))
            end_time = pad_hhmm(tm.group(2))

            bucket = grouped.get(title)
            if bucket is None:
                movie_seq += 1
                movie_id = f"{safe_theater}_{date_compact}_m{movie_seq}"
                bucket = {
                    "movie_id": movie_id,
                    "info_url": resolved_info_url,
                    "screenings": [],
                }
                grouped[title] = bucket

            screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
            screen_name = "スクリーン1"
            event_id = (
                f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"
            )
            tags = extract_special_tags(title, screen_name, norm_line)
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


class CinemaIrisProvider(BaseCinemaProvider):
    """
    函館シネマアイリス向け Provider。
    """

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "cinemairis"
    BASE_BOOKING_URL: str = ""

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str]
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or f"https://{_IRIS_HOST}"
        fallback = (
            theater_info.get("official_url") or f"https://{_IRIS_HOST}/schedule"
        )
        return _build_cinemairis_safe_url(base_url, raw_href, fallback=fallback)

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or f"https://{_IRIS_HOST}"

        index_url = build_safe_url(base_url, path_segments=["schedule"])
        index_html = self._fetch_html(
            index_url,
            encoding="utf-8",
            context=f"{safe_theater}:index",
            ignore_404=True,
        )
        if not index_html:
            return []

        entries = parse_cinemairis_schedule_index(index_html, target_date)
        target_href: Optional[str] = None
        for start_d, end_d, href in entries:
            if start_d <= target_date <= end_d:
                target_href = href
                break
        if not target_href:
            return []

        sub_url = _build_cinemairis_safe_url(base_url, target_href, fallback="")
        if not sub_url:
            return []

        sub_html = self._fetch_html(
            sub_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not sub_html:
            return []

        return parse_cinemairis_schedule_html(
            html=sub_html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_builder=self.resolve_movie_info_url,
        )
