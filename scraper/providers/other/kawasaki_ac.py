from datetime import date, datetime, timedelta
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_TABLE_RE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TH_RE = re.compile(r"<th\b[^>]*>(.*?)</th>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_MD_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})")
_TIME_P_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\btime\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_TTL_P_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bttl\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_SHOWTIME_P_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\bshowtime\b[^"\']*["\'][^>]*>(.*?)</p>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"(\d{1,2}:\d{2})")
_DURATION_HM_RE = re.compile(r"(\d+)h(\d+)")


def _calc_end_time(start_time: str, duration_text: str) -> str:
    m = _DURATION_HM_RE.search(duration_text)
    if not m:
        return ""
    try:
        hours = int(m.group(1))
        mins = int(m.group(2))
        dt = datetime.strptime(start_time, "%H:%M") + timedelta(minutes=hours * 60 + mins)
        return dt.strftime("%H:%M")
    except ValueError:
        return ""


def parse_kawasaki_ac_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "kawasaki_ac",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """川崎市アートセンター（アルテリオ映像館） /movie/schedule/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_md = (target_date.month, target_date.day)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for table_m in _TABLE_RE.finditer(html):
        rows = [m.group(1) for m in _TR_RE.finditer(table_m.group(1))]
        if not rows:
            continue

        headers = _TH_RE.findall(rows[0])
        if not headers:
            continue

        target_col: Optional[int] = None
        for col_idx, th_html in enumerate(headers):
            th_text = clean_text(th_html)
            md_m = _MD_RE.search(th_text)
            if not md_m:
                continue
            if (int(md_m.group(1)), int(md_m.group(2))) == target_md:
                if "休映" in th_text or "休館" in th_text:
                    return []
                target_col = col_idx
                break

        if target_col is None:
            continue

        for row_html in rows[1:]:
            cells = _TD_RE.findall(row_html)
            if target_col >= len(cells):
                continue
            cell_html = cells[target_col]

            time_matches = _TIME_P_RE.findall(cell_html)
            ttl_matches = _TTL_P_RE.findall(cell_html)
            showtime_matches = _SHOWTIME_P_RE.findall(cell_html)

            for idx, (t_html, ttl_html) in enumerate(zip(time_matches, ttl_matches)):
                times = _TIME_RE.findall(clean_text(t_html))
                if not times:
                    continue
                start_time = pad_hhmm(times[0])

                a_m = _ANCHOR_RE.search(ttl_html)
                if a_m:
                    title = clean_text(a_m.group(2))
                    raw_href = get_attr(a_m.group(1), "href")
                else:
                    title = clean_text(ttl_html)
                    raw_href = ""

                if not title:
                    continue

                dur_text = clean_text(showtime_matches[idx]) if idx < len(showtime_matches) else ""
                end_time = _calc_end_time(start_time, dur_text)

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
                elif info_url and not movies_map[title].info_url:
                    movies_map[title].info_url = info_url

                movie_idx = movies_order.index(title) + 1
                existing = {s.start_time for s in movies_map[title].screenings}
                if start_time in existing:
                    continue

                tags = extract_special_tags(title, "")
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="アルテリオ映像館",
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


class KawasakiAcProvider(BaseCinemaProvider):
    """川崎市アートセンター（アルテリオ映像館）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "kawasaki_ac"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://kawasaki-ac.jp"
        raw_official = theater_info.get("official_url") or f"{base_url}/movie/schedule/"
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
        base_url = theater_info.get("base_url") or "https://kawasaki-ac.jp"
        schedule_url = build_safe_url(base_url, ["movie", "schedule", ""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_kawasaki_ac_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
