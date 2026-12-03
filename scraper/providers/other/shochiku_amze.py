from datetime import date, timedelta
import re
from typing import Dict, List, Optional, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus, TheaterScheduleResponse
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

_ANCHOR_MD_RE = re.compile(r"^(\d{1,2})/(\d{1,2})$")
_HEADING_MD_RE = re.compile(r"^(\d{1,2})\s*月\s*(\d{1,2})\s*日(?:\s*\([^)]*\))?$")
_TIME_RANGE_RE = re.compile(r"(\d{1,2}:\d{2})\s*[~〜～\-]+\s*(\d{1,2}:\d{2})")
_RUNTIME_RE = re.compile(r"本編\s*(\d{1,3})\s*分")
_NOTE_PREFIX_RE = re.compile(r"^[※＊*☆★]")


def resolve_shochiku_amze_month_day(
    month: int, day: int, reference_date: date
) -> Optional[date]:
    """月日表記 ('12/3', '12月3日') を reference_date に最も近い年へ解決する。"""
    candidates: List[date] = []
    for year in (reference_date.year - 1, reference_date.year, reference_date.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            continue
    if not candidates:
        return None
    return min(candidates, key=lambda d: abs((d - reference_date).days))


def _calculate_end_time(start_hhmm: str, runtime_minutes: int) -> str:
    hh, mm = (int(x) for x in start_hhmm.split(":"))
    total = hh * 60 + mm + runtime_minutes
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def _extract_section_date(table_html: str, reference_date: date) -> Optional[date]:
    """テーブルが日別見出し ('12月3日(木)' 等) の場合、解決済み date を返す。"""
    for a_m in re.finditer(r"<a\b([^>]*)>", table_html, re.IGNORECASE):
        attrs = a_m.group(1)
        for attr_name in ("name", "id"):
            val = get_attr(attrs, attr_name)
            m = _ANCHOR_MD_RE.fullmatch(val)
            if m:
                resolved = resolve_shochiku_amze_month_day(
                    int(m.group(1)), int(m.group(2)), reference_date
                )
                if resolved is not None:
                    return resolved

    trs = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table_html, re.IGNORECASE | re.DOTALL)
    if len(trs) == 1:
        heading_norm = unicodedata.normalize("NFKC", clean_text(trs[0])).strip()
        hm = _HEADING_MD_RE.fullmatch(heading_norm)
        if hm:
            return resolve_shochiku_amze_month_day(
                int(hm.group(1)), int(hm.group(2)), reference_date
            )
    return None


def _extract_amze_movie_title(table_html: str, first_tr_html: str) -> str:
    """先頭行HTMLと画像アイコンから作品タイトル（字幕/吹替補完含む）を抽出する。"""
    parts = re.split(r"<br\b[^>]*>", first_tr_html, flags=re.IGNORECASE)
    title_lines: List[str] = []
    for part in parts:
        txt = re.sub(r"[\s　]+", " ", clean_text(part)).strip()
        if not txt or _NOTE_PREFIX_RE.match(txt):
            continue
        txt = re.sub(r"\s*[※＊*☆★].*$", "", txt).strip()
        if txt:
            title_lines.append(txt)

    title = re.sub(r"\s+", " ", " ".join(title_lines)).strip()
    if not title or title in ("休館", "休館日", "休映"):
        return ""

    is_sub = False
    is_dub = False
    for img_m in re.finditer(r"<img\b([^>]*)>", table_html, re.IGNORECASE):
        src = get_attr(img_m.group(1), "src").lower()
        if "ic_jimaku" in src or "jimaku" in src:
            is_sub = True
        if "ic_fukikae" in src or "fukikae" in src:
            is_dub = True

    if is_sub and "字幕" not in title:
        title = f"{title}（字幕）"
    elif is_dub and "吹替" not in title:
        title = f"{title}（吹替）"
    return title


def _collect_target_section_tables(
    html: str, target_date: date
) -> Tuple[bool, List[str]]:
    """HTML内のテーブルを走査し、target_date セクション内の作品テーブル群を返す。"""
    tables = extract_balanced_elements(
        html, "table", re.compile(r"<table\b([^>]*)>", re.IGNORECASE)
    )
    current_date: Optional[date] = None
    section_seen = False
    section_tables: List[str] = []

    for _, table_html in tables:
        sec_date = _extract_section_date(table_html, target_date)
        if sec_date is not None:
            current_date = sec_date
            if sec_date == target_date:
                section_seen = True
            continue

        if current_date == target_date:
            section_tables.append(table_html)

    return section_seen, section_tables


