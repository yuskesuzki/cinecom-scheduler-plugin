from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_DAY_H2_RE = re.compile(
    r"<h2>\s*<em>\s*(?:(\d{1,2})\s*/\s*)?(\d{1,2})\s*</em>[^<]*</h2>",
    re.DOTALL | re.IGNORECASE,
)
_PROGRAM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-program\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_P_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_LI_RE = re.compile(r"<li\b[^>]*>(.*?)</li>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def parse_shin_bungeiza_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "shin_bungeiza",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """新文芸坐 (/schedule) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    h2_matches = list(_DAY_H2_RE.finditer(html))
    if not h2_matches:
        return []

    selected_block = ""
    current_month: Optional[int] = None
    for idx, hm in enumerate(h2_matches):
        if hm.group(1):
            current_month = int(hm.group(1))
        day_val = int(hm.group(2))
        month_val = current_month if current_month is not None else target_date.month
        if month_val == target_date.month and day_val == target_date.day:
            next_start = h2_matches[idx + 1].start() if idx + 1 < len(h2_matches) else len(html)
            selected_block = html[hm.end() : next_start]
            break

    if not selected_block:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _attrs, prog_html in extract_balanced_elements(selected_block, "div", _PROGRAM_RE):
        p_m = _P_RE.search(prog_html)
        if not p_m:
            continue
        title = clean_text(p_m.group(1))
        if not title:
            continue

        for li_html in _LI_RE.findall(prog_html):
            li_text = clean_text(li_html)
            t_m = _TIME_RE.search(li_text)
            if not t_m:
                continue
            start_time = pad_hhmm(t_m.group(1))

            booking_url = ""
            seat_status = SeatStatus.UNKNOWN
            a_m = _ANCHOR_RE.search(li_html)
            if a_m:
                raw_href = get_attr(a_m.group(1), "href")
                if raw_href:
                    try:
                        booking_url = build_safe_url(raw_href)
                        seat_status = SeatStatus.AVAILABLE
                    except UnsafeUrlError:
                        booking_url = ""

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
                    screen_name="スクリーン1",
                    start_time=start_time,
                    end_time="",
                    seat_status=seat_status,
                    booking_url=booking_url,
                    tags=extract_special_tags(title, li_text),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class ShinBungeizaProvider(BaseCinemaProvider):
    """新文芸坐（東京都豊島区東池袋）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "shin_bungeiza"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://www.shin-bungeiza.com"
        schedule_url = build_safe_url(base_url, path_segments=["schedule"])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_shin_bungeiza_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
