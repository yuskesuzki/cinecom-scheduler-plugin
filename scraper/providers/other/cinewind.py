from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..aeon import match_screen_facility
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, get_attr, pad_hhmm

_ARTICLE_RE = re.compile(
    r'<article\b([^>]*\bclass\s*=\s*["\'][^"\']*\barchive__item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_LINK_RE = re.compile(
    r'<h2\b[^>]*\barchive__detail-title\b[^>]*>.*?<a\b([^>]*)>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_FLEXITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bflexitem\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_DT_DATE_RE = re.compile(r"<dt\b[^>]*>\s*(\d{1,2})/(\d{1,2})\b", re.IGNORECASE)
_GCAL_DATE_RE = re.compile(r"dates=(\d{8})T(\d{4})\d{2}/(\d{8})T(\d{4})\d{2}")
_START_TIME_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bstart-time\b[^"\']*["\'][^>]*>\s*(\d{1,2}:\d{2})\s*</p>',
    re.IGNORECASE,
)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


def parse_cinewind_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cine_wind",
    theater_info: Optional[Dict[str, Any]] = None,
) -> List[MovieSchedule]:
    """新潟・市民映画館シネ・ウインドの /schedule/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    target_md = (target_date.month, target_date.day)

    movies: List[MovieSchedule] = []
    for _, article_inner in extract_balanced_elements(html, "article", _ARTICLE_RE):
        title_match = _TITLE_LINK_RE.search(article_inner)
        if not title_match:
            continue

        title = clean_text(title_match.group(2))
        if not title:
            continue

        screenings: List[Screening] = []
        for _, flex_inner in extract_balanced_elements(article_inner, "div", _FLEXITEM_RE):
            dt_match = _DT_DATE_RE.search(flex_inner)
            if not dt_match:
                continue
            month_num, day_num = int(dt_match.group(1)), int(dt_match.group(2))
            if (month_num, day_num) != target_md:
                continue

            for dd_match in re.finditer(r"<dd\b[^>]*>(.*?)</dd>", flex_inner, re.DOTALL | re.IGNORECASE):
                dd_html = dd_match.group(1)

                gcal_match = _GCAL_DATE_RE.search(dd_html)
                if gcal_match and gcal_match.group(1) != target_compact:
                    continue

                start_match = _START_TIME_RE.search(dd_html)
                times = _TIME_RE.findall(dd_html)
                if start_match:
                    start_time = pad_hhmm(start_match.group(1))
                elif times:
                    start_time = pad_hhmm(times[0])
                else:
                    continue

                end_time = pad_hhmm(times[1]) if len(times) >= 2 else None
                screen_name = "スクリーン1"
                event_id = f"{safe_theater}_{target_compact}_{len(movies)}_{start_time.replace(':', '')}"
                screenings.append(
                    Screening(
                        event_id=event_id,
                        screen_name=screen_name,
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                    )
                )

        if screenings:
            movies.append(
                MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies) + 1}",
                    movie_title=title,
                    screenings=screenings,
                )
            )

    return movies


class CinewindProvider(BaseCinemaProvider):
    """新潟・市民映画館シネ・ウインド用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "cinewind"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.cinewind.com"
        schedule_url = build_safe_url(base_url, ["schedule"]) + "/"
        html = self._fetch_html(schedule_url)
        return parse_cinewind_schedule_html(
            html,
            target_date=target_date,
            theater_id=theater_id,
            theater_info=theater_info,
        )
