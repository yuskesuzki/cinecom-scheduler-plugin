from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_DAY_BLOCK_RE = re.compile(
    r'cd_date\s*:\s*["\'](\d{4}/\d{2}/\d{2})["\'].*?content\s*:\s*\[(.*?)\]\s*,?\s*\}',
    re.DOTALL,
)
_ITEM_BLOCK_RE = re.compile(r'\{([^{}]*)\}', re.DOTALL)
_FIELD_RE = re.compile(r'(\w+)\s*:\s*"((?:\\.|[^"\\])*)"')
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


def _extract_js_string_fields(obj_body: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for m in _FIELD_RE.finditer(obj_body):
        key = m.group(1)
        val = m.group(2).replace('\\"', '"').replace("\\/", "/")
        fields[key] = val
    return fields


def parse_okaya_scalaza_js(
    js_text: str,
    target_date: date,
    theater_id: str = "okaya_scalaza",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """長野・岡谷スカラ座の data/sd-content.js をパースする。"""
    if not js_text or "contentData" not in js_text:
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_slash = target_date.strftime("%Y/%m/%d")
    target_compact = target_date.strftime("%Y%m%d")

    target_content: Optional[str] = None
    for m in _DAY_BLOCK_RE.finditer(js_text):
        if m.group(1) == target_slash:
            target_content = m.group(2)
            break

    if target_content is None:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []
    for item_m in _ITEM_BLOCK_RE.finditer(target_content):
        fields = _extract_js_string_fields(item_m.group(1))
        title = clean_text(fields.get("title") or "")
        if not title:
            continue

        raw_tt = f"{fields.get('timetable', '')} {fields.get('timetable_late', '')}"
        norm_tt = unicodedata.normalize("NFKC", clean_text(raw_tt))
        times = _TIME_RE.findall(norm_tt)
        if not times:
            continue

        threed = clean_text(fields.get("threed") or "")
        tags = extract_special_tags(title, threed)

        if title not in movies_map:
            movies_order.append(title)
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order)}",
                movie_title=title,
                info_url=info_url,
                screenings=[],
            )
        movie_idx = movies_order.index(title) + 1
        existing_starts = {s.start_time for s in movies_map[title].screenings}

        for t in times:
            st = pad_hhmm(t)
            if st in existing_starts:
                continue
            existing_starts.add(st)
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{st.replace(':', '')}",
                    screen_name="スクリーン未定",
                    start_time=st,
                    end_time="",
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=tags,
                )
            )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class OkayaScalazaProvider(BaseCinemaProvider):
    """長野・岡谷スカラ座用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "okaya_scalaza"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://userweb.alles.or.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/scalaza/schedule.html"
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
        base_url = theater_info.get("base_url") or "https://userweb.alles.or.jp"
        js_url = build_safe_url(base_url, ["scalaza", "data", "sd-content.js"])
        js_text = self._fetch_html(js_url, encoding="utf-8", context=safe_theater)
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_okaya_scalaza_js(
            js_text,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
