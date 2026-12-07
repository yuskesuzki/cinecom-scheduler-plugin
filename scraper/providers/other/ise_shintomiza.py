from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_TABLE_RE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
_TITLE_FONT_RE = re.compile(
    r'<font\b[^>]*\bsize\s*=\s*["\']?\+2["\']?[^>]*>(.*?)</font>',
    re.DOTALL | re.IGNORECASE,
)
_MD_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})")
_TIME_RANGE_RE = re.compile(r"(\d{1,2}:\d{2})\s*[～〜~\-]\s*(\d{1,2}:\d{2})?")


def _clean_shintomiza_title(raw_text: str) -> str:
    txt = clean_text(raw_text)
    if txt.startswith("『") and txt.endswith("』") and len(txt) > 2:
        txt = txt[1:-1]
    return txt.strip()


def parse_ise_shintomiza_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "ise_shintomiza",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """三重 伊勢 進富座 /jouei/index.htm HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for tbl_m in _TABLE_RE.finditer(html):
        tbl_html = tbl_m.group(1)
        rows = [m.group(1) for m in _TR_RE.finditer(tbl_html)]
        if len(rows) < 3:
            continue

        ttl_m = _TITLE_FONT_RE.search(rows[0])
        title = _clean_shintomiza_title(ttl_m.group(1)) if ttl_m else ""
        if not title:
            continue

        # rows[1] の先頭セルは rowspan="2" のポスター画像、それ以降が日付列
        header_cells = _TD_RE.findall(rows[1])
        if len(header_cells) < 2:
            continue
        date_headers = header_cells[1:]
        target_col: Optional[int] = None
        for col_idx, cell_html in enumerate(date_headers):
            md_m = _MD_RE.search(clean_text(cell_html))
            if md_m and (int(md_m.group(1)), int(md_m.group(2))) == target_md:
                target_col = col_idx
                break
        if target_col is None:
            continue

        for row_html in rows[2:]:
            cells = _TD_RE.findall(row_html)
            if target_col >= len(cells):
                continue
            cell_text = clean_text(cells[target_col])
            for tm in _TIME_RANGE_RE.finditer(cell_text):
                start_time = pad_hhmm(tm.group(1))
                end_time = pad_hhmm(tm.group(2)) if tm.group(2) else ""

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
                        end_time=end_time,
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


class IseShintomizaProvider(BaseCinemaProvider):
    """三重 伊勢 進富座用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "ise_shintomiza"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "http://shintomiza.whitesnow.jp"
        schedule_url = build_safe_url(base_url, ["jouei", "index.htm"])
        html = self._fetch_html(schedule_url, encoding="cp932", context=safe_theater)
        return parse_ise_shintomiza_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
