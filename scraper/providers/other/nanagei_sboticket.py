from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm
from .sboticket import (
    _CONTENT_DAY_RE,
    _LI_RE,
    _SCHEDULE_BY_DAY_RE,
    _SECTION_RE,
    _TICKET_DIV_RE,
    _TIME_RANGE_RE,
    _TIME_TXT_RE,
    _TITLE_DIV_RE,
    is_sboticket_closed_date,
    map_sboticket_seat_status,
    validate_sboticket_booking_url,
)

_DAY_DIV_RE = re.compile(
    r'<div\b([^>]*\bdata-content-id\s*=\s*["\'][^"\']+["\'][^>]*)>',
    re.IGNORECASE,
)
_LOGO_ICON_RE = re.compile(
    r'<span\b([^>]*\bclass\s*=\s*["\'][^"\']*\blogoIcon\b[^"\']*["\'][^>]*)>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)


def parse_nanagei_sboticket_html(
    html: str,
    target_date: date,
    theater_id: str,
    target_logo_class: str = "logoNanagei",
    base_url: str = "https://nanageitheater7.sboticket.net",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """第七藝術劇場 / シアターセブン 共通 SBOticket HTML を館別フィルタしてパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    if is_sboticket_closed_date(html, target_date):
        return []

    # 対象日付の data-content-id を取得
    day_header_m = re.search(
        rf'<h3\b[^>]*\bdata-date\s*=\s*["\']{target_compact}["\'][^>]*>',
        html,
        re.IGNORECASE,
    )
    if not day_header_m:
        return []
    content_id = get_attr(day_header_m.group(0), "data-content-id")
    if not content_id:
        return []

    sched_elems = extract_balanced_elements(html, "div", _SCHEDULE_BY_DAY_RE)
    sched_html = sched_elems[0][1] if sched_elems else html

    day_chunks = [
        inner
        for attrs, inner in extract_balanced_elements(sched_html, "div", _DAY_DIV_RE)
        if get_attr(attrs, "data-content-id") == content_id
    ]
    if not day_chunks:
        return []
    day_html = "\n".join(day_chunks)

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, sec_inner in extract_balanced_elements(day_html, "section", _SECTION_RE):
        ttl_m = _TITLE_DIV_RE.search(sec_inner)
        if not ttl_m:
            continue
        title = clean_text(ttl_m.group(1))
        if not title:
            continue

        for li_attrs, li_inner in extract_balanced_elements(sec_inner, "li", _LI_RE):
            logo_m = _LOGO_ICON_RE.search(li_inner)
            if not logo_m:
                continue
            logo_cls = get_attr(logo_m.group(1), "class")
            if target_logo_class not in logo_cls:
                continue
            screen_name = clean_text(logo_m.group(2)) or "スクリーン1"

            t_elems = extract_balanced_elements(li_inner, "div", _TIME_TXT_RE)
            if not t_elems:
                continue
            t_text = clean_text(_LOGO_ICON_RE.sub("", t_elems[0][1]))
            t_m = _TIME_RANGE_RE.search(t_text)
            if not t_m:
                continue
            start_time = pad_hhmm(t_m.group(1))
            end_time = pad_hhmm(t_m.group(2)) if t_m.group(2) else ""

            ticket_elems = extract_balanced_elements(li_inner, "div", _TICKET_DIV_RE)
            ticket_html = ticket_elems[0][1] if ticket_elems else li_inner
            seat_status, can_book, raw_href = map_sboticket_seat_status(ticket_html)
            booking_url = ""
            if can_book and raw_href:
                booking_url, _ = validate_sboticket_booking_url(base_url, raw_href)

            if title not in movies_map:
                movies_order.append(title)
                movies_map[title] = MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies_order)}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=[],
                )
            movie_idx = movies_order.index(title) + 1
            if (screen_name, start_time) in {
                (s.screen_name, s.start_time) for s in movies_map[title].screenings
            }:
                continue
            movies_map[title].screenings.append(
                Screening(
                    event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=seat_status,
                    booking_url=booking_url,
                    tags=extract_special_tags(title, ""),
                )
            )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class NanageiSboticketProvider(BaseCinemaProvider):
    """第七藝術劇場 / シアターセブン（共通 SBOticket）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "nanagei_sboticket"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://nanageitheater7.sboticket.net"
        schedule_url = build_safe_url(base_url, [""])
        code = str(theater_info.get("code") or "").lower()
        logo_class = "logoTheater7" if "seven" in code or "7" in code else "logoNanagei"
        info_url = str(theater_info.get("official_url") or schedule_url)
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_nanagei_sboticket_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            target_logo_class=logo_class,
            base_url=base_url,
            info_url=info_url,
        )
