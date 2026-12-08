from datetime import date
import re
from typing import Dict, List, Optional, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_TBODY_RE = re.compile(r"<tbody>(.*?)</tbody>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")
_DAY_TOKEN_RE = re.compile(r"(?:(\d{1,2})\s*/\s*)?(\d{1,2})\s*(?:\([^)]*\))?")


def _matches_date_list(prefix_text: str, target_date: date) -> bool:
    """`12/8(火)・10(木)` のような列挙日付に target_date が含まれるか判定する。"""
    norm = unicodedata.normalize("NFKC", prefix_text)
    current_month: Optional[int] = None
    for m in _DAY_TOKEN_RE.finditer(norm):
        month_str, day_str = m.group(1), m.group(2)
        if month_str:
            current_month = int(month_str)
        day_val = int(day_str)
        month_val = current_month if current_month is not None else target_date.month
        if month_val == target_date.month and day_val == target_date.day:
            return True
    return False


def _resolve_ciema_times(
    schedule_text: str, target_date: date
) -> Tuple[bool, List[Tuple[str, str]]]:
    """
    `9:35～(終了時刻11:27)｜※12/8(火)・10(木)は11:40～に変更` を解析し、
    (休映フラグ, [(start_time, end_time), ...]) を返す。
    """
    norm = unicodedata.normalize("NFKC", schedule_text)
    segments = [seg.strip() for seg in re.split(r"[|｜]", norm) if seg.strip()]
    if not segments:
        return False, []

    # まず日付指定の注記セグメントを確認
    for seg in segments[1:]:
        if "は" not in seg:
            continue
        date_part, action_part = seg.split("は", 1)
        if _matches_date_list(date_part, target_date):
            if "休映" in action_part or "休館" in action_part:
                return True, []
            override_times = [pad_hhmm(t) for t in _TIME_RE.findall(action_part)]
            if override_times:
                end_t = override_times[1] if len(override_times) > 1 else ""
                return False, [(override_times[0], end_t)]

    # 通常スケジュール（先頭セグメント）
    base_times = [pad_hhmm(t) for t in _TIME_RE.findall(segments[0])]
    if not base_times:
        return False, []
    end_t = base_times[1] if len(base_times) > 1 else ""
    return False, [(base_times[0], end_t)]


def parse_theater_ciema_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "theater_ciema",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """シアター・シエマ (http://ciema.info/) のスケジュールテーブル HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    tbody_m = _TBODY_RE.search(html)
    scope = tbody_m.group(1) if tbody_m else html

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for row_html in _TR_RE.findall(scope):
        cells = _TD_RE.findall(row_html)
        if len(cells) < 3:
            continue

        title = clean_text(cells[0])
        if not title or title == "上映タイトル":
            continue

        schedule_text = clean_text(cells[2])
        is_suspended, time_pairs = _resolve_ciema_times(schedule_text, target_date)
        if is_suspended or not time_pairs:
            continue

        note_text = clean_text(cells[3]) if len(cells) > 3 else ""
        if title not in movies_map:
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                movie_title=title,
                screenings=[],
                info_url=info_url,
            )
            movies_order.append(title)

        for start_time, end_time in time_pairs:
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{len(movies_map[title].screenings) + 1}",
                    screen_name="スクリーン未定",
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=extract_special_tags(title, schedule_text, note_text),
                )
            )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class TheaterCiemaProvider(BaseCinemaProvider):
    """シアター・シエマ（佐賀市松原）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "theater_ciema"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "http://ciema.info"
        schedule_url = build_safe_url(base_url)
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_theater_ciema_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
