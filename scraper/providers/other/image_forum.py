from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

_DAY_BOX_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-day-box\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_DAY_TITLE_RE = re.compile(
    r'class\s*=\s*["\'][^"\']*schedule-day-title[^"\']*["\'][^>]*>(.*?)</h2>',
    re.DOTALL | re.IGNORECASE,
)
_MD_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})")
_TABLE_RE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_CAPTION_ALT_RE = re.compile(r'<caption\b[^>]*>.*?alt\s*=\s*["\']([^"\']+)["\']', re.DOTALL | re.IGNORECASE)
_TD_SCHEBOX_RE = re.compile(
    r'<td\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschebox\b[^"\']*["\'][^>]*>(.*?)</td>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_P_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _normalize_image_forum_screen_name(raw_alt: str) -> str:
    norm = unicodedata.normalize("NFKC", clean_text(raw_alt))
    m = re.search(r"(シアター\s*\d+)", norm)
    return m.group(1).replace(" ", "") if m else (norm or "シアター1")


def parse_image_forum_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "image_forum",
    base_url: str = "https://www.imageforum.co.jp",
) -> List[MovieSchedule]:
    """シアター・イメージフォーラム (/theatre/schedule/) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    selected_day_html = ""
    for _attrs, day_html in extract_balanced_elements(html, "div", _DAY_BOX_RE):
        dt_m = _DAY_TITLE_RE.search(day_html)
        if not dt_m:
            continue
        md_m = _MD_RE.search(unicodedata.normalize("NFKC", clean_text(dt_m.group(1))))
        if not md_m:
            continue
        if int(md_m.group(1)) == target_date.month and int(md_m.group(2)) == target_date.day:
            selected_day_html = day_html
            break

    if not selected_day_html:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for table_html in _TABLE_RE.findall(selected_day_html):
        cap_m = _CAPTION_ALT_RE.search(table_html)
        screen_name = _normalize_image_forum_screen_name(cap_m.group(1) if cap_m else "")

        for cell_html in _TD_SCHEBOX_RE.findall(table_html):
            p_m = _P_RE.search(cell_html)
            if not p_m:
                continue
            title = clean_text(p_m.group(1))
            if not title:
                continue

            cell_norm = unicodedata.normalize("NFKC", clean_text(cell_html))
            times = _TIME_RE.findall(cell_norm)
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) > 1 else ""

            info_url: Optional[str] = None
            a_m = _ANCHOR_RE.search(cell_html)
            if a_m:
                raw_href = get_attr(a_m.group(1), "href")
                if raw_href:
                    try:
                        info_url = (
                            build_safe_url(base_url, path_segments=[s for s in raw_href.split("/") if s])
                            if raw_href.startswith("/")
                            else build_safe_url(raw_href)
                        )
                    except UnsafeUrlError:
                        info_url = None

            if title not in movies_map:
                movies_map[title] = MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                    movie_title=title,
                    screenings=[],
                    info_url=info_url,
                )
                movies_order.append(title)

            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}",
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=extract_special_tags(title, cell_norm),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class ImageForumProvider(BaseCinemaProvider):
    """シアター・イメージフォーラム（東京都渋谷区渋谷）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "image_forum"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://www.imageforum.co.jp"
        schedule_url = build_safe_url(base_url, path_segments=["theatre", "schedule", ""])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_image_forum_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )
