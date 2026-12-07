from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_H4_SPLIT_RE = re.compile(r"<h4\b[^>]*>(.*?)</h4>", re.DOTALL | re.IGNORECASE)
_PERIOD_RE = re.compile(
    r"(\d{1,2})月(\d{1,2})日\s*[（(][月火水木金土日][）)]\s*[～〜~\-]\s*(?:(\d{1,2})月)?(\d{1,2})日\s*[（(][月火水木金土日][）)]"
)
_TIME_RANGE_RE = re.compile(
    r"[①②③④⑤⑥⑦⑧⑨⑩]?\s*(\d{1,2}:\d{2})\s*[～〜~\-]\s*(\d{1,2}:\d{2})?"
)


def _resolve_date_for_target(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def parse_cinema_era_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinema_era",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """浜松 CINEMA e_ra /schedule.html をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _H4_SPLIT_RE.split(html)
    if len(parts) < 3:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for idx in range(1, len(parts), 2):
        title = clean_text(parts[idx])
        if not title:
            continue
        body_html = parts[idx + 1] if idx + 1 < len(parts) else ""
        hr_pos = body_html.find("<HR")
        if hr_pos == -1:
            hr_pos = body_html.find("<hr")
        if hr_pos != -1:
            body_html = body_html[:hr_pos]

        clean_body = re.sub(r"[①②③④⑤⑥⑦⑧⑨⑩]", " ", clean_text(body_html))
        body_text = unicodedata.normalize("NFKC", clean_body)
        period_matches = list(_PERIOD_RE.finditer(body_text))
        if not period_matches:
            continue

        for p_idx, pm in enumerate(period_matches):
            s_month = int(pm.group(1))
            s_day = int(pm.group(2))
            e_month = int(pm.group(3)) if pm.group(3) else s_month
            e_day = int(pm.group(4))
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
                else len(body_text)
            )
            sub_text = body_text[pm.end() : sub_end]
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


class CinemaEraProvider(BaseCinemaProvider):
    """浜松 CINEMA e_ra 用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "cinema_era"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "http://cinemae-ra.jp"
        schedule_url = build_safe_url(base_url, ["schedule.html"])
        html = self._fetch_html(schedule_url, encoding="cp932", context=safe_theater)
        return parse_cinema_era_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
