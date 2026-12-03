from datetime import date
import json
import re
from typing import Dict, List, Optional, Set, Tuple
import unicodedata
import urllib.parse

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import (
    clean_text,
    extract_special_tags,
    normalize_screen_name,
    pad_hhmm,
)
from .chugeki import validate_chugeki_booking_url

_ISO_TIME_RE = re.compile(r"T(\d{1,2}:\d{2})")


def clean_alve_movie_title(raw_title: str) -> str:
    """作品名末尾の '【YYYY年M月D日 終了予定】' 等の注記を除去し空白を正規化する。"""
    cleaned = clean_text(raw_title)
    cleaned = re.sub(r"\s*【[^】]*終了予定】\s*$", "", cleaned)
    return re.sub(r"[\s　]+", " ", cleaned).strip()


def _is_ascii_english_title(text: str) -> bool:
    if not text:
        return False
    if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", text):
        return False
    return bool(re.search(r"[A-Za-z]", text))


def _extract_iso_hhmm(iso_str: Optional[str]) -> str:
    if not iso_str or not isinstance(iso_str, str):
        return ""
    m = _ISO_TIME_RE.search(iso_str)
    return pad_hhmm(m.group(1)) if m else ""


def map_alve_seat_status(
    congestion_status: Optional[str],
    purchasable: bool,
    remaining_seat: Optional[int] = None,
) -> SeatStatus:
    """AL☆VEシアター API の congestionStatus / purchasable から SeatStatus を判定する。"""
    status_norm = unicodedata.normalize("NFKC", str(congestion_status or "")).strip()
    if any(k in status_norm for k in ("×", "✕", "満席", "完売")) or (
        purchasable and remaining_seat == 0
    ):
        return SeatStatus.FULL
    if any(k in status_norm for k in ("△", "わずか", "残少")):
        return SeatStatus.FEW
    if (
        not purchasable
        or any(k in status_norm for k in ("販売対象外", "販売終了", "販売前"))
        or status_norm.startswith("-")
    ):
        return SeatStatus.UNSOLD
    if any(k in status_norm for k in ("◯", "○", "◎", "余裕")) or purchasable:
        return SeatStatus.AVAILABLE
    return SeatStatus.UNKNOWN


def _build_alve_info_url(base_url: str, raw_movie_id: Optional[str]) -> str:
    trimmed_base = (base_url or "https://alvetheater.com").strip()
    fallback = build_safe_url(trimmed_base.rstrip("/") + "/")
    if not raw_movie_id or not isinstance(raw_movie_id, str):
        return fallback
    try:
        safe_mid = sanitize_identifier(raw_movie_id.strip(), max_length=64)
        return build_safe_url(trimmed_base, path_segments=["showing", safe_mid])
    except UnsafeUrlError:
        return fallback


