import concurrent.futures
from datetime import datetime, timezone, date
import json
import re
from typing import Any, Callable, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..aeon import JST, match_screen_facility
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, normalize_screen_name
from ..korona import _parse_utc_iso, determine_korona_seat_status


def normalize_smart_theater_screen_name(raw_name: str) -> str:
    """SmartTheater 系（新千歳空港シアター等）のスクリーン名を正規化する。"""
    cleaned = unicodedata.normalize("NFKC", clean_text(raw_name))
    if not cleaned:
        return "スクリーン未定"
    cleaned = re.sub(
        r"\s*\((?:指定席|自由席|全席指定|定員制)\)\s*$",
        "",
        cleaned,
    ).strip()
    if not cleaned:
        return "スクリーン未定"
    normalized = normalize_screen_name(cleaned)
    return "スクリーン未定" if normalized == "シアター未定" else (normalized or "スクリーン未定")


def determine_smart_theater_seat_status(
    ev: Dict[str, Any],
    now_utc: Optional[datetime] = None,
) -> SeatStatus:
    """SmartTheater 形式イベントJSONから空席ステータスを判定する。"""
    return determine_korona_seat_status(ev, now_utc=now_utc)


def parse_smart_theater_work_schedule(
    work_json: Dict[str, Any],
    theater_info: Dict[str, Any],
    booking_builder: Callable[[str], str],
    info_url: Optional[str] = None,
    now_utc: Optional[datetime] = None,
) -> Dict[str, MovieSchedule]:
    """
    SmartTheater 形式の 1作品×1日 JSON ({HHMM: {scrCode: event_obj}}) を解析し、
    movie_id ごとの MovieSchedule マップを返す。
    """
    fac_screens = (theater_info.get("facility") or {}).get("screens")
    movies_by_id: Dict[str, MovieSchedule] = {}
    seen_event_keys: Dict[str, set] = {}

    if not isinstance(work_json, dict):
        return movies_by_id

    for _hhmm, screen_map in work_json.items():
        if not isinstance(screen_map, dict):
            continue
        for scr_code, ev in screen_map.items():
            if not isinstance(ev, dict):
                continue

            name_obj = ev.get("name") or {}
            super_ev = ev.get("superEvent") or {}
            super_name_obj = super_ev.get("name") or {}
            work_perf = super_ev.get("workPerformed") or ev.get("workPerformed") or {}

            title = (
                clean_text(name_obj.get("ja") or super_name_obj.get("ja") or "")
                or "名称未設定"
            )
            title_en = (
                clean_text(name_obj.get("en") or super_name_obj.get("en") or "")
                or None
            )
            movie_id = str(
                super_ev.get("id")
                or work_perf.get("identifier")
                or ev.get("smartTheaterNo")
                or title
            )

            start_dt = _parse_utc_iso(ev.get("startDate") or "")
            end_dt = _parse_utc_iso(ev.get("endDate") or "")
            start_time = start_dt.astimezone(JST).strftime("%H:%M") if start_dt else "--:--"
            end_time = end_dt.astimezone(JST).strftime("%H:%M") if end_dt else "--:--"

            loc = ev.get("location") or {}
            raw_screen = ((loc.get("name") or {}).get("ja")) or str(scr_code)
            screen_name = normalize_smart_theater_screen_name(raw_screen)

            screen_fac = match_screen_facility(screen_name, fac_screens)
            features = list(screen_fac.get("features", [])) if screen_fac else []
            desc_ja = (super_ev.get("description") or {}).get("ja") or ""
            tags = extract_special_tags(title, screen_name, desc_ja, *features)

            seat_status = determine_smart_theater_seat_status(ev, now_utc=now_utc)
            raw_event_id = str(
                ev.get("id")
                or ((ev.get("offers") or {}).get("itemOffered") or {}).get("id")
                or ""
            ).strip()

            booking_url = ""
            if raw_event_id and seat_status not in (SeatStatus.FULL, SeatStatus.UNSOLD):
                try:
                    booking_url = booking_builder(raw_event_id)
                except UnsafeUrlError:
                    booking_url = ""

            if movie_id not in movies_by_id:
                movies_by_id[movie_id] = MovieSchedule(
                    movie_id=movie_id,
                    movie_title=title,
                    screenings=[],
                    movie_title_en=title_en,
                    info_url=info_url,
                )
                seen_event_keys[movie_id] = set()

            dedup_key = raw_event_id or f"{screen_name}|{start_time}|{end_time}"
            if dedup_key in seen_event_keys[movie_id]:
                continue
            seen_event_keys[movie_id].add(dedup_key)

            movies_by_id[movie_id].screenings.append(
                Screening(
                    event_id=raw_event_id,
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=seat_status,
                    booking_url=booking_url,
                    tags=tags,
                )
            )

    return movies_by_id


