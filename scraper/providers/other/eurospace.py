from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_DAY_H3_RE = re.compile(
    r"<h3>\s*(\d{4})年(\d{1,2})月(\d{1,2})日[^<]*</h3>",
    re.IGNORECASE,
)
_TABLE_SPLIT_RE = re.compile(
    r"(スクリーン\s*\d+)",
    re.IGNORECASE,
)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def parse_eurospace_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "eurospace",
    base_url: str = "https://www.eurospace.co.jp",
) -> List[MovieSchedule]:
    """ユーロスペース (/schedule/) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    h3_matches = list(_DAY_H3_RE.finditer(html))
    if not h3_matches:
        return []

    selected_block = ""
    for idx, hm in enumerate(h3_matches):
        if (
            int(hm.group(1)) == target_date.year
            and int(hm.group(2)) == target_date.month
            and int(hm.group(3)) == target_date.day
        ):
            next_start = h3_matches[idx + 1].start() if idx + 1 < len(h3_matches) else len(html)
            selected_block = html[hm.end() : next_start]
            break

    if not selected_block:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    sec_parts = _TABLE_SPLIT_RE.split(selected_block)
    sections = []
    if len(sec_parts) >= 3:
        for idx in range(1, len(sec_parts), 2):
            sections.append((clean_text(sec_parts[idx]), sec_parts[idx + 1]))
    else:
        sections.append(("スクリーン1", selected_block))

    for screen_name, sec_html in sections:
        rows = _TR_RE.findall(sec_html)
        if len(rows) < 2:
            continue
        start_cells = _TD_RE.findall(rows[0])
        detail_cells = _TD_RE.findall(rows[1])

        for col_idx, st_cell in enumerate(start_cells):
            st_m = _TIME_RE.search(unicodedata.normalize("NFKC", clean_text(st_cell)))
            if not st_m:
                continue
            start_time = pad_hhmm(st_m.group(1))

            detail_html = detail_cells[col_idx] if col_idx < len(detail_cells) else ""
            if not detail_html:
                continue

            anchor_m = _ANCHOR_RE.search(detail_html)
            if anchor_m:
                title = clean_text(anchor_m.group(2))
                raw_href = get_attr(anchor_m.group(1), "href")
            else:
                first_line = re.split(r"<br\s*/?>", detail_html, maxsplit=1, flags=re.IGNORECASE)[0]
                title = clean_text(first_line)
                raw_href = ""

            if not title:
                continue

            info_url: Optional[str] = None
            if raw_href:
                try:
                    info_url = (
                        build_safe_url(base_url, path_segments=[s for s in raw_href.split("/") if s])
                        if raw_href.startswith("/")
                        else build_safe_url(raw_href)
                    )
                except UnsafeUrlError:
                    info_url = None

            detail_norm = unicodedata.normalize("NFKC", clean_text(detail_html))
            end_m = re.search(r"[〜～~\-]\s*(\d{1,2}:\d{2})", detail_norm)
            end_time = pad_hhmm(end_m.group(1)) if end_m else ""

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
                    tags=extract_special_tags(title, detail_norm),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class EurospaceProvider(BaseCinemaProvider):
    """ユーロスペース（東京都渋谷区円山町）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "eurospace"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://www.eurospace.co.jp"
        schedule_url = build_safe_url(base_url, path_segments=["schedule", ""])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_eurospace_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )
