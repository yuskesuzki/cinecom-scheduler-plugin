from datetime import date
import re
from typing import Dict, List, Optional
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

_DAY_LI_RE = re.compile(
    r'<li\b([^>]*\bclass\s*=\s*["\'][^"\']*\btime_schedule\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_MOVIE_DIV_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bschedule\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<h4\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmovie-title\b[^"\']*["\'][^>]*>(.*?)</h4>',
    re.DOTALL | re.IGNORECASE,
)
_SHOWTIME_LI_RE = re.compile(r"<li\b([^>]*)>(.*?)</li>", re.DOTALL | re.IGNORECASE)
_START_TIME_RE = re.compile(
    r'<time\b[^>]*\bclass\s*=\s*["\'][^"\']*\bstart-time\b[^"\']*["\'][^>]*>(.*?)</time>',
    re.DOTALL | re.IGNORECASE,
)
_END_TIME_RE = re.compile(
    r'<time\b[^>]*\bclass\s*=\s*["\'][^"\']*\bend-time\b[^"\']*["\'][^>]*>(.*?)</time>',
    re.DOTALL | re.IGNORECASE,
)
_SCREEN_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bscreen-name\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_STATUS_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bstatus\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>", re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def normalize_odawara_screen_name(raw_name: str) -> str:
    """小田原シネマ館のスクリーン名（座席数表記除去等）を正規化する。"""
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    text = re.sub(r"\([^)]*席[^)]*\)", "", text).strip()
    if not text:
        return "スクリーン1"
    m = re.search(r"(スクリーン\s*\d+)", text)
    if m:
        return re.sub(r"\s+", "", m.group(1))
    return text


def map_odawara_seat_status(li_class: str, status_text: str) -> SeatStatus:
    """小田原シネマ館の販売状況クラス・テキストから SeatStatus を判定する。"""
    cls = li_class.lower().split()
    txt = clean_text(status_text)
    if "-close" in cls or "販売終了" in txt or "販売期間外" in txt:
        return SeatStatus.UNSOLD
    if "満席" in txt or "×" in txt or "-full" in cls:
        return SeatStatus.FULL
    if "わずか" in txt or "△" in txt or "-few" in cls:
        return SeatStatus.FEW
    if "-available" in cls or "購入" in txt or "○" in txt or "◯" in txt or "◎" in txt:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_odawara_cinema_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "odawara_cinema",
    base_url: str = "https://odawara-cinema.jp",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """小田原シネマ館 /schedule/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    day_marker = f"-day{target_compact}"

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for day_attrs, day_inner in extract_balanced_elements(html, "li", _DAY_LI_RE):
        day_cls = get_attr(day_attrs, "class").split()
        if day_marker not in day_cls:
            continue

        for _, sched_inner in extract_balanced_elements(day_inner, "div", _MOVIE_DIV_RE):
            title_m = _TITLE_RE.search(sched_inner)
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

            for li_m in _SHOWTIME_LI_RE.finditer(sched_inner):
                li_attrs = li_m.group(1)
                li_inner = li_m.group(2)

                start_m = _START_TIME_RE.search(li_inner)
                if not start_m:
                    continue
                s_times = _TIME_RE.findall(clean_text(start_m.group(1)))
                if not s_times:
                    continue
                start_time = pad_hhmm(s_times[0])

                end_time = ""
                end_m = _END_TIME_RE.search(li_inner)
                if end_m:
                    e_times = _TIME_RE.findall(clean_text(end_m.group(1)))
                    if e_times:
                        end_time = pad_hhmm(e_times[0])

                screen_m = _SCREEN_RE.search(li_inner)
                screen_name = normalize_odawara_screen_name(
                    screen_m.group(1) if screen_m else ""
                )

                status_m = _STATUS_RE.search(li_inner)
                status_text = status_m.group(1) if status_m else ""
                seat_status = map_odawara_seat_status(
                    get_attr(li_attrs, "class"), status_text
                )

                booking_url = ""
                a_m = _ANCHOR_RE.search(li_inner)
                if a_m and seat_status not in (SeatStatus.UNSOLD, SeatStatus.FULL):
                    raw_href = get_attr(a_m.group(1), "href")
                    if raw_href:
                        try:
                            booking_url = build_safe_url(base_url, raw_href)
                        except UnsafeUrlError:
                            booking_url = ""

                tags = extract_special_tags(title, "")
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


class OdawaraCinemaProvider(BaseCinemaProvider):
    """小田原シネマ館用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "odawara_cinema"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://odawara-cinema.jp"
        schedule_url = build_safe_url(base_url, ["schedule", ""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_odawara_cinema_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
            info_url=schedule_url,
        )
