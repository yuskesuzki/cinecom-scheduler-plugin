from datetime import date
import json
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm


def normalize_ginsee_screen_name(raw_name: Any) -> str:
    """銀星映画（GINSEE）系のスクリーン番号・名称を統一形式へ正規化する。"""
    text = clean_text(str(raw_name or ""))
    if not text:
        return "スクリーン未定"
    if re.fullmatch(r"\d+", text):
        return f"スクリーン{int(text)}"
    return text


def map_ginsee_seat_status(raw_status: Optional[str]) -> SeatStatus:
    """GINSEE API v1 の status 文字列を共通 SeatStatus へ変換する。"""
    status = str(raw_status or "").strip().lower()
    if status == "afford":
        return SeatStatus.AVAILABLE
    if status == "little":
        return SeatStatus.FEW
    if status in ("full", "soldout", "sold_out"):
        return SeatStatus.FULL
    if status == "unavailable":
        return SeatStatus.UNSOLD
    return SeatStatus.UNKNOWN


def _sanitize_ginsee_booking_url(raw_url: Any) -> str:
    if not raw_url or not isinstance(raw_url, str):
        return ""
    candidate = raw_url.strip()
    if not candidate:
        return ""
    try:
        return build_safe_url(candidate)
    except UnsafeUrlError:
        return ""


def parse_ginsee_v1_schedule_json(
    payload: Dict[str, Any],
    target_date: date,
    theater_id: str,
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """GINSEE /api/theaters/{code}/schedules (v1) JSON をパースする。"""
    if not isinstance(payload, dict):
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")

    schedules = payload.get("schedules")
    if not isinstance(schedules, list):
        return []

    day_entry: Optional[Dict[str, Any]] = None
    for entry in schedules:
        if isinstance(entry, dict) and entry.get("date") == target_iso:
            day_entry = entry
            break
    if day_entry is None:
        return []

    raw_movies = day_entry.get("movies")
    if not isinstance(raw_movies, list):
        return []

    movies: List[MovieSchedule] = []
    for idx, m in enumerate(raw_movies):
        if not isinstance(m, dict):
            continue
        title = clean_text(str(m.get("title") or ""))
        if not title:
            continue

        raw_code = str(m.get("code") or "").strip()
        raw_branch = str(m.get("branch") or "").strip()
        if raw_code:
            raw_mid = f"{raw_code}-{raw_branch}" if raw_branch else raw_code
            try:
                movie_id = sanitize_identifier(raw_mid)
            except UnsafeUrlError:
                movie_id = f"{safe_theater}_m{idx + 1}"
        else:
            movie_id = f"{safe_theater}_m{idx + 1}"

        raw_times = m.get("times")
        if not isinstance(raw_times, list):
            continue

        screenings: List[Screening] = []
        for t in raw_times:
            if not isinstance(t, dict):
                continue
            raw_start = str(t.get("startTime") or "").strip()
            if not raw_start:
                continue
            start_time = pad_hhmm(raw_start)
            raw_end = str(t.get("endTime") or "").strip()
            end_time = pad_hhmm(raw_end) if raw_end else ""
            screen_name = normalize_ginsee_screen_name(t.get("screen"))
            seat_status = map_ginsee_seat_status(t.get("status"))
            booking_url = _sanitize_ginsee_booking_url(t.get("url"))
            tags = extract_special_tags(title, screen_name)

            event_id = (
                f"{safe_theater}_{target_compact}_{movie_id}_{start_time.replace(':', '')}"
            )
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
            movies.append(
                MovieSchedule(
                    movie_id=movie_id,
                    movie_title=title,
                    info_url=info_url,
                    screenings=screenings,
                )
            )

    return movies


def parse_ginsee_v2_schedule_json(
    payload: Dict[str, Any],
    target_date: date,
    theater_id: str,
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """GINSEE /api2/theaters/{code}/schedules (v2: 宇都宮ヒカリ座等) JSON をパースする。"""
    if not isinstance(payload, dict):
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")

    movie_meta: Dict[Any, Dict[str, Any]] = {}
    raw_movies = payload.get("movies")
    if isinstance(raw_movies, list):
        for m in raw_movies:
            if isinstance(m, dict) and m.get("id") is not None:
                movie_meta[m["id"]] = m

    schedules = payload.get("schedules")
    if not isinstance(schedules, list):
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for entry in schedules:
        if not isinstance(entry, dict) or entry.get("screeningDate") != target_iso:
            continue

        raw_movie_id = entry.get("movieId")
        meta = movie_meta.get(raw_movie_id, {})
        raw_title = (
            meta.get("name")
            or entry.get("__sortKey3")
            or ""
        )
        title = clean_text(str(raw_title))
        if not title:
            continue

        try:
            movie_id = sanitize_identifier(str(raw_movie_id)) if raw_movie_id is not None else ""
        except UnsafeUrlError:
            movie_id = ""
        if not movie_id:
            movie_id = f"{safe_theater}_m{len(movies_order) + 1}"

        raw_times = entry.get("screeningTimes")
        if not isinstance(raw_times, list):
            continue

        for st in raw_times:
            if not isinstance(st, dict):
                continue
            raw_begin = str(st.get("beginTime") or "").strip()
            if not raw_begin:
                continue
            start_time = pad_hhmm(raw_begin)
            raw_end = str(st.get("endTime") or "").strip()
            end_time = pad_hhmm(raw_end) if raw_end else ""
            screen_name = normalize_ginsee_screen_name(st.get("screenName"))
            tags = extract_special_tags(title, screen_name)

            if movie_id not in movies_map:
                movies_order.append(movie_id)
                movies_map[movie_id] = MovieSchedule(
                    movie_id=movie_id,
                    movie_title=title,
                    info_url=info_url,
                    screenings=[],
                )

            event_id = (
                f"{safe_theater}_{target_compact}_{movie_id}_{start_time.replace(':', '')}"
            )
            movies_map[movie_id].screenings.append(
                Screening(
                    event_id=event_id,
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=tags,
                )
            )

    return [movies_map[mid] for mid in movies_order]


class GinseeProvider(BaseCinemaProvider):
    """銀星映画（GINSEE: 宇都宮ヒカリ座・小山シネマハーヴェスト・小山シネマロブレ）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "ginsee"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.ginsee.jp"
        raw_official = theater_info.get("official_url") or base_url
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
        base_url = theater_info.get("base_url") or "https://www.ginsee.jp"
        code = sanitize_identifier(str(theater_info.get("code") or safe_theater))
        api_version = str(theater_info.get("api_version") or "v1").strip().lower()
        api_prefix = "api2" if api_version == "v2" else "api"

        api_url = build_safe_url(
            base_url, path_segments=[api_prefix, "theaters", code, "schedules"]
        )
        raw_json = self._fetch_html(
            api_url,
            encoding="utf-8",
            context=safe_theater,
            extra_headers={"Accept": "application/json"},
        )
        payload = json.loads(raw_json)
        info_url = self.resolve_movie_info_url(safe_theater) or None

        if api_version == "v2":
            return parse_ginsee_v2_schedule_json(
                payload,
                target_date=target_date,
                theater_id=safe_theater,
                info_url=info_url,
            )
        return parse_ginsee_v1_schedule_json(
            payload,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
