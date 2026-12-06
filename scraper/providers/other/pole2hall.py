from datetime import date, timedelta
import re
from typing import Any, Dict, List, Optional, Set

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, pad_hhmm

_HEADING_SPLIT_RE = re.compile(
    r'(<h4\b[^>]*\belementor-heading-title\b[^>]*>.*?</h4>)',
    re.DOTALL | re.IGNORECASE,
)
_P_BLOCK_RE = re.compile(r'<p\b[^>]*>(.*?)</p>', re.DOTALL | re.IGNORECASE)
_BR_RE = re.compile(r'<br\s*/?>', re.IGNORECASE)
_TAG_STRIP_RE = re.compile(r'<[^>]+>')
_DATE_TOKEN_RE = re.compile(r'(?:(\d{4})\s*[年/]\s*)?(?:(\d{1,2})\s*[月/]\s*)?(\d{1,2})\s*日?')
_TIME_LINE_RE = re.compile(r'(\d{1,2}:\d{2})(?:\s*[〜～\-~]+\s*(\d{1,2}:\d{2}))?')


def _clean_pole2hall_title(raw_html: str) -> str:
    text = clean_text(raw_html)
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", text).strip()
    m = re.fullmatch(r"(?:映画\s*)?[『「](.+?)[』」]", text)
    if m:
        text = m.group(1).strip()
    return text


def _resolve_date(
    year: int,
    month: int,
    day: int,
    ref_date: Optional[date] = None,
) -> Optional[date]:
    try:
        candidate = date(year, month, day)
    except ValueError:
        return None
    if ref_date is not None and candidate < ref_date and (ref_date - candidate).days > 180:
        try:
            candidate = date(year + 1, month, day)
        except ValueError:
            return None
    return candidate


def expand_pole2hall_period(
    line_text: str,
    default_year: int,
) -> Set[date]:
    """
    ポレポレ笠間シネマズの日付表記（例: '12月4日（金）～12月10日（木）'）を
    date 集合へ展開する。
    """
    if not line_text or ":" in line_text:
        return set()

    normalized = re.sub(r"[（(][^）)]*[）)]", "", clean_text(line_text))
    normalized = re.sub(r"\s+", "", normalized)
    if not normalized or not re.search(r"[月/]", normalized):
        return set()

    dates: Set[date] = set()
    current_year = default_year
    current_month: Optional[int] = None

    for part in re.split(r"[・,、]", normalized):
        if not part:
            continue
        if any(sep in part for sep in ("〜", "～", "-", "~")):
            halves = re.split(r"[〜～\-~]+", part, maxsplit=1)
            if len(halves) != 2:
                continue
            m1 = _DATE_TOKEN_RE.search(halves[0])
            m2 = _DATE_TOKEN_RE.search(halves[1])
            if not m1 or not m2:
                continue

            y1 = int(m1.group(1)) if m1.group(1) else current_year
            mo1 = int(m1.group(2)) if m1.group(2) else current_month
            d1 = int(m1.group(3))
            if mo1 is None:
                continue
            current_year, current_month = y1, mo1
            start_d = _resolve_date(y1, mo1, d1)
            if start_d is None:
                continue

            y2 = int(m2.group(1)) if m2.group(1) else current_year
            mo2 = int(m2.group(2)) if m2.group(2) else current_month
            d2 = int(m2.group(3))
            if mo2 is None:
                continue
            end_d = _resolve_date(y2, mo2, d2, ref_date=start_d)
            if end_d is None or end_d < start_d or (end_d - start_d).days > 90:
                continue
            current_year, current_month = end_d.year, end_d.month

            cur = start_d
            while cur <= end_d:
                dates.add(cur)
                cur += timedelta(days=1)
        else:
            m = _DATE_TOKEN_RE.search(part)
            if not m:
                continue
            y = int(m.group(1)) if m.group(1) else current_year
            mo = int(m.group(2)) if m.group(2) else current_month
            d = int(m.group(3))
            if mo is None:
                continue
            current_year, current_month = y, mo
            resolved = _resolve_date(y, mo, d)
            if resolved is not None:
                dates.add(resolved)

    return dates


def parse_pole2hall_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "pole2hall",
    theater_info: Optional[Dict[str, Any]] = None,
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """笠間・ポレポレ笠間シネマズ（ポレポレホール）の /calendar/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _HEADING_SPLIT_RE.split(html)
    movies: List[MovieSchedule] = []

    for i in range(1, len(parts), 2):
        title = _clean_pole2hall_title(parts[i])
        if not title:
            continue

        body = parts[i + 1] if i + 1 < len(parts) else ""
        for stop_marker in ("上映予定作品", "<footer"):
            stop_idx = body.find(stop_marker)
            if stop_idx != -1:
                body = body[:stop_idx]

        screenings: List[Screening] = []
        for p_m in _P_BLOCK_RE.finditer(body):
            raw_p = _BR_RE.sub("\n", p_m.group(1))
            lines = [clean_text(_TAG_STRIP_RE.sub("", line)) for line in raw_p.splitlines()]
            lines = [line for line in lines if line]
            if not lines or not any(_TIME_LINE_RE.search(l) for l in lines):
                continue

            active_dates: Set[date] = set()
            for line in lines:
                parsed_dates = expand_pole2hall_period(line, default_year=target_date.year)
                if parsed_dates:
                    active_dates = parsed_dates
                    continue
                if target_date not in active_dates:
                    continue
                t_m = _TIME_LINE_RE.search(line)
                if not t_m:
                    continue
                start_time = pad_hhmm(t_m.group(1))
                end_time = pad_hhmm(t_m.group(2)) if t_m.group(2) else ""
                event_id = (
                    f"{safe_theater}_{target_compact}_{len(movies) + 1}_{start_time.replace(':', '')}"
                )
                screenings.append(
                    Screening(
                        event_id=event_id,
                        screen_name="スクリーン未定",
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                    )
                )

        if screenings:
            movies.append(
                MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies) + 1}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=screenings,
                )
            )

    return movies


class Pole2HallProvider(BaseCinemaProvider):
    """茨城・ポレポレ笠間シネマズ（ポレポレホール）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "pole2hall"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://pole2hall.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/calendar/"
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
        base_url = theater_info.get("base_url") or "https://pole2hall.jp"
        schedule_url = build_safe_url(base_url, ["calendar"]) + "/"
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_pole2hall_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            theater_info=theater_info,
            info_url=info_url,
        )
