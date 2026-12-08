from datetime import date
import json
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..aeon import match_screen_facility
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)


def _is_truthy(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() not in ("", "0", "false", "none")


def normalize_cineticket_screen_name(raw_name: str) -> str:
    """cineticket 系のスクリーン名（全角数字・空白等）を統一形式へ正規化する。"""
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    if not text:
        return "スクリーン未定"
    m = re.fullmatch(r"(シアター|シネマ|スクリーン)\s*(\d+)", text)
    if m:
        return f"{m.group(1)}{m.group(2)}"
    return text


def map_cineticket_seat_status(
    entry: Optional[Dict[str, Any]],
) -> Tuple[SeatStatus, bool]:
    """
    cineticket schedule_check_available JSON の1枠エントリから
    (SeatStatus, ネット予約可否) を判定する。
    """
    if not isinstance(entry, dict):
        return SeatStatus.UNKNOWN, False

    if not _is_truthy(entry.get("in_time")):
        return SeatStatus.UNSOLD, False
    if _is_truthy(entry.get("is_empty")):
        return SeatStatus.FULL, False

    can_book = not _is_truthy(entry.get("is_window"))
    if _is_truthy(entry.get("is_few")):
        return SeatStatus.FEW, can_book
    if _is_truthy(entry.get("is_not_sell")):
        return SeatStatus.UNSOLD, False
    return SeatStatus.AVAILABLE, can_book


def _extract_class_inner(html: str, tag: str, class_name: str) -> str:
    m = re.search(
        rf'<{tag}\b[^>]*\bclass\s*=\s*(?:"[^"]*(?<![-\w]){re.escape(class_name)}(?![-\w])[^"]*"|\'[^\']*(?<![-\w]){re.escape(class_name)}(?![-\w])[^\']*\')[^>]*>(.*?)</{tag}>',
        html,
        re.DOTALL | re.IGNORECASE,
    )
    return m.group(1) if m else ""


def parse_cineticket_schedule_html(
    html: str,
    target_date: date,
    theater_id: str,
    availability_items: Optional[Sequence[Dict[str, Any]]] = None,
    booking_url_builder: Optional[Callable[[str, str, Optional[Dict[str, str]]], str]] = None,
    info_url: Optional[str] = None,
    theater_info: Optional[Dict[str, Any]] = None,
) -> List[MovieSchedule]:
    """
    cineticket (taiyo.cineticket.jp 等) の schedule HTML と
    schedule_check_available JSON をマージして MovieSchedule リストを返す。
    """
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")

    date_div_re = re.compile(
        rf'<div\b([^>]*\bid\s*=\s*(?:"dateJouei{date_compact}"|\'dateJouei{date_compact}\'|dateJouei{date_compact})(?=[\s>])[^>]*)>',
        re.IGNORECASE,
    )
    date_blocks = extract_balanced_elements(html, "div", date_div_re)
    if not date_blocks:
        return []

    availability_map: Dict[Tuple[str, str, str, str], Dict[str, Any]] = {}
    for item in availability_items or ():
        if not isinstance(item, dict):
            continue
        key = (
            str(item.get("screen_code") or "").strip(),
            str(item.get("date_jouei") or "").strip(),
            str(item.get("title_full") or "").strip(),
            str(item.get("time_begin") or "").strip(),
        )
        availability_map[key] = item

    panel_re = re.compile(
        r'<div\b([^>]*\bclass\s*=\s*(?:"[^"]*(?<![-\w])movie-panel(?![-\w])[^"]*"|\'[^\']*(?<![-\w])movie-panel(?![-\w])[^\']*\')[^>]*)>',
        re.IGNORECASE,
    )
    slot_re = re.compile(
        r'<div\b([^>]*\bclass\s*=\s*(?:"[^"]*(?<![-\w])movie-schedule(?![-\w])[^"]*"|\'[^\']*(?<![-\w])movie-schedule(?![-\w])[^\']*\')[^>]*)>',
        re.IGNORECASE,
    )

    fac_screens = ((theater_info or {}).get("facility") or {}).get("screens")
    screen_name_prefix = str((theater_info or {}).get("screen_name_prefix") or "").strip()
    movies: List[MovieSchedule] = []
    day_html = date_blocks[0][1]
    panels = extract_balanced_elements(day_html, "div", panel_re)

    for panel_idx, (_, panel_html) in enumerate(panels, start=1):
        title_ja = clean_text(_extract_class_inner(panel_html, "div", "title-jp"))
        if not title_ja:
            continue
        title_en = clean_text(_extract_class_inner(panel_html, "div", "title-eng")) or None
        biko = clean_text(_extract_class_inner(panel_html, "div", "title-biko"))

        slots = extract_balanced_elements(panel_html, "div", slot_re)
        screenings: List[Screening] = []
        movie_id = ""

        for slot_idx, (slot_attrs, slot_html) in enumerate(slots, start=1):
            data_screen = get_attr(slot_attrs, "data-screen")
            data_date = get_attr(slot_attrs, "data-date")
            data_title_full = get_attr(slot_attrs, "data-title-full")
            data_start = get_attr(slot_attrs, "data-start")

            if data_date and data_date != date_compact:
                continue

            if not movie_id and data_title_full:
                movie_id = data_title_full

            begin_text = clean_text(
                _extract_class_inner(slot_html, "span", "movie-schedule-begin")
            )
            begin_m = re.search(r"(\d{1,2}:\d{2})", begin_text)
            if begin_m:
                start_time = pad_hhmm(begin_m.group(1))
            elif len(data_start) == 4 and data_start.isdigit():
                start_time = pad_hhmm(f"{data_start[:2]}:{data_start[2:]}")
            else:
                continue

            end_text = clean_text(
                _extract_class_inner(slot_html, "span", "movie-schedule-end")
            )
            end_m = re.search(r"(\d{1,2}:\d{2})", end_text)
            end_time = pad_hhmm(end_m.group(1)) if end_m else ""

            raw_screen_name = _extract_class_inner(slot_html, "span", "screen-name")
            screen_name = normalize_cineticket_screen_name(raw_screen_name)
            if screen_name_prefix and not screen_name.startswith(screen_name_prefix):
                continue

            slot_date = data_date or date_compact
            avail_entry = availability_map.get(
                (data_screen, slot_date, data_title_full, data_start)
            )
            seat_status, can_book = map_cineticket_seat_status(avail_entry)

            if data_screen and data_title_full and data_start:
                event_id = (
                    f"{safe_theater}_{slot_date}_{data_screen}_{data_title_full}_{data_start}"
                )
            else:
                event_id = (
                    f"{safe_theater}_{slot_date}_p{panel_idx}_{slot_idx}_{start_time.replace(':', '')}"
                )

            booking_url = ""
            if (
                can_book
                and booking_url_builder
                and data_screen
                and slot_date
                and data_title_full
                and data_start
            ):
                try:
                    booking_url = booking_url_builder(
                        safe_theater,
                        event_id,
                        {
                            "screen": data_screen,
                            "date": slot_date,
                            "title": data_title_full,
                            "start": data_start,
                        },
                    )
                except UnsafeUrlError:
                    booking_url = ""

            scr_fac = match_screen_facility(screen_name, fac_screens)
            fac_features = list(scr_fac.get("features", [])) if scr_fac else []
            tags = extract_special_tags(title_ja, raw_screen_name, screen_name, biko, *fac_features)
            screenings.append(
                Screening(
                    event_id=event_id,
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=seat_status,
                    booking_url=booking_url,
                    tags=tags,
                )
            )

        if screenings:
            screenings.sort(key=lambda s: (s.start_time, s.screen_name))
            movies.append(
                MovieSchedule(
                    movie_id=movie_id or f"{safe_theater}_m{panel_idx}",
                    movie_title=title_ja,
                    screenings=screenings,
                    movie_title_en=title_en,
                    info_url=info_url,
                )
            )

    movies.sort(
        key=lambda m: (
            m.screenings[0].start_time if m.screenings else "99:99",
            m.movie_title.lower(),
        )
    )
    return movies


class CineticketProvider(BaseCinemaProvider):
    """
    cineticket (シネマ太陽帯広・函館・MOVIE ON やまがた等) 向け Provider。
    """

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "cineticket"

    def _get_prefix_segments(self, theater_info: Dict[str, Any]) -> List[str]:
        raw_prefix = str(theater_info.get("schedule_path_prefix") or "").strip("/")
        segments = [seg for seg in raw_prefix.split("/") if seg]
        if not segments:
            theater_id = theater_info.get("id", "")
            raise ValueError(f"Theater '{theater_id}' has no schedule_path_prefix")
        return [sanitize_identifier(seg) for seg in segments]

    def build_booking_url(
        self,
        theater_id: str,
        event_id: str,
        extra_params: Optional[Dict[str, str]] = None,
    ) -> str:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://taiyo.cineticket.jp"
        prefix_segments = self._get_prefix_segments(theater_info)

        params = dict(extra_params or {})
        screen = str(params.get("screen") or "").strip()
        date_val = str(params.get("date") or "").strip()
        title_val = str(params.get("title") or "").strip()
        start_val = str(params.get("start") or "").strip()
        if not all((screen, date_val, title_val, start_val)):
            raise UnsafeUrlError("Missing cineticket booking parameters")

        return build_safe_url(
            base_url,
            path_segments=[
                *prefix_segments,
                "screen",
                sanitize_identifier(screen),
                "select_seat_pre",
            ],
            query_params={
                "date": sanitize_identifier(date_val),
                "title": sanitize_identifier(title_val),
                "start": sanitize_identifier(start_val),
                "early": "0",
            },
        )

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://taiyo.cineticket.jp"
        raw_official = theater_info.get("official_url") or base_url
        try:
            safe_fallback = build_safe_url(raw_official)
        except UnsafeUrlError:
            safe_fallback = ""
        if not raw_href:
            return safe_fallback
        return self.build_same_host_info_url(base_url, raw_href, fallback=safe_fallback)

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://taiyo.cineticket.jp"
        prefix_segments = self._get_prefix_segments(theater_info)

        schedule_url = build_safe_url(
            base_url, path_segments=[*prefix_segments, "schedule"]
        )
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        date_compact = target_date.strftime("%Y%m%d")
        if not html or f"dateJouei{date_compact}" not in html:
            return []

        avail_url = build_safe_url(
            base_url,
            path_segments=[*prefix_segments, "schedule_check_available"],
            query_params={"selected_date": date_compact},
        )
        availability_items: Optional[List[Dict[str, Any]]] = None
        try:
            avail_raw = self._fetch_html(
                avail_url,
                encoding="utf-8",
                context=f"{safe_theater}:available",
                extra_headers={
                    "X-Requested-With": "XMLHttpRequest",
                    "Referer": schedule_url,
                },
                ignore_404=True,
            )
            if avail_raw:
                payload = json.loads(avail_raw)
                if isinstance(payload, dict) and not payload.get("has_error"):
                    contents = payload.get("contents")
                    if isinstance(contents, list):
                        availability_items = contents
        except Exception:
            availability_items = None

        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_cineticket_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            availability_items=availability_items,
            booking_url_builder=self.build_booking_url,
            info_url=info_url,
            theater_info=theater_info,
        )
