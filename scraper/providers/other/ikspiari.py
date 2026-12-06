from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, pad_hhmm

_SCHEDULE_TAB_RE = re.compile(
    r'<ul\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-tab\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_LI_OPEN_RE = re.compile(r'<li\b([^>]*)>', re.IGNORECASE)
_MONTH_RE = re.compile(
    r'<span\b[^>]*\bjs-cinema-schedule-date-title-month\b[^>]*>\s*(\d{1,2})\s*</span>',
    re.IGNORECASE,
)
_DAY_RE = re.compile(
    r'<span\b[^>]*\bjs-cinema-schedule-date-title-day\b[^>]*>\s*(\d{1,2})\s*</span>',
    re.IGNORECASE,
)
_MOVIE_BOX_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-day__movie__lst__box02\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_NAME_RE = re.compile(
    r'<span\b[^>]*\bschedule-day__movie__lst__box02__ttl__name\b[^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_EN_RE = re.compile(
    r'<p\b[^>]*\bschedule-day__movie__lst__box02__ttl__en\b[^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_THEATER_BLOCK_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-day__movie__lst__box02__theater\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_THEATER_NUM_RE = re.compile(
    r'<p\b[^>]*\bschedule-day__movie__lst__box02__theater__num\b[^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_SHOW_DIV_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule-day__movie__lst__box02__theater__show\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


def normalize_ikspiari_screen_name(raw_name: str) -> str:
    """シネマイクスピアリの 'シアター No.5' 等を 'スクリーン5' へ正規化する。"""
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    if not text:
        return "スクリーン未定"
    m = re.search(r"(\d+)", text)
    if m:
        return f"スクリーン{int(m.group(1))}"
    return text


def parse_ikspiari_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinema_ikspiari",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """シネマイクスピアリの /cinema/schedule.html をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    tabs = extract_balanced_elements(html, "ul", _SCHEDULE_TAB_RE)
    if not tabs:
        return []
    tab_inner = tabs[0][1]

    day_inner: Optional[str] = None
    for _, li_inner in extract_balanced_elements(tab_inner, "li", _LI_OPEN_RE):
        m_mon = _MONTH_RE.search(li_inner)
        m_day = _DAY_RE.search(li_inner)
        if not m_mon or not m_day:
            continue
        if int(m_mon.group(1)) == target_date.month and int(m_day.group(1)) == target_date.day:
            day_inner = li_inner
            break

    if day_inner is None:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []
    for _, box_inner in extract_balanced_elements(day_inner, "div", _MOVIE_BOX_RE):
        ttl_m = _TITLE_NAME_RE.search(box_inner)
        if not ttl_m:
            continue
        title = clean_text(ttl_m.group(1))
        if not title:
            continue

        en_m = _TITLE_EN_RE.search(box_inner)
        title_en = clean_text(en_m.group(1)) if en_m else None
        if title_en == "":
            title_en = None

        if title not in movies_map:
            movies_order.append(title)
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order)}",
                movie_title=title,
                movie_title_en=title_en,
                info_url=info_url,
                screenings=[],
            )
        movie_idx = movies_order.index(title) + 1

        for _, th_inner in extract_balanced_elements(box_inner, "div", _THEATER_BLOCK_RE):
            num_m = _THEATER_NUM_RE.search(th_inner)
            screen_name = normalize_ikspiari_screen_name(num_m.group(1) if num_m else "")

            show_blocks = extract_balanced_elements(th_inner, "div", _SHOW_DIV_RE)
            if not show_blocks:
                continue
            show_inner = show_blocks[0][1]
            for _, time_li in extract_balanced_elements(show_inner, "li", _LI_OPEN_RE):
                t_m = _TIME_RE.search(clean_text(time_li))
                if not t_m:
                    continue
                start_time = pad_hhmm(t_m.group(1))
                tags = extract_special_tags(title, screen_name)
                event_id = (
                    f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}"
                )
                movies_map[title].screenings.append(
                    Screening(
                        event_id=event_id,
                        screen_name=screen_name,
                        start_time=start_time,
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


class IkspiariProvider(BaseCinemaProvider):
    """シネマイクスピアリ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "ikspiari"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.ikspiari.com"
        raw_official = theater_info.get("official_url") or f"{base_url}/cinema/schedule.html"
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
        base_url = theater_info.get("base_url") or "https://www.ikspiari.com"
        schedule_url = build_safe_url(base_url, ["cinema", "schedule.html"])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_ikspiari_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
