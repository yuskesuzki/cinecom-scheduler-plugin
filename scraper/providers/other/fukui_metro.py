from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_CATEGORY_ENTRY_RE = re.compile(
    r'<a\b[^>]*\bhref\s*=\s*["\'](https?://fukuimetro\.jp/blog-entry-\d+\.html)["\'][^>]*>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_METRO_TABLE_RE = re.compile(
    r'<table\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmetro-table\b[^"\']*["\'][^>]*>(.*?)</table>',
    re.DOTALL | re.IGNORECASE,
)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_CELL_RE = re.compile(r"<(td|th)\b([^>]*)>(.*?)</\1>", re.DOTALL | re.IGNORECASE)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_MD_RE = re.compile(r"(?:(\d{1,2})\s*/\s*)?(\d{1,2})\s*\([月火水木金土日]\)")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")
_DURATION_RE = re.compile(r"(?:最長)?\s*[\[［]\s*\d+h\d+\s*[\]］]")


def select_fukui_metro_entry_url(category_html: str, target_date: date) -> str:
    """カテゴリ一覧HTMLから対象年月に合う上映時間表記事URL（なければ先頭記事）を返す。"""
    target_title_marker = f"{target_date.month}月{target_date.year}年"
    first_url = ""
    for m in _CATEGORY_ENTRY_RE.finditer(category_html):
        url = m.group(1)
        title = clean_text(m.group(2))
        if not first_url:
            first_url = url
        if "上映時間表" in title and target_title_marker in title:
            return url
    return first_url


def _expand_metro_row(tr_html: str) -> List[str]:
    cells: List[str] = []
    for cell_m in _CELL_RE.finditer(tr_html):
        attrs = cell_m.group(2)
        inner = cell_m.group(3)
        cs_m = re.search(r'\bcolspan\s*=\s*["\']?(\d+)', attrs, re.IGNORECASE)
        colspan = max(1, int(cs_m.group(1))) if cs_m else 1
        for _ in range(colspan):
            cells.append(inner)
    return cells


def parse_fukui_metro_entry_html(
    html: str,
    target_date: date,
    theater_id: str = "fukui_metro",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """福井メトロ劇場 blog-entry HTML の metro-table をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for tbl_m in _METRO_TABLE_RE.finditer(html):
        rows = [_expand_metro_row(tr_m.group(1)) for tr_m in _TR_RE.finditer(tbl_m.group(1))]
        if not rows:
            continue

        headers = rows[0]
        target_col: Optional[int] = None
        current_month: Optional[int] = None
        for col_idx, h_html in enumerate(headers):
            h_text = clean_text(h_html)
            md_m = _MD_RE.search(h_text)
            if not md_m:
                continue
            if md_m.group(1):
                current_month = int(md_m.group(1))
            day = int(md_m.group(2))
            if current_month is None:
                current_month = target_date.month
            if (current_month, day) == target_md:
                target_col = col_idx
                break

        if target_col is None:
            continue

        last_time_in_block = ""
        for row in rows[1:]:
            if target_col >= len(row):
                continue
            cell_html = row[target_col]
            cell_text = clean_text(cell_html)
            if not cell_text or "休映" in cell_text or "休館" in cell_text:
                continue

            times = _TIME_RE.findall(cell_text)
            if times:
                start_time = pad_hhmm(times[0])
                last_time_in_block = start_time
            elif last_time_in_block:
                start_time = last_time_in_block
            else:
                continue

            a_m = _ANCHOR_RE.search(cell_html)
            raw_href = get_attr(a_m.group(1), "href") if a_m else ""
            title_src = _TIME_RE.sub("", cell_text)
            title_src = _DURATION_RE.sub("", title_src)
            title = re.sub(r"\s+", " ", title_src).strip()
            if not title:
                continue

            info_url: Optional[str] = None
            if raw_href and "XXXX" not in raw_href and info_url_resolver is not None:
                info_url = info_url_resolver(safe_theater, raw_href) or None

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


class FukuiMetroProvider(BaseCinemaProvider):
    """福井メトロ劇場用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "fukui_metro"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://fukuimetro.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/blog-category-2.html"
        try:
            safe_fallback = build_safe_url(raw_official)
        except UnsafeUrlError:
            safe_fallback = ""
        if not raw_href:
            return safe_fallback
        return self.build_same_host_info_url(base_url, raw_href, fallback=safe_fallback)

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://fukuimetro.jp"
        cat_url = build_safe_url(base_url, ["blog-category-2.html"])
        cat_html = self._fetch_html(cat_url, encoding="utf-8", context=safe_theater)
        entry_url = select_fukui_metro_entry_url(cat_html, target_date)
        if not entry_url:
            return []
        safe_entry_url = build_safe_url(entry_url)
        entry_html = self._fetch_html(safe_entry_url, encoding="utf-8", context=safe_theater)
        return parse_fukui_metro_entry_html(
            entry_html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
