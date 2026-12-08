from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_ENTRY_SPLIT_RE = re.compile(
    r'<h2\b[^>]*\bclass\s*=\s*["\'][^"\']*\bentry-title\b[^"\']*["\'][^>]*>(.*?)</h2>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_RANGE_RE = re.compile(
    r"[＜<]\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日(?:\s*\([^)]*\))?\s*[ー\-~〜～]+\s*(?:(\d{1,2})\s*月\s*)?(\d{1,2})\s*日(?:\s*\([^)]*\))?\s*[＞>]"
)
_SINGLE_DAY_RE = re.compile(
    r"[＜<]\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日(?:\s*\([^)]*\))?\s*のみ\s*[＞>]"
)
_DURATION_RE = re.compile(r"上映時間[：:]\s*(?:(\d+)\s*時間\s*)?(?:(\d+)\s*分)?")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")

_DEFAULT_TIMES_SHORT = ["10:30", "13:30", "16:30", "19:30"]
_DEFAULT_TIMES_LONG = ["10:30", "14:30", "19:30"]


def _resolve_date_near(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def _matches_target_date(heading: str, target_date: date) -> bool:
    norm = unicodedata.normalize("NFKC", heading)
    single_m = _SINGLE_DAY_RE.search(norm)
    if single_m:
        dt = _resolve_date_near(int(single_m.group(1)), int(single_m.group(2)), target_date)
        return dt == target_date

    range_m = _RANGE_RE.search(norm)
    if not range_m:
        return False
    start_m, start_d = int(range_m.group(1)), int(range_m.group(2))
    end_m = int(range_m.group(3)) if range_m.group(3) else start_m
    end_d = int(range_m.group(4))
    start_dt = _resolve_date_near(start_m, start_d, target_date)
    if not start_dt:
        return False
    end_dt = _resolve_date_near(end_m, end_d, start_dt)
    if not end_dt:
        return False
    if end_dt < start_dt:
        try:
            end_dt = date(end_dt.year + 1, end_m, end_d)
        except ValueError:
            return False
    return start_dt <= target_date <= end_dt


def _extract_title_from_heading(heading: str) -> str:
    norm = unicodedata.normalize("NFKC", heading)
    for pat in (_SINGLE_DAY_RE, _RANGE_RE):
        m = pat.search(norm)
        if m:
            return norm[:m.start()].strip()
    return norm.strip()


def _extract_runtime_minutes(body_text: str) -> Optional[int]:
    norm = unicodedata.normalize("NFKC", body_text)
    m = _DURATION_RE.search(norm)
    if not m:
        return None
    hours = int(m.group(1) or 0)
    mins = int(m.group(2) or 0)
    total = hours * 60 + mins
    return total if total > 0 else None


def parse_cinemapost_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinemapost",
    info_url_resolver: Optional[object] = None,
) -> List[MovieSchedule]:
    """シネマポスト /movies/ の上映一覧 HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    parts = _ENTRY_SPLIT_RE.split(html)
    if len(parts) < 3:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for idx in range(1, len(parts), 2):
        title_html = parts[idx]
        body_html = parts[idx + 1] if idx + 1 < len(parts) else ""
        heading = clean_text(title_html)
        if not heading or not _matches_target_date(heading, target_date):
            continue

        title = _extract_title_from_heading(heading)
        if not title:
            continue

        raw_href = ""
        anchor_m = _ANCHOR_RE.search(title_html)
        if anchor_m:
            raw_href = get_attr(anchor_m.group(1), "href")

        movie_info_url = None
        if callable(info_url_resolver):
            movie_info_url = info_url_resolver(safe_theater, raw_href) or None

        # タイトル内に【10:30 ／ 14:30 ／ 19:30】等の明示時刻があれば優先
        norm_heading = unicodedata.normalize("NFKC", heading)
        explicit_times = [pad_hhmm(t) for t in _TIME_RE.findall(norm_heading)]
        if not explicit_times:
            body_text = clean_text(body_html)
            runtime = _extract_runtime_minutes(body_text)
            explicit_times = (
                list(_DEFAULT_TIMES_LONG)
                if runtime is not None and runtime >= 130
                else list(_DEFAULT_TIMES_SHORT)
            )

        if title not in movies_map:
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                movie_title=title,
                screenings=[],
                info_url=movie_info_url,
            )
            movies_order.append(title)

        for slot_idx, start_time in enumerate(explicit_times, start=1):
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}_{slot_idx}",
                    screen_name="スクリーン1",
                    start_time=start_time,
                    end_time="",
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=extract_special_tags(title, heading),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class CinemaPostProvider(BaseCinemaProvider):
    """シネマポスト（下関市）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "cinemapost"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://cinemapost.jp"
        schedule_url = build_safe_url(base_url, path_segments=["movies", ""])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        return parse_cinemapost_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=lambda tid, href: self.resolve_movie_info_url(tid, href),
        )
