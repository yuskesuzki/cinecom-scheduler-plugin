from datetime import date
import re
from typing import Dict, List, Optional, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_LINK_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_RANGE_RE = re.compile(
    r"(\d{1,2})\s*/\s*(\d{1,2})(?:\s*\([^)]*\))?\s*[~〜～\-]+\s*(?:(\d{1,2})\s*/\s*)?(\d{1,2})"
)
_TABLE_RE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_CIRCLED_NUM_RE = re.compile(r"[①-⑳]")
_TIME_PAIR_RE = re.compile(r"(\d{1,2}:\d{2})\s*[~〜～\-]+\s*(\d{1,2}:\d{2})?")
_RUNTIME_PARENS_RE = re.compile(r"[（(]\s*本編\s*\d+\s*分\s*[）)]")


def _resolve_date_near(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def _is_date_in_range_text(label: str, target_date: date) -> bool:
    norm = unicodedata.normalize("NFKC", label)
    m = _RANGE_RE.search(norm)
    if not m:
        return False
    start_m, start_d = int(m.group(1)), int(m.group(2))
    end_m = int(m.group(3)) if m.group(3) else start_m
    end_d = int(m.group(4))
    start_dt = _resolve_date_near(start_m, start_d, target_date)
    if not start_dt:
        return False
    end_dt = _resolve_date_near(end_m, end_d, start_dt)
    if not end_dt:
        return False
    if end_dt < start_dt:
        try:
            end_dt = date(end_dt.year + 1, end_m, end_d)
        except ValueError:
            return False
    return start_dt <= target_date <= end_dt


def find_hall_soleil_timetable_url(
    index_html: str,
    target_date: date,
    base_url: str = "https://kagawa-soleil.co.jp",
) -> str:
    """/timetable HTML から対象日付に一致する週間早見表記事 URL を返す。"""
    if not index_html:
        return ""
    for attrs, inner in _LINK_RE.findall(index_html):
        href = get_attr(attrs, "href").strip()
        label = clean_text(inner)
        if not href or "上映時間早見表" not in label:
            continue
        if _is_date_in_range_text(label, target_date):
            if href.startswith("http"):
                return href
            return build_safe_url(base_url, path_segments=[s for s in href.split("/") if s])
    return ""


def parse_hall_soleil_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "hall_soleil",
    info_url_resolver: Optional[object] = None,
) -> List[MovieSchedule]:
    """ホール・ソレイユ ／ ソレイユ・2 の週間上映時間早見表 HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for table_html in _TABLE_RE.findall(html):
        if "ホール・ソレイユ" not in table_html and "ソレイユ" not in table_html:
            continue

        col_screens: Dict[int, str] = {}
        col_current_movie: Dict[int, str] = {}

        for tr_html in _TR_RE.findall(table_html):
            cells = _TD_RE.findall(tr_html)
            if not cells:
                continue

            # スクリーンヘッダー行検出
            row_text = clean_text(" ".join(cells))
            if "ホール・ソレイユ" in row_text or "ソレイユ・2" in row_text:
                for col_idx, cell_html in enumerate(cells):
                    ctext = clean_text(cell_html)
                    if "ホール・ソレイユ" in ctext:
                        col_screens[col_idx] = "ホール・ソレイユ(4F)"
                    elif "ソレイユ・2" in ctext:
                        col_screens[col_idx] = "ソレイユ・2(地下)"
                continue

            for col_idx, cell_html in enumerate(cells):
                screen_name = col_screens.get(col_idx)
                if not screen_name:
                    continue

                cell_text = unicodedata.normalize(
                    "NFKC", _CIRCLED_NUM_RE.sub(" ", clean_text(cell_html))
                )
                if not cell_text or "各回予告" in cell_text:
                    continue

                time_matches = list(_TIME_PAIR_RE.finditer(cell_text))
                if time_matches:
                    movie_title = col_current_movie.get(col_idx, "")
                    if not movie_title or movie_title not in movies_map:
                        continue
                    for slot_idx, tm in enumerate(time_matches, start=1):
                        start_time = pad_hhmm(tm.group(1))
                        end_time = pad_hhmm(tm.group(2)) if tm.group(2) else ""
                        movies_map[movie_title].screenings.append(
                            Screening(
                                event_id=f"{safe_theater}_{target_compact}_{len(movies_map[movie_title].screenings) + 1}_{slot_idx}",
                                screen_name=screen_name,
                                start_time=start_time,
                                end_time=end_time,
                                seat_status=SeatStatus.UNKNOWN,
                                booking_url="",
                                tags=extract_special_tags(movie_title, screen_name),
                            )
                        )
                else:
                    # 作品名セル（本編XX分 を除去）
                    cleaned_title = _RUNTIME_PARENS_RE.sub("", cell_text).strip()
                    if not cleaned_title:
                        continue
                    col_current_movie[col_idx] = cleaned_title

                    raw_href = ""
                    link_m = _LINK_RE.search(cell_html)
                    if link_m:
                        raw_href = get_attr(link_m.group(1), "href")

                    movie_info_url = None
                    if callable(info_url_resolver):
                        movie_info_url = info_url_resolver(safe_theater, raw_href) or None

                    if cleaned_title not in movies_map:
                        movies_map[cleaned_title] = MovieSchedule(
                            movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                            movie_title=cleaned_title,
                            screenings=[],
                            info_url=movie_info_url,
                        )
                        movies_order.append(cleaned_title)

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    for movie in movies:
        movie.screenings.sort(key=lambda s: (s.start_time, s.screen_name))
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class HallSoleilProvider(BaseCinemaProvider):
    """ホール・ソレイユ ／ ソレイユ・2（高松市）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "hall_soleil"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://kagawa-soleil.co.jp"
        index_url = build_safe_url(base_url, path_segments=["timetable"])
        index_html = self._fetch_html(
            index_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        post_url = find_hall_soleil_timetable_url(
            index_html, target_date=target_date, base_url=base_url
        )
        if not post_url:
            return []

        safe_post_url = self.build_same_host_info_url(base_url, post_url)
        if not safe_post_url:
            return []

        post_html = self._fetch_html(
            safe_post_url,
            encoding="utf-8",
            context=f"{safe_theater}:post",
            ignore_404=True,
        )
        return parse_hall_soleil_schedule_html(
            html=post_html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=lambda tid, href: self.resolve_movie_info_url(tid, href),
        )