def is_shochiku_amze_closed_date(html: str, target_date: date) -> bool:
    """対象日のセクションが存在し、休館・休映表記のみか判定する。"""
    if not html or not html.strip():
        return False
    section_seen, section_tables = _collect_target_section_tables(html, target_date)
    if not section_seen:
        return False
    joined_text = " ".join(clean_text(t) for t in section_tables)
    return "休館" in joined_text or "休映" in joined_text


def parse_shochiku_amze_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "aomori_amze",
    info_url: str = "https://www.s-cinema.com/sakuhin.html",
) -> List[MovieSchedule]:
    """
    青森松竹アムゼ公式サイト (nowplaying.html) から target_date の MovieSchedule リストを構築する。
    """
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")
    _, section_tables = _collect_target_section_tables(html, target_date)

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0

    for table_html in section_tables:
        trs = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table_html, re.IGNORECASE | re.DOTALL)
        if len(trs) < 2:
            continue

        title = _extract_amze_movie_title(table_html, trs[0])
        if not title:
            continue

        table_norm = unicodedata.normalize("NFKC", clean_text(table_html))
        rt_m = _RUNTIME_RE.search(table_norm)
        runtime_minutes = int(rt_m.group(1)) if rt_m and 1 <= int(rt_m.group(1)) <= 600 else None

        screenings_pairs: List[Tuple[str, str]] = []
        for tr_html in trs[1:]:
            for td_m in re.finditer(
                r"<td\b([^>]*)>(.*?)</td>", tr_html, re.IGNORECASE | re.DOTALL
            ):
                td_attrs, td_body = td_m.group(1), td_m.group(2)
                if get_attr(td_attrs, "colspan") == "3":
                    continue
                td_norm = unicodedata.normalize("NFKC", clean_text(td_body))
                if not td_norm or "本編" in td_norm:
                    continue
                for tm in _TIME_RANGE_RE.finditer(td_norm):
                    start_t = pad_hhmm(tm.group(1))
                    end_t = pad_hhmm(tm.group(2))
                    if not end_t and runtime_minutes:
                        end_t = _calculate_end_time(start_t, runtime_minutes)
                    screenings_pairs.append((start_t, end_t))

        if not screenings_pairs:
            continue

        bucket = grouped.get(title)
        if bucket is None:
            movie_seq += 1
            movie_id = f"{safe_theater}_{date_compact}_m{movie_seq}"
            bucket = {
                "movie_id": movie_id,
                "info_url": info_url,
                "screenings": [],
                "seen_slots": set(),
            }
            grouped[title] = bucket

        screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
        seen_slots = bucket["seen_slots"]  # type: ignore[assignment]
        screen_name = "シアター未定"
        tags = extract_special_tags(title, screen_name)

        for start_time, end_time in screenings_pairs:
            slot_key = (start_time, end_time)
            if slot_key in seen_slots:
                continue
            seen_slots.add(slot_key)
            event_id = (
                f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"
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


class ShochikuAmzeProvider(BaseCinemaProvider):
    """青森松竹アムゼ向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "shochiku_amze"
    BASE_BOOKING_URL: str = ""

    def _fetch_schedule_page(self, safe_theater: str) -> Tuple[str, str, str]:
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "https://www.s-cinema.com").strip()
        schedule_url = build_safe_url(base_url, path_segments=["nowplaying.html"])
        info_url = build_safe_url(base_url, path_segments=["sakuhin.html"])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        return info_url, html, schedule_url

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info_url, html, _ = self._fetch_schedule_page(safe_theater)
        if not html:
            return []
        return parse_shochiku_amze_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )

    def get_schedule_response(
        self, theater_id: str, target_date: date
    ) -> TheaterScheduleResponse:
        safe_theater = sanitize_identifier(theater_id)
        info_url, html, _ = self._fetch_schedule_page(safe_theater)
        movies = (
            parse_shochiku_amze_schedule_html(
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
            if (html and not movies and is_shochiku_amze_closed_date(html, target_date))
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
