from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

_THEATER_WRAP_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_wrap\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_DATE_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_date_item\b[^"\']*["\'][^>]*)>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_DATE_DAY_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_date_item_day\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_DATE_BOX_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_datawrap_date_box\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_DATA_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_dataitem\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_dataitem_tit\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_SCHED_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_dataitem_schduleitem\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_THEATER_NUM_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_dataitem_theater-num\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_START_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_dataitem_start\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_END_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_dataitem_end\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_TICKET_RE = re.compile(
    r'<p\b([^>]*\bclass\s*=\s*["\'][^"\']*\bsearch-theater_dataitem_ticket\b[^"\']*["\'][^>]*)>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>", re.IGNORECASE)
_MD_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _map_xyst_seat_status(ticket_attrs: str, ticket_html: str) -> SeatStatus:
    cls = get_attr(ticket_attrs, "class").lower().split()
    txt = clean_text(ticket_html)
    if "販売期間外" in txt or "販売終了" in txt:
        return SeatStatus.UNSOLD
    if "soldout" in cls or "満席" in txt or "×" in txt:
        return SeatStatus.FULL
    if "わずか" in txt or "△" in txt:
        return SeatStatus.FEW
    if "購入" in txt or "○" in txt or "◯" in txt or "◎" in txt or "<a" in ticket_html.lower():
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_xystcinema_schedule_html(
    html: str,
    target_date: date,
    theater_id: str,
    theater_slug: str = "theater_wakayama",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """和歌山 ジストシネマ共通 /search-theater/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    target_wrap_html = ""
    for attrs, inner in extract_balanced_elements(html, "div", _THEATER_WRAP_RE):
        if get_attr(attrs, "id") == theater_slug:
            target_wrap_html = inner
            break
    if not target_wrap_html:
        return []

    target_box_id = ""
    for d_m in _DATE_ITEM_RE.finditer(target_wrap_html):
        day_m = _DATE_DAY_RE.search(d_m.group(2))
        if not day_m:
            continue
        md_m = _MD_RE.search(clean_text(day_m.group(1)))
        if md_m and (int(md_m.group(1)), int(md_m.group(2))) == target_md:
            target_box_id = get_attr(d_m.group(1), "data-target")
            break
    if not target_box_id:
        return []

    box_html = ""
    for b_attrs, b_inner in extract_balanced_elements(target_wrap_html, "div", _DATE_BOX_RE):
        if get_attr(b_attrs, "id") == target_box_id:
            box_html = b_inner
            break
    if not box_html:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, item_inner in extract_balanced_elements(box_html, "div", _DATA_ITEM_RE):
        tit_m = _TITLE_RE.search(item_inner)
        if not tit_m:
            continue
        title = unicodedata.normalize("NFKC", clean_text(tit_m.group(1)))
        if not title:
            continue

        for _, sched_inner in extract_balanced_elements(item_inner, "div", _SCHED_ITEM_RE):
            scr_m = _THEATER_NUM_RE.search(sched_inner)
            screen_name = (
                unicodedata.normalize("NFKC", clean_text(scr_m.group(1)))
                if scr_m
                else "スクリーン1"
            ) or "スクリーン1"

            s_m = _START_RE.search(sched_inner)
            if not s_m:
                continue
            s_times = _TIME_RE.findall(clean_text(s_m.group(1)))
            if not s_times:
                continue
            start_time = pad_hhmm(s_times[0])

            e_m = _END_RE.search(sched_inner)
            e_times = _TIME_RE.findall(clean_text(e_m.group(1))) if e_m else []
            end_time = pad_hhmm(e_times[0]) if e_times else ""

            t_m = _TICKET_RE.search(sched_inner)
            seat_status = (
                _map_xyst_seat_status(t_m.group(1), t_m.group(2))
                if t_m
                else SeatStatus.UNKNOWN
            )

            booking_url = ""
            if t_m and seat_status not in (SeatStatus.UNSOLD, SeatStatus.FULL):
                a_m = _ANCHOR_RE.search(t_m.group(2))
                if a_m:
                    raw_href = get_attr(a_m.group(1), "href")
                    if raw_href:
                        try:
                            booking_url = build_safe_url(raw_href)
                        except UnsafeUrlError:
                            booking_url = ""

            if title not in movies_map:
                movies_order.append(title)
                movies_map[title] = MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies_order)}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=[],
                )
            movie_idx = movies_order.index(title) + 1
            key = (screen_name, start_time)
            if key in {(s.screen_name, s.start_time) for s in movies_map[title].screenings}:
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
            ms.screenings.sort(key=lambda s: (s.start_time, s.screen_name))
            result.append(ms)
    return result


class XystCinemaProvider(BaseCinemaProvider):
    """和歌山 ジストシネマ（和歌山・御坊・田辺・南紀）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "xystcinema"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://xystcinema.com"
        schedule_url = build_safe_url(base_url, ["search-theater", ""])
        theater_slug = str(theater_info.get("code") or "theater_wakayama")
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_xystcinema_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            theater_slug=theater_slug,
            info_url=f"{schedule_url}#{theater_slug}",
        )
