from datetime import date
import re
from typing import Dict, List, Optional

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

_MOVIE_ITEM_RE = re.compile(
    r'<article\b([^>]*\bclass\s*=\s*["\'][^"\']*\bmovie-item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_TEXT_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmovie-item__title-text\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_H2_RE = re.compile(
    r'<h2\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmovie-item__title\b[^"\']*["\'][^>]*>(.*?)</h2>',
    re.DOTALL | re.IGNORECASE,
)
_SCHEDULE_ITEM_RE = re.compile(
    r'<li\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)


def parse_kinema_lantern_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "kinema_lantern",
    base_url: str = "https://kinema-lantern.com",
) -> List[MovieSchedule]:
    """キネマランタン (https://kinema-lantern.com/) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")

    panel_re = re.compile(
        rf'<div\b([^>]*\bdata-date-panel\s*=\s*["\']{re.escape(target_iso)}["\'][^>]*)>',
        re.IGNORECASE,
    )
    panels = extract_balanced_elements(html, "div", panel_re)
    if not panels:
        return []

    _panel_attrs, panel_html = panels[0]
    if "休館日" in clean_text(panel_html) and "schedule-item" not in panel_html:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _item_attrs, item_html in extract_balanced_elements(panel_html, "article", _MOVIE_ITEM_RE):
        title_m = _TITLE_TEXT_RE.search(item_html) or _TITLE_H2_RE.search(item_html)
        if not title_m:
            continue
        title = clean_text(title_m.group(1))
        if not title:
            continue

        info_url: Optional[str] = None
        for anchor_m in _ANCHOR_RE.finditer(item_html):
            raw_href = get_attr(anchor_m.group(1), "href")
            if raw_href and "/movies/" in raw_href:
                try:
                    info_url = (
                        build_safe_url(base_url, path_segments=[s for s in raw_href.split("/") if s])
                        if raw_href.startswith("/")
                        else build_safe_url(raw_href)
                    )
                    break
                except UnsafeUrlError:
                    info_url = None

        sched_items = extract_balanced_elements(item_html, "li", _SCHEDULE_ITEM_RE)
        if not sched_items:
            continue

        if title not in movies_map:
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                movie_title=title,
                screenings=[],
                info_url=info_url,
            )
            movies_order.append(title)

        for _li_attrs, li_html in sched_items:
            li_text = clean_text(li_html)
            times = _TIME_RE.findall(li_text)
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) > 1 else ""
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}",
                    screen_name="スクリーン1",
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=extract_special_tags(title, li_text),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class KinemaLanternProvider(BaseCinemaProvider):
    """キネマランタン（熊本県山鹿市）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "kinema_lantern"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://kinema-lantern.com"
        schedule_url = build_safe_url(base_url)
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_kinema_lantern_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )
