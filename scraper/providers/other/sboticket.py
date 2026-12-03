from datetime import date
import html as html_lib
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
import unicodedata
import urllib.parse

from ...models import MovieSchedule, Screening, SeatStatus, TheaterScheduleResponse
from ...sanitizer import (
    ALLOWED_DOMAINS,
    UnsafeUrlError,
    build_safe_url,
    sanitize_identifier,
)
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_SCHEDULE_BY_DAY_RE = re.compile(
    r'<div\b([^>]*\bid\s*=\s*(?:"scheduleByDay"|\'scheduleByDay\')[^>]*)>',
    re.IGNORECASE,
)
_CONTENT_DAY_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*(?:"[^"]*\bcontent\b[^"]*"|\'[^\']*\bcontent\b[^\']*\')[^>]*)>',
    re.IGNORECASE,
)
_SECTION_RE = re.compile(r"<section\b([^>]*)>", re.IGNORECASE)
_LI_RE = re.compile(r"<li\b([^>]*)>", re.IGNORECASE)
_TIME_TXT_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*(?:"[^"]*\btimeTxt\b[^"]*"|\'[^\']*\btimeTxt\b[^\']*\')[^>]*)>',
    re.IGNORECASE,
)
_TICKET_DIV_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*(?:"[^"]*\bticket\b[^"]*"|\'[^\']*\bticket\b[^\']*\')[^>]*)>',
    re.IGNORECASE,
)
_TITLE_DIV_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*(?:"title(?:_rating)?"|\'title(?:_rating)?\')[^>]*>(.*?)</div>',
    re.IGNORECASE | re.DOTALL,
)
_RATING_AREA_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*(?:"[^"]*\btitle_rating_area\b[^"]*"|\'[^\']*\btitle_rating_area\b[^\']*\')[^>]*>(.*?)</div>',
    re.IGNORECASE | re.DOTALL,
)
_TIME_RANGE_RE = re.compile(
    r"(\d{1,2}:\d{2})(?:\s*[〜~～\-ー–—]\s*(\d{1,2}:\d{2}))?"
)
_COUNTER_SALES_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*(?:"[^"]*\bcounterSales\b[^"]*"|\'[^\']*\bcounterSales\b[^\']*\')[^>]*>(.*?)</span>',
    re.IGNORECASE | re.DOTALL,
)
_ANCHOR_HREF_RE = re.compile(
    r'<a\b[^>]*\bhref\s*=\s*(?:"([^"]*)"|\'([^\']*)\')[^>]*>',
    re.IGNORECASE,
)


def validate_sboticket_booking_url(base_url: str, raw_href: str) -> Tuple[str, str]:
    """
    Smart Box Office (*.sboticket.net) の予約URL (/reserve?schedule=...) を検証し、
    (安全な正規化URL, schedule ID) を返す。不正または外部URLは ("", "")。
    """
    if (
        not base_url
        or not raw_href
        or not isinstance(base_url, str)
        or not isinstance(raw_href, str)
        or _CONTROL_CHARS_RE.search(base_url)
        or _CONTROL_CHARS_RE.search(raw_href)
    ):
        return "", ""

    base_parsed = urllib.parse.urlparse(base_url.strip())
    expected_host = (base_parsed.hostname or "").lower()
    if (
        base_parsed.scheme != "https"
        or not expected_host
        or expected_host not in ALLOWED_DOMAINS
    ):
        return "", ""

    unescaped_href = html_lib.unescape(raw_href).strip()
    if (
        not unescaped_href
        or unescaped_href.startswith("#")
        or _CONTROL_CHARS_RE.search(unescaped_href)
        or ".." in unescaped_href
        or ".." in urllib.parse.unquote(unescaped_href)
    ):
        return "", ""

    joined = urllib.parse.urljoin(base_url.rstrip("/") + "/", unescaped_href)
    parsed = urllib.parse.urlparse(joined)
    if (
        parsed.scheme != "https"
        or (parsed.hostname or "").lower() != expected_host
        or parsed.path.rstrip("/") != "/reserve"
    ):
        return "", ""

    qs = urllib.parse.parse_qs(parsed.query)
    schedule_vals = qs.get("schedule") or []
    schedule_raw = str(schedule_vals[0]).strip() if schedule_vals else ""
    if not schedule_raw:
        return "", ""

    try:
        safe_schedule = sanitize_identifier(schedule_raw, max_length=64)
        safe_url = build_safe_url(
            f"https://{expected_host}",
            path_segments=["reserve"],
            query_params={"schedule": safe_schedule},
        )
        return safe_url, safe_schedule
    except UnsafeUrlError:
        return "", ""