def parse_alve_schedule_json(
    raw_json: str,
    target_date: date,
    theater_id: str = "alve_theater",
    base_url: str = "https://alvetheater.com",
) -> List[MovieSchedule]:
    """
    AL☆VEシアター API (/api/website/show/listByDomainAndDate) の JSON から
    target_date の MovieSchedule リストを構築する。
    """
    if not raw_json or not raw_json.strip():
        return []

    try:
        payload = json.loads(raw_json)
    except ValueError as e:
        raise RuntimeError(
            f"AL☆VEシアター スケジュールJSONの解析に失敗しました: {e}"
        ) from e

    if not isinstance(payload, list):
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_iso = target_date.isoformat()
    date_compact = target_date.strftime("%Y%m%d")

    grouped: Dict[str, Dict[str, object]] = {}
    movie_seq = 0

    for item in payload:
        if not isinstance(item, dict):
            continue
        movie_detail = item.get("movieDetail")
        house_list = item.get("houseList")
        if not isinstance(movie_detail, dict) or not isinstance(house_list, list):
            continue

        base_title = clean_alve_movie_title(str(movie_detail.get("movieName") or ""))
        if not base_title:
            continue

        orig_name = re.sub(
            r"[\s　]+", " ", str(movie_detail.get("originalName") or "")
        ).strip()
        movie_title_en = orig_name if _is_ascii_english_title(orig_name) else None

        raw_movie_id = str(movie_detail.get("movieId") or "").strip()
        info_url = _build_alve_info_url(base_url, raw_movie_id)

        for house in house_list:
            if not isinstance(house, dict):
                continue
            house_name = str(house.get("houseName") or "")
            show_list = house.get("showList")
            if not isinstance(show_list, list):
                continue

            for show in show_list:
                if not isinstance(show, dict):
                    continue
                raw_start = str(show.get("startTime") or "").strip()
                if len(raw_start) >= 10 and raw_start[:10] != target_iso:
                    continue
                start_time = _extract_iso_hhmm(raw_start)
                if not start_time:
                    continue
                end_time = _extract_iso_hhmm(str(show.get("endTime") or ""))

                screen_name = normalize_screen_name(
                    str(show.get("screenName") or house_name)
                )
                if screen_name == "シアター未定" and not (
                    show.get("screenName") or house_name
                ):
                    screen_name = "スクリーン未定"

                v2 = str(show.get("version2") or "").strip()
                effective_title = base_title
                if "字幕" in v2 and "字幕" not in effective_title:
                    effective_title = f"{base_title}（字幕）"
                elif "吹替" in v2 and "吹替" not in effective_title:
                    effective_title = f"{base_title}（吹替）"

                purchasable = bool(show.get("purchasable"))
                rem_val = show.get("remainingSeat")
                remaining_seat = int(rem_val) if isinstance(rem_val, int) else None
                seat_status = map_alve_seat_status(
                    show.get("congestionStatus"),
                    purchasable=purchasable,
                    remaining_seat=remaining_seat,
                )

                booking_url = ""
                if purchasable and seat_status not in (
                    SeatStatus.FULL,
                    SeatStatus.UNSOLD,
                ):
                    booking_url = validate_chugeki_booking_url(
                        show.get("ticketingUrl")
                    )

                v1 = str(show.get("version") or "")
                v3_raw = show.get("version3")
                v3_txt = (
                    " ".join(str(x) for x in v3_raw)
                    if isinstance(v3_raw, list)
                    else str(v3_raw or "")
                )
                tags = extract_special_tags(effective_title, screen_name, v1, v3_txt)

                bucket = grouped.get(effective_title)
                if bucket is None:
                    movie_seq += 1
                    try:
                        safe_bucket_mid = (
                            sanitize_identifier(raw_movie_id, max_length=64)
                            if raw_movie_id
                            else f"{safe_theater}_{date_compact}_m{movie_seq}"
                        )
                    except UnsafeUrlError:
                        safe_bucket_mid = f"{safe_theater}_{date_compact}_m{movie_seq}"
                    bucket = {
                        "movie_id": safe_bucket_mid,
                        "movie_title_en": movie_title_en,
                        "info_url": info_url,
                        "screenings": [],
                        "seen_keys": set(),
                    }
                    grouped[effective_title] = bucket

                seen_keys: Set[Tuple[str, str, str]] = bucket["seen_keys"]  # type: ignore[assignment]
                slot_key = (screen_name, start_time, end_time)
                if slot_key in seen_keys:
                    continue
                seen_keys.add(slot_key)

                screenings_list: List[Screening] = bucket["screenings"]  # type: ignore[assignment]
                raw_show_id = str(show.get("showId") or "").strip()
                try:
                    event_id = (
                        sanitize_identifier(raw_show_id, max_length=64)
                        if raw_show_id
                        else f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"
                    )
                except UnsafeUrlError:
                    event_id = f"{bucket['movie_id']}_{len(screenings_list) + 1}_{start_time.replace(':', '')}"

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
        screenings_list.sort(key=lambda s: (s.start_time, s.end_time, s.screen_name))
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


class AlveTheaterProvider(BaseCinemaProvider):
    """秋田市 AL☆VEシアター supported by 109シネマズ向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "alve_theater"
    BASE_BOOKING_URL: str = "https://app.eigaland.com/booking"

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "https://alvetheater.com").strip()
        domain = (
            urllib.parse.urlparse(base_url).hostname or "alvetheater.com"
        ).lower()
        api_url = build_safe_url(
            base_url,
            path_segments=["api", "website", "show", "listByDomainAndDate"],
            query_params={
                "domain": sanitize_identifier(domain, max_length=128),
                "date": target_date.isoformat(),
            },
        )
        raw_json = self._fetch_html(
            api_url,
            encoding="utf-8",
            context=safe_theater,
            extra_headers={"Accept": "application/json"},
            ignore_404=True,
        )
        if not raw_json:
            return []
        return parse_alve_schedule_json(
            raw_json=raw_json,
            target_date=target_date,
            theater_id=safe_theater,
            base_url=base_url,
        )
