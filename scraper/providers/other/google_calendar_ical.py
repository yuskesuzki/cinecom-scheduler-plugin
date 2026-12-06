from datetime import date, datetime, timedelta, timezone
import re
from typing import Any, Dict, List, Optional, Tuple

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..aeon import JST
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags

_VEVENT_RE = re.compile(r"BEGIN:VEVENT\r?\n(.*?)\r?\nEND:VEVENT", re.DOTALL)
_FULL_PREFIX_RE = re.compile(r"^[《\[【](?:定員につき受付終了|満席|受付終了|売切)[》\]】]\s*")


def _unfold_ical(raw_ics: str) -> str:
    return re.sub(r"\r?\n[ \t]", "", raw_ics)


def _unescape_ical_text(val: str) -> str:
    return (
        val.replace("\\n", " ")
        .replace("\\N", " ")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
    )


def _parse_ical_datetime(raw_val: str, params: str) -> Optional[datetime]:
    val = raw_val.strip()
    # 終日イベント (VALUE=DATE または YYYYMMDD のみ) は時刻表から除外
    if "VALUE=DATE" in params.upper() or re.fullmatch(r"\d{8}", val):
        return None
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})(Z?)", val)
    if not m:
        return None
    y, mo, d, hh, mm, ss = map(int, m.groups()[:6])
    is_utc = m.group(7) == "Z"
    if is_utc:
        return datetime(y, mo, d, hh, mm, ss, tzinfo=timezone.utc).astimezone(JST)
    return datetime(y, mo, d, hh, mm, ss, tzinfo=JST)


def parse_ical_schedule(
    raw_ics: str,
    target_date: date,
    theater_id: str,
    default_screen_name: str = "スクリーン1",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """Googleカレンダー等の公開 iCalendar (.ics) 文字列から対象日の上映スケジュールを抽出する。"""
    if not raw_ics or "BEGIN:VEVENT" not in raw_ics:
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    unfolded = _unfold_ical(raw_ics)

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for m in _VEVENT_RE.finditer(unfolded):
        block = m.group(1)
        props: Dict[str, Tuple[str, str]] = {}
        for line in block.splitlines():
            if ":" not in line:
                continue
            key_part, val_part = line.split(":", 1)
            if ";" in key_part:
                prop_name, prop_params = key_part.split(";", 1)
            else:
                prop_name, prop_params = key_part, ""
            props[prop_name.strip().upper()] = (prop_params.strip(), val_part.strip())

        status_val = props.get("STATUS", ("", ""))[1].upper()
        if status_val == "CANCELLED":
            continue

        dtstart_entry = props.get("DTSTART")
        if not dtstart_entry:
            continue
        start_dt = _parse_ical_datetime(dtstart_entry[1], dtstart_entry[0])
        if start_dt is None or start_dt.date() != target_date:
            continue

        raw_summary = _unescape_ical_text(props.get("SUMMARY", ("", ""))[1])
        title = clean_text(raw_summary)
        if not title:
            continue

        seat_status = SeatStatus.UNKNOWN
        if _FULL_PREFIX_RE.match(title):
            seat_status = SeatStatus.FULL
            title = _FULL_PREFIX_RE.sub("", title).strip()
        if not title:
            continue

        end_time = ""
        dtend_entry = props.get("DTEND")
        if dtend_entry:
            end_dt = _parse_ical_datetime(dtend_entry[1], dtend_entry[0])
            if end_dt is not None:
                end_time = f"{end_dt.hour:02d}:{end_dt.minute:02d}"

        start_time = f"{start_dt.hour:02d}:{start_dt.minute:02d}"
        tags = extract_special_tags(title, default_screen_name)

        if title not in movies_map:
            movies_order.append(title)
            movies_map[title] = MovieSchedule(
                movie_id=f"{safe_theater}_m{len(movies_order)}",
                movie_title=title,
                info_url=info_url,
                screenings=[],
            )

        event_id = (
            f"{safe_theater}_{target_compact}_{len(movies_order)}_{start_time.replace(':', '')}"
        )
        movies_map[title].screenings.append(
            Screening(
                event_id=event_id,
                screen_name=default_screen_name,
                start_time=start_time,
                end_time=end_time,
                seat_status=seat_status,
                booking_url="",
                tags=tags,
            )
        )

    for ms in movies_map.values():
        ms.screenings.sort(key=lambda s: s.start_time)

    return [movies_map[t] for t in movies_order]


class GoogleCalendarIcalProvider(BaseCinemaProvider):
    """公開 Google カレンダー (iCalendar .ics) を使用する劇場向けプロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "google_calendar_ical"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://takasaki-denkikan.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/"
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
        ical_url = str(theater_info.get("ical_url") or "").strip()
        if not ical_url:
            raise ValueError(f"Missing ical_url for theater '{safe_theater}'")

        safe_ical_url = build_safe_url(ical_url)
        raw_ics = self._fetch_html(safe_ical_url, encoding="utf-8", context=safe_theater)
        default_screen = str(theater_info.get("default_screen_name") or "スクリーン1").strip()
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_ical_schedule(
            raw_ics,
            target_date=target_date,
            theater_id=safe_theater,
            default_screen_name=default_screen,
            info_url=info_url,
        )
