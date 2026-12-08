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

_TAB_CONTENT_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bjs-tab-content\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_HEADING_DATE_RE = re.compile(
    r'class\s*=\s*["\'][^"\']*c-tab-display__content__heading__date[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_DL_RE = re.compile(
    r'<dl\b[^>]*\bclass\s*=\s*["\'][^"\']*c-list--schedule\b[^"\']*["\'][^>]*>(.*?)</dl>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_H4_RE = re.compile(
    r'<h4\b[^>]*\bclass\s*=\s*["\'][^"\']*c-list--schedule__title\b[^"\']*["\'][^>]*>(.*?)</h4>',
    re.DOTALL | re.IGNORECASE,
)
_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*c-list--schedule__item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")
_MD_RE = re.compile(r"(\d{1,2})/(\d{1,2})")


def parse_theater_enya_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "theater_enya",
    base_url: str = "https://theater-enya.com",
) -> List[MovieSchedule]:
    """THEATER ENYA (/schedule) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    tab_blocks = extract_balanced_elements(html, "div", _TAB_CONTENT_RE)
    selected_block = ""
    for _tab_attrs, block in tab_blocks:
        date_m = _HEADING_DATE_RE.search(block)
        if not date_m:
            continue
        md_m = _MD_RE.search(unicodedata.normalize("NFKC", clean_text(date_m.group(1))))
        if not md_m:
            continue
        if int(md_m.group(1)) == target_date.month and int(md_m.group(2)) == target_date.day:
            selected_block = block
            break

    if not selected_block:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for dl_html in _DL_RE.findall(selected_block):
        title_m = _TITLE_H4_RE.search(dl_html)
        if not title_m:
            continue
        title_inner = title_m.group(1)
        anchor_m = _ANCHOR_RE.search(title_inner)
        title = clean_text(anchor_m.group(2) if anchor_m else title_inner)
        if not title:
            continue

        info_url: Optional[str] = None
        if anchor_m:
            raw_href = get_attr(anchor_m.group(1), "href")
            if raw_href:
                try:
                    info_url = (
                        build_safe_url(base_url, path_segments=[s for s in raw_href.split("/") if s])
                        if raw_href.startswith("/")
                        else build_safe_url(raw_href)
                    )
                except UnsafeUrlError:
                    info_url = None

        items = extract_balanced_elements(dl_html, "div", _ITEM_RE)
        if not items:
            continue

        if title not in movies_map:
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                movie_title=title,
                screenings=[],
                info_url=info_url,
            )
            movies_order.append(title)

        for _item_attrs, item_html in items:
            item_text = clean_text(item_html)
            times = _TIME_RE.findall(item_text)
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) > 1 else ""

            booking_url = ""
            seat_status = SeatStatus.UNKNOWN
            btn_anchor = _ANCHOR_RE.search(item_html)
            if btn_anchor:
                raw_book_href = get_attr(btn_anchor.group(1), "href")
                if raw_book_href:
                    try:
                        booking_url = build_safe_url(raw_book_href)
                        seat_status = SeatStatus.AVAILABLE
                    except UnsafeUrlError:
                        booking_url = ""

            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}",
                    screen_name="スクリーン1",
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=seat_status,
                    booking_url=booking_url,
                    tags=extract_special_tags(title, clean_text(dl_html)),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class TheaterEnyaProvider(BaseCinemaProvider):
    """THEATER ENYA（佐賀県唐津市）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "theater_enya"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://theater-enya.com"
        schedule_url = build_safe_url(base_url, path_segments=["schedule"])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_theater_enya_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )
