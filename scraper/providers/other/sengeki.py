from datetime import date, timedelta
import re
from typing import Any, Dict, List, Optional, Set
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_PERIOD_SPLIT_RE = re.compile(
    r'(\d{1,2}\s*月\s*\d{1,2}\s*日[^<\n]*?[〜～\-~]+[^<\n]*?\d{1,2}\s*月\s*\d{1,2}\s*日[^<\n]*)',
    re.DOTALL,
)
_TR_RE = re.compile(r'<tr\b[^>]*>(.*?)</tr>', re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r'<td\b([^>]*)>(.*?)</td>', re.DOTALL | re.IGNORECASE)
_DATE_TOKEN_RE = re.compile(r'(?:(\d{4})\s*年\s*)?(?:(\d{1,2})\s*月\s*)?(\d{1,2})\s*日?')
_TIME_RE = re.compile(r'(\d{1,2}:\d{2})')
_END_LIMIT_RE = re.compile(r'(\d{1,2})月(\d{1,2})日[^<\n]*まで')
_WEEKDAYS_STR = "月火水木金土日"


def _resolve_date(year: int, month: int, day: int, ref_date: Optional[date] = None) -> Optional[date]:
    try:
        cand = date(year, month, day)
    except ValueError:
        return None
    if ref_date is not None and cand < ref_date and (ref_date - cand).days > 180:
        try:
            cand = date(year + 1, month, day)
        except ValueError:
            return None
    return cand


def expand_sengeki_period(period_text: str, default_year: int) -> Set[date]:
    cleaned = re.sub(r"[（(][^）)]*[）)]", "", unicodedata.normalize("NFKC", clean_text(period_text)))
    cleaned = re.sub(r"\s+", "", cleaned)
    if not cleaned or "月" not in cleaned:
        return set()

    dates: Set[date] = set()
    halves = re.split(r"[〜～\-~]+", cleaned, maxsplit=1)
    if len(halves) != 2:
        return set()
    m1 = _DATE_TOKEN_RE.search(halves[0])
    m2 = _DATE_TOKEN_RE.search(halves[1])
    if not m1 or not m2:
        return set()

    y1 = int(m1.group(1)) if m1.group(1) else default_year
    mo1 = int(m1.group(2)) if m1.group(2) else None
    d1 = int(m1.group(3))
    if mo1 is None:
        return set()
    start_d = _resolve_date(y1, mo1, d1)
    if start_d is None:
        return set()

    y2 = int(m2.group(1)) if m2.group(1) else start_d.year
    mo2 = int(m2.group(2)) if m2.group(2) else mo1
    d2 = int(m2.group(3))
    end_d = _resolve_date(y2, mo2, d2, ref_date=start_d)
    if end_d is None or end_d < start_d or (end_d - start_d).days > 90:
        return set()

    cur = start_d
    while cur <= end_d:
        dates.add(cur)
        cur += timedelta(days=1)
    return dates


def _extract_weekday_filter(cell_text: str) -> Optional[Set[int]]:
    """'金土日 13:00~15:10' のような先頭の曜日指定を抽出する。"""
    before_time = re.split(r"\d{1,2}:\d{2}", cell_text, maxsplit=1)[0]
    found = {idx for idx, ch in enumerate(_WEEKDAYS_STR) if ch in before_time}
    return found if found else None


def parse_sengeki_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "iida_sengeki",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """長野・飯田センゲキシネマズのトップページ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    target_weekday = target_date.weekday()

    parts = _PERIOD_SPLIT_RE.split(html)
    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for i in range(1, len(parts), 2):
        period_text = clean_text(parts[i])
        valid_dates = expand_sengeki_period(period_text, default_year=target_date.year)
        if target_date not in valid_dates:
            continue

        body = parts[i + 1] if i + 1 < len(parts) else ""
        # 次セクションの終了目印で切る
        for stop_marker in ("定休日/毎週木曜日", "COMING SOON"):
            stop_idx = body.find(stop_marker)
            if stop_idx != -1:
                body = body[:stop_idx]

        for tr_m in _TR_RE.finditer(body):
            tr_html = tr_m.group(1)
            tds = list(_TD_RE.finditer(tr_html))
            if len(tds) < 3:
                continue

            # タイトルセル (bgcolor="#ffcd69")
            title_cell_html = ""
            time_cells: List[str] = []
            for td in tds:
                attrs = td.group(1).lower()
                inner = td.group(2)
                if "#ffcd69" in attrs:
                    title_cell_html = inner
                elif "#d7d7c3" in attrs:
                    time_cells.append(inner)

            if not title_cell_html or not time_cells:
                continue

            # 終了日制限チェック（例: 12月6日日曜まで!）
            title_cell_text = clean_text(title_cell_html)
            end_m = _END_LIMIT_RE.search(title_cell_text)
            if end_m:
                lim_d = _resolve_date(target_date.year, int(end_m.group(1)), int(end_m.group(2)))
                if lim_d is not None and target_date > lim_d:
                    continue

            strong_m = re.search(r"<strong\b[^>]*>(.*?)</strong>", title_cell_html, re.DOTALL | re.IGNORECASE)
            raw_title = clean_text(strong_m.group(1) if strong_m else title_cell_text)
            title = re.sub(r"\s+", " ", raw_title).strip()
            if not title:
                continue

            if title not in movies_map:
                movies_order.append(title)
                movies_map[title] = MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies_order)}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=[],
                )
            movie_idx = movies_order.index(title) + 1
            existing_starts = {s.start_time for s in movies_map[title].screenings}

            for cell_html in time_cells:
                cell_text = unicodedata.normalize("NFKC", clean_text(cell_html))
                times = _TIME_RE.findall(cell_text)
                if not times:
                    continue
                wk_filter = _extract_weekday_filter(cell_text)
                if wk_filter is not None and target_weekday not in wk_filter:
                    continue

                start_time = pad_hhmm(times[0])
                if start_time in existing_starts:
                    continue
                existing_starts.add(start_time)
                end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""
                tags = extract_special_tags(title, "")
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="スクリーン未定",
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=tags,
                    )
                )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class SengekiProvider(BaseCinemaProvider):
    """長野・飯田センゲキシネマズ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "sengeki"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "http://www.sengeki.co.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/"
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
        base_url = theater_info.get("base_url") or "http://www.sengeki.co.jp"
        schedule_url = build_safe_url(base_url, []) + "/"
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_sengeki_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
