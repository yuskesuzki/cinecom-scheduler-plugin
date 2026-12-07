from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_TAB_UL_RE = re.compile(
    r'<ul\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmain-movie-tab\b[^"\']*["\'][^>]*>(.*?)</ul>',
    re.DOTALL | re.IGNORECASE,
)
_LI_TEXT_RE = re.compile(r"<li\b[^>]*>(.*?)</li>", re.DOTALL | re.IGNORECASE)
_CONTENT_UL_RE = re.compile(
    r'<ul\b([^>]*\bclass\s*=\s*["\'][^"\']*\bmain-movie-content\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_CONTENT_ONCE_RE = re.compile(
    r'<li\b([^>]*\bclass\s*=\s*["\'][^"\']*\bmain-movie-content-once\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_MOVIE_ONCE_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bmain-movie-once\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<h2\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmain-movie-title\b[^"\']*["\'][^>]*>(.*?)</h2>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>", re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_MD_RE = re.compile(r"(\d{1,2})\s*[./]\s*(\d{1,2})")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def parse_kyoto_cinema_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "kyoto_cinema",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """京都シネマ トップHTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    tab_m = _TAB_UL_RE.search(html)
    if not tab_m:
        return []

    tab_idx: Optional[int] = None
    for idx, li_html in enumerate(_LI_TEXT_RE.findall(tab_m.group(1))):
        md_m = _MD_RE.search(clean_text(li_html))
        if md_m and (int(md_m.group(1)), int(md_m.group(2))) == target_md:
            tab_idx = idx
            break
    if tab_idx is None:
        return []

    content_uls = extract_balanced_elements(html, "ul", _CONTENT_UL_RE)
    if not content_uls:
        return []
    day_lis = extract_balanced_elements(content_uls[0][1], "li", _CONTENT_ONCE_RE)
    if tab_idx >= len(day_lis):
        return []

    day_html = day_lis[tab_idx][1]
    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, movie_inner in extract_balanced_elements(day_html, "div", _MOVIE_ONCE_RE):
        ttl_m = _TITLE_RE.search(movie_inner)
        if not ttl_m:
            continue
        title = clean_text(ttl_m.group(1))
        if not title:
            continue

        info_url: Optional[str] = None
        a_m = _ANCHOR_RE.search(movie_inner)
        if a_m and info_url_resolver is not None:
            raw_href = get_attr(a_m.group(1), "href")
            if raw_href:
                info_url = info_url_resolver(safe_theater, raw_href) or None

        for td_html in _TD_RE.findall(movie_inner):
            times = _TIME_RE.findall(clean_text(td_html))
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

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
                    tags=extract_special_tags(title, ""),
                )
            )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class KyotoCinemaProvider(BaseCinemaProvider):
    """京都シネマ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "kyoto_cinema"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.kyotocinema.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/"
        try:
            safe_fallback = build_safe_url(raw_official)
        except UnsafeUrlError:
            safe_fallback = ""
        if not raw_href:
            return safe_fallback
        return self.build_same_host_info_url(base_url, raw_href, fallback=safe_fallback)

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://www.kyotocinema.jp"
        schedule_url = build_safe_url(base_url, [""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_kyoto_cinema_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