def map_sboticket_seat_status(ticket_html: str) -> Tuple[SeatStatus, bool, str]:
    """
    <div class="ticket"> HTML から (SeatStatus, ネット購入可否, 生予約href) を判定する。
    """
    if not ticket_html or not ticket_html.strip():
        return SeatStatus.UNKNOWN, False, ""

    href_m = _ANCHOR_HREF_RE.search(ticket_html)
    raw_href = (
        html_lib.unescape((href_m.group(1) or href_m.group(2) or "")).strip()
        if href_m
        else ""
    )

    counter_m = _COUNTER_SALES_RE.search(ticket_html)
    counter_text = (
        unicodedata.normalize("NFKC", clean_text(counter_m.group(1)))
        if counter_m
        else ""
    )

    stripped = re.sub(r"<a\b[^>]*>.*?</a>", " ", ticket_html, flags=re.IGNORECASE | re.DOTALL)
    stripped = _COUNTER_SALES_RE.sub(" ", stripped)
    symbol_text = unicodedata.normalize("NFKC", clean_text(stripped))
    full_text = unicodedata.normalize("NFKC", clean_text(ticket_html))

    if any(tok in symbol_text or tok in full_text for tok in ("×", "✕", "満席", "完売")):
        return SeatStatus.FULL, False, ""

    if any(tok in symbol_text for tok in ("△", "わずか", "残少")):
        return SeatStatus.FEW, bool(raw_href), raw_href

    if any(tok in symbol_text for tok in ("◎", "○", "◯", "余裕")):
        return SeatStatus.AVAILABLE, bool(raw_href), raw_href

    if (
        not symbol_text
        or symbol_text.startswith("-")
        or any(tok in counter_text or tok in full_text for tok in ("販売前", "販売対象外", "販売終了"))
    ):
        return SeatStatus.UNSOLD, False, ""

    if raw_href:
        return SeatStatus.AVAILABLE, True, raw_href

    return SeatStatus.UNKNOWN, False, ""


def _extract_sboticket_day_blocks(html: str) -> List[Tuple[str, str]]:
    """
    #scheduleByDay 配下の <div class="content" data-date="YYYYMMDD"> 群を抽出する。
    """
    if not html or not html.strip():
        return []

    day_containers = extract_balanced_elements(html, "div", _SCHEDULE_BY_DAY_RE)
    container_html = day_containers[0][1] if day_containers else html

    blocks: List[Tuple[str, str]] = []
    for attrs, body in extract_balanced_elements(container_html, "div", _CONTENT_DAY_RE):
        data_date = get_attr(attrs, "data-date").strip()
        if re.fullmatch(r"\d{8}", data_date):
            blocks.append((data_date, body))
    return blocks


