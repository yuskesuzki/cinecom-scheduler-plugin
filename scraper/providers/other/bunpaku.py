from datetime import date
import re
from typing import Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, pad_hhmm

_H4_SPLIT_RE = re.compile(r"<h4\b[^>]*>(.*?)</h4>", re.DOTALL | re.IGNORECASE)
_DAY_DIV_RE = re.compile(r"<div\b[^>]*>(.*?)</div>", re.DOTALL | re.IGNORECASE)
_P_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
_SPAN_RE = re.compile(r"<span\b[^>]*>(.*?)</span>", re.DOTALL | re.IGNORECASE)
_FILM_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bfilm_item\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_H5_RE = re.compile(r"<h5\b[^>]*>(.*?)</h5>", re.DOTALL | re.IGNORECASE)
_MD_RE = re.compile(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _clean_bunpaku_title(raw_text: str) -> str:
    txt = clean_text(raw_text)
    if txt.startswith("『") and txt.endswith("』") and len(txt) > 2:
        txt = txt[1:-1]
    return txt.strip()


def parse_bunpaku_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "bunpaku_film",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """京都文化博物館フィルムシアター /exhi_film/schedule/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _H4_SPLIT_RE.split(html)
    if len(parts) < 3:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for idx in range(1, len(parts), 2):
        h4_html = parts[idx]
        body_html = parts[idx + 1] if idx + 1 < len(parts) else ""

        matched_times: List[str] = []
        for div_html in _DAY_DIV_RE.findall(h4_html):
            p_m = _P_RE.search(div_html)
            if not p_m:
                continue
            md_m = _MD_RE.search(clean_text(p_m.group(1)))
            if not md_m or (int(md_m.group(1)), int(md_m.group(2))) != target_md:
                continue
            for sp_html in _SPAN_RE.findall(div_html):
                sp_norm = unicodedata.normalize("NFKC", clean_text(sp_html))
                for t in _TIME_RE.findall(sp_norm):
                    matched_times.append(pad_hhmm(t))

        if not matched_times:
            continue

        for _, film_inner in extract_balanced_elements(body_html, "div", _FILM_ITEM_RE):
            h5_m = _H5_RE.search(film_inner)
            if not h5_m:
                continue
            title = _clean_bunpaku_title(h5_m.group(1))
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
            for start_time in matched_times:
                if start_time in {s.start_time for s in movies_map[title].screenings}:
                    continue
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="フィルムシアター",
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


class BunpakuProvider(BaseCinemaProvider):
    """京都文化博物館フィルムシアター用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "bunpaku"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        theater_info = self.get_theater_info(safe_theater)
        base_url = theater_info.get("base_url") or "https://www.bunpaku.or.jp"
        schedule_url = build_safe_url(base_url, ["exhi_film", "schedule", ""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_bunpaku_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
