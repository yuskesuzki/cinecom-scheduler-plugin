from datetime import date, datetime
import json
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm


def normalize_eigaland_web_screen_name(raw_name: Any) -> str:
    """Eigaland Web 系（キネマ旬報シアター等）のスクリーン名を正規化する。"""
    text = unicodedata.normalize("NFKC", clean_text(str(raw_name or "")))
    if not text:
        return "スクリーン未定"
    m = re.fullmatch(r"(スクリーン|シアター|シネマ)\s*(\d+)", text)
    if m:
        return f"{m.group(1)}{int(m.group(2))}"
    return text


def _extract_hhmm_from_iso(raw_iso: Any) -> str:
    text = str(raw_iso or "").strip()
    if not text:
        return ""
    try:
        dt = datetime.fromisoformat(text)
        return f"{dt.hour:02d}:{dt.minute:02d}"
    except ValueError:
        m = re.search(r"T(\d{1,2}:\d{2})", text)
        return pad_hhmm(m.group(1)) if m else ""


def map_eigaland_web_seat_status(show: Dict[str, Any]) -> SeatStatus:
    """Eigaland Web show オブジェクトから共通 SeatStatus を判定する。"""
    if not isinstance(show, dict):
        return SeatStatus.UNKNOWN

    remaining = show.get("remainingSeat")
    congestion = str(show.get("congestionStatus") or "").strip()
    purchasable = show.get("purchasable")

    if isinstance(remaining, int) and remaining <= 0:
        return SeatStatus.FULL
    if "満席" in congestion or "×" in congestion:
        return SeatStatus.FULL
    if purchasable is False:
        return SeatStatus.UNSOLD
    if "わずか" in congestion or "△" in congestion:
        return SeatStatus.FEW
    if "余裕" in congestion or "◯" in congestion or "○" in congestion or "◎" in congestion:
        return SeatStatus.AVAILABLE
    if purchasable is True:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_eigaland_web_schedule_json(
    payload: Any,
    target_date: date,
    theater_id: str,
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """Eigaland Web /api/website/show/listByDomainAndDate JSON をパースする。"""
    if not isinstance(payload, list):
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    movies: List[MovieSchedule] = []

    for idx, item in enumerate(payload):
        if not isinstance(item, dict):
            continue
        detail = item.get("movieDetail") or {}
        if not isinstance(detail, dict):
            continue

        title = clean_text(str(detail.get("movieName") or ""))
        if not title:
            continue

        raw_mid = str(detail.get("movieId") or "").strip()
        try:
            movie_id = sanitize_identifier(raw_mid) if raw_mid else f"{safe_theater}_m{idx + 1}"
        except UnsafeUrlError:
            movie_id = f"{safe_theater}_m{idx + 1}"

        house_list = item.get("houseList")
        if not isinstance(house_list, list):
            continue

        screenings: List[Screening] = []
        for house in house_list:
            if not isinstance(house, dict):
                continue
            house_screen = house.get("houseName")
            show_list = house.get("showList")
            if not isinstance(show_list, list):
                continue

            for show in show_list:
                if not isinstance(show, dict):
                    continue
                start_time = _extract_hhmm_from_iso(show.get("startTime"))
                if not start_time:
                    continue
                end_time = _extract_hhmm_from_iso(show.get("endTime"))
                screen_name = normalize_eigaland_web_screen_name(
                    show.get("screenName") or house_screen
                )
                seat_status = map_eigaland_web_seat_status(show)

                booking_url = ""
                raw_ticket = show.get("ticketingUrl")
                if raw_ticket and isinstance(raw_ticket, str) and seat_status not in (
                    SeatStatus.UNSOLD,
                    SeatStatus.FULL,
                ):
                    try:
                        booking_url = build_safe_url(raw_ticket.strip())
                    except UnsafeUrlError:
                        booking_url = ""

                ver = str(show.get("version") or "").strip()
                ver_tag = ver if ver and ver not in ("2D", "なし") else ""
                tags = extract_special_tags(title, screen_name, ver_tag)

                raw_show_id = str(show.get("showId") or "").strip()
                try:
                    event_id = (
                        sanitize_identifier(raw_show_id)
                        if raw_show_id
                        else f"{safe_theater}_{target_compact}_{movie_id}_{start_time.replace(':', '')}"
                    )
                except UnsafeUrlError:
                    event_id = f"{safe_theater}_{target_compact}_{movie_id}_{start_time.replace(':', '')}"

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
            screenings.sort(key=lambda s: s.start_time)
            movies.append(
                MovieSchedule(
                    movie_id=movie_id,
                    movie_title=title,
                    info_url=info_url,
                    screenings=screenings,
                )
            )

    return movies


class EigalandWebProvider(BaseCinemaProvider):
    """Eigaland Web（キネマ旬報シアター等）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "eigaland_web"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.kinejun-theater.com"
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
        base_url = theater_info.get("base_url") or "https://www.kinejun-theater.com"
        web_key = str(theater_info.get("web_key") or "").strip()

        if web_key:
            api_url = build_safe_url(
                base_url,
                path_segments=["api", "schedulePage", "show", "listByCinemaIdAndDate"],
                query_params={
                    "webKey": sanitize_identifier(web_key),
                    "date": target_date.isoformat(),
                },
            )
        else:
            domain = str(theater_info.get("api_domain") or "www.kinejun-theater.com").strip()
            api_url = build_safe_url(
                base_url,
                path_segments=["api", "website", "show", "listByDomainAndDate"],
                query_params={
                    "domain": domain,
                    "date": target_date.isoformat(),
                },
            )
        raw_json = self._fetch_html(
            api_url,
            encoding="utf-8",
            context=safe_theater,
            extra_headers={"Accept": "application/json"},
        )
        payload = json.loads(raw_json)
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_eigaland_web_schedule_json(
            payload,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
