from datetime import date
import re
from typing import Any, Dict, List, Optional, Set, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus, TheaterScheduleResponse
from ...sanitizer import build_safe_url, sanitize_identifier
from ..aeon import match_screen_facility
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    normalize_screen_name,
    pad_hhmm,
)

_INNER_TABLE_RE = re.compile(
    r'<table\b([^>]*\bwidth\s*=\s*["\']?100%["\']?[^>]*)>',
    re.IGNORECASE,
)
_TR_RE = re.compile(r"<tr\b([^>]*)>", re.IGNORECASE)
_TD_RE = re.compile(r"<td\b([^>]*)>", re.IGNORECASE)
_HEADER_FONT_RE = re.compile(
    r'<font\b([^>]*\bsize\s*=\s*["\']?4["\']?[^>]*)>',
    re.IGNORECASE,
)
_TITLE_TD_RE = re.compile(
    r'<td\b[^>]*\bbgcolor\s*=\s*["\']?#bbbbff["\']?[^>]*>(.*?)</td>',
    re.IGNORECASE | re.DOTALL,
)
_TITLE_FONT_RE = re.compile(
    r'<font\b[^>]*\bsize\s*=\s*["\']?3["\']?[^>]*>(.*?)</font>',
    re.IGNORECASE | re.DOTALL,
)
_RATING_SUFFIX_RE = re.compile(
    r"[＜<]\s*(?:PG-?12|R15[+＋]?|R18[+＋]?|G)\s*[＞>]",
    re.IGNORECASE,
)
_RUNTIME_RE = re.compile(r"\(\s*(\d{1,3})\s*分\s*\)")
_MONTH_DAY_RE = re.compile(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日")
_TIME_SLOT_RE = re.compile(
    r"(\d{1,2}:\d{2})(?:\s*(?:<br\s*/?>|\s)*[〜~～\-ー–—]\s*(\d{1,2}:\d{2}))?",
    re.IGNORECASE,
)


def _calculate_end_time(start_hhmm: str, runtime_minutes: int) -> str:
    hh, mm = (int(x) for x in start_hhmm.split(":"))
    total = hh * 60 + mm + runtime_minutes
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def clean_cinema_rione_title(raw_title_html: str) -> str:
    """
    シネマ・リオーネ古川の作品名HTMLから装飾タグ・映倫区分表記（<PG12> 等）を除去し、
    空白を正規化する。
    """
    cleaned = clean_text(raw_title_html)
    cleaned = _RATING_SUFFIX_RE.sub("", cleaned)
    return re.sub(r"[\s　]+", " ", cleaned).strip()


def _extract_header_month_day(html: str) -> Optional[Tuple[int, int]]:
    fonts = extract_balanced_elements(html, "font", _HEADER_FONT_RE)
    for _, inner in fonts:
        norm = unicodedata.normalize("NFKC", clean_text(inner))
        m = _MONTH_DAY_RE.search(norm)
        if m:
            return int(m.group(1)), int(m.group(2))
    return None


def is_cinema_rione_closed_date(html: str, target_date: date) -> bool:
    """
    view_today.cgi のHTMLが target_date の休館・臨時休業ページであるか判定する。
    スケジュール未発表（日付ヘッダ＋空テーブルのみ）の場合は False を返す。
    """
    if not html or not html.strip():
        return False

    header_md = _extract_header_month_day(html)
    if header_md is not None and header_md != (target_date.month, target_date.day):
        return False

    if _TITLE_TD_RE.search(html):
        return False

    body_text = unicodedata.normalize("NFKC", clean_text(html))
    return "休館" in body_text or "臨時休業" in body_text


def parse_cinema_rione_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinema_rione_furukawa",
    info_url: Optional[str] = None,
    theater_info: Optional[Dict[str, Any]] = None,
) -> List[MovieSchedule]:
    """
    シネマ・リオーネ古川 (view_today.cgi?date=YYYYMMDD) のHTMLから
    target_date に該当する MovieSchedule リストを抽出する。
    """
    if not html or not html.strip():
        return []

    header_md = _extract_header_month_day(html)
    if header_md is not None and header_md != (target_date.month, target_date.day):
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")
    fac_screens = ((theater_info or {}).get("facility") or {}).get("screens")

    inner_tables = extract_balanced_elements(html, "table", _INNER_TABLE_RE)
    sched_table = inner_tables[0][1] if inner_tables else html
    outer_trs = extract_balanced_elements(sched_table, "tr", _TR_RE)

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0
    current_title: Optional[str] = None
    current_runtime: Optional[int] = None

    for _, tr_body in outer_trs:
        title_td_m = _TITLE_TD_RE.search(tr_body)
        if title_td_m:
            td_inner = title_td_m.group(1)
            font_m = _TITLE_FONT_RE.search(td_inner)
            title = clean_cinema_rione_title(font_m.group(1) if font_m else td_inner)
            if title:
                current_title = title
                rt_m = _RUNTIME_RE.search(
                    unicodedata.normalize("NFKC", clean_text(td_inner))
                )
                rt_val = int(rt_m.group(1)) if rt_m else None
                current_runtime = rt_val if (rt_val is not None and 1 <= rt_val <= 600) else None
            else:
                current_title = None
                current_runtime = None
            continue

        if not current_title:
            continue

        tds = extract_balanced_elements(tr_body, "td", _TD_RE)
        if len(tds) < 3:
            continue

        scr_txt = unicodedata.normalize("NFKC", clean_text(tds[0][1]))
        if scr_txt.isdigit():
            scr_num = int(scr_txt)
            screen_name = f"シアター{scr_num}"
            scr_slug = f"s{scr_num}"
        else:
            screen_name = normalize_screen_name(scr_txt)
            scr_slug = "s0"

        tl_html = unicodedata.normalize("NFKC", tds[-1][1])
        slots = list(_TIME_SLOT_RE.finditer(tl_html))
        if slots:
            scr_fac = match_screen_facility(screen_name, fac_screens)
            fac_features = list(scr_fac.get("features", [])) if scr_fac else []
            tags = extract_special_tags(current_title, screen_name, *fac_features)

            bucket = grouped.get(current_title)
            if bucket is None:
                movie_seq += 1
                bucket = {
                    "movie_id": f"{safe_theater}_{date_compact}_m{movie_seq}",
                    "screenings": [],
                    "seen_slots": set(),
                }
                grouped[current_title] = bucket

            seen_slots: Set[Tuple[str, str, str]] = bucket["seen_slots"]  # type: ignore[assignment]
            screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]

            for m in slots:
                start_time = pad_hhmm(m.group(1))
                if m.group(2):
                    end_time = pad_hhmm(m.group(2))
                elif current_runtime is not None:
                    end_time = _calculate_end_time(start_time, current_runtime)
                else:
                    end_time = ""

                slot_key = (screen_name, start_time, end_time)
                if slot_key in seen_slots:
                    continue
                seen_slots.add(slot_key)

                event_id = (
                    f"{safe_theater}_{date_compact}_{scr_slug}_{start_time.replace(':', '')}"
                )
                screenings_list.append(
                    Screening(
                        event_id=event_id,
                        screen_name=screen_name,
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=list(tags),
                    )
                )

        current_title = None
        current_runtime = None

    movies: List[MovieSchedule] = []
    for title, bucket in grouped.items():
        screenings_list = bucket["screenings"]  # type: ignore[assignment]
        if not screenings_list:
            continue
        screenings_list.sort(key=lambda s: (s.start_time, s.screen_name))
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


