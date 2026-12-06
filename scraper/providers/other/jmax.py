from datetime import date
import re
from typing import Any, Dict, List, Optional

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..aeon import match_screen_facility
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_DATE_LI_RE = re.compile(
    r'<li\b[^>]*\bclass\s*=\s*["\'][^"\']*\bdate\b[^"\']*["\'][^>]*>(.*?)</li>',
    re.DOTALL | re.IGNORECASE,
)
_DATE_LINK_RE = re.compile(
    r'<a\b([^>]*)href\s*=\s*["\']([^"\']+)["\']([^>]*)>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_TODAY_P_RE = re.compile(
    r'<p\b[^>]*\bclass\s*=\s*["\'][^"\']*\btoday\b[^"\']*["\'][^>]*>\s*(\d{1,2})/(\d{1,2})',
    re.IGNORECASE,
)
_MOVIE_TITLE_SPLIT_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmovie_title\b[^"\']*["\'][^>]*>',
    re.IGNORECASE,
)
_TD_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_RULE_LI_RE = re.compile(r"<li\b[^>]*>(.*?)</li>", re.DOTALL | re.IGNORECASE)


def find_jmax_daily_schedule_path(index_html: str, target_date: date) -> Optional[str]:
    """JMAX THEATER の /schedule/ ページから対象日の詳細スケジュールパスを抽出する。"""
    if not index_html:
        return None
    target_md = (target_date.month, target_date.day)
    for li_match in _DATE_LI_RE.finditer(index_html):
        li_html = li_match.group(1)
        link_match = _DATE_LINK_RE.search(li_html)
        if not link_match:
            continue
        href = link_match.group(2).strip()
        if not href or href == "#":
            continue
        today_match = _TODAY_P_RE.search(li_html)
        if not today_match:
            continue
        if (int(today_match.group(1)), int(today_match.group(2))) == target_md:
            return href
    return None


def parse_jmax_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "jmax_joetsu",
    theater_info: Optional[Dict[str, Any]] = None,
) -> List[MovieSchedule]:
    """JMAX THEATER の日別スケジュール HTML (indexYYMMDD.php 等) をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    parts = _MOVIE_TITLE_SPLIT_RE.split(html)
    if len(parts) <= 1:
        return []

    movies: List[MovieSchedule] = []
    for block in parts[1:]:
        title_end = block.find("</div>")
        if title_end == -1:
            continue
        title = clean_text(block[:title_end])
        if not title:
            continue

        rest = block[title_end + len("</div>") :]
        table_match = re.search(
            r'<table\b[^>]*\bclass\s*=\s*["\'][^"\']*\bcf\b[^"\']*["\'][^>]*>(.*?)</table>',
            rest,
            re.DOTALL | re.IGNORECASE,
        )
        if not table_match:
            continue

        tags: List[str] = []
        rule_match = re.search(
            r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\brule\b[^"\']*["\'][^>]*>(.*?)</div>',
            rest[: table_match.start()],
            re.DOTALL | re.IGNORECASE,
        )
        if rule_match:
            for li_m in _RULE_LI_RE.finditer(rule_match.group(1)):
                tag_text = clean_text(li_m.group(1))
                if tag_text and tag_text not in tags:
                    tags.append(tag_text)
        for extra_tag in extract_special_tags(title):
            if extra_tag not in tags:
                tags.append(extra_tag)

        starts: List[str] = []
        ends: List[str] = []
        screens: List[str] = []
        for tr_m in _TR_RE.finditer(table_match.group(1)):
            cells = [clean_text(td_m.group(1)) for td_m in _TD_RE.finditer(tr_m.group(1))]
            if not cells:
                continue
            label = cells[0].upper()
            values = cells[1:]
            if label == "START":
                starts = values
            elif label == "END":
                ends = values
            elif label == "SCREEN":
                screens = values

        screenings: List[Screening] = []
        for idx, raw_start in enumerate(starts):
            if not re.match(r"^\d{1,2}:\d{2}$", raw_start):
                continue
            start_time = pad_hhmm(raw_start)
            raw_end = ends[idx] if idx < len(ends) else ""
            end_time = pad_hhmm(raw_end) if re.match(r"^\d{1,2}:\d{2}$", raw_end) else None

            raw_screen = screens[idx] if idx < len(screens) else ""
            if re.fullmatch(r"\d+", raw_screen):
                screen_name = f"シアター{raw_screen}"
            elif raw_screen:
                screen_name = raw_screen
            else:
                screen_name = "スクリーン未定"

            event_id = f"{safe_theater}_{target_compact}_{len(movies)}_{idx}_{start_time.replace(':', '')}"
            screenings.append(
                Screening(
                    event_id=event_id,
                    screen_name=screen_name,
                    start_time=start_time,
                    end_time=end_time,
                    seat_status=SeatStatus.UNKNOWN,
                    booking_url="",
                    tags=list(tags),
                )
            )

        if screenings:
            movies.append(
                MovieSchedule(
                    movie_id=f"{safe_theater}_m{len(movies) + 1}",
                    movie_title=title,
                    screenings=screenings,
                )
            )

    return movies


class JmaxProvider(BaseCinemaProvider):
    """JMAX THEATER（上越・富山）用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "jmax"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "https://www.j-max.jp"
        code = sanitize_identifier(theater_info.get("code") or "joetsu")
        index_url = build_safe_url(base_url, [code, "schedule"]) + "/"
        index_html = self._fetch_html(index_url)

        daily_path = find_jmax_daily_schedule_path(index_html, target_date)
        if not daily_path:
            return []

        daily_url = build_safe_url(base_url, [code, "schedule", daily_path.lstrip("/")])
        daily_html = self._fetch_html(daily_url)
        return parse_jmax_schedule_html(
            daily_html,
            target_date=target_date,
            theater_id=theater_id,
            theater_info=theater_info,
        )
