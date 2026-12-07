from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_DATE_DETAIL_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bdate-detail\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_DATE_TTL_RE = re.compile(
    r'<h3\b[^>]*\bclass\s*=\s*["\'][^"\']*\btime-box-ttl\b[^"\']*["\'][^>]*>(.*?)</h3>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\btime-item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_HALL_TTL_RE = re.compile(
    r'<h4\b[^>]*\bclass\s*=\s*["\'][^"\']*\btime-item-ttl\b[^"\']*["\'][^>]*>(.*?)</h4>',
    re.DOTALL | re.IGNORECASE,
)
_ITEM_LINK_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_TIME_TAG_RE = re.compile(r"<time\b[^>]*>(.*?)</time>", re.DOTALL | re.IGNORECASE)
_P_TTL_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bttl\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_MD_RE = re.compile(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _normalize_hall_name(raw_name: str) -> str:
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    text = re.sub(r"\([^)]*席[^)]*\)", "", text).strip()
    return text or "映像ホール1"


def parse_tokai_souzou_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "tokai_souzou",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """愛知 東海市創造の杜交流館 /film-showing/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, detail_inner in extract_balanced_elements(html, "div", _DATE_DETAIL_RE):
        d_m = _DATE_TTL_RE.search(detail_inner)
        if not d_m:
            continue
        md_m = _MD_RE.search(clean_text(d_m.group(1)))
        if not md_m or (int(md_m.group(1)), int(md_m.group(2))) != target_md:
            continue

        for _, item_inner in extract_balanced_elements(detail_inner, "div", _TIME_ITEM_RE):
            h_m = _HALL_TTL_RE.search(item_inner)
            screen_name = _normalize_hall_name(h_m.group(1) if h_m else "")

            for a_m in _ITEM_LINK_RE.finditer(item_inner):
                raw_href = get_attr(a_m.group(1), "href")
                a_inner = a_m.group(2)

                t_m = _TIME_TAG_RE.search(a_inner)
                ttl_m = _P_TTL_RE.search(a_inner)
                if not t_m or not ttl_m:
                    continue

                times = _TIME_RE.findall(clean_text(t_m.group(1)))
                if not times:
                    continue
                start_time = pad_hhmm(times[0])
                end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

                title = clean_text(ttl_m.group(1))
                if not title:
                    continue

                info_url: Optional[str] = None
                if raw_href and info_url_resolver is not None:
                    info_url = info_url_resolver(safe_theater, raw_href) or None

                if title not in movies_map:
                    movies_order.append(title)
                    movies_map[title] = MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies_order)}",
                        movie_title=title,
                        info_url=info_url,
                        screenings=[],
                    )
                movie_idx = movies_order.index(title) + 1
                if (screen_name, start_time) in {
                    (s.screen_name, s.start_time) for s in movies_map[title].screenings
                }:
                    continue
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name=screen_name,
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
            ms.screenings.sort(key=lambda s: (s.start_time, s.screen_name))
            result.append(ms)
    return result


class TokaiSouzouProvider(BaseCinemaProvider):
    """愛知 東海市創造の杜交流館用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "tokai_souzou"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://tokai-souzou.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/film-showing/"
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
        base_url = theater_info.get("base_url") or "https://tokai-souzou.jp"
        schedule_url = build_safe_url(base_url, ["film-showing", ""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_tokai_souzou_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