class CinemaRioneProvider(BaseCinemaProvider):
    """宮城県大崎市 シネマ・リオーネ古川 向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "cinema_rione"
    BASE_BOOKING_URL: str = ""

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        info = self.get_theater_info(theater_id)
        raw_official = str(
            info.get("official_url")
            or info.get("base_url")
            or "http://www.cinema-rione.jp/"
        ).strip()
        return build_safe_url(raw_official)

    def _fetch_schedule_page(
        self, safe_theater: str, target_date: date
    ) -> Tuple[Dict[str, Any], Optional[str], str]:
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "http://www.cinema-rione.jp").strip()
        schedule_url = build_safe_url(
            base_url,
            path_segments=["main", "view_today.cgi"],
            query_params={"date": target_date.strftime("%Y%m%d")},
        )
        html = self._fetch_html(
            schedule_url,
            encoding="cp932",
            context=safe_theater,
            ignore_404=True,
        )
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return info, info_url, html

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info, info_url, html = self._fetch_schedule_page(safe_theater, target_date)
        if not html:
            return []
        return parse_cinema_rione_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
            theater_info=info,
        )

    def get_schedule_response(
        self, theater_id: str, target_date: date
    ) -> TheaterScheduleResponse:
        safe_theater = sanitize_identifier(theater_id)
        info, info_url, html = self._fetch_schedule_page(safe_theater, target_date)
        movies = (
            parse_cinema_rione_schedule_html(
                html=html,
                target_date=target_date,
                theater_id=safe_theater,
                info_url=info_url,
                theater_info=info,
            )
            if html
            else []
        )
        message = (
            "休館日です"
            if (html and not movies and is_cinema_rione_closed_date(html, target_date))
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
