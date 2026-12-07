from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_MTITLE_SPLIT_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmtitle\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_TIME_TABLE_RE = re.compile(
    r'<table\b([^>]*\bclass\s*=\s*["\'][^"\']*\b(mtj|mtb)\b[^"\']*["\'][^>]*)>(.*?)</table>',
    re.DOTALL | re.IGNORECASE,
)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_TH_RE = re.compile(r"<th\b[^>]*>(.*?)</th>", re.DOTALL | re.IGNORECASE)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_RANGE_RE = re.compile(
    r"(\d{1,2})月(\d{1,2})日[^〜～~\-]*[〜～~\-]\s*(?:(\d{1,2})月)?(\d{1,2})日"
)
_SINGLE_MD_RE = re.compile(r"(\d{1,2})月(\d{1,2})日")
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


def parse_jack_and_betty_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "jack_and_betty",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """横浜 シネマ・ジャック&ベティ トップHTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _MTITLE_SPLIT_RE.split(html)
    if len(parts) < 3:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for idx in range(1, len(parts), 2):
        title_html = parts[idx]
        body_html = parts[idx + 1] if idx + 1 < len(parts) else ""

        a_m = _ANCHOR_RE.search(title_html)
        if a_m:
            title = clean_text(a_m.group(2))
            raw_href = get_attr(a_m.group(1), "href")
        else:
            title = clean_text(title_html)
            raw_href = ""

        if not title:
            continue

        info_url: Optional[str] = None
        if raw_href and info_url_resolver is not None:
            info_url = info_url_resolver(safe_theater, raw_href) or None

        for tbl_m in _TIME_TABLE_RE.finditer(body_html):
            tbl_kind = tbl_m.group(2).lower()
            screen_name = "シネマ・ジャック" if tbl_kind == "mtj" else "シネマ・ベティ"
            tbl_inner = tbl_m.group(3)

            for tr_m in _TR_RE.finditer(tbl_inner):
                tr_html = tr_m.group(1)
                th_m = _TH_RE.search(tr_html)
                td_m = _TD_RE.search(tr_html)
                if not th_m or not td_m:
                    continue

                if not _is_date_in_period(th_m.group(1), target_date):
                    continue

                times = _TIME_RE.findall(clean_text(td_m.group(1)))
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
                elif info_url and not movies_map[title].info_url:
                    movies_map[title].info_url = info_url

                movie_idx = movies_order.index(title) + 1
                existing = {
                    (s.screen_name, s.start_time) for s in movies_map[title].screenings
                }
                if (screen_name, start_time) in existing:
                    continue

                tags = extract_special_tags(title, "")
                movies_map[title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name=screen_name,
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
            ms.screenings.sort(key=lambda s: (s.start_time, s.screen_name))
            result.append(ms)
    return result


class JackAndBettyProvider(BaseCinemaProvider):
    """横浜 シネマ・ジャック&ベティ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "jack_and_betty"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.jackandbetty.net"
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
        base_url = theater_info.get("base_url") or "https://www.jackandbetty.net"
        schedule_url = build_safe_url(base_url, [""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_jack_and_betty_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
