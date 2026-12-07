from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, pad_hhmm

_WEEK_CONTAINER_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bweek-container\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_H3_RE = re.compile(r"<h3\b[^>]*>(.*?)</h3>", re.DOTALL | re.IGNORECASE)
_MOVIE_DIV_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bmovie\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_DIV_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\btitle\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_LI_RE = re.compile(r"<li\b[^>]*>(.*?)</li>", re.DOTALL | re.IGNORECASE)
_MD_RE = re.compile(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日")
_TIME_RANGE_RE = re.compile(r"(\d{1,2}:\d{2})\s*[～〜~\-]\s*(\d{1,2}:\d{2})?")


def parse_maizuru_yachiyo_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "maizuru_yachiyo",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """京都 舞鶴八千代館 /schedule.html HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, week_inner in extract_balanced_elements(html, "div", _WEEK_CONTAINER_RE):
        h3_m = _H3_RE.search(week_inner)
        if not h3_m:
            continue
        md_m = _MD_RE.search(clean_text(h3_m.group(1)))
        if not md_m or (int(md_m.group(1)), int(md_m.group(2))) != target_md:
            continue

        for _, movie_inner in extract_balanced_elements(week_inner, "div", _MOVIE_DIV_RE):
            ttl_m = _TITLE_DIV_RE.search(movie_inner)
            if not ttl_m:
                continue
            title = clean_text(ttl_m.group(1))
            if not title:
                continue

            for li_html in _LI_RE.findall(movie_inner):
                li_text = clean_text(li_html)
                tm = _TIME_RANGE_RE.search(li_text)
                if not tm:
                    continue
                start_time = pad_hhmm(tm.group(1))
                end_time = pad_hhmm(tm.group(2)) if tm.group(2) else ""

                if title not in movies_map:
                    movies_order.append(title)
                    movies_map[title] = MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies_order)}",
                        movie_title=title,
                        info_url=info_url,
                        screenings=[],
                    )
                movie_idx = movies_order.index(title) + 1
                if start_time in {s.start_time for s in movies_map[title].screenings}:
                    continue
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="スクリーン1",
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=extract_special_tags(title, li_text),
                    )
                )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class MaizuruYachiyoProvider(BaseCinemaProvider):
    """京都 舞鶴八千代館用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "maizuru_yachiyo"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://maizuru-yachiyo.com"
        schedule_url = build_safe_url(base_url, ["schedule.html"])
        html = self._fetch_html(schedule_url, encoding="cp932", context=safe_theater)
        return parse_maizuru_yachiyo_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
