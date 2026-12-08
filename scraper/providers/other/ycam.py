from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

_ARTICLE_RE = re.compile(
    r'<article\b([^>]*\bclass\s*=\s*["\'][^"\']*\bunitMovie\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>", re.IGNORECASE)
_START_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bstart\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_END_RE = re.compile(
    r'<small\b[^>]*\bclass\s*=\s*["\'][^"\']*\bend\b[^"\']*["\'][^>]*>(.*?)</small>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\btitle\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def parse_ycam_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "ycam",
    base_url: str = "https://www.ycam.jp",
    info_url_resolver: Optional[object] = None,
) -> List[MovieSchedule]:
    """山口情報芸術センター［YCAM］の月別上映カレンダー HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    day_id = f"day{target_date.year}{target_date.month}{target_date.day}"
    day_div_re = re.compile(
        rf'<div\b([^>]*\bid\s*=\s*["\']{re.escape(day_id)}["\'][^>]*)>',
        re.IGNORECASE,
    )
    day_blocks = extract_balanced_elements(html, "div", day_div_re)
    if not day_blocks:
        return []

    target_compact = target_date.strftime("%Y%m%d")
    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, day_html in day_blocks:
        for slot_idx, (_, art_html) in enumerate(
            extract_balanced_elements(day_html, "article", _ARTICLE_RE), start=1
        ):
            title_m = _TITLE_RE.search(art_html)
            title = clean_text(title_m.group(1)) if title_m else ""
            if not title:
                continue

            start_m = _START_RE.search(art_html)
            start_time_m = _TIME_RE.search(clean_text(start_m.group(1))) if start_m else None
            if not start_time_m:
                continue
            start_time = pad_hhmm(start_time_m.group(1))

            end_m = _END_RE.search(art_html)
            end_time_m = _TIME_RE.search(clean_text(end_m.group(1))) if end_m else None
            end_time = pad_hhmm(end_time_m.group(1)) if end_time_m else ""

            raw_href = ""
            anchor_m = _ANCHOR_RE.search(art_html)
            if anchor_m:
                raw_href = get_attr(anchor_m.group(1), "href")

            movie_info_url = None
            if callable(info_url_resolver):
                movie_info_url = info_url_resolver(safe_theater, raw_href) or None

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
                    screen_name="YCAMシネマ",
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=extract_special_tags(title),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    for movie in movies:
        movie.screenings.sort(key=lambda s: s.start_time)
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class YcamProvider(BaseCinemaProvider):
    """山口情報芸術センター［YCAM］向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "ycam"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://www.ycam.jp"
        schedule_url = build_safe_url(
            base_url,
            path_segments=[
                "cinema",
                "calendar",
                str(target_date.year),
                f"{target_date.month:02d}",
                "",
            ],
        )
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        return parse_ycam_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
            info_url_resolver=lambda tid, href: self.resolve_movie_info_url(tid, href),
        )
