from datetime import date
import re
from typing import Any, Dict, List, Optional, Tuple
import urllib.parse

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_TABLE_RE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_CELL_RE = re.compile(r"<(td|th)\b([^>]*)>(.*?)</\1>", re.DOTALL | re.IGNORECASE)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_MD_RE = re.compile(r"(?:(\d{1,2})\s*/\s*)?(\d{1,2})\s*\(\s*[月火水木金土日]\s*\)")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")
_DURATION_RE = re.compile(r"[\[［]\s*\d+h\d+\s*[\]］]")


def _expand_table_grid(table_html: str) -> List[List[str]]:
    """HTML テーブルの rowspan / colspan を展開してセルHTMLの2次元配列を返す。"""
    grid: List[List[Optional[str]]] = []
    for row_idx, tr_m in enumerate(_TR_RE.finditer(table_html)):
        while len(grid) <= row_idx:
            grid.append([])
        col_idx = 0
        for cell_m in _CELL_RE.finditer(tr_m.group(1)):
            attrs = cell_m.group(2)
            inner = cell_m.group(3)
            while col_idx < len(grid[row_idx]) and grid[row_idx][col_idx] is not None:
                col_idx += 1
            rs_m = re.search(r'\browspan\s*=\s*["\']?(\d+)', attrs, re.IGNORECASE)
            cs_m = re.search(r'\bcolspan\s*=\s*["\']?(\d+)', attrs, re.IGNORECASE)
            rowspan = max(1, int(rs_m.group(1))) if rs_m else 1
            colspan = max(1, int(cs_m.group(1))) if cs_m else 1

            for dr in range(rowspan):
                r = row_idx + dr
                while len(grid) <= r:
                    grid.append([])
                for dc in range(colspan):
                    c = col_idx + dc
                    while len(grid[r]) <= c:
                        grid[r].append(None)
                    grid[r][c] = inner if (dr == 0 and dc == 0) else ""
            col_idx += colspan
    return [[cell or "" for cell in row] for row in grid]


def _extract_title_and_time(cell_html: str) -> Optional[Tuple[str, str]]:
    text = clean_text(cell_html)
    if not text or any(k in text for k in ("休映", "休館")):
        return None
    times = _TIME_RE.findall(text)
    if not times:
        return None
    start_time = pad_hhmm(times[-1])

    # タイトルは時刻や上映時間表記を除いた部分
    title_part = _TIME_RE.sub("", text)
    title_part = _DURATION_RE.sub("", title_part)
    title = re.sub(r"\s+", " ", title_part).strip(" 　・")
    if not title:
        return None
    return title, start_time


def parse_cine_monde_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cine_monde",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """金沢 シネモンド /スケジュール/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for table_m in _TABLE_RE.finditer(html):
        grid_ref: List[List[Optional[str]]] = []
        for row_idx, tr_m in enumerate(_TR_RE.finditer(table_m.group(1))):
            while len(grid_ref) <= row_idx:
                grid_ref.append([])
            col_idx = 0
            for cell_m in _CELL_RE.finditer(tr_m.group(1)):
                attrs = cell_m.group(2)
                inner = cell_m.group(3)
                while col_idx < len(grid_ref[row_idx]) and grid_ref[row_idx][col_idx] is not None:
                    col_idx += 1
                rs_m = re.search(r'\browspan\s*=\s*["\']?(\d+)', attrs, re.IGNORECASE)
                cs_m = re.search(r'\bcolspan\s*=\s*["\']?(\d+)', attrs, re.IGNORECASE)
                rowspan = max(1, int(rs_m.group(1))) if rs_m else 1
                colspan = max(1, int(cs_m.group(1))) if cs_m else 1
                for dr in range(rowspan):
                    r = row_idx + dr
                    while len(grid_ref) <= r:
                        grid_ref.append([])
                    for dc in range(colspan):
                        c = col_idx + dc
                        while len(grid_ref[r]) <= c:
                            grid_ref[r].append(None)
                        grid_ref[r][c] = inner
                col_idx += colspan

        current_month = None
        for row in grid_ref:
            if not row or row[0] is None:
                continue
            first_text = clean_text(row[0])
            md_m = _MD_RE.search(first_text)
            if not md_m:
                ym_m = re.search(r"(\d{4})年(\d{1,2})\s*月", first_text)
                if ym_m and current_month is None:
                    current_month = int(ym_m.group(2))
                continue

            if md_m.group(1):
                current_month = int(md_m.group(1))
            day = int(md_m.group(2))
            if current_month is None:
                current_month = target_date.month

            if (current_month, day) != target_md:
                continue

            for cell_html in row[1:]:
                if not cell_html:
                    continue
                parsed = _extract_title_and_time(cell_html)
                if not parsed:
                    continue
                title, start_time = parsed
                if title not in movies_map:
                    movies_order.append(title)
                    movies_map[title] = MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies_order)}",
                        movie_title=title,
                        info_url=info_url,
                        screenings=[],
                    )
                movie_idx = movies_order.index(title) + 1
                if start_time in {s.start_time for s in movies_map[title].screenings}:
                    continue
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="スクリーン1",
                        start_time=start_time,
                        end_time="",
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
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


class CineMondeProvider(BaseCinemaProvider):
    """金沢 シネモンド用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "cine_monde"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://cine-monde.jimdofree.com"
        schedule_url = build_safe_url(base_url, ["スケジュール", ""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_cine_monde_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
