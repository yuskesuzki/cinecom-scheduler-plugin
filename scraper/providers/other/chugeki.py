from datetime import date
import re
from typing import Dict, List, Optional, Set, Tuple
import unicodedata
import urllib.parse

from ...models import MovieSchedule, Screening, SeatStatus, TheaterScheduleResponse
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_PANEL_DIV_RE = re.compile(
    r'<div\b([^>]*\bclass=["\'][^"\']*\bpanel\b[^"\']*\btab-\d+\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_MOVIETITLE_H4_RE = re.compile(
    r'<h4\b([^>]*\bclass=["\'][^"\']*\bmovietitle\b[^"\']*["\'][^>]*)>(.*?)</h4>',
    re.IGNORECASE | re.DOTALL,
)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")
_RUNTIME_RE = re.compile(r"(\d{1,3})\s*分")


def _calculate_end_time(start_hhmm: str, runtime_minutes: int) -> str:
    hh, mm = (int(x) for x in start_hhmm.split(":"))
    total = hh * 60 + mm + runtime_minutes
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def _resolve_panel_date(heading_text: str, reference_date: date) -> Optional[date]:
    norm = unicodedata.normalize("NFKC", clean_text(heading_text))
    ymd_m = re.search(r"(\d{4})\s*/\s*(\d{1,2})\s*/\s*(\d{1,2})", norm)
    if ymd_m:
        try:
            return date(int(ymd_m.group(1)), int(ymd_m.group(2)), int(ymd_m.group(3)))
        except ValueError:
            return None

    md_m = re.search(r"(\d{1,2})\s*/\s*(\d{1,2})", norm)
    if not md_m:
        return None
    month, day = int(md_m.group(1)), int(md_m.group(2))
    candidates: List[date] = []
    for year in (reference_date.year - 1, reference_date.year, reference_date.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            continue
    if not candidates:
        return None
    return min(candidates, key=lambda d: abs((d - reference_date).days))


def validate_chugeki_booking_url(raw_href: Optional[str]) -> str:
    """
    中央映画劇場の購入 URL (https://app.eigaland.com/booking?&scheduleId=...) を厳格検証して再構築する。
    不正・非対象・'#' 等は空文字を返す。
    """
    if (
        not raw_href
        or not isinstance(raw_href, str)
        or _CONTROL_CHARS_RE.search(raw_href)
    ):
        return ""

    trimmed = raw_href.strip()
    if not trimmed or trimmed.startswith("#"):
        return ""

    parsed = urllib.parse.urlparse(trimmed)
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or host != "app.eigaland.com"
        or parsed.path.rstrip("/") != "/booking"
    ):
        return ""

    qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)
    schedule_vals = qs.get("scheduleId") or []
    schedule_id = next((v.strip() for v in schedule_vals if v and v.strip()), "")
    if not schedule_id:
        return ""

    try:
        safe_sid = sanitize_identifier(schedule_id, max_length=64)
        return build_safe_url(
            "https://app.eigaland.com/booking",
            query_params={"scheduleId": safe_sid},
        )
    except UnsafeUrlError:
        return ""


def _find_target_panel_html(html: str, target_date: date) -> Optional[str]:
    for _, panel_html in extract_balanced_elements(html, "div", _PANEL_DIV_RE):
        h3_m = re.search(r"<h3\b[^>]*>(.*?)</h3>", panel_html, re.IGNORECASE | re.DOTALL)
        if not h3_m:
            continue
        if _resolve_panel_date(h3_m.group(1), target_date) == target_date:
            return panel_html
    return None


def is_chugeki_closed_date(html: str, target_date: date) -> bool:
    """対象日パネルが存在し、作品掲載がなく休館・休映表記がある場合のみ True を返す。"""
    if not html or not html.strip():
        return False
    panel_html = _find_target_panel_html(html, target_date)
    if panel_html is None:
        return False
    if _MOVIETITLE_H4_RE.search(panel_html):
        return False
    panel_txt = clean_text(panel_html)
    return "休館" in panel_txt or "休映" in panel_txt


