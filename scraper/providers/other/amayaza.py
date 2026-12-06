from datetime import date, timedelta
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, get_attr, pad_hhmm

_SEC_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bamz-sec\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_PERIOD_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bamz-period\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_TAG_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\bamz-tag\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_ROW_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bamz-row\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TIME_DIV_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bamz-time\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_ONLY_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bamz-only\b[^"\']*["\'][^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_SPAN_RE = re.compile(
    r'<(?:div|span)\b[^>]*\bclass\s*=\s*["\'][^"\']*\bamz-title\b[^"\']*["\'][^>]*>(.*?)</(?:div|span)>',
    re.DOTALL | re.IGNORECASE,
)
_DAYS_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bamz-days\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_LI_RE = re.compile(
    r'<div\b([^>]*\bclass\s*=\s*["\'][^"\']*\bamz-li\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_DATE_DAY_RE = re.compile(
    r'<span\b([^>]*\bclass\s*=\s*["\'][^"\']*\bamz-d\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_SERIES_LINK_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bamz-series\b[^"\']*["\'][^>]*>.*?<a\b([^>]*)>',
    re.DOTALL | re.IGNORECASE,
)
_LINK_RE = re.compile(r'<a\b([^>]*)>(.*?)</a>', re.DOTALL | re.IGNORECASE)
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")
_MD_TOKEN_RE = re.compile(r"(?:(\d{4})\s*/\s*)?(?:(\d{1,2})\s*/\s*)?(\d{1,2})")


def _strip_parens_and_spaces(text: str) -> str:
    cleaned = re.sub(r"[（(][^）)]*[）)]", "", text)
    return re.sub(r"\s+", "", cleaned)


def _resolve_date(
    year: int,
    month: int,
    day: int,
    ref_date: Optional[date] = None,
) -> Optional[date]:
    try:
        candidate = date(year, month, day)
    except ValueError:
        return None
    if ref_date is not None and candidate < ref_date and (ref_date - candidate).days > 180:
        try:
            candidate = date(year + 1, month, day)
        except ValueError:
            return None
    return candidate


def expand_amayaza_period(
    period_text: str,
    default_year: int,
    closed_weekdays: Optional[Set[int]] = None,
) -> Set[date]:
    """
    あまや座の日付表記（例: '2026/12/5（土）・12/7（月）〜 12/11（金）' や
    '12/19（土）・25（金）'）を date 集合へ展開する。
    """
    if not period_text:
        return set()

    normalized = _strip_parens_and_spaces(clean_text(period_text))
    if not normalized:
        return set()

    dates: Set[date] = set()
    current_year = default_year
    current_month: Optional[int] = None

    for part in re.split(r"[・,、]", normalized):
        if not part:
            continue
        if any(sep in part for sep in ("〜", "～", "-", "~")):
            halves = re.split(r"[〜～\-~]+", part, maxsplit=1)
            if len(halves) != 2:
                continue
            m1 = _MD_TOKEN_RE.search(halves[0])
            m2 = _MD_TOKEN_RE.search(halves[1])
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
                if not closed_weekdays or cur.weekday() not in closed_weekdays:
                    dates.add(cur)
                cur += timedelta(days=1)
        else:
            m = _MD_TOKEN_RE.search(part)
            if not m:
                continue
            y = int(m.group(1)) if m.group(1) else current_year
            mo = int(m.group(2)) if m.group(2) else current_month
            d = int(m.group(3))
            if mo is None:
                continue
            current_year, current_month = y, mo
            resolved = _resolve_date(y, mo, d)
            if resolved is not None and (
                not closed_weekdays or resolved.weekday() not in closed_weekdays
            ):
                dates.add(resolved)

    return dates


def _clean_amayaza_title(raw_title_html: str) -> Tuple[str, Optional[str]]:
    href: Optional[str] = None
    link_m = _LINK_RE.search(raw_title_html)
    if link_m:
        href = get_attr(link_m.group(1), "href")
    text = clean_text(raw_title_html)
    text = re.sub(r"^[『「]+|[』」]+$", "", text).strip()
    return text, href