def parse_sboticket_schedule_html(
    html: str,
    target_date: date,
    theater_id: str,
    base_url: str,
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """
    Smart Box Office (*.sboticket.net) のスケジュールHTMLから
    target_date に該当する MovieSchedule リストを抽出する。
    """
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")

    target_day_html = ""
    for d_str, body in _extract_sboticket_day_blocks(html):
        if d_str == date_compact:
            target_day_html = body
            break

    if not target_day_html:
        return []

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0

    for _, sec_html in extract_balanced_elements(target_day_html, "section", _SECTION_RE):
        title_m = _TITLE_DIV_RE.search(sec_html)
        title = clean_text(title_m.group(1)) if title_m else ""
        if not title:
            continue

        rating_m = _RATING_AREA_RE.search(sec_html)
        rating_area_text = clean_text(rating_m.group(1)) if rating_m else ""
        tags = extract_special_tags(title, rating_area_text)

        li_items = extract_balanced_elements(sec_html, "li", _LI_RE)
        for slot_seq, (_, li_html) in enumerate(li_items, start=1):
            time_divs = extract_balanced_elements(li_html, "div", _TIME_TXT_RE)
            if not time_divs:
                continue
            time_txt = unicodedata.normalize("NFKC", clean_text(time_divs[0][1]))
            time_m = _TIME_RANGE_RE.search(time_txt)
            if not time_m:
                continue
            start_time = pad_hhmm(time_m.group(1))
            end_time = pad_hhmm(time_m.group(2)) if time_m.group(2) else ""

            ticket_divs = extract_balanced_elements(li_html, "div", _TICKET_DIV_RE)
            ticket_html = ticket_divs[0][1] if ticket_divs else ""
            seat_status, can_book, raw_href = map_sboticket_seat_status(ticket_html)

            booking_url = ""
            schedule_id = ""
            if raw_href:
                validated_url, schedule_id = validate_sboticket_booking_url(base_url, raw_href)
                if can_book and validated_url:
                    booking_url = validated_url

            bucket = grouped.get(title)
            if bucket is None:
                movie_seq += 1
                movie_id = f"{safe_theater}_{date_compact}_m{movie_seq}"
                bucket = {
                    "movie_id": movie_id,
                    "screenings": [],
                    "seen_slots": set(),
                }
                grouped[title] = bucket

            seen_slots: Set[Tuple[str, str, str]] = bucket["seen_slots"]  # type: ignore[assignment]
            slot_key = (start_time, end_time, schedule_id)
            if slot_key in seen_slots:
                continue
            seen_slots.add(slot_key)

            event_id = (
                f"{safe_theater}_{date_compact}_{schedule_id}"
                if schedule_id
                else f"{safe_theater}_{date_compact}_m{movie_seq}_s{slot_seq}_{start_time.replace(':', '')}"
            )

            screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
            screenings_list.append(
                Screening(
                    event_id=event_id,
                    screen_name="スクリーン未定",
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=seat_status,
                    booking_url=booking_url,
                    tags=list(tags),
                )
            )

    movies: List[MovieSchedule] = []
    for title, bucket in grouped.items():
        screenings_list = bucket["screenings"]  # type: ignore[assignment]
        if not screenings_list:
            continue
        screenings_list.sort(key=lambda s: (s.start_time, s.end_time))
        movies.append(
            MovieSchedule(
                movie_id=str(bucket["movie_id"]),
                movie_title=title,
                screenings=screenings_list,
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


def is_sboticket_closed_date(
    html: str,
    target_date: date,
    closed_weekdays: Optional[Sequence[int]] = None,
) -> bool:
    """
    Smart Box Office スケジュールHTML上で target_date が休館日として空枠になっているか判定する。
    未発表の将来週 (.emp のみ続く範囲) は休館日と誤判定しない。
    """
    day_blocks = _extract_sboticket_day_blocks(html)
    if not day_blocks:
        return False

    active_dates: List[str] = []
    empty_dates: Set[str] = set()
    for d_str, body in day_blocks:
        if _TIME_TXT_RE.search(body):
            active_dates.append(d_str)
        else:
            empty_dates.add(d_str)

    date_compact = target_date.strftime("%Y%m%d")
    if date_compact not in empty_dates:
        return False

    closed_wd_set = {int(x) for x in (closed_weekdays or ())}
    if active_dates:
        min_active = min(active_dates)
        max_active = max(active_dates)
        if min_active <= date_compact <= max_active:
            return True
        if target_date.weekday() in closed_wd_set and date_compact <= max_active:
            return True
        return False

    return target_date.weekday() in closed_wd_set


class SboTicketProvider(BaseCinemaProvider):
    """Smart Box Office (*.sboticket.net / 鶴岡まちなかキネマ等) 向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "sboticket"

    def build_booking_url(
        self,
        theater_id: str,
        event_id: str,
        extra_params: Optional[Dict[str, str]] = None,
    ) -> str:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "").strip()
        if not base_url:
            raise UnsafeUrlError(f"Theater '{safe_theater}' has no base_url")

        params = dict(extra_params or {})
        raw_schedule = str(params.get("schedule") or "").strip()
        if not raw_schedule:
            raw_schedule = str(event_id or "").rsplit("_", 1)[-1].strip()
        safe_schedule = sanitize_identifier(raw_schedule, max_length=64)
        return build_safe_url(
            base_url,
            path_segments=["reserve"],
            query_params={"schedule": safe_schedule},
        )

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        info = self.get_theater_info(theater_id)
        raw_official = str(
            info.get("official_url") or info.get("base_url") or ""
        ).strip()
        try:
            safe_fallback = build_safe_url(raw_official) if raw_official else ""
        except UnsafeUrlError:
            safe_fallback = ""
        if not raw_href:
            return safe_fallback
        return self.build_same_host_info_url(
            raw_official, raw_href, fallback=safe_fallback
        )

    def _fetch_schedule_page(
        self, safe_theater: str
    ) -> Tuple[Dict[str, Any], str, Optional[str], str]:
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "").strip()
        if not base_url:
            raise UnsafeUrlError(f"Theater '{safe_theater}' has no base_url")

        page_url = build_safe_url(base_url.rstrip("/") + "/")
        html = self._fetch_html(
            page_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return info, base_url, info_url, html

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        _, base_url, info_url, html = self._fetch_schedule_page(safe_theater)
        if not html:
            return []
        return parse_sboticket_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
            info_url=info_url,
        )

    def get_schedule_response(
        self, theater_id: str, target_date: date
    ) -> TheaterScheduleResponse:
        safe_theater = sanitize_identifier(theater_id)
        info, base_url, info_url, html = self._fetch_schedule_page(safe_theater)
        movies = (
            parse_sboticket_schedule_html(
                html=html,
                target_date=target_date,
                theater_id=safe_theater,
                base_url=base_url,
                info_url=info_url,
            )
            if html
            else []
        )
        closed_weekdays = info.get("closed_weekdays")
        message = (
            "休館日です"
            if (
                html
                and not movies
                and is_sboticket_closed_date(html, target_date, closed_weekdays)
            )
            else None
        )
        return TheaterScheduleResponse(
            chain_id=self.CHAIN_ID,
            theater_id=safe_theater,
            theater_name=self.get_theater_name(safe_theater),
            target_date=target_date.isoformat(),
            movies=movies,
            message=message,
        )