def _determine_ticket_status_and_url(
    li_html: str,
) -> Tuple[SeatStatus, str, str]:
    """<li> 内の .ticketbtn から (SeatStatus, booking_url, scheduleId) を抽出する。"""
    btn_m = re.search(
        r'<(?:a|span)\b([^>]*\bclass=["\'][^"\']*\bticketbtn\b[^"\']*["\'][^>]*)>(.*?)</(?:a|span)>',
        li_html,
        re.IGNORECASE | re.DOTALL,
    )
    if not btn_m:
        return SeatStatus.UNKNOWN, "", ""

    attrs, inner = btn_m.group(1), btn_m.group(2)
    btn_classes = set(get_attr(attrs, "class").lower().split())
    btn_text = unicodedata.normalize("NFKC", clean_text(inner))
    raw_href = get_attr(attrs, "href")

    sid = ""
    if raw_href and not raw_href.startswith("#"):
        sid_m = re.search(r"scheduleId=([A-Za-z0-9_.-]+)", raw_href)
        if sid_m:
            sid = sid_m.group(1)

    if any(k in btn_text for k in ("満席", "完売", "×")):
        return SeatStatus.FULL, "", sid

    if "わずか" in btn_text or "△" in btn_text:
        return SeatStatus.FEW, validate_chugeki_booking_url(raw_href), sid

    if (
        "ticketbtn2" in btn_classes
        or any(k in btn_text for k in ("販売時間外", "販売終了", "受付終了"))
        or raw_href == "#"
    ):
        return SeatStatus.UNSOLD, "", sid

    booking_url = validate_chugeki_booking_url(raw_href)
    if "○" in btn_text or "◎" in btn_text:
        return SeatStatus.AVAILABLE, booking_url, sid
    return SeatStatus.UNKNOWN, booking_url, sid


