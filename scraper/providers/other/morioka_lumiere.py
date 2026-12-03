from datetime import date
import re
from typing import Dict, List, Optional, Set, Tuple
import unicodedata
import urllib.parse

from ...models import MovieSchedule, Screening, SeatStatus, TheaterScheduleResponse
from ...sanitizer import ALLOWED_DOMAINS, UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_ALLOWED_LUMIERE_HOSTS = frozenset({"nanbukogyo.jp", "www.nanbukogyo.jp"})
_SCHE_BOX_RE = re.compile(
    r'<div\b([^>]*\bclass=["\'][^"\']*\bsche-box\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_SC_LIST_RE = re.compile(
    r'<ul\b([^>]*\bclass=["\'][^"\']*\bsc-list\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_TIME_RANGE_RE = re.compile(
    r"(\d{1,2}:\d{2})\s*[~〜～\-\u2010-\u2015\u2212]*\s*(\d{1,2}:\d{2})?"
)
_RUNTIME_RE = re.compile(r"(\d{1,3})\s*分")


def _calculate_end_time(start_hhmm: str, runtime_minutes: int) -> str:
    hh, mm = (int(x) for x in start_hhmm.split(":"))
    total = hh * 60 + mm + runtime_minutes
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def _resolve_md_nearest(
    md_text: str, reference_date: date
) -> Optional[date]:
    norm = unicodedata.normalize("NFKC", clean_text(md_text))
    m = re.search(r"(\d{1,2})\s*/\s*(\d{1,2})", norm)
    if not m:
        return None
    month, day = int(m.group(1)), int(m.group(2))
    candidates: List[date] = []
    for year in (reference_date.year - 1, reference_date.year, reference_date.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            continue
    if not candidates:
        return None
    return min(candidates, key=lambda d: abs((d - reference_date).days))


def build_morioka_lumiere_info_url(
    base_url: str, raw_href: Optional[str], fallback: str = ""
) -> str:
    """
    盛岡ルミエールの作品詳細 URL（https://nanbukogyo.jp/morioka/movie/movie-.../ 等）を検証・再構築する。
    """
    if (
        not base_url
        or not raw_href
        or not isinstance(raw_href, str)
        or _CONTROL_CHARS_RE.search(base_url)
        or _CONTROL_CHARS_RE.search(raw_href)
    ):
        return fallback

    trimmed = raw_href.strip()
    if (
        not trimmed
        or trimmed.startswith("#")
        or ".." in trimmed
        or ".." in urllib.parse.unquote(trimmed)
    ):
        return fallback

    base_parsed = urllib.parse.urlparse(base_url.strip())
    expected_host = (base_parsed.hostname or "").lower()
    if (
        base_parsed.scheme != "https"
        or expected_host not in _ALLOWED_LUMIERE_HOSTS
        or expected_host not in ALLOWED_DOMAINS
    ):
        return fallback

    joined = urllib.parse.urljoin(base_url.rstrip("/") + "/", trimmed)
    parsed = urllib.parse.urlparse(joined)
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or host not in _ALLOWED_LUMIERE_HOSTS
        or host not in ALLOWED_DOMAINS
    ):
        return fallback

    unquoted_path = urllib.parse.unquote(parsed.path or "")
    if _CONTROL_CHARS_RE.search(unquoted_path):
        return fallback

    segments = [seg for seg in unquoted_path.split("/") if seg]
    for seg in segments:
        if len(seg) > 160 or ".." in seg or seg.startswith("."):
            return fallback

    try:
        if not segments:
            return build_safe_url(f"https://{host}/morioka/")
        encoded_path = "/".join(urllib.parse.quote(seg, safe="") for seg in segments)
        trailing = "/" if (parsed.path or "").endswith("/") else ""
        return build_safe_url(f"https://{host}/{encoded_path}{trailing}")
    except UnsafeUrlError:
        return fallback


