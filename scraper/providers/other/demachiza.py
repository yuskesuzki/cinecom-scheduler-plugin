from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_DATE_TITLE_SPLIT_RE = re.compile(
    r'<h3\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-item-date\b[^"\']*["\'][^>]*>(.*?)</h3>',
    re.DOTALL | re.IGNORECASE,
)
_PROG_ITEM_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-program-item\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>", re.IGNORECASE)
_PROG_TITLE_RE = re.compile(
    r'<h4\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-program-title\b[^"\']*["\'][^>]*>(.*?)</h4>',
    re.DOTALL | re.IGNORECASE,
)
_TIMES_UL_RE = re.compile(
    r'<ul\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-program-times\b[^"\']*["\'][^>]*>(.*?)</ul>',
    re.DOTALL | re.IGNORECASE,
)
_LI_RE = re.compile(r"<li\b[^>]*>(.*?)</li>", re.DOTALL | re.IGNORECASE)
_MD_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def parse_demachiza_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "demachiza",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """京都 出町座 /schedule HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _DATE_TITLE_SPLIT_RE.split(html)
    if len(parts) < 3:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for idx in range(1, len(parts), 2):
        date_text = clean_text(parts[idx])
        md_m = _MD_RE.search(date_text)
        if not md_m or (int(md_m.group(1)), int(md_m.group(2))) != target_md:
            continue

        day_html = parts[idx + 1] if idx + 1 < len(parts) else ""
        for item_html in _PROG_ITEM_RE.findall(day_html):
            ttl_m = _PROG_TITLE_RE.search(item_html)
            if not ttl_m:
                continue
            title = clean_text(ttl_m.group(1))
            if not title or "営業時間" in title or "休館" in title:
                continue

            info_url: Optional[str] = None
            a_m = _ANCHOR_RE.search(item_html)
            if a_m and info_url_resolver is not None:
                raw_href = get_attr(a_m.group(1), "href")
                if raw_href:
                    info_url = info_url_resolver(safe_theater, raw_href) or None

            ul_m = _TIMES_UL_RE.search(item_html)
            if not ul_m:
                continue

            for li_html in _LI_RE.findall(ul_m.group(1)):
                times = _TIME_RE.findall(clean_text(li_html))
                if not times:
                    continue
                start_time = pad_hhmm(times[0])
                end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

                if title not in movies_map:
                    movies_order.append(title)
                    movies_map[title] = MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies_order)}",
                        movie_title=title,
                        info_url=info_url,
                        screenings=[],
                    )
                movie_idx = movies_order.index(title) + 1
                if start_time in {s.start_time for s in movies_map[title].screenings}:
                    continue
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="スクリーン1",
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=extract_special_tags(title, ""),
                    )
                )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class DemachizaProvider(BaseCinemaProvider):
    """京都 出町座用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "demachiza"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://demachiza.com"
        raw_official = theater_info.get("official_url") or f"{base_url}/schedule"
        try:
            safe_fallback = build_safe_url(raw_official)
        except UnsafeUrlError:
            safe_fallback = ""
        if not raw_href:
            return safe_fallback
        return self.build_same_host_info_url(base_url, raw_href, fallback=safe_fallback)

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://demachiza.com"
        schedule_url = build_safe_url(base_url, ["schedule"])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_demachiza_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
