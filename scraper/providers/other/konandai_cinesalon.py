from datetime import date
import re
from typing import Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    pad_hhmm,
)

_MV_DIV_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bmv\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TTL_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmv_ttl\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_PERIOD_TABLE_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmv_md\b[^"\']*["\'][^>]*>(.*?)</p>\s*<table\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmv_tv\b[^"\']*["\'][^>]*>(.*?)</table>',
    re.DOTALL | re.IGNORECASE,
)
_RANGE_RE = re.compile(
    r"(\d{1,2})月(\d{1,2})日[^～〜~\-]*[～〜~\-]\s*(?:(\d{1,2})月)?(\d{1,2})日"
)
_SINGLE_MD_RE = re.compile(r"(\d{1,2})月(\d{1,2})日")
_TH_RE = re.compile(r"<th\b[^>]*>(.*?)</th>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"^(\d{1,2}:\d{2})$")


def _resolve_date_for_target(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def _is_date_in_period(period_text: str, target_date: date) -> bool:
    txt = clean_text(period_text)
    m = _RANGE_RE.search(txt)
    if m:
        s_month = int(m.group(1))
        s_day = int(m.group(2))
        e_month = int(m.group(3)) if m.group(3) else s_month
        e_day = int(m.group(4))
        start_d = _resolve_date_for_target(s_month, s_day, target_date)
        end_d = _resolve_date_for_target(e_month, e_day, target_date)
        if start_d and end_d:
            if end_d < start_d:
                end_d = date(end_d.year + 1, end_d.month, end_d.day)
            return start_d <= target_date <= end_d
        return False

    m_single = _SINGLE_MD_RE.search(txt)
    if m_single:
        return (int(m_single.group(1)), int(m_single.group(2))) == (
            target_date.month,
            target_date.day,
        )
    return False


def map_konandai_seat_status(mark: str) -> SeatStatus:
    """港南台シネサロンの空席記号（◯/△/×）から SeatStatus を判定する。"""
    txt = clean_text(mark)
    if "×" in txt or "満席" in txt:
        return SeatStatus.FULL
    if "△" in txt or "わずか" in txt:
        return SeatStatus.FEW
    if "◯" in txt or "○" in txt or "◎" in txt:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def parse_konandai_cinesalon_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "konandai_cinesalon",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """港南台シネサロン /cinema/movie/contents/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, mv_inner in extract_balanced_elements(html, "div", _MV_DIV_RE):
        ttl_m = _TTL_RE.search(mv_inner)
        if not ttl_m:
            continue
        title = clean_text(ttl_m.group(1))
        if not title:
            continue

        for period_html, table_html in _PERIOD_TABLE_RE.findall(mv_inner):
            if not _is_date_in_period(period_html, target_date):
                continue

            ths = [clean_text(x) for x in _TH_RE.findall(table_html)]
            tds = [clean_text(x) for x in _TD_RE.findall(table_html)]

            for idx, raw_time in enumerate(ths):
                t_m = _TIME_RE.match(raw_time)
                if not t_m:
                    continue
                start_time = pad_hhmm(t_m.group(1))
                mark = tds[idx] if idx < len(tds) else ""
                # プレースホルダ "00:00" かつ空席情報なしのダミーセルはスキップ
                if start_time == "00:00" and not mark:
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
                existing = {s.start_time for s in movies_map[title].screenings}
                if start_time in existing:
                    continue

                tags = extract_special_tags(title, "")
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="スクリーン1",
                        start_time=start_time,
                        end_time="",
                        seat_status=map_konandai_seat_status(mark),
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


class KonandaiCinesalonProvider(BaseCinemaProvider):
    """港南台シネサロン用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "konandai_cinesalon"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        schedule_url = (
            theater_info.get("official_url")
            or "https://www.konandai-birds.com/cinema/movie/contents/"
        )
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_konandai_cinesalon_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
