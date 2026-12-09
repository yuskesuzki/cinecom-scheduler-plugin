from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_MOVIE_TITLE_SPLIT_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-movie-title\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_STUDIO_SPLIT_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-studio-name\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_SLOT_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bstart-time\b[^"\']*["\'][^>]*>(.*?)</span>'
    r'(?:.*?<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bend-time\b[^"\']*["\'][^>]*>(.*?)</span>)?',
    re.DOTALL | re.IGNORECASE,
)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def parse_tachikawa_cinemacity_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "tachikawa_cinemacity",
    base_url: str = "https://res.cinemacity.co.jp",
) -> List[MovieSchedule]:
    """立川シネマシティ (/TicketReserver/schedule/YYYYMMDD) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _MOVIE_TITLE_SPLIT_RE.split(html)
    if len(parts) < 3:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for idx in range(1, len(parts), 2):
        title_html = parts[idx]
        body_html = parts[idx + 1] if idx + 1 < len(parts) else ""

        anchor_m = _ANCHOR_RE.search(title_html)
        title = clean_text(anchor_m.group(2) if anchor_m else title_html)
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

        studio_parts = _STUDIO_SPLIT_RE.split(body_html)
        screenings: List[Screening] = []

        if len(studio_parts) >= 3:
            for s_idx in range(1, len(studio_parts), 2):
                screen_name = clean_text(studio_parts[s_idx]) or "スクリーン未定"
                slot_html = studio_parts[s_idx + 1]
                for slot_m in _SLOT_RE.finditer(slot_html):
                    st_m = _TIME_RE.search(clean_text(slot_m.group(1)))
                    if not st_m:
                        continue
                    start_t = pad_hhmm(st_m.group(1))
                    end_t = ""
                    if slot_m.group(2):
                        et_m = _TIME_RE.search(clean_text(slot_m.group(2)))
                        if et_m:
                            end_t = pad_hhmm(et_m.group(1))
                    screenings.append(
                        Screening(
                            event_id=f"{safe_theater}_{target_compact}_{len(movies_order) + 1}_{len(screenings) + 1}",
                            screen_name=screen_name,
                            start_time=start_t,
                            end_time=end_t,
                            seat_status=SeatStatus.UNKNOWN,
                            booking_url="",
                            tags=extract_special_tags(title, screen_name),
                        )
                    )

        if not screenings:
            continue

        if title not in movies_map:
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                movie_title=title,
                screenings=[],
                info_url=info_url,
            )
            movies_order.append(title)
        movies_map[title].screenings.extend(screenings)

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class TachikawaCinemacityProvider(BaseCinemaProvider):
    """立川シネマシティ（東京都立川市）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "tachikawa_cinemacity"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://res.cinemacity.co.jp"
        schedule_url = build_safe_url(
            base_url,
            path_segments=["TicketReserver", "schedule", target_date.strftime("%Y%m%d")],
        )
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_tachikawa_cinemacity_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )
