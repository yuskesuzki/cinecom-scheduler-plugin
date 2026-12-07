from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_TABLE_RE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
_RANGE_RE = re.compile(
    r"(\d{1,2})/(\d{1,2})\([月火水木金土日]\)\s*[-〜～~]\s*(?:(\d{1,2})/)?(\d{1,2})\([月火水木金土日]\)"
)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _resolve_date_for_target(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def _is_date_in_range(text: str, target_date: date) -> bool:
    m = _RANGE_RE.search(clean_text(text))
    if not m:
        return False
    s_month = int(m.group(1))
    s_day = int(m.group(2))
    e_month = int(m.group(3)) if m.group(3) else s_month
    e_day = int(m.group(4))
    start_d = _resolve_date_for_target(s_month, s_day, target_date)
    end_d = _resolve_date_for_target(e_month, e_day, target_date)
    if not start_d or not end_d:
        return False
    if end_d < start_d:
        end_d = date(end_d.year + 1, end_d.month, end_d.day)
    return start_d <= target_date <= end_d


def _clean_kinboshi_title(raw_text: str) -> str:
    txt = clean_text(raw_text)
    if txt.startswith("『") and txt.endswith("』") and len(txt) > 2:
        txt = txt[1:-1]
    return txt.strip()


def parse_kinboshi_cinema_html(
    html: str,
    target_date: date,
    theater_id: str = "kinboshi_cinema",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """静岡・伊東 金星シネマ トップHTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for tbl_m in _TABLE_RE.finditer(html):
        rows = [m.group(1) for m in _TR_RE.finditer(tbl_m.group(1))]
        if len(rows) < 3:
            continue

        header_cells = _TD_RE.findall(rows[0])
        if not header_cells or not _is_date_in_range(header_cells[0], target_date):
            continue

        time_cells = _TD_RE.findall(rows[1])
        title_cells = _TD_RE.findall(rows[2])

        for t_html, ttl_html in zip(time_cells, title_cells):
            times = _TIME_RE.findall(clean_text(t_html))
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

            title = _clean_kinboshi_title(ttl_html)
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
            if start_time in {s.start_time for s in movies_map[title].screenings}:
                continue
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                    screen_name="スクリーン1",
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
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class KinboshiCinemaProvider(BaseCinemaProvider):
    """静岡・伊東 金星シネマ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "kinboshi_cinema"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://kinboshicinema.com"
        schedule_url = build_safe_url(base_url, [""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_kinboshi_cinema_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
