from datetime import date, timedelta
import re
from typing import Any, Dict, List, Optional, Set
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, extract_special_tags, get_attr, pad_hhmm

_DETAIL_BOX_RE = re.compile(
    r'<ul\b([^>]*\bclass\s*=\s*["\'][^"\']*\bdetailBox\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_LI_RE = re.compile(
    r'<li\b([^>]*)>(.*?)</li>',
    re.DOTALL | re.IGNORECASE,
)
_LINK_RE = re.compile(r'<a\b([^>]*)>', re.IGNORECASE)
_MD_RE = re.compile(r'(\d{1,2})/(\d{1,2})')
_TIME_RE = re.compile(r'(\d{1,2}:\d{2})(?:\s*[-〜～~]+\s*(\d{1,2}:\d{2}))?')


def normalize_maecine_screen_name(raw_name: str) -> str:
    text = unicodedata.normalize("NFKC", clean_text(raw_name))
    if not text:
        return "スクリーン未定"
    m = re.search(r"(THEATER|シアター|スクリーン)\s*(\d+)", text, re.IGNORECASE)
    if m:
        return f"THEATER{int(m.group(2))}"
    return text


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


def expand_maecine_period(period_text: str, ref_year: int) -> Set[date]:
    """
    前橋シネマハウスの日付表記（例: '12/5(土)～12/11(金)', '1/2(土)～1/8(金)'）を
    date 集合へ展開する。
    """
    cleaned = re.sub(r"[（(][^）)]*[）)]", "", clean_text(period_text))
    cleaned = re.sub(r"\s+", "", cleaned)
    if not cleaned:
        return set()

    dates: Set[date] = set()
    for part in re.split(r"[・,、]", cleaned):
        if not part:
            continue
        if any(sep in part for sep in ("〜", "～", "-", "~")):
            halves = re.split(r"[〜～\-~]+", part, maxsplit=1)
            if len(halves) != 2:
                continue
            m1 = _MD_RE.search(halves[0])
            m2 = _MD_RE.search(halves[1])
            if not m1 or not m2:
                continue
            mo1, d1 = int(m1.group(1)), int(m1.group(2))
            mo2, d2 = int(m2.group(1)), int(m2.group(2))
            # 基準年から最も近い開始日を決める（年末の1月予定も考慮）
            y1 = ref_year + 1 if (mo1 == 1 and date.today().month == 12) else ref_year
            start_d = _resolve_date(y1, mo1, d1)
            if start_d is None:
                continue
            end_d = _resolve_date(start_d.year, mo2, d2, ref_date=start_d)
            if end_d is None or end_d < start_d or (end_d - start_d).days > 90:
                continue
            cur = start_d
            while cur <= end_d:
                dates.add(cur)
                cur += timedelta(days=1)
        else:
            m = _MD_RE.search(part)
            if not m:
                continue
            mo, d = int(m.group(1)), int(m.group(2))
            y = ref_year + 1 if (mo == 1 and date.today().month == 12) else ref_year
            resolved = _resolve_date(y, mo, d)
            if resolved is not None:
                dates.add(resolved)
    return dates


def _parse_closed_weekdays(notice_text: str) -> Set[int]:
    closed: Set[int] = set()
    if "休館" not in notice_text and "定休" not in notice_text:
        return closed
    wk_map = {"月": 0, "火": 1, "水": 2, "木": 3, "金": 4, "土": 5, "日": 6}
    for ch, idx in wk_map.items():
        if f"{ch}曜" in notice_text:
            closed.add(idx)
    return closed


def parse_maecine_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "maebashi_cinema_house",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """群馬・前橋シネマハウスのトップページ HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")
    movies: List[MovieSchedule] = []

    for _, box_inner in extract_balanced_elements(html, "ul", _DETAIL_BOX_RE):
        title = ""
        info_url: Optional[str] = None
        current_screen = "スクリーン未定"
        current_dates: Set[date] = set()
        closed_weekdays: Set[int] = set()
        pending_screenings: List[Screening] = []

        for li_m in _LI_RE.finditer(box_inner):
            li_attrs = li_m.group(1)
            li_html = li_m.group(2)
            li_cls = (get_attr(li_attrs, "class") or "").lower()
            tokens = li_cls.split()

            if "img" in tokens:
                a_m = _LINK_RE.search(li_html)
                if a_m and info_url_resolver is not None:
                    raw_href = get_attr(a_m.group(1), "href")
                    if raw_href:
                        info_url = info_url_resolver(safe_theater, raw_href) or None
            elif "title" in tokens:
                title = clean_text(li_html)
            elif "screen" in tokens:
                current_screen = normalize_maecine_screen_name(li_html)
            elif "hiduke2" in tokens:
                closed_weekdays.update(_parse_closed_weekdays(clean_text(li_html)))
            elif "hiduke" in tokens:
                current_dates = expand_maecine_period(li_html, ref_year=target_date.year)
            elif "time" in tokens:
                if target_date not in current_dates:
                    continue
                t_m = _TIME_RE.search(clean_text(li_html))
                if not t_m:
                    continue
                start_time = pad_hhmm(t_m.group(1))
                end_time = pad_hhmm(t_m.group(2)) if t_m.group(2) else ""
                tags = extract_special_tags(title, current_screen)
                pending_screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{len(movies) + 1}_{start_time.replace(':', '')}",
                        screen_name=current_screen,
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=tags,
                    )
                )

        if target_date.weekday() in closed_weekdays:
            continue
        if title and pending_screenings:
            pending_screenings.sort(key=lambda s: s.start_time)
            movies.append(
                MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies) + 1}",
                    movie_title=title,
                    info_url=info_url,
                    screenings=pending_screenings,
                )
            )

    return movies


class MaecineProvider(BaseCinemaProvider):
    """群馬・前橋シネマハウス用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "maecine"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://maecine.com"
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
        base_url = theater_info.get("base_url") or "https://maecine.com"
        schedule_url = build_safe_url(base_url, []) + "/"
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_maecine_schedule_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