def _extract_title_and_info_url(
    box_html: str, base_url: str, fallback_url: str
) -> Tuple[str, str]:
    h3_m = re.search(r"<h3\b[^>]*>(.*?)</h3>", box_html, re.IGNORECASE | re.DOTALL)
    if not h3_m:
        return "", fallback_url

    h3_inner = h3_m.group(1)
    raw_href: Optional[str] = None
    a_m = re.search(r"<a\b([^>]*)>(.*?)</a>", h3_inner, re.IGNORECASE | re.DOTALL)
    if a_m:
        raw_href = get_attr(a_m.group(1), "href")
        title_html = a_m.group(2)
    else:
        title_html = h3_inner

    title_html = re.sub(
        r'<span\b[^>]*\bclass=["\'][^"\']*\b(?:sc-new|movie-kubun)\b[^"\']*["\'][^>]*>.*?</span>',
        " ",
        title_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    title = re.sub(r"[\s　]+", " ", clean_text(title_html)).strip()
    info_url = build_morioka_lumiere_info_url(base_url, raw_href, fallback=fallback_url)
    return title, info_url


def is_morioka_lumiere_closed_date(html: str, target_date: date) -> bool:
    """対象日の枠が掲載されており、上映時間が0件かつ休館・休映表記がある場合 True を返す。"""
    if not html or not html.strip():
        return False

    saw_target_day = False
    saw_closed_text = False
    saw_screening_time = False

    for _, box_html in extract_balanced_elements(html, "div", _SCHE_BOX_RE):
        for _, sc_list_html in extract_balanced_elements(box_html, "ul", _SC_LIST_RE):
            for _, li_body in extract_balanced_elements(
                sc_list_html, "li", re.compile(r"<li\b([^>]*)>", re.IGNORECASE)
            ):
                d_m = re.search(
                    r'<div\b[^>]*\bclass=["\'][^"\']*\bdays-in\b[^"\']*["\'][^>]*>(.*?)</div>',
                    li_body,
                    re.IGNORECASE | re.DOTALL,
                )
                if not d_m or _resolve_md_nearest(d_m.group(1), target_date) != target_date:
                    continue
                saw_target_day = True
                li_txt = clean_text(li_body)
                if "休館" in li_txt or "休映" in li_txt:
                    saw_closed_text = True
                t_m = re.search(
                    r'<ul\b[^>]*\bclass=["\'][^"\']*\btime\b[^"\']*["\'][^>]*>(.*?)</ul>',
                    li_body,
                    re.IGNORECASE | re.DOTALL,
                )
                if t_m and _TIME_RANGE_RE.search(
                    unicodedata.normalize("NFKC", clean_text(t_m.group(1)))
                ):
                    saw_screening_time = True

    return saw_target_day and not saw_screening_time and saw_closed_text


def parse_morioka_lumiere_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "morioka_lumiere",
    base_url: str = "https://nanbukogyo.jp",
) -> List[MovieSchedule]:
    """
    盛岡ルミエール公式サイト (https://nanbukogyo.jp/morioka/) から
    target_date の MovieSchedule リストを構築する。
    """
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")
    fallback_url = build_safe_url(base_url.rstrip("/") + "/morioka/")

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0

    for _, box_html in extract_balanced_elements(html, "div", _SCHE_BOX_RE):
        title, info_url = _extract_title_and_info_url(
            box_html, base_url=base_url, fallback_url=fallback_url
        )
        if not title:
            continue

        screen_m = re.search(
            r'<span\b[^>]*\bclass=["\'][^"\']*\bm-rumi(?:-2)?\b[^"\']*["\'][^>]*>(.*?)</span>',
            box_html,
            re.IGNORECASE | re.DOTALL,
        )
        screen_name = (
            re.sub(r"[\s　]+", "", clean_text(screen_m.group(1))) if screen_m else ""
        ) or "スクリーン未定"

        rt_span_m = re.search(
            r'<span\b[^>]*\bclass=["\'][^"\']*\bmv-maintime\b[^"\']*["\'][^>]*>(.*?)</span>',
            box_html,
            re.IGNORECASE | re.DOTALL,
        )
        runtime_minutes: Optional[int] = None
        if rt_span_m:
            rt_m = _RUNTIME_RE.search(
                unicodedata.normalize("NFKC", clean_text(rt_span_m.group(1)))
            )
            if rt_m and 1 <= int(rt_m.group(1)) <= 600:
                runtime_minutes = int(rt_m.group(1))

        mv_text_m = re.search(
            r'<p\b[^>]*\bclass=["\'][^"\']*\bmv-text\b[^"\']*["\'][^>]*>(.*?)</p>',
            box_html,
            re.IGNORECASE | re.DOTALL,
        )
        mv_text = clean_text(mv_text_m.group(1)) if mv_text_m else ""
        event_tags = [
            tag for tag in ("舞台挨拶", "トークイベント") if tag in title or tag in mv_text
        ]

        time_slots: List[Tuple[str, str]] = []
        for _, sc_list_html in extract_balanced_elements(box_html, "ul", _SC_LIST_RE):
            for _, li_body in extract_balanced_elements(
                sc_list_html, "li", re.compile(r"<li\b([^>]*)>", re.IGNORECASE)
            ):
                d_m = re.search(
                    r'<div\b[^>]*\bclass=["\'][^"\']*\bdays-in\b[^"\']*["\'][^>]*>(.*?)</div>',
                    li_body,
                    re.IGNORECASE | re.DOTALL,
                )
                if not d_m or _resolve_md_nearest(d_m.group(1), target_date) != target_date:
                    continue

                t_ul_m = re.search(
                    r'<ul\b[^>]*\bclass=["\'][^"\']*\btime\b[^"\']*["\'][^>]*>(.*?)</ul>',
                    li_body,
                    re.IGNORECASE | re.DOTALL,
                )
                if not t_ul_m:
                    continue

                for time_li in re.findall(
                    r"<li\b[^>]*>(.*?)</li>", t_ul_m.group(1), re.IGNORECASE | re.DOTALL
                ):
                    norm_t = unicodedata.normalize("NFKC", clean_text(time_li))
                    tm = _TIME_RANGE_RE.search(norm_t)
                    if not tm:
                        continue
                    start_time = pad_hhmm(tm.group(1))
                    end_time = pad_hhmm(tm.group(2)) if tm.group(2) else ""
                    if not end_time and runtime_minutes is not None:
                        end_time = _calculate_end_time(start_time, runtime_minutes)
                    time_slots.append((start_time, end_time))

        if not time_slots:
            continue

        bucket = grouped.get(title)
        if bucket is None:
            movie_seq += 1
            movie_id = f"{safe_theater}_{date_compact}_m{movie_seq}"
            bucket = {
                "movie_id": movie_id,
                "info_url": info_url,
                "screenings": [],
                "seen_slots": set(),
            }
            grouped[title] = bucket

        screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
        seen_slots: Set[Tuple[str, str, str]] = bucket["seen_slots"]  # type: ignore[assignment]

        tags = extract_special_tags(title, screen_name, mv_text)
        seen_tags = set(tags)
        for etag in event_tags:
            if etag not in seen_tags:
                seen_tags.add(etag)
                tags.append(etag)

        for start_time, end_time in time_slots:
            slot_key = (screen_name, start_time, end_time)
            if slot_key in seen_slots:
                continue
            seen_slots.add(slot_key)
            event_id = (
                f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"
            )
            screenings_list.append(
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

    movies: List[MovieSchedule] = []
    for title, bucket in grouped.items():
        screenings_list = bucket["screenings"]  # type: ignore[assignment]
        if not screenings_list:
            continue
        screenings_list.sort(key=lambda s: (s.start_time, s.end_time))
        movies.append(
            MovieSchedule(
                movie_id=str(bucket["movie_id"]),
                movie_title=title,
                screenings=screenings_list,
                info_url=str(bucket["info_url"]),
            )
        )

    movies.sort(
        key=lambda m: (
            m.screenings[0].start_time if m.screenings else "99:99",
            m.movie_title.lower(),
        )
    )
    return movies


class MoriokaLumiereProvider(BaseCinemaProvider):
    """岩手県盛岡市 盛岡ルミエール向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "morioka_lumiere"
    BASE_BOOKING_URL: str = ""

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str]
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = str(theater_info.get("base_url") or "https://nanbukogyo.jp").strip()
        fallback = str(
            theater_info.get("official_url") or f"{base_url.rstrip('/')}/morioka/"
        ).strip()
        return build_morioka_lumiere_info_url(base_url, raw_href, fallback=fallback)

    def _fetch_schedule_page(self, safe_theater: str) -> Tuple[str, str]:
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "https://nanbukogyo.jp").strip()
        schedule_url = build_safe_url(base_url.rstrip("/") + "/morioka/")
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        return base_url, html

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        base_url, html = self._fetch_schedule_page(safe_theater)
        if not html:
            return []
        return parse_morioka_lumiere_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )

    def get_schedule_response(
        self, theater_id: str, target_date: date
    ) -> TheaterScheduleResponse:
        safe_theater = sanitize_identifier(theater_id)
        base_url, html = self._fetch_schedule_page(safe_theater)
        movies = (
            parse_morioka_lumiere_schedule_html(
                html=html,
                target_date=target_date,
                theater_id=safe_theater,
                base_url=base_url,
            )
            if html
            else []
        )
        message = (
            "休館日です"
            if (html and not movies and is_morioka_lumiere_closed_date(html, target_date))
            else None
        )
        return TheaterScheduleResponse(
            chain_id=self.CHAIN_ID,
            theater_id=safe_theater,
            theater_name=self.get_theater_name(safe_theater),
            target_date=target_date.isoformat(),
            movies=movies,
            message=message,
        )
