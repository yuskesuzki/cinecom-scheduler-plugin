from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_TABLE_RE = re.compile(
    r'<table\b[^>]*\bclass\s*=\s*["\'][^"\']*\bschedule\b[^"\']*["\'][^>]*>(.*?)</table>',
    re.DOTALL | re.IGNORECASE,
)
_THEAD_RE = re.compile(r"<thead\b[^>]*>(.*?)</thead>", re.DOTALL | re.IGNORECASE)
_TBODY_RE = re.compile(r"<tbody\b[^>]*>(.*?)</tbody>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TH_RE = re.compile(r"<th\b[^>]*>(.*?)</th>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_RANGE_RE = re.compile(
    r"(\d{1,2})\s*/\s*(\d{1,2})[^～〜~\-]*[～〜~\-]\s*(?:(\d{1,2})\s*/\s*)?(\d{1,2})"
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


def _is_date_in_range(header_text: str, target_date: date) -> bool:
    m = _RANGE_RE.search(clean_text(header_text))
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


def parse_hikone_vivacity_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "hikone_vivacity",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """滋賀 彦根ビバシティシネマ /schedule/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for tbl_m in _TABLE_RE.finditer(html):
        tbl_html = tbl_m.group(1)
        thead_m = _THEAD_RE.search(tbl_html)
        if not thead_m or not _is_date_in_range(thead_m.group(1), target_date):
            continue

        tbody_m = _TBODY_RE.search(tbl_html)
        body_html = tbody_m.group(1) if tbody_m else tbl_html

        current_title = ""
        current_info_url: Optional[str] = None

        for tr_m in _TR_RE.finditer(body_html):
            tr_html = tr_m.group(1)
            th_m = _TH_RE.search(tr_html)
            if th_m:
                a_m = _ANCHOR_RE.search(th_m.group(1))
                if a_m:
                    current_title = clean_text(a_m.group(2))
                    raw_href = get_attr(a_m.group(1), "href")
                    if raw_href and info_url_resolver is not None:
                        current_info_url = info_url_resolver(safe_theater, raw_href) or None
                else:
                    current_title = clean_text(th_m.group(1))
                    current_info_url = None
                continue

            if not current_title:
                continue

            tds = _TD_RE.findall(tr_html)
            for td_html in tds:
                times = _TIME_RE.findall(clean_text(td_html))
                if not times:
                    continue
                start_time = pad_hhmm(times[0])
                end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

                if current_title not in movies_map:
                    movies_order.append(current_title)
                    movies_map[current_title] = MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies_order)}",
                        movie_title=current_title,
                        info_url=current_info_url,
                        screenings=[],
                    )
                movie_idx = movies_order.index(current_title) + 1
                if start_time in {s.start_time for s in movies_map[current_title].screenings}:
                    continue
                movies_map[current_title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="スクリーン1",
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=extract_special_tags(current_title, ""),
                    )
                )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class HikoneVivacityProvider(BaseCinemaProvider):
    """滋賀 彦根ビバシティシネマ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "hikone_vivacity"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.vivacitycinema.co.jp"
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
        base_url = theater_info.get("base_url") or "https://www.vivacitycinema.co.jp"
        schedule_url = build_safe_url(base_url, ["schedule", ""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_hikone_vivacity_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