def parse_chugeki_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "morioka_chugeki",
    info_url: str = "https://chugeki.jp/",
) -> List[MovieSchedule]:
    """
    中央映画劇場公式サイト (https://chugeki.jp/) から target_date の MovieSchedule リストを構築する。
    """
    if not html or not html.strip():
        return []

    panel_html = _find_target_panel_html(html, target_date)
    if not panel_html:
        return []

    h4_matches = list(_MOVIETITLE_H4_RE.finditer(panel_html))
    if not h4_matches:
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0

    for idx, h4_m in enumerate(h4_matches):
        base_title = re.sub(r"[\s　]+", " ", clean_text(h4_m.group(2))).strip()
        if not base_title:
            continue

        block_start = h4_m.end()
        block_end = (
            h4_matches[idx + 1].start() if idx + 1 < len(h4_matches) else len(panel_html)
        )
        block_html = panel_html[block_start:block_end]

        min_m = re.search(
            r'<p\b[^>]*\bclass=["\'][^"\']*\bmin\b[^"\']*["\'][^>]*>(.*?)</p>',
            block_html,
            re.IGNORECASE | re.DOTALL,
        )
        runtime_minutes: Optional[int] = None
        if min_m:
            rt_m = _RUNTIME_RE.search(unicodedata.normalize("NFKC", clean_text(min_m.group(1))))
            if rt_m and 1 <= int(rt_m.group(1)) <= 600:
                runtime_minutes = int(rt_m.group(1))

        tt_m = re.search(
            r'<ul\b[^>]*\bclass=["\'][^"\']*\btimetable\b[^"\']*["\'][^>]*>(.*?)</ul>',
            block_html,
            re.IGNORECASE | re.DOTALL,
        )
        if not tt_m:
            continue

        block_text = clean_text(block_html)

        for li_html in re.findall(
            r"<li\b[^>]*>(.*?)</li>", tt_m.group(1), re.IGNORECASE | re.DOTALL
        ):
            st_m = re.search(
                r'<span\b[^>]*\bclass=["\'][^"\']*\bstarttime\b[^"\']*["\'][^>]*>(.*?)</span>',
                li_html,
                re.IGNORECASE | re.DOTALL,
            )
            if not st_m:
                continue
            st_time_m = _TIME_RE.search(
                unicodedata.normalize("NFKC", clean_text(st_m.group(1)))
            )
            if not st_time_m:
                continue
            start_time = pad_hhmm(st_time_m.group(1))

            end_time = ""
            et_m = re.search(
                r'<span\b[^>]*\bclass=["\'][^"\']*\bendtime\b[^"\']*["\'][^>]*>(.*?)</span>',
                li_html,
                re.IGNORECASE | re.DOTALL,
            )
            if et_m:
                et_time_m = _TIME_RE.search(
                    unicodedata.normalize("NFKC", clean_text(et_m.group(1)))
                )
                if et_time_m:
                    end_time = pad_hhmm(et_time_m.group(1))
            if not end_time and runtime_minutes is not None:
                end_time = _calculate_end_time(start_time, runtime_minutes)

            li_text = clean_text(li_html)
            effective_title = base_title
            if "【字幕】" in li_text and "字幕" not in effective_title:
                effective_title = f"{base_title}（字幕）"
            elif "【吹替】" in li_text and "吹替" not in effective_title:
                effective_title = f"{base_title}（吹替）"

            seat_status, booking_url, raw_sid = _determine_ticket_status_and_url(li_html)

            bucket = grouped.get(effective_title)
            if bucket is None:
                movie_seq += 1
                movie_id = f"{safe_theater}_{date_compact}_m{movie_seq}"
                bucket = {
                    "movie_id": movie_id,
                    "info_url": info_url,
                    "screenings": [],
                    "seen_slots": set(),
                }
                grouped[effective_title] = bucket

            seen_slots: Set[Tuple[str, str]] = bucket["seen_slots"]  # type: ignore[assignment]
            slot_key = (start_time, end_time)
            if slot_key in seen_slots:
                continue
            seen_slots.add(slot_key)

            screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
            screen_name = "スクリーン未定"
            tags = extract_special_tags(effective_title, screen_name, block_text, li_text)
            if raw_sid:
                try:
                    event_id = sanitize_identifier(raw_sid, max_length=64)
                except UnsafeUrlError:
                    event_id = f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"
            else:
                event_id = f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"

            screenings_list.append(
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
                info_url=str(bucket["info_url"]),
            )
        )

    movies.sort(
        key=lambda m: (
            m.screenings[0].start_time if m.screenings else "99:99",
            m.movie_title.lower(),
        )
    )
    return movies


class ChugekiProvider(BaseCinemaProvider):
    """岩手県盛岡市 中央映画劇場（盛岡中劇）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "chugeki"
    BASE_BOOKING_URL: str = "https://app.eigaland.com/booking"

    def _fetch_schedule_page(self, safe_theater: str) -> Tuple[str, str]:
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "https://chugeki.jp").strip()
        page_url = build_safe_url(base_url.rstrip("/") + "/")
        html = self._fetch_html(
            page_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        return page_url, html

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info_url, html = self._fetch_schedule_page(safe_theater)
        if not html:
            return []
        return parse_chugeki_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )

    def get_schedule_response(
        self, theater_id: str, target_date: date
    ) -> TheaterScheduleResponse:
        safe_theater = sanitize_identifier(theater_id)
        info_url, html = self._fetch_schedule_page(safe_theater)
        movies = (
            parse_chugeki_schedule_html(
                html=html,
                target_date=target_date,
                theater_id=safe_theater,
                info_url=info_url,
            )
            if html
            else []
        )
        message = (
            "休館日です"
            if (html and not movies and is_chugeki_closed_date(html, target_date))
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
