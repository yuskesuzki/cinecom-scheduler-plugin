from datetime import date, timedelta
import re
from typing import Any, Dict, List, Optional, Set, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_DAY_HEADER_RE = re.compile(
    r'<td\b[^>]*\bclass\s*=\s*["\'][^"\']*\bjyouei-day\b[^"\']*["\'][^>]*>(.*?)</td>',
    re.DOTALL | re.IGNORECASE,
)
_TIME_CELL_RE = re.compile(
    r'<td\b[^>]*\bclass\s*=\s*["\'][^"\']*\bjyouei-text-\d+\b[^"\']*["\'][^>]*>(.*?)</td>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_CELL_RE = re.compile(
    r'<td\b[^>]*\bbgcolor\s*=\s*["\']#BEA43A["\'][^>]*\bclass\s*=\s*["\'][^"\']*\bjyouei-day\b[^"\']*["\'][^>]*>(.*?)</td>',
    re.DOTALL | re.IGNORECASE,
)
_DATE_TOKEN_RE = re.compile(r'(?:(\d{4})\s*年\s*)?(?:(\d{1,2})\s*月\s*)?(\d{1,2})\s*日?')
_AMPM_TIME_RE = re.compile(r'(AM|PM)?\s*(\d{1,2}:\d{2})', re.IGNORECASE)


def _to_24h_hhmm(ampm: Optional[str], raw_hhmm: str) -> str:
    h_str, m_str = raw_hhmm.split(":", 1)
    hour = int(h_str)
    minute = int(m_str)
    prefix = (ampm or "").upper()
    if prefix == "PM":
        if hour == 0:
            hour = 12
        elif 1 <= hour <= 11:
            hour += 12
    elif prefix == "AM":
        if hour == 12:
            hour = 0
    return f"{hour:02d}:{minute:02d}"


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


def expand_asahiza_period(period_text: str, default_year: int) -> Set[date]:
    cleaned = re.sub(r"[（(][^）)]*[）)]", "", unicodedata.normalize("NFKC", clean_text(period_text)))
    cleaned = re.sub(r"\s+", "", cleaned)
    if not cleaned or "月" not in cleaned:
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
            if end_d is None or end_d < start_d or (end_d - start_d).days > 120:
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


def parse_ina_asahiza_html(
    html: str,
    target_date: date,
    theater_id: str = "ina_asahiza",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """長野・伊那旭座の html/jyouei-main.html をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    # asahiza1.gif / asahiza2.gif でスクリーンを分割
    idx2 = html.find("asahiza2")
    sections: List[Tuple[str, str]] = []
    if idx2 != -1:
        sections.append(("旭座1", html[:idx2]))
        sections.append(("旭座2", html[idx2:]))
    else:
        sections.append(("旭座1", html))

    movies: List[MovieSchedule] = []
    for screen_name, sec_html in sections:
        # 期間ヘッダごとに次のボーダーテーブルまでを切り出す
        headers = list(_DAY_HEADER_RE.finditer(sec_html))
        for idx, hdr_m in enumerate(headers):
            hdr_text = clean_text(hdr_m.group(1))
            if "月" not in hdr_text or "日" not in hdr_text:
                continue
            valid_dates = expand_asahiza_period(hdr_text, default_year=target_date.year)
            if target_date not in valid_dates:
                continue

            start_pos = hdr_m.end()
            # タイトルセルも jyouei-day を持つため、最初の border="1" テーブルの </table> までをそのまま切り出す
            tbl_start = sec_html.find('border="1"', start_pos)
            if tbl_start == -1:
                continue
            tbl_end = sec_html.find("</table>", tbl_start)
            tbl_html = sec_html[tbl_start:tbl_end] if tbl_end != -1 else sec_html[tbl_start:]

            title_m = _TITLE_CELL_RE.search(tbl_html)
            title = clean_text(title_m.group(1)) if title_m else ""
            if not title:
                continue

            screenings: List[Screening] = []
            for cell_m in _TIME_CELL_RE.finditer(tbl_html):
                cell_text = unicodedata.normalize("NFKC", clean_text(cell_m.group(1)))
                found = _AMPM_TIME_RE.findall(cell_text)
                if not found:
                    continue
                start_time = _to_24h_hhmm(found[0][0], found[0][1])
                end_time = _to_24h_hhmm(found[1][0], found[1][1]) if len(found) >= 2 else ""
                tags = extract_special_tags(title, screen_name)
                screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{len(movies) + 1}_{start_time.replace(':', '')}",
                        screen_name=screen_name,
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=tags,
                    )
                )

            if screenings:
                movies.append(
                    MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies) + 1}",
                        movie_title=title,
                        info_url=info_url,
                        screenings=screenings,
                    )
                )

    return movies


class InaAsahizaProvider(BaseCinemaProvider):
    """長野・伊那旭座用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "ina_asahiza"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://asahiza.jpn.org"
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
        base_url = theater_info.get("base_url") or "https://asahiza.jpn.org"
        schedule_url = build_safe_url(base_url, ["html", "jyouei-main.html"])
        html = self._fetch_html(schedule_url, encoding="cp932", context=safe_theater)
        info_url = self.resolve_movie_info_url(safe_theater) or None
        return parse_ina_asahiza_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=info_url,
        )
