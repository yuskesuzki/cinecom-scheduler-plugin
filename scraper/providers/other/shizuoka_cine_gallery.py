from datetime import date
import re
from typing import Any, Dict, List, Optional
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, get_attr, pad_hhmm

_MOVIE_LINK_RE = re.compile(
    r'<a\b([^>]*\bhref\s*=\s*["\'](cinema/[^"\']+)["\'][^>]*)>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_PERIOD_RE = re.compile(
    r"(?:(\d{4})\s*/\s*)?(\d{1,2})\s*/\s*(\d{1,2})\s*[（(][月火水木金土日][）)]\s*[～〜~\-]\s*(?:(\d{1,2})\s*/\s*)?(\d{1,2})\s*[（(][月火水木金土日][）)]\s*(?:まで)?"
)
_TIME_RANGE_RE = re.compile(
    r"[①②③④⑤⑥⑦⑧⑨⑩]?\s*(\d{1,2}:\d{2})\s*[～〜~\-]\s*(\d{1,2}:\d{2})?"
)


def _resolve_date_for_target(month: int, day: int, target_date: date) -> Optional[date]:
    for year in (target_date.year - 1, target_date.year, target_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - target_date).days) <= 180:
            return cand
    return None


def parse_shizuoka_cine_gallery_html(
    html: str,
    target_date: date,
    theater_id: str = "shizuoka_cine_gallery",
    info_url_resolver: Optional[Any] = None,
) -> List[MovieSchedule]:
    """静岡シネ・ギャラリー トップHTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    matches = list(_MOVIE_LINK_RE.finditer(html))
    if not matches:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    for i, m in enumerate(matches):
        href = m.group(2)
        raw_title = clean_text(m.group(3))
        if not raw_title or raw_title in ("さらに詳しく", "作品紹介", "詳細"):
            continue

        block_end = matches[i + 1].start() if i + 1 < len(matches) else len(html)
        block_html = html[m.end() : block_end]
        # 「さらに詳しく」リンク以降を切り落とす
        detail_pos = block_html.find("さらに詳しく")
        if detail_pos != -1:
            block_html = block_html[:detail_pos]

        clean_block = re.sub(r"[①②③④⑤⑥⑦⑧⑨⑩]", " ", clean_text(block_html))
        block_text = unicodedata.normalize("NFKC", clean_block)
        if not block_text:
            continue

        # 期間見出しごとに分割して時刻を拾う
        period_matches = list(_PERIOD_RE.finditer(block_text))
        if not period_matches:
            continue

        info_url: Optional[str] = None
        if info_url_resolver is not None:
            info_url = info_url_resolver(safe_theater, href) or None

        for p_idx, pm in enumerate(period_matches):
            s_month = int(pm.group(2))
            s_day = int(pm.group(3))
            e_month = int(pm.group(4)) if pm.group(4) else s_month
            e_day = int(pm.group(5))

            start_d = _resolve_date_for_target(s_month, s_day, target_date)
            end_d = _resolve_date_for_target(e_month, e_day, target_date)
            if not start_d or not end_d:
                continue
            if end_d < start_d:
                end_d = date(end_d.year + 1, end_d.month, end_d.day)
            if not (start_d <= target_date <= end_d):
                continue

            sub_end = (
                period_matches[p_idx + 1].start()
                if p_idx + 1 < len(period_matches)
                else len(block_text)
            )
            sub_text = block_text[pm.end() : sub_end]
            for tm in _TIME_RANGE_RE.finditer(sub_text):
                start_time = pad_hhmm(tm.group(1))
                end_time = pad_hhmm(tm.group(2)) if tm.group(2) else ""

                if raw_title not in movies_map:
                    movies_order.append(raw_title)
                    movies_map[raw_title] = MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies_order)}",
                        movie_title=raw_title,
                        info_url=info_url,
                        screenings=[],
                    )
                movie_idx = movies_order.index(raw_title) + 1
                if start_time in {s.start_time for s in movies_map[raw_title].screenings}:
                    continue
                movies_map[raw_title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{movie_idx}_{start_time.replace(':', '')}",
                        screen_name="スクリーン1",
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=extract_special_tags(raw_title, ""),
                    )
                )

    result: List[MovieSchedule] = []
    for title in movies_order:
        ms = movies_map[title]
        if ms.screenings:
            ms.screenings.sort(key=lambda s: s.start_time)
            result.append(ms)
    return result


class ShizuokaCineGalleryProvider(BaseCinemaProvider):
    """静岡シネ・ギャラリー用プロバイダ"""

    CHAIN_ID = "other"
    ADAPTER_ID = "shizuoka_cine_gallery"

    def resolve_movie_info_url(
        self, theater_id: str, raw_href: Optional[str] = None
    ) -> str:
        theater_info = self.get_theater_info(theater_id)
        base_url = theater_info.get("base_url") or "http://www.cine-gallery.jp"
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
        base_url = theater_info.get("base_url") or "http://www.cine-gallery.jp"
        schedule_url = build_safe_url(base_url, [""])
        html = self._fetch_html(schedule_url, encoding="utf-8", context=safe_theater)
        return parse_shizuoka_cine_gallery_html(
            html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url_resolver=self.resolve_movie_info_url,
        )
