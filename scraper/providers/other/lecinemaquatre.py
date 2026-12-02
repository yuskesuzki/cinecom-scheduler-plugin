from datetime import date, datetime, timedelta, timezone
import re
from typing import Dict, List, Optional, Set, Tuple
import unicodedata
import urllib.parse

from ...models import MovieSchedule, Screening, SeatStatus, TheaterScheduleResponse
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_balanced_elements,
    extract_special_tags,
    get_attr,
    pad_hhmm,
)

JST = timezone(timedelta(hours=9))
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_TIME_RANGE_RE = re.compile(
    r"(\d{1,2}:\d{2})\s*[~〜～\-]*\s*(\d{1,2}:\d{2})?"
)


def _normalize_title_key(title: str) -> str:
    """作品名照合用に空白・全角半角揺れを吸収したキーを返す。"""
    if not title:
        return ""
    norm = unicodedata.normalize("NFKC", clean_text(title))
    return re.sub(r"[\s　]+", "", norm).lower()


def _is_ascii_english_title(text: str) -> bool:
    """原題表記が日本語・漢字を含まない欧文タイトルか判定する。"""
    if not text:
        return False
    if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", text):
        return False
    return bool(re.search(r"[A-Za-z]", text))


def build_lecinemaquatre_booking_url(
    raw_href: Optional[str],
    base_url: str = "https://lecinemaquatre.com",
) -> str:
    """
    ル・シネマ・キャトルの予約フォーム URL（Google フォーム等）を厳格に検証して返す。
    """
    if (
        not raw_href
        or not isinstance(raw_href, str)
        or _CONTROL_CHARS_RE.search(raw_href)
    ):
        return ""

    raw_trimmed = raw_href.strip()
    if (
        not raw_trimmed
        or raw_trimmed.startswith("#")
        or ".." in raw_trimmed
        or ".." in urllib.parse.unquote(raw_trimmed)
    ):
        return ""

    if not base_url or _CONTROL_CHARS_RE.search(base_url):
        return ""

    base_parsed = urllib.parse.urlparse(base_url.strip())
    expected_host = (base_parsed.hostname or "").lower()

    joined = urllib.parse.urljoin(base_url.rstrip("/") + "/", raw_trimmed)
    parsed = urllib.parse.urlparse(joined)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        return ""

    unquoted_path = urllib.parse.unquote(parsed.path or "")
    if _CONTROL_CHARS_RE.search(unquoted_path):
        return ""
    segments = [seg for seg in unquoted_path.split("/") if seg]

    try:
        if host == "docs.google.com":
            if (
                len(segments) == 5
                and segments[:3] == ["forms", "d", "e"]
                and segments[4] == "viewform"
            ):
                form_id = sanitize_identifier(segments[3], max_length=128)
                return build_safe_url(
                    "https://docs.google.com",
                    path_segments=["forms", "d", "e", form_id, "viewform"],
                )
            if (
                len(segments) == 4
                and segments[:2] == ["forms", "d"]
                and segments[3] == "viewform"
            ):
                form_id = sanitize_identifier(segments[2], max_length=128)
                return build_safe_url(
                    "https://docs.google.com",
                    path_segments=["forms", "d", form_id, "viewform"],
                )
            return ""

        if expected_host and host == expected_host and segments:
            safe_segments = [
                sanitize_identifier(seg, max_length=128) for seg in segments
            ]
            return build_safe_url(
                f"https://{host}", path_segments=safe_segments
            )
    except UnsafeUrlError:
        return ""

    return ""


