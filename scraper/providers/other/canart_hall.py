from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, pad_hhmm

_MOVIE_BOX_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bmovie_Box\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TTL_RE = re.compile(
    r'<h4\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmovie_ttl\b[^"\']*["\'][^>]*>(.*?)</h4>',
    re.DOTALL | re.IGNORECASE,
)
_DETAIL_DD_RE = re.compile(
    r'<dt\b[^>]*>.*?上映(?:予定)?時間.*?</dt>\s*<dd\b[^>]*>(.*?)</dd>',
    re.DOTALL | re.IGNORECASE,
)
_PERIOD_RE = re.compile(
    r"(?:(\d{4})年)?\s*(\d{1,2})月(\d{1,2})日\s*[（(][月火水木金土日][）)]\s*[～〜~\-]\s*(?:(\d{1,2})月)?(\d{1,2})日\s*[（(][月火水木金土日][）)]"
)
_TIME_RANGE_RE = re.compile(r"(\d{1,2}:\d{2})\s*[～〜~\-]\s*(\d{1,2}:\d{2})?")


def _clean_canart_title(raw_html: str) -> str:
    txt = clean_text(raw_html)
    m = re.search(r"『([^』]+)』", txt)
    if m:
        return m.group(1).strip()
    txt = re.sub(r"^\d{4}年\d{1,2}月\d{1,2}日[^～]*～(?:上映予定)?\s*", "", txt)
    return txt.strip()


def _resolve_date_for_target(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def parse_canart_hall_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "canart_hall",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """神戸 カナートホール /SC/nishikobe/hall/index.html をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, box_inner in extract_balanced_elements(html, "div", _MOVIE_BOX_RE):
        ttl_m = _TTL_RE.search(box_inner)
        if not ttl_m:
            continue
        title = _clean_canart_title(ttl_m.group(1))
        if not title:
            continue

        dd_m = _DETAIL_DD_RE.search(box_inner)
        if not dd_m:
            continue

        dd_clean = re.sub(r"[①②③④⑤⑥⑦⑧⑨⑩]", " ", clean_text(dd_m.group(1)))
        dd_text = unicodedata.normalize("NFKC", dd_clean)

        period_matches = list(_PERIOD_RE.finditer(dd_text))
        if not period_matches:
            continue

        current_year = target_date.year
        for p_idx, pm in enumerate(period_matches):
            if pm.group(1):
                current_year = int(pm.group(1))
            s_month = int(pm.group(2))
            s_day = int(pm.group(3))
            e_month = int(pm.group(4)) if pm.group(4) else s_month
            e_day = int(pm.group(5))

            if pm.group(1):
                try:
                    start_d = date(current_year, s_month, s_day)
                    end_d = date(
                        current_year + 1 if e_month < s_month else current_year,
                        e_month,
                        e_day,
                    )
                except ValueError:
                    continue
            else:
                start_d = _resolve_date_for_target(s_month, s_day, target_date)
                end_d = _resolve_date_for_target(e_month, e_day, target_date)
                if not start_d or not end_d:
                    continue
                if end_d < start_d:
                    end_d = date(end_d.year + 1, end_d.month, end_d.day)

            if not (start_d <= target_date <= end_d):
                continue

            sub_end = (
                period_matches[p_idx + 1].start()
                if p_idx + 1 < len(period_matches)
                else len(dd_text)
            )
            sub_text = dd_text[pm.end() : sub_end]
            for tm in _TIME_RANGE_RE.finditer(sub_text):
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
                        screen_name="カナートホール",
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


class CanartHallProvider(BaseCinemaProvider):
    """神戸 カナートホール用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "canart_hall"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://h2o-scdev.co.jp"
        schedule_url = build_safe_url(base_url, ["SC", "nishikobe", "hall", "index.html"])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_canart_hall_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
