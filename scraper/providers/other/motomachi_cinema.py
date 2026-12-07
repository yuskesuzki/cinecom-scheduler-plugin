from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_TERM_SPLIT_RE = re.compile(
    r'<h6\b[^>]*\bclass\s*=\s*["\'][^"\']*\bterm\b[^"\']*["\'][^>]*>(.*?)</h6>',
    re.DOTALL | re.IGNORECASE,
)
_LI_RE = re.compile(r"<li\b[^>]*>(.*?)</li>", re.DOTALL | re.IGNORECASE)
_TIME_DIV_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\btoday_ymd\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_TTL_SPAN_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\btoday_ttl\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_RANGE_RE = re.compile(
    r"(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\s*[-〜～~]\s*(?:(\d{4})\.\s*)?(?:(\d{1,2})\.\s*)?(\d{1,2})"
)
_SINGLE_YMD_RE = re.compile(r"(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _is_date_in_term(term_text: str, target_date: date) -> bool:
    txt = clean_text(term_text)
    m = _RANGE_RE.search(txt)
    if m:
        s_year = int(m.group(1))
        s_month = int(m.group(2))
        s_day = int(m.group(3))
        e_year = int(m.group(4)) if m.group(4) else s_year
        e_month = int(m.group(5)) if m.group(5) else s_month
        e_day = int(m.group(6))
        try:
            start_d = date(s_year, s_month, s_day)
            end_d = date(e_year, e_month, e_day)
            if end_d < start_d and not m.group(4):
                end_d = date(s_year + 1, e_month, e_day)
            return start_d <= target_date <= end_d
        except ValueError:
            return False
    m_single = _SINGLE_YMD_RE.search(txt)
    if m_single:
        try:
            return date(int(m_single.group(1)), int(m_single.group(2)), int(m_single.group(3))) == target_date
        except ValueError:
            return False
    return False


def parse_motomachi_cinema_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "motomachi_cinema",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """神戸 元町映画館 /post_schedule HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _TERM_SPLIT_RE.split(html)
    if len(parts) < 3:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for idx in range(1, len(parts), 2):
        term_html = parts[idx]
        body_html = parts[idx + 1] if idx + 1 < len(parts) else ""
        if not _is_date_in_term(term_html, target_date):
            continue

        for li_html in _LI_RE.findall(body_html):
            t_m = _TIME_DIV_RE.search(li_html)
            ttl_m = _TTL_SPAN_RE.search(li_html)
            if not t_m or not ttl_m:
                continue

            times = _TIME_RE.findall(clean_text(t_m.group(1)))
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

            title = clean_text(ttl_m.group(1))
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


class MotomachiCinemaProvider(BaseCinemaProvider):
    """神戸 元町映画館用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "motomachi_cinema"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://www.motoei.com"
        schedule_url = build_safe_url(base_url, ["post_schedule"])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_motomachi_cinema_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
