from datetime import date
import re
from typing import Dict, List, Optional, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_POST_LINK_RE = re.compile(
    r'<a\b([^>]*)>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_DATE_RANGE_RE = re.compile(
    r"(\d{1,2})\s*月\s*(\d{1,2})\s*日(?:\s*\([^)]*\))?\s*[~〜～\-]+\s*(?:(\d{1,2})\s*月\s*)?(\d{1,2})\s*日"
)
_H2_RE = re.compile(
    r"<h2\b[^>]*>(.*?)</h2>",
    re.DOTALL | re.IGNORECASE,
)
_TIME_PAIR_RE = re.compile(
    r"(\d{1,2}:\d{2})\s*[~〜～\-]+\s*(\d{1,2}:\d{2})?"
)


def _resolve_date_near(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def _is_date_in_range_text(text: str, target_date: date) -> bool:
    norm = unicodedata.normalize("NFKC", text)
    m = _DATE_RANGE_RE.search(norm)
    if not m:
        return False
    start_m, start_d = int(m.group(1)), int(m.group(2))
    end_m = int(m.group(3)) if m.group(3) else start_m
    end_d = int(m.group(4))
    start_dt = _resolve_date_near(start_m, start_d, target_date)
    if not start_dt:
        return False
    end_dt = _resolve_date_near(end_m, end_d, start_dt)
    if not end_dt:
        return False
    if end_dt < start_dt:
        try:
            end_dt = date(end_dt.year + 1, end_m, end_d)
        except ValueError:
            return False
    return start_dt <= target_date <= end_dt


def find_onozawa_schedule_post_url(
    category_html: str,
    target_date: date,
    base_url: str = "https://onozawacinema.com",
) -> str:
    """category/schedule/ HTML から対象日の週間スケジュール記事 URL を探す。"""
    if not category_html:
        return ""
    for m in _POST_LINK_RE.finditer(category_html):
        attrs, inner = m.group(1), m.group(2)
        href = get_attr(attrs, "href")
        text = clean_text(inner)
        if not href or "/schedule/" not in href:
            continue
        if _is_date_in_range_text(text, target_date):
            if href.startswith("http"):
                return href
            return build_safe_url(base_url, path_segments=[s for s in href.split("/") if s])
    return ""


def parse_onozawa_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "onozawa_cinema",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """Shimane Cinema ONOZAWA の週間スケジュール記事 HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for h2_inner in _H2_RE.findall(html):
        heading = unicodedata.normalize("NFKC", clean_text(h2_inner))
        if not heading:
            continue
        tm = _TIME_PAIR_RE.search(heading)
        if not tm:
            continue
        title = heading[:tm.start()].strip(" 　・/／")
        if not title:
            continue
        start_time = pad_hhmm(tm.group(1))
        end_time = pad_hhmm(tm.group(2)) if tm.group(2) else ""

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
                end_time=end_time,
                seat_status=SeatStatus.UNKNOWN,
                booking_url="",
                tags=extract_special_tags(title),
            )
        )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class OnozawaCinemaProvider(BaseCinemaProvider):
    """Shimane Cinema ONOZAWA 向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "onozawa_cinema"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://onozawacinema.com"
        category_url = build_safe_url(base_url, path_segments=["category", "schedule", ""])
        category_html = self._fetch_html(
            category_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        post_url = find_onozawa_schedule_post_url(
            category_html, target_date=target_date, base_url=base_url
        )
        if not post_url:
            return []

        safe_post_url = self.build_same_host_info_url(base_url, post_url)
        if not safe_post_url:
            return []

        post_html = self._fetch_html(
            safe_post_url,
            encoding="utf-8",
            context=f"{safe_theater}:post",
            ignore_404=True,
        )
        return parse_onozawa_schedule_html(
            html=post_html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=safe_post_url,
        )
