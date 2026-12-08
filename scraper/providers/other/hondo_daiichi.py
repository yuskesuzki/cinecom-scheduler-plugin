from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_MD_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})")
_SLOT_RE = re.compile(
    r"(\d{1,2}:\d{2})\s*(?:<br\s*/?>|\s)*(?:<a\b([^>]*)>(.*?)</a>|([^\n<]+))",
    re.DOTALL | re.IGNORECASE,
)


def parse_hondo_daiichi_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "hondo_daiichi",
    base_url: str = "https://daiichieigeki.com",
) -> List[MovieSchedule]:
    """本渡第一映劇 (/schedule/) のテーブル HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for row_html in _TR_RE.findall(html):
        cells = _TD_RE.findall(row_html)
        if len(cells) < 3:
            continue

        date_text = unicodedata.normalize("NFKC", clean_text(cells[1]))
        md_m = _MD_RE.search(date_text)
        if not md_m:
            continue
        if int(md_m.group(1)) != target_date.month or int(md_m.group(2)) != target_date.day:
            continue

        body_html = cells[2]
        body_text = clean_text(body_html)
        if not body_text or "休館" in body_text:
            continue

        # タグを残しつつ時刻直後の作品名を抽出するため、spanタグだけ除去した簡易HTMLを使う
        simplified = re.sub(r"</?span\b[^>]*>", "", body_html, flags=re.IGNORECASE)
        for slot_m in _SLOT_RE.finditer(simplified):
            start_time = pad_hhmm(slot_m.group(1))
            a_attrs = slot_m.group(2) or ""
            raw_title = slot_m.group(3) if slot_m.group(3) is not None else (slot_m.group(4) or "")
            title = clean_text(raw_title)
            if not title or "休館" in title:
                continue

            info_url: Optional[str] = None
            if a_attrs:
                raw_href = get_attr(a_attrs, "href")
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
                    screen_name="スクリーン1",
                    start_time=start_time,
                    end_time="",
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=extract_special_tags(title, body_text),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class HondoDaiichiProvider(BaseCinemaProvider):
    """本渡第一映劇（熊本県天草市）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "hondo_daiichi"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://daiichieigeki.com"
        schedule_url = build_safe_url(base_url, path_segments=["schedule", ""])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_hondo_daiichi_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )
