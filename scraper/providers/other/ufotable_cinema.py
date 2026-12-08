from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_SCHEDULEDATE_DIV_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bscheduledate\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_LINK_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_RANGE_RE = re.compile(
    r"(\d{1,2})\s*/\s*(\d{1,2})(?:\s*\([^)]*\))?\s*[~〜～\-]+\s*(?:(\d{1,2})\s*/\s*)?(\d{1,2})"
)
_SINGLE_MD_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})")
_TABLE_RE = re.compile(
    r'<table\b[^>]*\bclass\s*=\s*["\'][^"\']*\btype1\b[^"\']*["\'][^>]*>(.*?)</table>',
    re.DOTALL | re.IGNORECASE,
)
_TH_RE = re.compile(r"<th\b[^>]*>(.*?)</th>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_THEATER_TD_RE = re.compile(
    r'<td\b[^>]*\bclass\s*=\s*["\'][^"\']*\btheater\b[^"\']*["\'][^>]*>(.*?)</td>',
    re.DOTALL | re.IGNORECASE,
)
_START_TD_RE = re.compile(
    r'<td\b[^>]*\bclass\s*=\s*["\'][^"\']*\bstart\b[^"\']*["\'][^>]*>(.*?)</td>',
    re.DOTALL | re.IGNORECASE,
)
_END_DIV_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bend\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _resolve_date_near(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def _matches_tab_date(label: str, target_date: date) -> bool:
    norm = unicodedata.normalize("NFKC", label)
    range_m = _RANGE_RE.search(norm)
    if range_m:
        start_m, start_d = int(range_m.group(1)), int(range_m.group(2))
        end_m = int(range_m.group(3)) if range_m.group(3) else start_m
        end_d = int(range_m.group(4))
        start_dt = _resolve_date_near(start_m, start_d, target_date)
        if not start_dt:
            return False
        end_dt = _resolve_date_near(end_m, end_d, start_dt)
        if not end_dt:
            return False
        if end_dt < start_dt:
            try:
                end_dt = date(end_dt.year + 1, end_m, end_d)
            except ValueError:
                return False
        return start_dt <= target_date <= end_dt

    single_m = _SINGLE_MD_RE.search(norm)
    if single_m:
        dt = _resolve_date_near(int(single_m.group(1)), int(single_m.group(2)), target_date)
        return dt == target_date
    return False


def find_ufotable_tab_href(html: str, target_date: date) -> str:
    """ufotable CINEMA の日付タブから対象日付に一致する HTML ファイル名（href）を返す。"""
    if not html:
        return ""
    div_m = _SCHEDULEDATE_DIV_RE.search(html)
    if not div_m:
        return ""
    for attrs, inner in _LINK_RE.findall(div_m.group(1)):
        href = get_attr(attrs, "href").strip()
        label = clean_text(inner)
        if href and label and _matches_tab_date(label, target_date):
            return href
    return ""


def parse_ufotable_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "ufotable_cinema",
    info_url_resolver: Optional[object] = None,
) -> List[MovieSchedule]:
    """ufotable CINEMA の schedule*.html をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for table_html in _TABLE_RE.findall(html):
        th_m = _TH_RE.search(table_html)
        if not th_m:
            continue
        th_inner = th_m.group(1)
        title = clean_text(th_inner)
        if not title:
            continue

        raw_href = ""
        link_m = _LINK_RE.search(th_inner)
        if link_m:
            raw_href = get_attr(link_m.group(1), "href")

        movie_info_url = None
        if callable(info_url_resolver):
            movie_info_url = info_url_resolver(safe_theater, raw_href) or None

        for tr_html in _TR_RE.findall(table_html):
            theater_m = _THEATER_TD_RE.search(tr_html)
            if not theater_m:
                continue
            screen_name = clean_text(theater_m.group(1)) or "シアター1"

            for slot_idx, start_inner in enumerate(_START_TD_RE.findall(tr_html), start=1):
                end_m = _END_DIV_RE.search(start_inner)
                end_raw = unicodedata.normalize("NFKC", clean_text(end_m.group(1))) if end_m else ""
                start_only = _END_DIV_RE.sub("", start_inner)
                start_norm = unicodedata.normalize("NFKC", clean_text(start_only))

                start_tm = _TIME_RE.search(start_norm)
                if not start_tm:
                    continue
                start_time = pad_hhmm(start_tm.group(1))

                end_tm = _TIME_RE.search(end_raw)
                end_time = pad_hhmm(end_tm.group(1)) if end_tm else ""

                if title not in movies_map:
                    movies_map[title] = MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                        movie_title=title,
                        screenings=[],
                        info_url=movie_info_url,
                    )
                    movies_order.append(title)

                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}_{slot_idx}",
                        screen_name=screen_name,
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=extract_special_tags(title, screen_name),
                    )
                )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    for movie in movies:
        movie.screenings.sort(key=lambda s: (s.start_time, s.screen_name))
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class UfotableCinemaProvider(BaseCinemaProvider):
    """ufotable CINEMA（徳島市）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "ufotable_cinema"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://www.ufotable.com"
        index_url = build_safe_url(base_url, path_segments=["cinema", "schedule.html"])
        index_html = self._fetch_html(
            index_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        tab_href = find_ufotable_tab_href(index_html, target_date)
        if not tab_href:
            return []

        target_html = index_html
        tab_file = tab_href.lstrip("./").split("/")[-1]
        if tab_file and tab_file != "schedule.html":
            tab_url = build_safe_url(base_url, path_segments=["cinema", tab_file])
            target_html = self._fetch_html(
                tab_url,
                encoding="utf-8",
                context=f"{safe_theater}:{tab_file}",
                ignore_404=True,
            )

        return parse_ufotable_schedule_html(
            html=target_html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=lambda tid, href: self.resolve_movie_info_url(
                tid, f"/cinema/{href.lstrip('./')}" if href and not href.startswith(("/", "http")) else href
            ),
        )