class SmartTheaterProvider(BaseCinemaProvider):
    """
    SmartTheater 形式の独立系劇場（新千歳空港シアター等）向け Provider。
    """

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "smart_theater"

    def __init__(self, timeout: int = 15, max_workers: int = 8):
        super().__init__(timeout=timeout)
        self.max_workers = max_workers

    def build_booking_url(
        self,
        theater_id: str,
        event_id: str,
        extra_params: Optional[Dict[str, str]] = None,
    ) -> str:
        safe_theater = sanitize_identifier(theater_id)
        safe_event = sanitize_identifier(event_id)
        theater_info = self.get_theater_info(safe_theater)
        booking_base_url = str(theater_info.get("booking_base_url") or "").strip()
        if not booking_base_url:
            return ""

        query_param = str(theater_info.get("booking_query_param") or "").strip()
        if query_param:
            params: Dict[str, str] = {sanitize_identifier(query_param): safe_event}
            if extra_params:
                for k, v in extra_params.items():
                    params[sanitize_identifier(k)] = str(v)
            return build_safe_url(booking_base_url, query_params=params)

        return build_safe_url(
            booking_base_url.rstrip("/"),
            path_segments=[safe_event],
        )

    def _fetch_work_schedule(
        self,
        base_url: str,
        work_id: str,
        branch_code: str,
        date_str: str,
        safe_theater: str,
        ts: str,
        headers: Dict[str, str],
    ) -> Optional[Dict[str, Any]]:
        safe_work = sanitize_identifier(work_id)
        work_url = build_safe_url(
            base_url,
            path_segments=["schedule", "data", safe_work, branch_code, f"{date_str}.json"],
            query_params={"v": ts},
        )
        raw = self._fetch_html(
            work_url,
            encoding="utf-8",
            context=f"{safe_theater}:{safe_work}",
            extra_headers=headers,
            ignore_404=True,
        )
        if not raw or not raw.strip():
            return None
        return json.loads(raw)

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)

        base_url = str(theater_info.get("base_url") or "").strip()
        if not base_url:
            raise ValueError(f"Theater '{safe_theater}' has no base_url")
        raw_code = str(theater_info.get("code") or "").strip()
        if not raw_code:
            raise ValueError(f"Theater '{safe_theater}' has no theater code")

        branch_code = sanitize_identifier(raw_code)
        date_str = target_date.strftime("%Y%m%d")
        ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
        referer = str(theater_info.get("official_url") or base_url)
        headers = {
            "Referer": referer,
            "Accept": "application/json, text/plain, */*",
        }

        index_url = build_safe_url(
            base_url,
            path_segments=["schedule", "data", "schedule.json"],
            query_params={"v": ts},
        )
        index_raw = self._fetch_html(
            index_url,
            encoding="utf-8",
            context=f"{safe_theater}:index",
            extra_headers=headers,
            ignore_404=True,
        )
        if not index_raw or not index_raw.strip():
            return []

        index_data = json.loads(index_raw)
        work_ids: List[str] = []
        if isinstance(index_data, dict):
            for work_id, branch_map in index_data.items():
                if not isinstance(branch_map, dict):
                    continue
                dates_map = branch_map.get(branch_code)
                if isinstance(dates_map, dict) and date_str in dates_map:
                    work_ids.append(str(work_id))

        if not work_ids:
            return []

        info_url = self.resolve_movie_info_url(safe_theater, None)

        def booking_builder(event_id: str) -> str:
            return self.build_booking_url(safe_theater, event_id)

        merged_movies: Dict[str, MovieSchedule] = {}
        seen_events: Dict[str, set] = {}
        workers = min(self.max_workers, len(work_ids))
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
            future_map = {
                executor.submit(
                    self._fetch_work_schedule,
                    base_url,
                    wid,
                    branch_code,
                    date_str,
                    safe_theater,
                    ts,
                    headers,
                ): wid
                for wid in work_ids
            }
            for future in concurrent.futures.as_completed(future_map):
                work_json = future.result()
                if not work_json:
                    continue
                parsed_map = parse_smart_theater_work_schedule(
                    work_json=work_json,
                    theater_info=theater_info,
                    booking_builder=booking_builder,
                    info_url=info_url,
                )
                for mid, m_sched in parsed_map.items():
                    if mid not in merged_movies:
                        merged_movies[mid] = m_sched
                        seen_events[mid] = {
                            s.event_id or f"{s.screen_name}|{s.start_time}|{s.end_time}"
                            for s in m_sched.screenings
                        }
                    else:
                        for sc in m_sched.screenings:
                            key = sc.event_id or f"{sc.screen_name}|{sc.start_time}|{sc.end_time}"
                            if key not in seen_events[mid]:
                                seen_event_keys = seen_events[mid]
                                seen_event_keys.add(key)
                                merged_movies[mid].screenings.append(sc)

        movies = [m for m in merged_movies.values() if m.screenings]
        for m in movies:
            m.screenings.sort(key=lambda s: (s.start_time, s.screen_name))
        movies.sort(
            key=lambda m: (
                m.screenings[0].start_time if m.screenings else "99:99",
                m.movie_title.lower(),
            )
        )
        return movies
