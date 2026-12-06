from datetime import date, datetime
import json
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, pad_hhmm

_JSONLD_RE = re.compile(
    r'<script\b[^>]*\btype\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)


def _clean_morinokoya_title(raw_title: str) -> str:
    text = clean_text(raw_title)
    m = re.search(r"『([^』]+)』", text)
    if m:
        return m.group(1).strip()
    text = re.sub(r"^映画\s*", "", text)
    text = re.sub(r"\s*上映$", "", text)
    return text.strip()


def _extract_hhmm_from_iso(raw_iso: Any) -> tuple[str, str]:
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


def parse_morinokoya_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "morinokoya",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """千葉・睦沢町 もりのこや のトップページ HTML (Schema.org JSON-LD) をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")

    movie_names_by_id: Dict[str, str] = {}
    events: List[Dict[str, Any]] = []

    for m in _JSONLD_RE.finditer(html):
        raw_json = m.group(1).strip()
        if not raw_json:
            continue
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError:
            continue

        nodes = data.get("@graph") if isinstance(data, dict) else (data if isinstance(data, list) else [data])
        if not isinstance(nodes, list):
            continue

        for node in nodes:
            if not isinstance(node, dict):
                continue
            node_type = node.get("@type")
            if node_type == "Movie" and node.get("@id") and node.get("name"):
                movie_names_by_id[str(node["@id"])] = clean_text(str(node["name"]))
            elif node_type == "ScreeningEvent":
                events.append(node)

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for ev in events:
        if ev.get("eventStatus") == "https://schema.org/EventCancelled":
            continue
        ev_date, start_time = _extract_hhmm_from_iso(ev.get("startDate"))
        if ev_date != target_iso or not start_time:
            continue

        work_ref = ev.get("workPresented")
        work_id = str(work_ref.get("@id") or "") if isinstance(work_ref, dict) else ""
        raw_name = movie_names_by_id.get(work_id) or str(ev.get("name") or "")
        title = _clean_morinokoya_title(raw_name)
        if not title:
            continue

        _, end_time = _extract_hhmm_from_iso(ev.get("endDate"))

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


class MorinokoyaProvider(BaseCinemaProvider):
    """千葉・睦沢町 もりのこや用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "morinokoya"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://morinokoya.jp"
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
        base_url = theater_info.get("base_url") or "https://morinokoya.jp"
        schedule_url = build_safe_url(base_url, []) + "/"
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_morinokoya_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
