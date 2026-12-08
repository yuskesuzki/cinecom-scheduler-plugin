from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_PERIOD_TABLE_RE = re.compile(
    r"(\d{1,2})\s*/\s*(\d{1,2})\s*[～〜~\-]+\s*(?:(\d{1,2})\s*/\s*)?(\d{1,2})\s*上映時間.*?"
    r"<table\b[^>]*>(.*?)</table>",
    re.DOTALL | re.IGNORECASE,
)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _resolve_date_near(month: int, day: int, ref_date: date) -> Optional[date]:
    for year in (ref_date.year - 1, ref_date.year, ref_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - ref_date).days) <= 180:
            return cand
    return None


def _matches_period(
    sm: int, sd: int, em: Optional[int], ed: int, target_date: date
) -> bool:
    start_dt = _resolve_date_near(sm, sd, target_date)
    if not start_dt:
        return False
    end_month = em if em is not None else sm
    end_dt = _resolve_date_near(end_month, ed, start_dt)
    if not end_dt:
        return False
    if end_dt < start_dt:
        try:
            end_dt = date(end_dt.year + 1, end_month, ed)
        except ValueError:
            return False
    return start_dt <= target_date <= end_dt


def parse_nagasaki_central_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "nagasaki_central",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """長崎セントラル劇場 (https://cinema-central.com/) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    norm_html = unicodedata.normalize("NFKC", html)

    selected_table = ""
    for m in _PERIOD_TABLE_RE.finditer(norm_html):
        sm = int(m.group(1))
        sd = int(m.group(2))
        em = int(m.group(3)) if m.group(3) else None
        ed = int(m.group(4))
        if _matches_period(sm, sd, em, ed, target_date):
            selected_table = m.group(5)
            break

    if not selected_table:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for row_html in _TR_RE.findall(selected_table):
        cells = _TD_RE.findall(row_html)
        if len(cells) < 2:
            continue
        title = clean_text(cells[0])
        if not title:
            continue

        slots = []
        for cell_html in cells[1:]:
            cell_text = clean_text(cell_html)
            times = _TIME_RE.findall(cell_text)
            if not times:
                continue
            start_t = pad_hhmm(times[0])
            end_t = pad_hhmm(times[1]) if len(times) > 1 else ""
            slots.append((start_t, end_t, cell_text))

        if not slots:
            continue

        if title not in movies_map:
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                movie_title=title,
                screenings=[],
                info_url=info_url,
            )
            movies_order.append(title)

        for start_t, end_t, cell_text in slots:
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}",
                    screen_name="スクリーン未定",
                    start_time=start_t,
                    end_time=end_t,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=extract_special_tags(title, cell_text),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class NagasakiCentralProvider(BaseCinemaProvider):
    """長崎セントラル劇場（長崎市万屋町）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "nagasaki_central"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://cinema-central.com"
        schedule_url = build_safe_url(base_url)
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_nagasaki_central_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
