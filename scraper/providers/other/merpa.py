from datetime import date
import re
from typing import Dict, List, Optional, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    pad_hhmm,
)

_TAB_BLOCK_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bswell-block-tab\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TAB_LIST_RE = re.compile(
    r'<ul\b[^>]*\bclass\s*=\s*["\'][^"\']*\bc-tabList\b[^"\']*["\'][^>]*>(.*?)</ul>',
    re.DOTALL | re.IGNORECASE,
)
_TAB_ITEM_RE = re.compile(
    r'<li\b[^>]*\bclass\s*=\s*["\'][^"\']*\bc-tabList__item\b[^"\']*["\'][^>]*>(.*?)</li>',
    re.DOTALL | re.IGNORECASE,
)
_TAB_BODY_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bc-tabBody__item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_SPAN_RE = re.compile(
    r'<p\b[^>]*>(?:\s*<strong>)?\s*<span\b[^>]*\bu-fz-l\b[^>]*>.*?</span>.*?</p>',
    re.DOTALL | re.IGNORECASE,
)
_DATE_RANGE_RE = re.compile(
    r"(\d{1,2})\s*/\s*(\d{1,2})(?:\s*\([^)]*\))?\s*[~〜～\-]+\s*(?:(\d{1,2})\s*/\s*)?(\d{1,2})?"
)
_CIRCLED_NUM_RE = re.compile(r"[①-⑳]")
_TIME_PAIR_RE = re.compile(
    r"(\d{1,2}:\d{2})(?:\s*[~〜～\-]+\s*(\d{1,2}:\d{2}))?"
)


def _resolve_date_near(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def _is_date_in_tab_label(label: str, target_date: date) -> bool:
    norm = unicodedata.normalize("NFKC", label)
    m = _DATE_RANGE_RE.search(norm)
    if not m:
        return False
    start_m, start_d = int(m.group(1)), int(m.group(2))
    start_dt = _resolve_date_near(start_m, start_d, target_date)
    if not start_dt:
        return False
    if m.group(4):
        end_m = int(m.group(3)) if m.group(3) else start_m
        end_d = int(m.group(4))
        end_dt = _resolve_date_near(end_m, end_d, start_dt)
        if not end_dt:
            return False
        if end_dt < start_dt:
            try:
                end_dt = date(end_dt.year + 1, end_m, end_d)
            except ValueError:
                return False
        return start_dt <= target_date <= end_dt
    return target_date >= start_dt


def _extract_title_before_tab(prefix_html: str) -> str:
    matches = _TITLE_SPAN_RE.findall(prefix_html)
    if not matches:
        return ""
    for raw_p in reversed(matches):
        title = clean_text(raw_p)
        if title and not re.fullmatch(r"[\d\-]+", title):
            return title
    return ""


def parse_merpa_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "merpa",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """岡山メルパ /now/ のスケジュール HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    tab_blocks = extract_balanced_elements(html, "div", _TAB_BLOCK_RE)
    if not tab_blocks:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []
    search_start = 0

    for _, tab_html in tab_blocks:
        pos = html.find(tab_html, search_start)
        prefix_html = html[search_start:pos] if pos != -1 else ""
        if pos != -1:
            search_start = pos + len(tab_html)

        title = _extract_title_before_tab(prefix_html)
        if not title:
            continue

        list_m = _TAB_LIST_RE.search(tab_html)
        if not list_m:
            continue
        labels = [clean_text(x) for x in _TAB_ITEM_RE.findall(list_m.group(1))]
        bodies = extract_balanced_elements(tab_html, "div", _TAB_BODY_ITEM_RE)
        if not labels or not bodies:
            continue

        matched_body = ""
        for idx, label in enumerate(labels):
            if idx < len(bodies) and _is_date_in_tab_label(label, target_date):
                matched_body = bodies[idx][1]
                break
        if not matched_body:
            continue

        body_norm = unicodedata.normalize(
            "NFKC", _CIRCLED_NUM_RE.sub(" ", clean_text(matched_body))
        )
        # 注記（例: ※12/10(木)で上映終了）を除外するため丸数字や時刻のみ拾う
        time_slots: List[Tuple[str, str]] = []
        for tm in _TIME_PAIR_RE.finditer(body_norm):
            start_time = pad_hhmm(tm.group(1))
            end_time = pad_hhmm(tm.group(2)) if tm.group(2) else ""
            time_slots.append((start_time, end_time))

        if not time_slots:
            continue

        if title not in movies_map:
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                movie_title=title,
                screenings=[],
                info_url=info_url,
            )
            movies_order.append(title)

        for slot_idx, (start_time, end_time) in enumerate(time_slots, start=1):
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}_{slot_idx}",
                    screen_name="スクリーン1",
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=extract_special_tags(title),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    for movie in movies:
        movie.screenings.sort(key=lambda s: s.start_time)
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class MerpaProvider(BaseCinemaProvider):
    """岡山メルパ向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "merpa"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://www.merpa.info"
        schedule_url = build_safe_url(base_url, path_segments=["now", ""])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        info_url = self.resolve_movie_info_url(safe_theater, "") or None
        return parse_merpa_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