def parse_lecinemaquatre_movies_metadata(
    html: str,
    base_url: str = "https://lecinemaquatre.com",
) -> Tuple[Dict[str, dict], Dict[str, dict]]:
    """
    <section id="movie"> 内の .movie-item から作品タイトル、上映時間(分)、英題、特別興行タグ、
    予約フォーム URL を抽出して (by_title_key, by_booking_url) を返す。
    """
    if not html or not html.strip():
        return {}, {}

    movie_sections = extract_balanced_elements(
        html,
        "section",
        re.compile(r'<section\b([^>]*\bid=["\']movie["\'][^>]*)>', re.IGNORECASE),
    )
    scope_html = movie_sections[0][1] if movie_sections else html

    items = extract_balanced_elements(
        scope_html,
        "div",
        re.compile(
            r'<div\b([^>]*\bclass=["\'][^"\']*\bmovie-item\b[^"\']*["\'][^>]*)>',
            re.IGNORECASE,
        ),
    )

    by_title_key: Dict[str, dict] = {}
    by_booking_url: Dict[str, dict] = {}

    for _, item_html in items:
        title_m = re.search(
            r'<p\b[^>]*\bclass=["\'][^"\']*\bmovie-title\b[^"\']*["\'][^>]*>(.*?)</p>',
            item_html,
            re.IGNORECASE | re.DOTALL,
        )
        if not title_m:
            continue
        raw_title = re.sub(
            r"<br\b[^>]*>", " ", title_m.group(1), flags=re.IGNORECASE
        )
        title = re.sub(r"[\s　]+", " ", clean_text(raw_title)).strip()
        if not title:
            continue

        details_blocks = extract_balanced_elements(
            item_html,
            "ul",
            re.compile(
                r'<ul\b([^>]*\bclass=["\'][^"\']*\bmovie-details\b[^"\']*["\'][^>]*)>',
                re.IGNORECASE,
            ),
        )
        details_html = details_blocks[0][1] if details_blocks else item_html

        runtime_minutes: Optional[int] = None
        movie_title_en: Optional[str] = None
        original_en_candidate: Optional[str] = None

        li_matches = re.findall(
            r"<li\b[^>]*>(.*?)</li>",
            details_html,
            re.IGNORECASE | re.DOTALL,
        )
        texts_to_scan = [
            unicodedata.normalize("NFKC", clean_text(li))
            for li in li_matches
        ]
        if not texts_to_scan:
            texts_to_scan = [unicodedata.normalize("NFKC", clean_text(details_html))]

        for txt in texts_to_scan:
            if not txt:
                continue
            if runtime_minutes is None:
                rt_m = re.search(r"(\d{1,3})\s*分", txt)
                if rt_m:
                    minutes = int(rt_m.group(1))
                    if 1 <= minutes <= 600:
                        runtime_minutes = minutes

            en_m = re.match(r"英題\s*[：:]\s*(.+)", txt)
            if en_m and movie_title_en is None:
                cand = en_m.group(1).strip()
                if cand:
                    movie_title_en = cand
                continue

            orig_m = re.match(r"原題\s*[：:]\s*(.+)", txt)
            if orig_m and original_en_candidate is None:
                cand = orig_m.group(1).strip()
                if _is_ascii_english_title(cand):
                    original_en_candidate = cand

        if movie_title_en is None:
            movie_title_en = original_en_candidate

        extra_tags: List[str] = []
        if "special-screening-film" in item_html or "特別興行" in clean_text(item_html):
            extra_tags.append("特別興行")

        booking_url = ""
        for a_m in re.finditer(r"<a\b([^>]*)>", item_html, re.IGNORECASE):
            a_attrs = a_m.group(1)
            cls = get_attr(a_attrs, "class")
            if "btn-reserve" in cls.split():
                booking_url = build_lecinemaquatre_booking_url(
                    get_attr(a_attrs, "href"), base_url=base_url
                )
                if booking_url:
                    break

        meta = {
            "title": title,
            "runtime_minutes": runtime_minutes,
            "movie_title_en": movie_title_en,
            "extra_tags": extra_tags,
            "booking_url": booking_url,
        }
        key = _normalize_title_key(title)
        if key:
            by_title_key[key] = meta
        if booking_url:
            by_booking_url[booking_url] = meta

    return by_title_key, by_booking_url


def _calculate_end_time(start_hhmm: str, runtime_minutes: int) -> str:
    hh, mm = (int(x) for x in start_hhmm.split(":"))
    total = hh * 60 + mm + runtime_minutes
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def _extract_schedule_scope_html(html: str) -> str:
    """#schedule セクションまたは .schedule-table ブロックを切り出す。"""
    schedule_sections = extract_balanced_elements(
        html,
        "section",
        re.compile(r'<section\b([^>]*\bid=["\']schedule["\'][^>]*)>', re.IGNORECASE),
    )
    if schedule_sections:
        return schedule_sections[0][1]

    table_blocks = extract_balanced_elements(
        html,
        "table",
        re.compile(
            r'<table\b([^>]*\bclass=["\'][^"\']*\bschedule-table\b[^"\']*["\'][^>]*)>',
            re.IGNORECASE,
        ),
    )
    return table_blocks[0][1] if table_blocks else html


