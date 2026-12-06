from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_DAY_BLOCK_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bcy-schedule-day\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bcy-schedule-date\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_SHOW_ROW_RE = re.compile(
    r'<a\b([^>]*\bclass\s*=\s*["\'][^"\']*\bcy-show-row\b[^"\']*["\'][^>]*)>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_SPAN_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bcy-show-time\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_SPAN_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bcy-show-title\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_MD_RE = re.compile(r"(\d{1,2})\s*月\s*(\d{1,2})")
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


def parse_cineyama_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cineyama",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """山梨・上野原 CineYama の /schedule HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, day_inner in extract_balanced_elements(html, "div", _DAY_BLOCK_RE):
        date_m = _DATE_RE.search(day_inner)
        if not date_m:
            continue
        md_m = _MD_RE.search(clean_text(date_m.group(1)))
        if not md_m:
            continue
        if (int(md_m.group(1)), int(md_m.group(2))) != target_md:
            continue

        for row_m in _SHOW_ROW_RE.finditer(day_inner):
            row_attrs = row_m.group(1)
            row_inner = row_m.group(2)

            time_m = _TIME_SPAN_RE.search(row_inner)
            title_m = _TITLE_SPAN_RE.search(row_inner)
            if not time_m or not title_m:
                continue

            times = _TIME_RE.findall(clean_text(time_m.group(1)))
            if not times:
                continue
            start_time = pad_hhmm(times[0])

            title = clean_text(title_m.group(1))
            if not title:
                continue

            raw_href = get_attr(row_attrs, "href")
            info_url: Optional[str] = None
            if raw_href and info_url_resolver is not None:
                info_url = info_url_resolver(safe_theater, raw_href) or None

            if title not in movies_map:
                movies_order.append(title)
                movies_map[title] = MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies_order)}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=[],
                )
            elif info_url and not movies_map[title].info_url:
                movies_map[title].info_url = info_url

            movie_idx = movies_order.index(title) + 1
            existing_starts = {s.start_time for s in movies_map[title].screenings}
            if start_time in existing_starts:
                continue

            tags = extract_special_tags(title, "")
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                    screen_name="スクリーン1",
                    start_time=start_time,
                    end_time="",
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=tags,
                )
            )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class CineYamaProvider(BaseCinemaProvider):
    """山梨・上野原 CineYama 用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "cineyama"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.cineyama.com"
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
        base_url = theater_info.get("base_url") or "https://www.cineyama.com"
        schedule_url = build_safe_url(base_url, ["schedule"])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_cineyama_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
