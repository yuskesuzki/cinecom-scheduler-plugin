from datetime import date
import html as html_lib
import re
from typing import Dict, List, Optional, Tuple
import unicodedata

from ...models import MovieSchedule, Screening, SeatStatus
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_special_tags, pad_hhmm

_WEEK_HEADER_RE = re.compile(
    r"(\d{1,2})月(\d{1,2})日(?:\([^)]*\))?\s*[〜～~\-]+\s*(?:(\d{1,2})月)?(\d{1,2})日(?:\([^)]*\))?"
)
_SCREEN_MARKER_RE = re.compile(
    r'images/(access0[12])\.png',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(
    r'<span\b[^>]*\bclass\s*=\s*["\'][^"\']*\btext_eigatitle\b[^"\']*["\'][^>]*>(.*?)</span>',
    re.DOTALL | re.IGNORECASE,
)
_H4_RE = re.compile(r"<h4\b[^>]*>(.*?)</h4>", re.DOTALL | re.IGNORECASE)
_END_LIMIT_RE = re.compile(r"[*＊]\s*(\d{1,2})月(\d{1,2})日(?:\([^)]*\))?\s*にて上映終了")
_ONE_DAY_ONLY_RE = re.compile(r"[*＊]\s*1日限定上映")
_TIME_PAIR_RE = re.compile(r"(朝|昼|夕|夜)?\s*(\d{1,2}:\d{2})\s*(?:[〜～~\-]+\s*(\d{1,2}:\d{2}))?")
_DAY_RANGE_RE = re.compile(r"(?:(\d{1,2})月)?(\d{1,2})日(?:\([^)]*\))?\s*[〜～~\-]+\s*(?:(\d{1,2})月)?(\d{1,2})日(?:\([^)]*\))?")
_DAY_SINGLE_RE = re.compile(r"(?:(\d{1,2})月)?(\d{1,2})日(?:\([^)]*\))?")
_SUBTITLE_RE = re.compile(r"「([^」]+)」")


def _resolve_date_near(month: int, day: int, ref_date: date) -> Optional[date]:
    for year in (ref_date.year - 1, ref_date.year, ref_date.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if abs((cand - ref_date).days) <= 180:
            return cand
    return None


def _matches_period(
    sm: int, sd: int, em: Optional[int], ed: int, target_date: date
) -> bool:
    start_dt = _resolve_date_near(sm, sd, target_date)
    if not start_dt:
        return False
    end_month = em if em is not None else sm
    end_dt = _resolve_date_near(end_month, ed, start_dt)
    if not end_dt:
        return False
    if end_dt < start_dt:
        try:
            end_dt = date(end_dt.year + 1, end_month, ed)
        except ValueError:
            return False
    return start_dt <= target_date <= end_dt


def _to_24h(prefix: str, raw_hhmm: str, min_minutes: Optional[int] = None) -> str:
    h_str, m_str = raw_hhmm.split(":", 1)
    hour = int(h_str)
    minute = int(m_str)
    if prefix in ("夕", "夜") and 1 <= hour <= 11:
        hour += 12
    elif prefix == "昼" and 1 <= hour <= 10:
        hour += 12
    if min_minutes is not None and hour * 60 + minute < min_minutes and hour < 12:
        hour += 12
    return pad_hhmm(f"{hour}:{minute:02d}")


def _matches_date_expr(expr_text: str, target_date: date, default_month: int) -> bool:
    """`12日(土)、14日(月)` や `21日(月)〜25日(金)` に target_date が含まれるか判定する。"""
    norm = unicodedata.normalize("NFKC", expr_text)
    if "連日" in norm:
        return True

    matched_any_token = False
    for rm in _DAY_RANGE_RE.finditer(norm):
        matched_any_token = True
        sm = int(rm.group(1)) if rm.group(1) else default_month
        sd = int(rm.group(2))
        em = int(rm.group(3)) if rm.group(3) else sm
        ed = int(rm.group(4))
        if _matches_period(sm, sd, em, ed, target_date):
            return True

    cleaned = _DAY_RANGE_RE.sub(" ", norm)
    for dm in _DAY_SINGLE_RE.finditer(cleaned):
        matched_any_token = True
        m_val = int(dm.group(1)) if dm.group(1) else default_month
        d_val = int(dm.group(2))
        if m_val == target_date.month and d_val == target_date.day:
            return True

    return False if matched_any_token else True


def _parse_h4_block(
    h4_html: str, target_date: date, default_month: int
) -> Optional[Tuple[str, str, Optional[str], str]]:
    """
    1つの <h4>...</h4> ブロックを解析し、target_date に該当すれば
    (start_time, end_time, subtitle, block_text) を返す。該当しなければ None。
    """
    text = unicodedata.normalize("NFKC", clean_text(h4_html))
    if not text:
        return None

    # 休映注記（例: ※13日(日)、15日(火)、17日(木)夜の回休映）
    for susp_m in re.finditer(r"※([^※■\n]+?休映)", text):
        if _matches_date_expr(susp_m.group(1), target_date, default_month):
            return None

    # 条件部（■...）があれば日付一致をチェック
    cond_m = re.search(r"■([^\n]+?)(?=(?:朝|昼|夕|夜)?\s*\d{1,2}:\d{2})", text)
    if cond_m and not _matches_date_expr(cond_m.group(1), target_date, default_month):
        return None

    time_m = _TIME_PAIR_RE.search(text)
    if not time_m:
        return None

    prefix = time_m.group(1) or ""
    start_24 = _to_24h(prefix, time_m.group(2))
    sh, sm_val = map(int, start_24.split(":"))
    end_24 = ""
    if time_m.group(3):
        end_24 = _to_24h(prefix, time_m.group(3), min_minutes=sh * 60 + sm_val)

    sub_m = _SUBTITLE_RE.search(text)
    subtitle = sub_m.group(1).strip() if sub_m else None
    return start_24, end_24, subtitle, text


def parse_cinema5_schedule_html(
    html: str,
    target_date: date,
    theater_id: str = "cinema5",
    info_url: Optional[str] = None,
) -> List[MovieSchedule]:
    """シネマ5 / シネマ5bis (https://www.cinema5.gr.jp/index.html) の HTML をパースする。"""
    if not html or not html.strip():
        return []

    safe_theater = sanitize_identifier(theater_id)
    target_compact = target_date.strftime("%Y%m%d")

    start_idx = html.find('id="01"')
    scope = html[start_idx if start_idx != -1 else 0 :]

    norm_scope = unicodedata.normalize("NFKC", html_lib.unescape(scope))
    week_matches = list(_WEEK_HEADER_RE.finditer(norm_scope))
    if not week_matches:
        return []

    selected_week_html = ""
    week_start_month = target_date.month
    for i, wm in enumerate(week_matches):
        sm, sd = int(wm.group(1)), int(wm.group(2))
        em = int(wm.group(3)) if wm.group(3) else None
        ed = int(wm.group(4))
        if _matches_period(sm, sd, em, ed, target_date):
            next_start = len(norm_scope)
            for j in range(i + 1, len(week_matches)):
                if week_matches[j].start() - wm.end() > 100:
                    next_start = week_matches[j].start()
                    break
            selected_week_html = norm_scope[wm.end() : next_start]
            week_start_month = sm
            break

    if not selected_week_html:
        return []

    movies_map: Dict[str, MovieSchedule] = {}
    movies_order: List[str] = []

    screen_splits = _SCREEN_MARKER_RE.split(selected_week_html)
    # split結果: [before, marker1, body1, marker2, body2, ...]
    screen_sections: List[Tuple[str, str]] = []
    if len(screen_splits) >= 3:
        for idx in range(1, len(screen_splits), 2):
            marker = screen_splits[idx].lower()
            screen_name = "シネマ5bis" if marker == "access02" else "シネマ5"
            screen_sections.append((screen_name, screen_splits[idx + 1]))
    else:
        screen_sections.append(("シネマ5", selected_week_html))

    for screen_name, sec_html in screen_sections:
        for item_raw in sec_html.split('<div class="itembox">')[1:]:
            inl_html = item_raw.split('<div class="iteminr">', 1)[0]
            title_m = _TITLE_RE.search(inl_html)
            if not title_m:
                continue
            base_title = clean_text(title_m.group(1))
            if not base_title:
                continue

            inl_text = unicodedata.normalize("NFKC", clean_text(inl_html))
            end_limit_dt: Optional[date] = None
            end_m = _END_LIMIT_RE.search(inl_text)
            if end_m:
                end_limit_dt = _resolve_date_near(
                    int(end_m.group(1)), int(end_m.group(2)), target_date
                )
                if end_limit_dt and target_date > end_limit_dt:
                    continue
            if _ONE_DAY_ONLY_RE.search(inl_text) and end_limit_dt and target_date != end_limit_dt:
                continue

            for h4_inner in _H4_RE.findall(inl_html):
                parsed = _parse_h4_block(h4_inner, target_date, week_start_month)
                if not parsed:
                    continue
                start_time, end_time, subtitle, block_text = parsed
                movie_title = f"{base_title}「{subtitle}」" if subtitle else base_title

                if movie_title not in movies_map:
                    movies_map[movie_title] = MovieSchedule(
                        movie_id=f"{safe_theater}_m{len(movies_order) + 1}",
                        movie_title=movie_title,
                        screenings=[],
                        info_url=info_url,
                    )
                    movies_order.append(movie_title)

                movies_map[movie_title].screenings.append(
                    Screening(
                        event_id=f"{safe_theater}_{target_compact}_{len(movies_map[movie_title].screenings) + 1}",
                        screen_name=screen_name,
                        start_time=start_time,
                        end_time=end_time,
                        seat_status=SeatStatus.UNKNOWN,
                        booking_url="",
                        tags=extract_special_tags(movie_title, block_text, inl_text),
                    )
                )

    movies = [movies_map[t] for t in movies_order if movies_map[t].screenings]
    movies.sort(key=lambda m: (m.screenings[0].start_time, m.movie_title.lower()))
    return movies


class Cinema5Provider(BaseCinemaProvider):
    """シネマ5 / シネマ5bis（大分市）向け Provider。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "cinema5"
    BASE_BOOKING_URL: str = ""

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = info.get("base_url") or "https://www.cinema5.gr.jp"
        schedule_url = build_safe_url(base_url, path_segments=["index.html"])
        html = self._fetch_html(
            schedule_url,
            encoding="utf-8",
            context=safe_theater,
            ignore_404=True,
        )
        if not html:
            return []
        return parse_cinema5_schedule_html(
            html=html,
            target_date=target_date,
            theater_id=safe_theater,
            info_url=schedule_url,
        )