def is_lecinemaquatre_closed_date(html: str, target_date: date) -> bool:
    """
    対象日が公開済みスケジュール月内の休映日（休館日表記あり、または上映予定なし）か判定する。
    未公開の将来月や HTML 空の場合は False を返す。
    """
    if not html or not html.strip():
        return False

    schedule_html = _extract_schedule_scope_html(html)
    row_dates: List[date] = []
    published_months: Set[Tuple[int, int]] = set()

    for tr_m in re.finditer(
        r"<tr\b([^>]*)>(.*?)</tr>",
        schedule_html,
        re.IGNORECASE | re.DOTALL,
    ):
        tr_attrs, tr_body = tr_m.group(1), tr_m.group(2)
        td_map: Dict[str, str] = {}
        for td_m in re.finditer(
            r"<td\b([^>]*)>(.*?)</td>",
            tr_body,
            re.IGNORECASE | re.DOTALL,
        ):
            td_title = get_attr(td_m.group(1), "data-title").strip().lower()
            if td_title:
                td_map[td_title] = td_m.group(2)

        if not td_map:
            continue

        row_date_attr = get_attr(tr_attrs, "data-date").strip()
        if not row_date_attr:
            continue
        try:
            row_date = date.fromisoformat(row_date_attr)
        except ValueError:
            continue

        row_dates.append(row_date)
        published_months.add((row_date.year, row_date.month))

        if row_date == target_date:
            title_txt = clean_text(td_map.get("title", ""))
            reserve_txt = clean_text(td_map.get("reserve", ""))
            if any(k in title_txt or k in reserve_txt for k in ("休館", "休映")):
                return True

    if not row_dates:
        return False

    return (
        (target_date.year, target_date.month) in published_months
        or min(row_dates) <= target_date <= max(row_dates)
    )


