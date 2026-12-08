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

_MOVIE_BLOCK_SPLIT_RE = re.compile(
    r'<h2\b[^>]*>(.*?)</h2>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def parse_kbc_cinema_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "kbc_cinema",
    base_url: str = "https://kbc-cinema.com",
) -> List[MovieSchedule]:
    """KBCシネマ1・2 (/pages/schedule) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")
    li_re = re.compile(
        rf'<li\b([^>]*\bid_{re.escape(target_iso)}\b[^>]*)>',
        re.IGNORECASE,
    )

    parts = _MOVIE_BLOCK_SPLIT_RE.split(html)
    if len(parts) < 3:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for idx in range(1, len(parts), 2):
        h2_inner = parts[idx]
        after_h2 = parts[idx + 1] if idx + 1 < len(parts) else ""
        # 次の作品エリアまでに限定（最初の </ol> まで）
        ol_end = after_h2.find("</ol>")
        scope_html = after_h2[: ol_end + 5] if ol_end != -1 else after_h2

        li_blocks = extract_balanced_elements(scope_html, "li", li_re)
        if not li_blocks:
            continue

        anchor_m = _ANCHOR_RE.search(h2_inner)
        title = clean_text(anchor_m.group(2) if anchor_m else h2_inner)
        if not title:
            continue

        info_url: Optional[str] = None
        if anchor_m:
            raw_href = get_attr(anchor_m.group(1), "href")
            if raw_href:
                try:
                    info_url = build_safe_url(base_url, path_segments=[s for s in raw_href.split("/") if s]) if raw_href.startswith("/") else build_safe_url(raw_href)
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

        for _li_attrs, li_html in li_blocks:
            times = _TIME_RE.findall(clean_text(li_html))
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) > 1 else ""

            booking_url = ""
            seat_status = SeatStatus.UNKNOWN
            ticket_anchor = _ANCHOR_RE.search(li_html)
            if ticket_anchor:
                raw_ticket_href = get_attr(ticket_anchor.group(1), "href")
                if raw_ticket_href:
                    try:
                        booking_url = (
                            build_safe_url(
                                base_url,
                                path_segments=[s for s in raw_ticket_href.split("/") if s],
                            )
                            if raw_ticket_href.startswith("/")
                            else build_safe_url(raw_ticket_href)
                        )
                        seat_status = SeatStatus.AVAILABLE
                    except UnsafeUrlError:
                        booking_url = ""

            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}",
                    screen_name="スクリーン未定",
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=seat_status,
                    booking_url=booking_url,
                    tags=extract_special_tags(title, clean_text(h2_inner)),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class KbcCinemaProvider(BaseCinemaProvider):
    """KBCシネマ1・2（福岡市中央区）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "kbc_cinema"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://kbc-cinema.com"
        schedule_url = build_safe_url(base_url, path_segments=["pages", "schedule"])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_kbc_cinema_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )
