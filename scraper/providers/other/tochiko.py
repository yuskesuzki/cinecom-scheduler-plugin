from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_TABLE_RE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<t[dh]\b([^>]*)>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
_RANGE_RE = re.compile(
    r"(\d{1,2})月(\d{1,2})日[^～〜~\-]*[～〜~\-]\s*(?:(\d{1,2})月)?(\d{1,2})日"
)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _resolve_date_for_target(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def _is_date_in_period(text: str, target_date: date) -> bool:
    m = _RANGE_RE.search(clean_text(text))
    if not m:
        return False
    s_month = int(m.group(1))
    s_day = int(m.group(2))
    e_month = int(m.group(3)) if m.group(3) else s_month
    e_day = int(m.group(4))
    start_d = _resolve_date_for_target(s_month, s_day, target_date)
    end_d = _resolve_date_for_target(e_month, e_day, target_date)
    if not start_d or not end_d:
        return False
    if end_d < start_d:
        end_d = date(end_d.year + 1, end_d.month, end_d.day)
    return start_d <= target_date <= end_d


def _clean_tochiko_title(raw_html: str) -> str:
    text = clean_text(raw_html)
    # 末尾の「12/18（金）迄」や料金案内などを軽く整理
    text = re.sub(r"\d{1,2}/\d{1,2}\s*[（(][月火水木金土日][）)]\s*迄", "", text)
    text = re.sub(r"■入場料金.*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_tochiko_schedule_html(
    html: str,
    target_date: date,
    theater_id: str,
    target_place: str = "CINEX",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """岐阜 トチコー（CINEX / ロイヤル劇場） schedule.html をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for tbl_m in _TABLE_RE.finditer(html):
        tbl_html = tbl_m.group(1)
        rows = [m.group(1) for m in _TR_RE.finditer(tbl_html)]
        if not rows:
            continue

        # テーブル先頭数行に期間表記があるか判定
        header_blob = " ".join(clean_text(r) for r in rows[:3])
        if not _is_date_in_period(header_blob, target_date):
            continue

        current_place = ""
        for row_html in rows:
            cells = _TD_RE.findall(row_html)
            if not cells:
                continue

            place_cell_idx: Optional[int] = None
            title_cell_idx: Optional[int] = None
            for idx, (attrs, inner) in enumerate(cells):
                if 'class="place"' in attrs or "class='place'" in attrs:
                    place_cell_idx = idx
                    current_place = clean_text(inner)
                elif 'class="title"' in attrs or "class='title'" in attrs:
                    title_cell_idx = idx

            # place セルが rowspan で省略されている行も考慮し、先頭セルに CINEX / ロイヤルがあれば更新
            if place_cell_idx is None:
                c0 = clean_text(cells[0][1])
                if "CINEX" in c0 or "ロイヤル" in c0:
                    current_place = c0
                    if len(cells) >= 2 and title_cell_idx is None:
                        title_cell_idx = 1

            if target_place not in current_place:
                continue

            if title_cell_idx is None:
                # フォールバック: place セルの次をタイトルとみなす
                if place_cell_idx is not None and place_cell_idx + 1 < len(cells):
                    title_cell_idx = place_cell_idx + 1
                elif len(cells) >= 2:
                    title_cell_idx = 0
                else:
                    continue

            title = _clean_tochiko_title(cells[title_cell_idx][1])
            if not title or "作品名" in title:
                continue

            for _, cell_inner in cells[title_cell_idx + 1 :]:
                times = _TIME_RE.findall(clean_text(cell_inner))
                if not times:
                    continue
                start_time = pad_hhmm(times[0])
                end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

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
                        screen_name=target_place,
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


class TochikoProvider(BaseCinemaProvider):
    """岐阜 トチコー（CINEX / ロイヤル劇場）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "tochiko"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://www.tochiko.co.jp"
        schedule_url = build_safe_url(base_url, ["schedule.html"])
        code = str(theater_info.get("code") or "").lower()
        target_place = "ロイヤル劇場" if "royal" in code else "CINEX"
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_tochiko_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            target_place=target_place,
            info_url=schedule_url,
        )