def parse_amayaza_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "amaya_za",
    theater_info: Optional[Dict[str, Any]] = None,
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """那珂・あまや座の /schedule/ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for _, sec_inner in extract_balanced_elements(html, "div", _SEC_RE):
        period_m = _PERIOD_RE.search(sec_inner)
        if not period_m:
            continue
        period_text = clean_text(period_m.group(1))

        closed_weekdays: Set[int] = set()
        for tag_m in _TAG_RE.finditer(sec_inner):
            tag_text = clean_text(tag_m.group(1))
            if "水曜定休" in tag_text:
                closed_weekdays.add(2)

        valid_dates = expand_amayaza_period(
            period_text,
            default_year=target_date.year,
            closed_weekdays=closed_weekdays,
        )
        if target_date not in valid_dates:
            continue

        for _, row_inner in extract_balanced_elements(sec_inner, "div", _ROW_RE):
            time_m = _TIME_DIV_RE.search(row_inner)
            if not time_m:
                continue
            times = _TIME_RE.findall(time_m.group(1))
            if not times:
                continue
            start_time = pad_hhmm(times[0])
            end_time = pad_hhmm(times[1]) if len(times) >= 2 else ""

            tags: List[str] = []
            only_m = _ONLY_RE.search(row_inner)
            if only_m:
                only_text = clean_text(only_m.group(1))
                if only_text:
                    tags.append(only_text)

            title = ""
            raw_href: Optional[str] = None

            days_blocks = extract_balanced_elements(row_inner, "div", _DAYS_RE)
            if days_blocks:
                series_link_m = _SERIES_LINK_RE.search(row_inner)
                series_href = get_attr(series_link_m.group(1), "href") if series_link_m else None
                days_inner = days_blocks[0][1]
                for _, li_inner in extract_balanced_elements(days_inner, "div", _LI_RE):
                    d_blocks = extract_balanced_elements(li_inner, "span", _DATE_DAY_RE)
                    if not d_blocks:
                        continue
                    li_dates = expand_amayaza_period(
                        d_blocks[0][1],
                        default_year=target_date.year,
                    )
                    if target_date not in li_dates:
                        continue
                    t_m = _TITLE_SPAN_RE.search(li_inner)
                    if t_m:
                        title, item_href = _clean_amayaza_title(t_m.group(1))
                        raw_href = item_href or series_href
                        break
            else:
                t_m = _TITLE_SPAN_RE.search(row_inner)
                if t_m:
                    title, raw_href = _clean_amayaza_title(t_m.group(1))

            if not title:
                continue

            resolved_info_url: Optional[str] = None
            if raw_href and info_url_resolver is not None:
                resolved_info_url = info_url_resolver(safe_theater, raw_href) or None

            if title not in movies_map:
                movies_order.append(title)
                movies_map[title] = MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies_order)}",
                    movie_title=title,
                    info_url=resolved_info_url,
                    screenings=[],
                )
            elif resolved_info_url and not movies_map[title].info_url:
                movies_map[title].info_url = resolved_info_url

            event_id = (
                f"{safe_theater}_{target_compact}_{len(movies_order)}_{start_time.replace(':', '')}"
            )
            movies_map[title].screenings.append(
                Screening(
                    event_id=event_id,
                    screen_name="スクリーン1",
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=tags,
                )
            )

    return [movies_map[t] for t in movies_order]


class AmayazaProvider(BaseCinemaProvider):
    """茨城・あまや座用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "amayaza"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://amaya-za.com"
        raw_official = theater_info.get("official_url") or base_url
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
        base_url = theater_info.get("base_url") or "https://amaya-za.com"
        schedule_url = build_safe_url(base_url, ["schedule"]) + "/"
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_amayaza_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            theater_info=theater_info,
            info_url_resolver=self.resolve_movie_info_url,
        )
