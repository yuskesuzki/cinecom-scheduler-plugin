from datetime import date, timedelta
import re
from typing import Any, Dict, List, Optional, Set

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, get_attr, pad_hhmm

_PERIOD_SPLIT_RE = re.compile(
    r'(<font\b[^>]*>\s*<b>\s*[^<]*\d{1,2}\s*月\s*\d{1,2}\s*日[^<]*</b>\s*</font>)',
    re.DOTALL | re.IGNORECASE,
)
_MOVIE_LINK_RE = re.compile(
    r'<a\b([^>]*\bhref\s*=\s*["\'][^"\']*\?eid=\d+[^"\']*["\'][^>]*)>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_DATE_TOKEN_RE = re.compile(r'(?:(\d{4})\s*年\s*)?(?:(\d{1,2})\s*月\s*)?(\d{1,2})\s*日?')
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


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


def expand_fukaya_period(period_text: str, default_year: int) -> Set[date]:
    """
    深谷シネマの日付表記（例: '12月6日(日)〜12日（土）' や '12月27日(日)〜1月2日(土)'）を
    date 集合へ展開する。
    """
    cleaned = re.sub(r"[（(][^）)]*[）)]", "", clean_text(period_text))
    cleaned = re.sub(r"\s+", "", cleaned)
    if not cleaned:
        return set()

    dates: Set[date] = set()
    current_year = default_year
    current_month: Optional[int] = None

    for part in re.split(r"[・,、]", cleaned):
        if not part:
            continue
        if any(sep in part for sep in ("〜", "～", "-", "~")):
            halves = re.split(r"[〜～\-~]+", part, maxsplit=1)
            if len(halves) != 2:
                continue
            m1 = _DATE_TOKEN_RE.search(halves[0])
            m2 = _DATE_TOKEN_RE.search(halves[1])
            if not m1 or not m2:
                continue

            y1 = int(m1.group(1)) if m1.group(1) else current_year
            mo1 = int(m1.group(2)) if m1.group(2) else current_month
            d1 = int(m1.group(3))
            if mo1 is None:
                continue
            current_year, current_month = y1, mo1
            start_d = _resolve_date(y1, mo1, d1)
            if start_d is None:
                continue

            y2 = int(m2.group(1)) if m2.group(1) else current_year
            mo2 = int(m2.group(2)) if m2.group(2) else current_month
            d2 = int(m2.group(3))
            if mo2 is None:
                continue
            end_d = _resolve_date(y2, mo2, d2, ref_date=start_d)
            if end_d is None or end_d < start_d or (end_d - start_d).days > 90:
                continue
            current_year, current_month = end_d.year, end_d.month

            cur = start_d
            while cur <= end_d:
                dates.add(cur)
                cur += timedelta(days=1)
        else:
            m = _DATE_TOKEN_RE.search(part)
            if not m:
                continue
            y = int(m.group(1)) if m.group(1) else current_year
            mo = int(m.group(2)) if m.group(2) else current_month
            d = int(m.group(3))
            if mo is None:
                continue
            current_year, current_month = y, mo
            resolved = _resolve_date(y, mo, d)
            if resolved is not None:
                dates.add(resolved)

    return dates


def parse_fukaya_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "fukaya_cinema",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """埼玉・深谷シネマのトップページ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _PERIOD_SPLIT_RE.split(html)
    movies: List[MovieSchedule] = []

    for i in range(1, len(parts), 2):
        period_text = clean_text(parts[i])
        valid_dates = expand_fukaya_period(period_text, default_year=target_date.year)
        if target_date not in valid_dates:
            continue

        body = parts[i + 1] if i + 1 < len(parts) else ""
        # 次の見出し・フッター等で区切る
        for stop_marker in ("<hr", "<footer", "<!--"):
            stop_idx = body.find(stop_marker)
            if stop_idx != -1:
                body = body[:stop_idx]

        for link_m in _MOVIE_LINK_RE.finditer(body):
            link_attrs = link_m.group(1)
            link_inner = link_m.group(2)

            b_m = re.search(r"<b\b[^>]*>(.*?)</b>", link_inner, re.DOTALL | re.IGNORECASE)
            raw_title = clean_text(b_m.group(1) if b_m else link_inner)
            title = re.sub(r"^([『「])([^』」]+)[』」]\s*(.*)$", lambda m: f"{m.group(2)} {m.group(3)}".strip(), raw_title).strip()
            # 末尾に時刻が混ざっていたら除去
            title = _TIME_RE.sub("", title).strip()
            if not title:
                continue

            times = _TIME_RE.findall(clean_text(link_inner))
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

            raw_href = get_attr(link_attrs, "href")
            info_url: Optional[str] = None
            if raw_href and info_url_resolver is not None:
                info_url = info_url_resolver(safe_theater, raw_href) or None

            eid_m = re.search(r"eid=(\d+)", raw_href or "")
            movie_id = eid_m.group(1) if eid_m else f"{safe_theater}_m{len(movies) + 1}"

            event_id = f"{safe_theater}_{target_compact}_{movie_id}_{start_time.replace(':', '')}"
            movies.append(
                MovieSchedule(
                    movie_id=movie_id,
                    movie_title=title,
                    info_url=info_url,
                    screenings=[
                        Screening(
                            event_id=event_id,
                            screen_name="スクリーン1",
                            start_time=start_time,
                            end_time=end_time,
                            seat_status=SeatStatus.UNKNOWN,
                            booking_url="",
                        )
                    ],
                )
            )

    return movies


class FukayaCinemaProvider(BaseCinemaProvider):
    """埼玉・深谷シネマ用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "fukaya_cinema"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "http://fukayacinema.jp"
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
        base_url = theater_info.get("base_url") or "http://fukayacinema.jp"
        schedule_url = build_safe_url(base_url, []) + "/"
        html = self._fetch_html(schedule_url, encoding="euc-jp", context=safe_theater)
        return parse_fukaya_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
