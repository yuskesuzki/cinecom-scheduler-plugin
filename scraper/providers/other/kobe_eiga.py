from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_ACTIVE_YM_RE = re.compile(
    r'rel\s*=\s*["\']prev["\'][^>]*>.*?</a>\s*</li>\s*<li>\s*<a\b[^>]*>(\d{4})年(\d{1,2})月</a>',
    re.DOTALL | re.IGNORECASE,
)
_MONTH_HEADER_SPLIT_RE = re.compile(
    r"(\d{4})年(\d{1,2})月(?!\s*\d{1,2}日)",
)
_DAY_BLOCK_SPLIT_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bdate\b[^"\']*["\'][^>]*>(.*?)</div>\s*<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\btxt\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_P_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_DAY_NUM_RE = re.compile(r"(\d{1,2})\s*日")
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _clean_kobe_title(raw_text: str) -> str:
    txt = clean_text(raw_text)
    if txt.startswith("『") and txt.endswith("』") and len(txt) > 2:
        txt = txt[1:-1]
    return txt.strip()


def parse_kobe_eiga_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "kobe_eiga",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """神戸映画資料館 /schedule/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    # カレンダー直前のアクティブ月（prev リンクの次の <li>）を優先取得
    active_m = _ACTIVE_YM_RE.search(html)
    if active_m:
        default_ym = (int(active_m.group(1)), int(active_m.group(2)))
        ym_positions = []
    else:
        default_ym = (target_date.year, target_date.month)
        ym_positions = [
            (m.start(), int(m.group(1)), int(m.group(2)))
            for m in _MONTH_HEADER_SPLIT_RE.finditer(html)
        ]

    for m in _DAY_BLOCK_SPLIT_RE.finditer(html):
        pos = m.start()
        cur_year, cur_month = default_ym
        for y_pos, y_val, m_val in ym_positions:
            if y_pos < pos:
                cur_year, cur_month = y_val, m_val
            else:
                break

        day_m = _DAY_NUM_RE.search(clean_text(m.group(1)))
        if not day_m:
            continue
        day_val = int(day_m.group(1))
        if (cur_year, cur_month, day_val) != (target_date.year, target_date.month, target_date.day):
            continue

        txt_html = m.group(2)
        for p_html in _P_RE.findall(txt_html):
            p_norm = unicodedata.normalize("NFKC", clean_text(p_html))
            t_m = _TIME_RE.search(p_norm)
            if not t_m:
                continue
            start_time = pad_hhmm(t_m.group(1))

            a_m = _ANCHOR_RE.search(p_html)
            if a_m:
                title = _clean_kobe_title(a_m.group(2))
                raw_href = get_attr(a_m.group(1), "href")
            else:
                title = _clean_kobe_title(_TIME_RE.sub("", p_norm))
                raw_href = ""

            if not title or "休館" in title:
                continue

            info_url: Optional[str] = None
            if raw_href and info_url_resolver is not None:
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


class KobeEigaProvider(BaseCinemaProvider):
    """神戸映画資料館用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "kobe_eiga"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://kobe-eiga.net"
        raw_official = theater_info.get("official_url") or f"{base_url}/schedule/"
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
        base_url = theater_info.get("base_url") or "https://kobe-eiga.net"
        schedule_url = build_safe_url(base_url, ["schedule", ""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_kobe_eiga_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
