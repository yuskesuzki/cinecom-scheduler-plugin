from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_CARD_RE = re.compile(
    r'<article\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-card\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<h3\b[^>]*\bschedule-card_hd_ttl_text\b[^>]*>(.*?)</h3>',
    re.DOTALL | re.IGNORECASE,
)
_INFO_LINK_RE = re.compile(
    r'<a\b([^>]*\bschedule-card_link\b[^>]*)>',
    re.IGNORECASE,
)
_ITEM_RE = re.compile(
    r'<li\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-card_settion_item\b[^"\']*["\'][^>]*)>(.*?)</li>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_SPAN_RE = re.compile(
    r'<span\b[^>]*\bschedule-card_settion_item_time\b[^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_SCREEN_SPAN_RE = re.compile(
    r'<span\b[^>]*\bschedule-card_settion_item_screen\b[^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_BTN_RE = re.compile(
    r'<(a|span)\b([^>]*\bschedule-card_settion_item_btn\b[^>]*)>(.*?)</\1>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


def _map_hotori_seat_status(
    item_class: str,
    btn_text: str,
    booking_url: str,
) -> SeatStatus:
    cls = item_class.lower()
    txt = clean_text(btn_text)
    if "-soldout" in cls or "販売終了" in txt or "終了" in txt:
        return SeatStatus.UNSOLD
    if "-full" in cls or "満席" in txt:
        return SeatStatus.FULL
    if "-few" in cls or "わずか" in txt or "△" in txt:
        return SeatStatus.FEW
    if booking_url or "購入" in txt or "予約" in txt or "◎" in txt or "○" in txt or "◯" in txt:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_hotori_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "hotori_za",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """富山・ほとり座の /schedule?date=YYYY-MM-DD HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    movies: List[MovieSchedule] = []

    for _, card_inner in extract_balanced_elements(html, "article", _CARD_RE):
        title_m = _TITLE_RE.search(card_inner)
        if not title_m:
            continue
        title = clean_text(title_m.group(1))
        if not title:
            continue

        info_link_m = _INFO_LINK_RE.search(card_inner)
        raw_info_href = get_attr(info_link_m.group(1), "href") if info_link_m else None
        info_url: Optional[str] = None
        if raw_info_href and info_url_resolver is not None:
            info_url = info_url_resolver(safe_theater, raw_info_href) or None

        mid_m = re.search(r"/movies/(\d+)", raw_info_href or "")
        movie_id = mid_m.group(1) if mid_m else f"{safe_theater}_m{len(movies) + 1}"

        screenings: List[Screening] = []
        for item_m in _ITEM_RE.finditer(card_inner):
            item_attrs = item_m.group(1)
            item_html = item_m.group(2)
            item_class = get_attr(item_attrs, "class") or ""

            time_blocks = extract_balanced_elements(
                item_html,
                "span",
                re.compile(r'<span\b([^>]*\bschedule-card_settion_item_time\b[^>]*)>', re.IGNORECASE),
            )
            if time_blocks:
                time_text = clean_text(time_blocks[0][1])
            else:
                t_m = _TIME_SPAN_RE.search(item_html)
                time_text = clean_text(t_m.group(1)) if t_m else ""

            times = _TIME_RE.findall(time_text)
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

            scr_m = _SCREEN_SPAN_RE.search(item_html)
            screen_name = clean_text(scr_m.group(1)) if scr_m else "スクリーン未定"
            if not screen_name:
                screen_name = "スクリーン未定"

            booking_url = ""
            btn_text = ""
            btn_m = _BTN_RE.search(item_html)
            if btn_m:
                btn_tag = btn_m.group(1).lower()
                btn_attrs = btn_m.group(2)
                btn_text = btn_m.group(3)
                if btn_tag == "a":
                    raw_href = get_attr(btn_attrs, "href")
                    if raw_href:
                        try:
                            booking_url = build_safe_url(raw_href.strip())
                        except UnsafeUrlError:
                            booking_url = ""

            seat_status = _map_hotori_seat_status(item_class, btn_text, booking_url)
            if seat_status in (SeatStatus.UNSOLD, SeatStatus.FULL):
                booking_url = ""

            tags = extract_special_tags(title, screen_name)
            event_id = f"{safe_theater}_{target_compact}_{movie_id}_{start_time.replace(':', '')}"
            screenings.append(
                Screening(
                    event_id=event_id,
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=seat_status,
                    booking_url=booking_url,
                    tags=tags,
                )
            )

        if screenings:
            screenings.sort(key=lambda s: s.start_time)
            movies.append(
                MovieSchedule(
                    movie_id=movie_id,
                    movie_title=title,
                    info_url=info_url,
                    screenings=screenings,
                )
            )

    return movies


class HotoriProvider(BaseCinemaProvider):
    """富山・ほとり座用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "hotori"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://hotori.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/schedule"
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
        base_url = theater_info.get("base_url") or "https://hotori.jp"
        schedule_url = build_safe_url(
            base_url,
            path_segments=["schedule"],
            query_params={"date": target_date.isoformat()},
        )
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_hotori_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
