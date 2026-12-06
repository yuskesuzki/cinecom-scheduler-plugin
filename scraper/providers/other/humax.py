from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_DAY_CONTENT_RE = re.compile(
    r'<div\b([^>]*\bdata-schedule-date\s*=\s*["\'](\d{4}-\d{2}-\d{2})["\'][^>]*)>',
    re.IGNORECASE,
)
_MOVIE_TITLE_SPLIT_RE = re.compile(
    r'(<h3\b[^>]*\bschedule-movie-information-title\b[^>]*>.*?</h3>)',
    re.DOTALL | re.IGNORECASE,
)
_SHOWTIME_ITEM_RE = re.compile(
    r'<li\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-showtime-item\b[^"\']*["\'][^>]*)>(.*?)</li>',
    re.DOTALL | re.IGNORECASE,
)
_SHOWTIME_LINK_RE = re.compile(
    r'<a\b([^>]*)>',
    re.IGNORECASE,
)
_TIME_SPAN_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-showtime-time\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_SCREEN_SPAN_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-showtime-screen\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_STATUS_SPAN_RE = re.compile(
    r'<span\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-showtime-status\b[^"\']*["\'][^>]*)>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


def normalize_humax_screen_name(raw_name: str) -> str:
    """HUMAXシネマズ系のスクリーン名（全角数字等）を統一形式へ正規化する。"""
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    if not text:
        return "スクリーン未定"
    m = re.search(r"(スクリーン|シアター|シネマ)\s*(\d+)", text)
    if m:
        return f"{m.group(1)}{int(m.group(2))}"
    return text


def map_humax_seat_status(
    item_class: str,
    status_class: str,
    status_text: str,
    has_booking_link: bool,
) -> SeatStatus:
    """HUMAXシネマズの販売状況クラス・テキストから SeatStatus を判定する。"""
    combined_cls = f"{item_class} {status_class}".lower()
    txt = clean_text(status_text)

    if "ended" in combined_cls or "販売終了" in txt or "販売期間外" in txt:
        return SeatStatus.UNSOLD
    if "full" in combined_cls or "soldout" in combined_cls or "満席" in txt or "×" in txt:
        return SeatStatus.FULL
    if "few" in combined_cls or "little" in combined_cls or "わずか" in txt or "△" in txt:
        return SeatStatus.FEW
    if "disabled" in combined_cls and not has_booking_link:
        return SeatStatus.UNSOLD
    if has_booking_link or "購入" in txt or "余裕" in txt or "空席" in txt or "◎" in txt or "○" in txt or "◯" in txt:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_humax_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "narita_humax",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """HUMAXシネマズ（成田HUMAXシネマズ等）の /schedule/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")

    day_inner: Optional[str] = None
    for open_tag, inner in extract_balanced_elements(html, "div", _DAY_CONTENT_RE):
        if get_attr(open_tag, "data-schedule-date") == target_iso:
            day_inner = inner
            break
    if day_inner is None:
        return []

    parts = _MOVIE_TITLE_SPLIT_RE.split(day_inner)
    movies: List[MovieSchedule] = []

    for i in range(1, len(parts), 2):
        title = clean_text(parts[i])
        if not title:
            continue
        block = parts[i + 1] if i + 1 < len(parts) else ""
        ul_end = block.find("</ul>")
        # タイトル直後の tag-list ではなく showtime-list まで含める
        showtime_list_idx = block.find("schedule-showtime-list")
        if showtime_list_idx == -1:
            continue
        showtime_end = block.find("</ul>", showtime_list_idx)
        showtime_block = block[showtime_list_idx:showtime_end] if showtime_end != -1 else block[showtime_list_idx:]

        screenings: List[Screening] = []
        for item_m in _SHOWTIME_ITEM_RE.finditer(showtime_block):
            item_attrs = item_m.group(1)
            item_html = item_m.group(2)
            item_class = get_attr(item_attrs, "class") or ""

            time_blocks = extract_balanced_elements(
                item_html,
                "span",
                re.compile(r'<span\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-showtime-time\b[^"\']*["\'][^>]*)>', re.IGNORECASE),
            )
            if not time_blocks:
                continue
            times = _TIME_RE.findall(clean_text(time_blocks[0][1]))
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

            screen_m = _SCREEN_SPAN_RE.search(item_html)
            screen_name = normalize_humax_screen_name(screen_m.group(1) if screen_m else "")

            link_m = _SHOWTIME_LINK_RE.search(item_html)
            raw_href = get_attr(link_m.group(1), "href") if link_m else None
            booking_url = ""
            if raw_href and raw_href.strip() not in ("", "#"):
                try:
                    booking_url = build_safe_url(raw_href.strip())
                except UnsafeUrlError:
                    booking_url = ""

            status_m = _STATUS_SPAN_RE.search(item_html)
            status_class = get_attr(status_m.group(1), "class") or "" if status_m else ""
            status_text = status_m.group(2) if status_m else ""
            seat_status = map_humax_seat_status(
                item_class=item_class,
                status_class=status_class,
                status_text=status_text,
                has_booking_link=bool(booking_url),
            )
            if seat_status in (SeatStatus.UNSOLD, SeatStatus.FULL):
                booking_url = ""

            tags = extract_special_tags(title, screen_name)
            event_id = (
                f"{safe_theater}_{target_compact}_{len(movies) + 1}_{start_time.replace(':', '')}"
            )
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
                    movie_id=f"{safe_theater}_m{len(movies) + 1}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=screenings,
                )
            )

    return movies


class HumaxProvider(BaseCinemaProvider):
    """HUMAXシネマズ（成田HUMAXシネマズ等）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "humax"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.humax-cinema.co.jp"
        raw_official = theater_info.get("official_url") or base_url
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
        base_url = theater_info.get("base_url") or "https://www.humax-cinema.co.jp"
        slug = sanitize_identifier(str(theater_info.get("code") or "narita"))
        schedule_url = build_safe_url(base_url, [slug, "schedule"]) + "/"
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_humax_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
