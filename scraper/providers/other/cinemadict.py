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
_ALLOWED_CINEMADICT_HOSTS = frozenset({"www.cinemadict.com", "cinemadict.com"})
_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")
_RUNTIME_RE = re.compile(r"(\d{1,3})\s*分")
_TODAY_TOMORROW_HEADING_RE = re.compile(
    r"(?:本日上映|明日の上映)\s*[（(]\s*(\d{1,2})\s*/\s*(\d{1,2})\s*[）)]"
)
_SCHED_CARD_RE = re.compile(
    r'<article\b([^>]*\bclass=["\'][^"\']*\bschedCard\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_DAY_BLOCK_RE = re.compile(
    r'<div\b([^>]*\bclass=["\'][^"\']*\bday\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_CARD_SECTION_RE = re.compile(
    r'<section\b([^>]*\bclass=["\'][^"\']*\bcard\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)
_SCREENING_ITEM_RE = re.compile(
    r'<div\b([^>]*\bclass=["\'][^"\']*\bscreeningItem\b[^"\']*["\'][^>]*)>',
    re.IGNORECASE,
)


def _calculate_end_time(start_hhmm: str, runtime_minutes: int) -> str:
    hh, mm = (int(x) for x in start_hhmm.split(":"))
    total = hh * 60 + mm + runtime_minutes
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def build_cinemadict_info_url(
    base_url: str, raw_href: Optional[str], fallback: str = ""
) -> str:
    """
    シネマディクトの作品詳細 URL（日本語スラッグを含む /films/... 等）を検証・再構築する。
    外部サイトや不正URLは拒否し fallback を返す。
    """
    if (
        not base_url
        or not raw_href
        or not isinstance(raw_href, str)
        or _CONTROL_CHARS_RE.search(base_url)
        or _CONTROL_CHARS_RE.search(raw_href)
    ):
        return fallback

    raw_trimmed = raw_href.strip()
    if (
        not raw_trimmed
        or raw_trimmed.startswith("#")
        or ".." in raw_trimmed
        or ".." in urllib.parse.unquote(raw_trimmed)
    ):
        return fallback

    base_parsed = urllib.parse.urlparse(base_url.strip())
    expected_host = (base_parsed.hostname or "").lower()
    if (
        base_parsed.scheme != "https"
        or expected_host not in _ALLOWED_CINEMADICT_HOSTS
        or expected_host not in ALLOWED_DOMAINS
    ):
        return fallback

    joined = urllib.parse.urljoin(base_url.rstrip("/") + "/", raw_trimmed)
    parsed = urllib.parse.urlparse(joined)
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or host not in _ALLOWED_CINEMADICT_HOSTS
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
            return build_safe_url(f"https://{host}/")
        encoded_path = "/".join(urllib.parse.quote(seg, safe="") for seg in segments)
        trailing = "/" if (parsed.path or "").endswith("/") else ""
        return build_safe_url(f"https://{host}/{encoded_path}{trailing}")
    except UnsafeUrlError:
        return fallback


def _extract_sched_card_info_url(
    card_html: str, base_url: str, fallback: str
) -> str:
    """schedActions 内のリンクから cinemadict.com の /films/... 作品詳細URLを抽出する。"""
    actions_blocks = extract_balanced_elements(
        card_html,
        "div",
        re.compile(
            r'<div\b([^>]*\bclass=["\'][^"\']*\bschedActions\b[^"\']*["\'][^>]*)>',
            re.IGNORECASE,
        ),
    )
    scope = actions_blocks[0][1] if actions_blocks else card_html

    same_host_fallback = ""
    for a_m in re.finditer(r"<a\b([^>]*)>", scope, re.IGNORECASE):
        href = get_attr(a_m.group(1), "href")
        safe_candidate = build_cinemadict_info_url(base_url, href, fallback="")
        if not safe_candidate:
            continue
        unquoted_path = urllib.parse.unquote(
            urllib.parse.urlparse(safe_candidate).path or ""
        )
        if unquoted_path.startswith("/films/") and len(unquoted_path) > len("/films/"):
            return safe_candidate
        if not same_host_fallback:
            same_host_fallback = safe_candidate

    return same_host_fallback or fallback


def _extract_runtime_minutes(raw_html: str) -> Optional[int]:
    norm = unicodedata.normalize("NFKC", clean_text(raw_html))
    m = _RUNTIME_RE.search(norm)
    if not m:
        return None
    mins = int(m.group(1))
    return mins if 1 <= mins <= 600 else None


def _has_closed_schedcard_day(html: str, target_date: date) -> bool:
    """週間カード内に target_date の休館日枠が存在するか判定する。"""
    target_iso = target_date.isoformat()
    found_target = False
    found_open_slot = False

    for _, card_html in extract_balanced_elements(html, "article", _SCHED_CARD_RE):
        for day_attrs, day_html in extract_balanced_elements(
            card_html, "div", _DAY_BLOCK_RE
        ):
            if get_attr(day_attrs, "data-date").strip() != target_iso:
                continue
            found_target = True
            day_classes = set(get_attr(day_attrs, "class").split())
            day_txt = clean_text(day_html)
            if "is-closed" in day_classes or "休館" in day_txt or "休映" in day_txt:
                continue
            for span_m in re.finditer(
                r'<span\b([^>]*\bclass=["\'][^"\']*\btime\b[^"\']*["\'][^>]*)>(.*?)</span>',
                day_html,
                re.IGNORECASE | re.DOTALL,
            ):
                if "closed" in get_attr(span_m.group(1), "class").split():
                    continue
                if _TIME_RE.search(unicodedata.normalize("NFKC", clean_text(span_m.group(2)))):
                    found_open_slot = True
                    break

    return found_target and not found_open_slot


def is_cinemadict_closed_date(html: str, target_date: date) -> bool:
    """対象日がシネマディクトの休館日か判定する。"""
    if not html or not html.strip():
        return False

    if _has_closed_schedcard_day(html, target_date):
        return True

    for _, sec_html in extract_balanced_elements(html, "section", _CARD_SECTION_RE):
        h2_m = re.search(r"<h2\b[^>]*>(.*?)</h2>", sec_html, re.IGNORECASE | re.DOTALL)
        if not h2_m:
            continue
        heading = unicodedata.normalize("NFKC", clean_text(h2_m.group(1)))
        hm = _TODAY_TOMORROW_HEADING_RE.search(heading)
        if not hm:
            continue
        if (int(hm.group(1)), int(hm.group(2))) != (target_date.month, target_date.day):
            continue
        body_txt = clean_text(sec_html)
        if "休館日" in body_txt or "休映" in body_txt:
            return True

    return False


def _append_screening(
    grouped: Dict[str, Dict[str, object]],
    movie_seq_ref: List[int],
    safe_theater: str,
    date_compact: str,
    title: str,
    start_time: str,
    runtime_minutes: Optional[int],
    info_url: str,
    extra_tags: List[str],
) -> None:
    bucket = grouped.get(title)
    if bucket is None:
        movie_seq_ref[0] += 1
        movie_id = f"{safe_theater}_{date_compact}_m{movie_seq_ref[0]}"
        bucket = {
            "movie_id": movie_id,
            "info_url": info_url,
            "screenings": [],
            "seen_starts": set(),
        }
        grouped[title] = bucket

    seen_starts: Set[str] = bucket["seen_starts"]  # type: ignore[assignment]
    if start_time in seen_starts:
        return
    seen_starts.add(start_time)

    end_time = (
        _calculate_end_time(start_time, runtime_minutes)
        if runtime_minutes is not None
        else ""
    )
    screen_name = "スクリーン未定"
    tags = extract_special_tags(title, screen_name)
    seen_tags = set(tags)
    for t in extra_tags:
        if t and t not in seen_tags:
            seen_tags.add(t)
            tags.append(t)

    screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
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
            tags=tags,
        )
    )