def parse_lecinemaquatre_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "le_cinema_quatre",
    base_url: str = "https://lecinemaquatre.com",
    now_jst: Optional[datetime] = None,
) -> List[MovieSchedule]:
    """
    ル・シネマ・キャトル公式サイト HTML から target_date の MovieSchedule リストを構築する。
    """
    if not html or not html.strip():
        return []

    effective_now = now_jst if now_jst is not None else datetime.now(JST)
    if effective_now.tzinfo is None:
        effective_now = effective_now.replace(tzinfo=JST)
    else:
        effective_now = effective_now.astimezone(JST)

    by_title_key, by_booking_url = parse_lecinemaquatre_movies_metadata(
        html, base_url=base_url
    )
    safe_info_url = build_safe_url(base_url)
    schedule_html = _extract_schedule_scope_html(html)

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    date_compact = target_date.strftime("%Y%m%d")

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0

    for tr_m in re.finditer(
        r"<tr\b([^>]*)>(.*?)</tr>",
        schedule_html,
        re.IGNORECASE | re.DOTALL,
    ):
        tr_attrs, tr_body = tr_m.group(1), tr_m.group(2)

        td_map: Dict[str, str] = {}
        for td_m in re.finditer(
            r"<td\b([^>]*)>(.*?)</td>",
            tr_body,
            re.IGNORECASE | re.DOTALL,
        ):
            td_title = get_attr(td_m.group(1), "data-title").strip().lower()
            if td_title:
                td_map[td_title] = td_m.group(2)

        if not td_map:
            continue

        row_date_attr = get_attr(tr_attrs, "data-date").strip()
        if row_date_attr:
            if row_date_attr != target_iso:
                continue
        else:
            date_cell = clean_text(td_map.get("date", ""))
            md_m = re.search(
                r"(\d{1,2})\s*/\s*(\d{1,2})",
                unicodedata.normalize("NFKC", date_cell),
            )
            if not md_m or (int(md_m.group(1)), int(md_m.group(2))) != (
                target_date.month,
                target_date.day,
            ):
                continue

        time_cell_norm = unicodedata.normalize(
            "NFKC", clean_text(td_map.get("time", ""))
        )
        tm = _TIME_RANGE_RE.search(time_cell_norm)
        if not tm:
            continue
        start_time = pad_hhmm(tm.group(1))
        explicit_end = pad_hhmm(tm.group(2)) if tm.group(2) else ""

        raw_title_cell = td_map.get("title", "")
        note_texts: List[str] = []

        def _collect_span(span_m: re.Match) -> str:
            txt = clean_text(span_m.group(1))
            if txt:
                note_texts.append(txt)
            return " "

        title_without_spans = re.sub(
            r"<span\b[^>]*>(.*?)</span>",
            _collect_span,
            raw_title_cell,
            flags=re.IGNORECASE | re.DOTALL,
        )
        title_with_spaces = re.sub(
            r"<br\b[^>]*>", " ", title_without_spans, flags=re.IGNORECASE
        )
        title = re.sub(r"[\s　]+", " ", clean_text(title_with_spaces)).strip()
        if not title or title in ("休館", "休映"):
            continue

        reserve_cell = td_map.get("reserve", "")
        raw_booking_url = ""
        for a_m in re.finditer(r"<a\b([^>]*)>", reserve_cell, re.IGNORECASE):
            cand_url = build_lecinemaquatre_booking_url(
                get_attr(a_m.group(1), "href"), base_url=base_url
            )
            if cand_url:
                raw_booking_url = cand_url
                break

        reserve_text = clean_text(reserve_cell)
        combined_notes = unicodedata.normalize(
            "NFKC", " ".join([*note_texts, reserve_text]).strip()
        )
        notes_lower = combined_notes.lower()

        meta = by_title_key.get(_normalize_title_key(title)) or (
            by_booking_url.get(raw_booking_url) if raw_booking_url else None
        )

        end_time = explicit_end
        if not end_time and meta and meta.get("runtime_minutes"):
            end_time = _calculate_end_time(start_time, int(meta["runtime_minutes"]))

        if "満席" in combined_notes or "完売" in combined_notes or "sold out" in notes_lower:
            seat_status = SeatStatus.FULL
            booking_url = ""
        elif any(k in combined_notes for k in ("受付終了", "予約終了", "販売前", "準備中")):
            seat_status = SeatStatus.UNSOLD
            booking_url = ""
        else:
            if any(k in combined_notes for k in ("残席わずか", "残りわずか", "残少")):
                seat_status = SeatStatus.FEW
            else:
                seat_status = SeatStatus.UNKNOWN

            if raw_booking_url:
                show_hh, show_mm = (int(x) for x in start_time.split(":"))
                show_dt = datetime(
                    target_date.year,
                    target_date.month,
                    target_date.day,
                    show_hh,
                    show_mm,
                    tzinfo=JST,
                )
                booking_url = (
                    raw_booking_url
                    if effective_now < show_dt - timedelta(hours=2)
                    else ""
                )
            else:
                booking_url = ""

        screen_name = "スクリーン1"
        tags = extract_special_tags(title, screen_name)
        seen_tags: Set[str] = set(tags)
        if meta:
            for extra_tag in meta.get("extra_tags", []):
                if extra_tag and extra_tag not in seen_tags:
                    seen_tags.add(extra_tag)
                    tags.append(extra_tag)
        for event_tag in ("トークイベント", "舞台挨拶"):
            if event_tag in combined_notes and event_tag not in seen_tags:
                seen_tags.add(event_tag)
                tags.append(event_tag)

        bucket = grouped.get(title)
        if bucket is None:
            movie_seq += 1
            movie_id = f"{safe_theater}_{date_compact}_m{movie_seq}"
            bucket = {
                "movie_id": movie_id,
                "movie_title_en": meta.get("movie_title_en") if meta else None,
                "info_url": safe_info_url,
                "screenings": [],
            }
            grouped[title] = bucket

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
                seat_status=seat_status,
                booking_url=booking_url,
                tags=tags,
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
                movie_title_en=bucket["movie_title_en"],  # type: ignore[arg-type]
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


class LeCinemaQuatreProvider(BaseCinemaProvider):
    """北海道東川町 ル・シネマ・キャトル向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "lecinemaquatre"
    BASE_BOOKING_URL: str = ""

    def _fetch_schedule_page(self, safe_theater: str) -> Tuple[str, str]:
        info = self.get_theater_info(safe_theater)
        base_url = str(
            info.get("base_url") or "https://lecinemaquatre.com"
        ).strip()
        page_url = build_safe_url(base_url)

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

        return parse_lecinemaquatre_schedule_html(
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
            parse_lecinemaquatre_schedule_html(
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
            if (html and not movies and is_lecinemaquatre_closed_date(html, target_date))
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
