from datetime import date, datetime, timedelta
import json
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, pad_hhmm


def _extract_date_and_hhmm(raw_iso: Any) -> tuple[str, str]:
    text = str(raw_iso or "").strip()
    if not text:
        return "", ""
    try:
        dt = datetime.fromisoformat(text)
        return dt.date().isoformat(), f"{dt.hour:02d}:{dt.minute:02d}"
    except ValueError:
        m = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{1,2}:\d{2})", text)
        if m:
            return m.group(1), pad_hhmm(m.group(2))
        return "", ""


def parse_otayaza_events_json(
    payload: Any,
    target_date: date,
    theater_id: str = "otayaza",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """富山・高岡 御旅屋座の WordPress Event Organiser JSON をパースする。"""
    if not isinstance(payload, list):
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for ev in payload:
        if not isinstance(ev, dict):
            continue
        if ev.get("allDay") is True:
            continue

        ev_date, start_time = _extract_date_and_hhmm(ev.get("start"))
        if ev_date != target_iso or not start_time:
            continue

        title = clean_text(str(ev.get("title") or ""))
        if not title or any(k in title for k in ("追加上映なし", "休館", "上映なし")):
            continue

        _, end_time = _extract_date_and_hhmm(ev.get("end"))
        raw_url = str(ev.get("url") or "").strip()
        info_url: Optional[str] = None
        if raw_url and info_url_resolver is not None:
            info_url = info_url_resolver(safe_theater, raw_url) or None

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
                screen_name="スクリーン1",
                start_time=start_time,
                end_time=end_time,
                seat_status=SeatStatus.UNKNOWN,
                booking_url="",
            )
        )

    for ms in movies_map.values():
        ms.screenings.sort(key=lambda s: s.start_time)

    return [movies_map[t] for t in movies_order]


class OtayazaProvider(BaseCinemaProvider):
    """富山・高岡 御旅屋座用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "otayaza"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://otayatomos.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/otayaza/"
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
        base_url = theater_info.get("base_url") or "https://otayatomos.jp"

        start_str = target_date.isoformat()
        end_str = (target_date + timedelta(days=1)).isoformat()
        ajax_url = build_safe_url(
            base_url,
            path_segments=["wp-admin", "admin-ajax.php"],
            query_params={
                "action": "eventorganiser-fullcal",
                "start": start_str,
                "end": end_str,
            },
        )
        raw_json = self._fetch_html(
            ajax_url,
            encoding="utf-8",
            context=safe_theater,
            extra_headers={"Accept": "application/json"},
        )
        payload = json.loads(raw_json)
        return parse_otayaza_events_json(
            payload,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
