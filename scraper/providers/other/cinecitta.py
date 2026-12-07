from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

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

_DAY_TAB_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsche_tabart\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_MOVIE_BLOCK_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsche_cine_list_block\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bsche_cine_list_title\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_ITEM_RE = re.compile(
    r'<li\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsche_cine_list_time_list_item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TIME_LINK_DIV_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsche_cine_list_time_list_link\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TIME_P_RE = re.compile(
    r'<p\b([^>]*\bclass\s*=\s*["\'][^"\']*\btime\b[^"\']*["\'][^>]*)>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_SCREEN_SPAN_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\btime_cine\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_BOOKING_LINK_RE = re.compile(
    r'<a\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsche_cine_list_pop_nologin\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def normalize_cinecitta_screen_name(raw_name: str) -> str:
    """チネチッタのスクリーン名（CINE1 等）を正規化する。"""
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    if not text:
        return "スクリーン未定"
    m = re.search(r"CINE\s*(\d+)", text, re.IGNORECASE)
    if m:
        return f"CINE{int(m.group(1))}"
    return text


def map_cinecitta_seat_status(link_class: str, time_class: str) -> SeatStatus:
    """チネチッタのリンククラス・残席クラスから SeatStatus を判定する。"""
    lcls = link_class.lower().split()
    tcls = time_class.lower().split()
    if "dark" in lcls:
        return SeatStatus.UNSOLD
    if "cross" in tcls:
        return SeatStatus.FULL
    if "triangle" in tcls:
        return SeatStatus.FEW
    if "ring" in tcls:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_cinecitta_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinecitta",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """川崎 チネチッタ /schedule HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for day_attrs, day_inner in extract_balanced_elements(html, "div", _DAY_TAB_RE):
        if get_attr(day_attrs, "data-date") != target_iso:
            continue

        for _, block_inner in extract_balanced_elements(day_inner, "div", _MOVIE_BLOCK_RE):
            title_m = _TITLE_RE.search(block_inner)
            if not title_m:
                continue
            title = clean_text(title_m.group(1))
            if not title:
                continue

            if title not in movies_map:
                movies_order.append(title)
                movies_map[title] = MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies_order)}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=[],
                )

            movie_idx = movies_order.index(title) + 1

            for _, item_inner in extract_balanced_elements(block_inner, "li", _TIME_ITEM_RE):
                time_p_m = _TIME_P_RE.search(item_inner)
                if not time_p_m:
                    continue
                time_p_attrs = time_p_m.group(1)
                time_p_inner = time_p_m.group(2)

                screen_m = _SCREEN_SPAN_RE.search(time_p_inner)
                screen_name = normalize_cinecitta_screen_name(
                    screen_m.group(1) if screen_m else ""
                )
                time_only_html = _SCREEN_SPAN_RE.sub(" ", time_p_inner)
                times = _TIME_RE.findall(clean_text(time_only_html))
                if not times:
                    continue
                start_time = pad_hhmm(times[0])
                end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

                link_div_m = _TIME_LINK_DIV_RE.search(item_inner)
                link_class = get_attr(link_div_m.group(1), "class") if link_div_m else ""
                time_class = get_attr(time_p_attrs, "class")
                seat_status = map_cinecitta_seat_status(link_class, time_class)

                booking_url = ""
                if seat_status not in (SeatStatus.UNSOLD, SeatStatus.FULL):
                    b_m = _BOOKING_LINK_RE.search(item_inner)
                    if b_m:
                        raw_href = get_attr(b_m.group(1), "href")
                        if raw_href:
                            try:
                                booking_url = build_safe_url(raw_href)
                            except UnsafeUrlError:
                                booking_url = ""

                tags = extract_special_tags(title, "")
                key = (screen_name, start_time)
                existing_keys = {(s.screen_name, s.start_time) for s in movies_map[title].screenings}
                if key in existing_keys:
                    continue

                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name=screen_name,
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=seat_status,
                        booking_url=booking_url,
                        tags=tags,
                    )
                )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: (s.start_time, s.screen_name))
            result.append(ms)
    return result


class CinecittaProvider(BaseCinemaProvider):
    """川崎 チネチッタ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "cinecitta"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://cinecitta.co.jp"
        schedule_url = build_safe_url(base_url, ["schedule"])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_cinecitta_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