def parse_cinemadict_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinemadict",
    base_url: str = "https://www.cinemadict.com",
) -> List[MovieSchedule]:
    """
    シネマディクト公式サイト HTML から target_date の MovieSchedule リストを構築する。
    """
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    date_compact = target_date.strftime("%Y%m%d")
    target_iso = target_date.isoformat()
    safe_fallback_url = build_safe_url(base_url.rstrip("/") + "/")

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq_ref = [0]

    # 1. 週間スケジュールカード (.schedCard) から対象日付を抽出
    for _, card_html in extract_balanced_elements(html, "article", _SCHED_CARD_RE):
        title_m = re.search(
            r'<div\b[^>]*\bclass=["\'][^"\']*\bschedTitle\b[^"\']*["\'][^>]*>(.*?)</div>',
            card_html,
            re.IGNORECASE | re.DOTALL,
        )
        if not title_m:
            continue
        title = re.sub(r"[\s　]+", " ", clean_text(title_m.group(1))).strip()
        if not title:
            continue

        meta_m = re.search(
            r'<div\b[^>]*\bclass=["\'][^"\']*\bschedMetaRow\b[^"\']*["\'][^>]*>(.*?)</div>',
            card_html,
            re.IGNORECASE | re.DOTALL,
        )
        runtime_minutes = (
            _extract_runtime_minutes(meta_m.group(1)) if meta_m else None
        )

        caution_m = re.search(
            r'<div\b[^>]*\bclass=["\'][^"\']*\bcaution\b[^"\']*["\'][^>]*>(.*?)</div>',
            card_html,
            re.IGNORECASE | re.DOTALL,
        )
        caution_txt = clean_text(caution_m.group(1)) if caution_m else ""
        extra_tags = [
            tag for tag in ("舞台挨拶", "トークイベント") if tag in caution_txt
        ]

        info_url = _extract_sched_card_info_url(
            card_html, base_url=base_url, fallback=safe_fallback_url
        )

        for day_attrs, day_html in extract_balanced_elements(
            card_html, "div", _DAY_BLOCK_RE
        ):
            if get_attr(day_attrs, "data-date").strip() != target_iso:
                continue
            day_classes = set(get_attr(day_attrs, "class").split())
            day_txt = clean_text(day_html)
            if "is-closed" in day_classes or "休館" in day_txt or "休映" in day_txt:
                continue

            for span_m in re.finditer(
                r'<span\b([^>]*\bclass=["\'][^"\']*\btime\b[^"\']*["\'][^>]*)>(.*?)</span>',
                day_html,
                re.IGNORECASE | re.DOTALL,
            ):
                if "closed" in get_attr(span_m.group(1), "class").split():
                    continue
                tm = _TIME_RE.search(
                    unicodedata.normalize("NFKC", clean_text(span_m.group(2)))
                )
                if not tm:
                    continue
                _append_screening(
                    grouped=grouped,
                    movie_seq_ref=movie_seq_ref,
                    safe_theater=safe_theater,
                    date_compact=date_compact,
                    title=title,
                    start_time=pad_hhmm(tm.group(1)),
                    runtime_minutes=runtime_minutes,
                    info_url=info_url,
                    extra_tags=extra_tags,
                )

    # 2. フォールバック: 本日上映 / 明日の上映セクション
    if not grouped and not _has_closed_schedcard_day(html, target_date):
        for _, sec_html in extract_balanced_elements(html, "section", _CARD_SECTION_RE):
            h2_m = re.search(
                r"<h2\b[^>]*>(.*?)</h2>", sec_html, re.IGNORECASE | re.DOTALL
            )
            if not h2_m:
                continue
            heading = unicodedata.normalize("NFKC", clean_text(h2_m.group(1)))
            hm = _TODAY_TOMORROW_HEADING_RE.search(heading)
            if not hm or (int(hm.group(1)), int(hm.group(2))) != (
                target_date.month,
                target_date.day,
            ):
                continue

            if "休館日" in clean_text(sec_html):
                continue

            for _, item_html in extract_balanced_elements(
                sec_html, "div", _SCREENING_ITEM_RE
            ):
                stitle_m = re.search(
                    r'<div\b[^>]*\bclass=["\'][^"\']*\bsTitle\b[^"\']*["\'][^>]*>(.*?)</div>',
                    item_html,
                    re.IGNORECASE | re.DOTALL,
                )
                if not stitle_m:
                    continue
                title = re.sub(
                    r"[\s　]+", " ", clean_text(stitle_m.group(1))
                ).strip()
                if not title:
                    continue

                smeta_m = re.search(
                    r'<div\b[^>]*\bclass=["\'][^"\']*\bsMeta\b[^"\']*["\'][^>]*>(.*?)</div>',
                    item_html,
                    re.IGNORECASE | re.DOTALL,
                )
                runtime_minutes = (
                    _extract_runtime_minutes(smeta_m.group(1)) if smeta_m else None
                )

                for chip_m in re.finditer(
                    r'<span\b[^>]*\bclass=["\'][^"\']*\btimeChip\b[^"\']*["\'][^>]*>(.*?)</span>',
                    item_html,
                    re.IGNORECASE | re.DOTALL,
                ):
                    tm = _TIME_RE.search(
                        unicodedata.normalize("NFKC", clean_text(chip_m.group(1)))
                    )
                    if not tm:
                        continue
                    _append_screening(
                        grouped=grouped,
                        movie_seq_ref=movie_seq_ref,
                        safe_theater=safe_theater,
                        date_compact=date_compact,
                        title=title,
                        start_time=pad_hhmm(tm.group(1)),
                        runtime_minutes=runtime_minutes,
                        info_url=safe_fallback_url,
                        extra_tags=[],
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


class CinemaDictProvider(BaseCinemaProvider):
    """青森市 シネマディクト向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "cinemadict"
    BASE_BOOKING_URL: str = ""

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str]
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = str(
            theater_info.get("base_url") or "https://www.cinemadict.com"
        ).strip()
        fallback = str(
            theater_info.get("official_url") or base_url.rstrip("/") + "/"
        ).strip()
        return build_cinemadict_info_url(base_url, raw_href, fallback=fallback)

    def _fetch_schedule_page(self, safe_theater: str) -> Tuple[str, str]:
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "https://www.cinemadict.com").strip()
        page_url = build_safe_url(base_url.rstrip("/") + "/")
        html = self._fetch_html(
            page_url,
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
        return parse_cinemadict_schedule_html(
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
            parse_cinemadict_schedule_html(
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
            if (html and not movies and is_cinemadict_closed_date(html, target_date))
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
