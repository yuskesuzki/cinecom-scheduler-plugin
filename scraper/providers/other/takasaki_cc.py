import concurrent.futures
from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_MOVIE_LINK_RE = re.compile(r'films/\?movieId=(\d+)', re.IGNORECASE)
_DAY_UL_RE = re.compile(
    r'<ul\b([^>]*\bclass\s*=\s*["\'][^"\']*\bp-schedule__movies__ul\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_MOVIE_LI_RE = re.compile(
    r'<li\b([^>]*\bclass\s*=\s*["\'][^"\']*\bp-schedule__movies__li\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TTL_RE = re.compile(r'<h3\b[^>]*\bclass\s*=\s*["\'][^"\']*\bttl\b[^"\']*["\'][^>]*>(.*?)</h3>', re.DOTALL | re.IGNORECASE)
_TIME_TABLE_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bp-schedule__movies__time-table\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TIME_DIV_RE = re.compile(r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\btime\b[^"\']*["\'][^>]*>(.*?)</div>', re.DOTALL | re.IGNORECASE)
_SCREEN_SPAN_RE = re.compile(r'<span\b[^>]*\bscreen-name\b[^>]*>(.*?)</span>', re.DOTALL | re.IGNORECASE)
_TICKET_LINK_RE = re.compile(r'<a\b([^>]*\bticket-status\b[^>]*)>(.*?)</a>', re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


def extract_takasaki_cc_movie_ids(index_html: str) -> List[str]:
    """トップページ HTML から上映中作品の movieId 一覧（重複排除・順序維持）を抽出する。"""
    seen = set()
    ids: List[str] = []
    for m in _MOVIE_LINK_RE.finditer(index_html or ""):
        mid = m.group(1)
        if mid not in seen:
            seen.add(mid)
            ids.append(mid)
    return ids


def normalize_takasaki_cc_screen_name(raw_name: str) -> str:
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    if not text:
        return "スクリーン未定"
    m = re.search(r"(スクリーン|シアター|シネマ)\s*(\d+)", text)
    if m:
        return f"{m.group(1)}{int(m.group(2))}"
    return text


def _map_takasaki_cc_seat_status(link_class: str, link_text: str, booking_url: str) -> SeatStatus:
    cls = link_class.lower()
    txt = clean_text(link_text)
    if "sold-out" in cls or "販売終了" in txt or "終了" in txt:
        return SeatStatus.UNSOLD
    if "full" in cls or "満席" in txt:
        return SeatStatus.FULL
    if "few" in cls or "わずか" in txt:
        return SeatStatus.FEW
    if ("available" in cls or "購入" in txt) and booking_url:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_takasaki_cc_film_html(
    html: str,
    target_date: date,
    movie_id: str,
    theater_id: str = "cinematheque_takasaki",
    info_url: Optional[str] = None,
) -> Optional[MovieSchedule]:
    """シネマテークたかさき /films/?movieId=... HTML から対象日のスケジュールを抽出する。"""
    if not html or not html.strip():
        return None

    safe_theater = sanitize_identifier(theater_id)
    safe_mid = sanitize_identifier(movie_id)
    target_iso = target_date.isoformat()
    target_compact = target_date.strftime("%Y%m%d")

    day_inner: Optional[str] = None
    for open_tag, inner in extract_balanced_elements(html, "ul", _DAY_UL_RE):
        if get_attr(open_tag, "data-screen-schedule-date") == target_iso:
            day_inner = inner
            break
    if day_inner is None:
        return None

    title = ""
    screenings: List[Screening] = []

    for _, li_inner in extract_balanced_elements(day_inner, "li", _MOVIE_LI_RE):
        ttl_m = _TTL_RE.search(li_inner)
        if ttl_m and not title:
            raw_title = clean_text(ttl_m.group(1))
            title = re.sub(r"^[『「]+|[』」]+$", "", raw_title).strip()

        for _, tt_inner in extract_balanced_elements(li_inner, "div", _TIME_TABLE_RE):
            t_m = _TIME_DIV_RE.search(tt_inner)
            if not t_m:
                continue
            times = _TIME_RE.findall(clean_text(t_m.group(1)))
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

            scr_m = _SCREEN_SPAN_RE.search(tt_inner)
            screen_name = normalize_takasaki_cc_screen_name(scr_m.group(1) if scr_m else "")

            link_m = _TICKET_LINK_RE.search(tt_inner)
            raw_href = get_attr(link_m.group(1), "href") if link_m else None
            link_cls = get_attr(link_m.group(1), "class") or "" if link_m else ""
            link_txt = link_m.group(2) if link_m else ""

            booking_url = ""
            if raw_href:
                try:
                    booking_url = build_safe_url(raw_href.strip())
                except UnsafeUrlError:
                    booking_url = ""

            seat_status = _map_takasaki_cc_seat_status(link_cls, link_txt, booking_url)
            if seat_status in (SeatStatus.UNSOLD, SeatStatus.FULL):
                booking_url = ""

            tags = extract_special_tags(title, screen_name)
            event_id = f"{safe_theater}_{target_compact}_{safe_mid}_{start_time.replace(':', '')}"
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

    if not title or not screenings:
        return None

    screenings.sort(key=lambda s: s.start_time)
    return MovieSchedule(
        movie_id=safe_mid,
        movie_title=title,
        info_url=info_url,
        screenings=screenings,
    )


class TakasakiCcProvider(BaseCinemaProvider):
    """群馬・シネマテークたかさき用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "takasaki_cc"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://takasaki-cc.jp"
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
        base_url = theater_info.get("base_url") or "https://takasaki-cc.jp"
        index_url = build_safe_url(base_url, []) + "/"
        index_html = self._fetch_html(index_url, encoding="utf-8", context=safe_theater)
        movie_ids = extract_takasaki_cc_movie_ids(index_html)
        if not movie_ids:
            return []

        def fetch_one(mid: str) -> Optional[MovieSchedule]:
            film_url = build_safe_url(
                base_url,
                path_segments=["films"],
                query_params={"movieId": sanitize_identifier(mid)},
            )
            # trailing slash before ?movieId=
            film_url = film_url.replace("/films?", "/films/?")
            try:
                film_html = self._fetch_html(film_url, encoding="utf-8", context=f"{safe_theater}:{mid}")
            except Exception:
                return None
            return parse_takasaki_cc_film_html(
                film_html,
                target_date=target_date,
                movie_id=mid,
                theater_id=safe_theater,
                info_url=film_url,
            )

        results: List[MovieSchedule] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            for item in executor.map(fetch_one, movie_ids):
                if item is not None:
                    results.append(item)
        return results
