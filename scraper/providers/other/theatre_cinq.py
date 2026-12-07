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

_ONE_MOVIE_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\boneMovie\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmovieTtl\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_DETAIL_LINK_RE = re.compile(
    r'<a\b([^>]*\bhref\s*=\s*["\']([^"\']+)["\'][^>]*)>\s*作品の詳細を見る\s*</a>',
    re.IGNORECASE,
)
_ONE_SCREEN_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\boneScreen\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_SCREEN_NUM_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bscreenNum\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_LI_RE = re.compile(r"<li\b([^>]*)>(.*?)</li>", re.DOTALL | re.IGNORECASE)
_TIME_P_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bdayTxt3\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_MARK_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmark\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>", re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _clean_theatrecinq_title(raw_html: str) -> str:
    text = clean_text(raw_html)
    text = re.sub(r"\[本編\d+分\]", "", text)
    text = re.sub(r"【※[^】]*】.*", "", text)
    return text.strip()


def map_theatrecinq_seat_status(li_class: str, mark_text: str) -> SeatStatus:
    """テアトルサンクの残席マーク・クラスから SeatStatus を判定する。"""
    cls = li_class.lower().split()
    txt = clean_text(mark_text)
    if "endscreening" in cls or "販売終了" in txt or "販売期間外" in txt:
        return SeatStatus.UNSOLD
    if "✕" in txt or "×" in txt or "満席" in txt or "不可" in txt:
        return SeatStatus.FULL
    if "△" in txt or "少" in txt or "わずか" in txt:
        return SeatStatus.FEW
    if "◯" in txt or "○" in txt or "◎" in txt or "販売中" in txt:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_theatre_cinq_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "theatre_cinq",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """福井 テアトルサンク /schedule/?date=YYYY-MM-DD HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, movie_inner in extract_balanced_elements(html, "div", _ONE_MOVIE_RE):
        ttl_m = _TITLE_RE.search(movie_inner)
        if not ttl_m:
            continue
        title = _clean_theatrecinq_title(ttl_m.group(1))
        if not title:
            continue

        info_url: Optional[str] = None
        d_m = _DETAIL_LINK_RE.search(movie_inner)
        if d_m and info_url_resolver is not None:
            info_url = info_url_resolver(safe_theater, d_m.group(2)) or None

        if title not in movies_map:
            movies_order.append(title)
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order)}",
                movie_title=title,
                info_url=info_url,
                screenings=[],
            )
        elif info_url and not movies_map[title].info_url:
            movies_map[title].info_url = info_url

        movie_idx = movies_order.index(title) + 1

        for _, screen_inner in extract_balanced_elements(movie_inner, "div", _ONE_SCREEN_RE):
            scr_m = _SCREEN_NUM_RE.search(screen_inner)
            screen_name = unicodedata.normalize(
                "NFKC", clean_text(scr_m.group(1)) if scr_m else ""
            ) or "スクリーン1"

            for li_m in _LI_RE.finditer(screen_inner):
                li_attrs = li_m.group(1)
                li_inner = li_m.group(2)

                t_m = _TIME_P_RE.search(li_inner)
                if not t_m:
                    continue
                times = _TIME_RE.findall(clean_text(t_m.group(1)))
                if not times:
                    continue
                start_time = pad_hhmm(times[0])
                end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

                mark_m = _MARK_RE.search(li_inner)
                mark_text = mark_m.group(1) if mark_m else ""
                seat_status = map_theatrecinq_seat_status(
                    get_attr(li_attrs, "class"), mark_text
                )

                booking_url = ""
                a_m = _ANCHOR_RE.search(li_inner)
                if a_m and seat_status not in (SeatStatus.UNSOLD, SeatStatus.FULL):
                    raw_href = get_attr(a_m.group(1), "href")
                    if raw_href:
                        try:
                            booking_url = build_safe_url(raw_href)
                        except UnsafeUrlError:
                            booking_url = ""

                existing = {
                    (s.screen_name, s.start_time) for s in movies_map[title].screenings
                }
                if (screen_name, start_time) in existing:
                    continue

                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name=screen_name,
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=seat_status,
                        booking_url=booking_url,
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


class TheatreCinqProvider(BaseCinemaProvider):
    """福井 テアトルサンク用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "theatre_cinq"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.theatrecinq.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/schedule/"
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
        base_url = theater_info.get("base_url") or "https://www.theatrecinq.jp"
        schedule_url = build_safe_url(
            base_url, ["schedule", ""], {"date": target_date.isoformat()}
        )
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_theatre_cinq_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
