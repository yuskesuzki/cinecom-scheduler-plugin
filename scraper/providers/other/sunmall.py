from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_PANEL_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-panel\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_MOVIE_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bmovie-item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<h3\b[^>]*\bmovie-title\b[^>]*>(.*?)</h3>',
    re.DOTALL | re.IGNORECASE,
)
_LINK_RE = re.compile(r'<a\b([^>]*)>', re.IGNORECASE)
_SCREENING_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bscreening-item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_START_RE = re.compile(
    r'<span\b[^>]*\bstart-time\b[^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_END_RE = re.compile(
    r'<span\b[^>]*\bend-time\b[^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_SCREEN_RE = re.compile(
    r'<span\b[^>]*\bscreen\b[^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


def normalize_sunmall_screen_name(raw_name: str) -> str:
    """サンモールシネマのスクリーン名を統一形式へ正規化する。"""
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    if not text:
        return "スクリーン未定"
    m = re.search(r"(スクリーン|シアター|シネマ)\s*(\d+)", text)
    if m:
        return f"{m.group(1)}{int(m.group(2))}"
    return text


def parse_sunmall_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "sunmall_cinema",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """千葉・旭市 サンモールシネマの /cinema/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_panel_id = f"panel-{target_date.isoformat()}"
    target_compact = target_date.strftime("%Y%m%d")

    panel_inner: Optional[str] = None
    for open_tag, inner in extract_balanced_elements(html, "div", _PANEL_RE):
        if get_attr(open_tag, "id") == target_panel_id:
            panel_inner = inner
            break
    if panel_inner is None:
        return []

    movies: List[MovieSchedule] = []
    for _, item_inner in extract_balanced_elements(panel_inner, "div", _MOVIE_ITEM_RE):
        title_m = _TITLE_RE.search(item_inner)
        if not title_m:
            continue
        title_html = title_m.group(1)
        title = clean_text(title_html)
        if not title:
            continue

        link_m = _LINK_RE.search(title_html)
        raw_href = get_attr(link_m.group(1), "href") if link_m else None
        info_url: Optional[str] = None
        if raw_href and info_url_resolver is not None:
            info_url = info_url_resolver(safe_theater, raw_href) or None

        screenings: List[Screening] = []
        for _, scr_inner in extract_balanced_elements(item_inner, "div", _SCREENING_ITEM_RE):
            start_m = _START_RE.search(scr_inner)
            if not start_m:
                continue
            s_times = _TIME_RE.findall(clean_text(start_m.group(1)))
            if not s_times:
                continue
            start_time = pad_hhmm(s_times[0])

            end_m = _END_RE.search(scr_inner)
            e_times = _TIME_RE.findall(clean_text(end_m.group(1))) if end_m else []
            end_time = pad_hhmm(e_times[0]) if e_times else ""

            scr_m = _SCREEN_RE.search(scr_inner)
            screen_name = normalize_sunmall_screen_name(scr_m.group(1) if scr_m else "")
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
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=tags,
                )
            )

        if screenings:
            movies.append(
                MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies) + 1}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=screenings,
                )
            )

    return movies


class SunmallCinemaProvider(BaseCinemaProvider):
    """千葉・旭市 サンモールシネマ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "sunmall"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.sunmall.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/cinema/"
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
        base_url = theater_info.get("base_url") or "https://www.sunmall.jp"
        schedule_url = build_safe_url(base_url, ["cinema"]) + "/"
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_sunmall_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
