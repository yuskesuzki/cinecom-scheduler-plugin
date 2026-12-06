from datetime import date
import posixpath
import re
from typing import Dict, List, Optional, Tuple
import unicodedata
import urllib.parse

from ...models import MovieSchedule, TheaterScheduleResponse
from ...sanitizer import ALLOWED_DOMAINS, LEGACY_HTTP_ALLOWED_DOMAINS, UnsafeUrlError, build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider
from ..html_utils import clean_text, extract_balanced_elements, get_attr

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_ALLOWED_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif")
_MAX_SCHEDULE_IMAGES = 12
_ARCHIVE_LINK_RE = re.compile(r"20\d{2}年の(?:手書き|上映)スケジュール")
_DATE_RANGE_RE = re.compile(
    r"\d{1,2}\s*[月/]\s*\d{1,2}\s*日?(?:\s*\([^)]*\))?\s*[~〜～\-⇒→]+\s*"
    r"(?:\d{1,2}\s*[月/]\s*)?\d{1,2}\s*日?(?:\s*\([^)]*\))?"
)
_SMARTSLIDER_CONTAINER_RE = re.compile(
    r'<div\b([^>]*\bclass=["\'](?:[^"\']*\s)?n2-ss-slider(?:\s[^"\']*)?["\'][^>]*)>',
    re.IGNORECASE,
)
_SMARTSLIDER_BG_RE = re.compile(
    r'<div\b([^>]*\bclass=["\'](?:[^"\']*\s)?n2-ss-slide-background(?:\s[^"\']*)?["\'][^>]*)>',
    re.IGNORECASE,
)
_SMARTSLIDER_SLIDE_RE = re.compile(
    r'<div\b([^>]*\bclass=["\'](?:[^"\']*\s)?n2-ss-slide(?:\s[^"\']*)?["\'][^>]*)>',
    re.IGNORECASE,
)


def _has_traversal(raw_value: str) -> bool:
    """urljoin 前に raw および unquote 後のパストラバーサル記号を検出する。"""
    return ".." in raw_value or ".." in urllib.parse.unquote(raw_value)


def build_image_schedule_page_url(
    base_url: str, raw_href: Optional[str], fallback: str = ""
) -> str:
    """
    画像スケジュール掲載ページ URL（日本語パス含む）を安全に検証・再構築する。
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
    if not raw_trimmed or _has_traversal(raw_trimmed):
        return fallback

    base_parsed = urllib.parse.urlparse(base_url.strip())
    expected_host = (base_parsed.hostname or "").lower()
    allowed_schemes = ("https", "http") if expected_host in LEGACY_HTTP_ALLOWED_DOMAINS else ("https",)
    if (
        base_parsed.scheme not in allowed_schemes
        or not expected_host
        or expected_host not in ALLOWED_DOMAINS
    ):
        return fallback

    joined = urllib.parse.urljoin(base_url.rstrip("/") + "/", raw_trimmed)
    parsed = urllib.parse.urlparse(joined)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in allowed_schemes or host != expected_host:
        return fallback

    unquoted_path = urllib.parse.unquote(parsed.path or "")
    if _CONTROL_CHARS_RE.search(unquoted_path):
        return fallback

    segments = [seg for seg in unquoted_path.split("/") if seg]
    for seg in segments:
        if len(seg) > 128 or ".." in seg or seg.startswith("."):
            return fallback

    try:
        return build_safe_url(
            f"{parsed.scheme}://{host}",
            path_segments=segments or None,
        )
    except UnsafeUrlError:
        return fallback


def sanitize_schedule_image_url(raw_url: str, base_url: str = "") -> str:
    """
    公式スケジュール画像の HTTPS URL を検証・再構築する。
    不正スキーム、許可外ドメイン、パストラバーサル、非画像拡張子は空文字を返す。
    """
    if (
        not raw_url
        or not isinstance(raw_url, str)
        or _CONTROL_CHARS_RE.search(raw_url)
    ):
        return ""

    raw_trimmed = raw_url.strip()
    if not raw_trimmed or _has_traversal(raw_trimmed):
        return ""

    if raw_trimmed.startswith("//"):
        resolved = f"https:{raw_trimmed}"
    elif base_url:
        if _CONTROL_CHARS_RE.search(base_url):
            return ""
        resolved = urllib.parse.urljoin(base_url.rstrip("/") + "/", raw_trimmed)
    else:
        resolved = raw_trimmed

    parsed = urllib.parse.urlparse(resolved)
    host = (parsed.hostname or "").lower()
    allowed_schemes = ("https", "http") if host in LEGACY_HTTP_ALLOWED_DOMAINS else ("https",)
    if parsed.scheme not in allowed_schemes or not host or host not in ALLOWED_DOMAINS:
        return ""

    unquoted_path = urllib.parse.unquote(parsed.path or "")
    if _CONTROL_CHARS_RE.search(unquoted_path):
        return ""

    segments = [seg for seg in unquoted_path.split("/") if seg]
    if not segments:
        return ""

    for seg in segments:
        if not seg or len(seg) > 160 or ".." in seg or seg.startswith("."):
            return ""

    if not segments[-1].lower().endswith(_ALLOWED_IMAGE_EXTS):
        return ""

    try:
        return build_safe_url(f"{parsed.scheme}://{host}", path_segments=segments)
    except UnsafeUrlError:
        return ""


def _parse_srcset_urls(srcset_value: str) -> List[str]:
    """srcset 属性を解像度幅 (w) の降順で URL リストへ展開する。"""
    if not srcset_value:
        return []
    entries: List[Tuple[int, int, str]] = []
    for idx, chunk in enumerate(srcset_value.split(",")):
        parts = chunk.strip().split()
        if not parts:
            continue
        url = parts[0].strip()
        width = 0
        if len(parts) >= 2 and parts[1].lower().endswith("w"):
            try:
                width = int(parts[1][:-1])
            except ValueError:
                width = 0
        entries.append((width, -idx, url))

    entries.sort(reverse=True)
    return [url for _, _, url in entries]


def _extract_image_candidates_from_block(block_html: str) -> List[str]:
    """
    <figure> または <img> を含むブロックから、高解像度優先で画像 URL 候補を列挙する。
    """
    candidates: List[str] = []

    for img_m in re.finditer(r"<img\b([^>]*)>", block_html, re.IGNORECASE):
        img_attrs = img_m.group(1)
        srcset_val = get_attr(img_attrs, "srcset")
        if srcset_val:
            candidates.extend(_parse_srcset_urls(srcset_val))

    for a_m in re.finditer(r"<a\b([^>]*)>", block_html, re.IGNORECASE):
        a_attrs = a_m.group(1)
        for attr_name in ("data-href", "href"):
            val = get_attr(a_attrs, attr_name)
            if val and not val.lower().startswith("javascript:") and not val.startswith("#"):
                candidates.append(val)

    for img_m in re.finditer(r"<img\b([^>]*)>", block_html, re.IGNORECASE):
        img_attrs = img_m.group(1)
        for attr_name in ("data-src", "src"):
            val = get_attr(img_attrs, attr_name)
            if val:
                candidates.append(val)

    deduped: List[str] = []
    seen = set()
    for cand in candidates:
        if cand and cand not in seen:
            seen.add(cand)
            deduped.append(cand)
    return deduped


def _extract_main_content_html(html: str, content_container_id: str) -> str:
    """ヘッダーバナーやサイドバーを除外したメインコンテンツ領域の HTML を切り出す。"""
    if content_container_id:
        matches = extract_balanced_elements(
            html,
            "div",
            re.compile(
                rf'<div\b([^>]*\bid=["\']{re.escape(content_container_id)}["\'][^>]*)>',
                re.IGNORECASE,
            ),
        )
        if matches:
            return matches[0][1]

    for tag_name in ("main", "article"):
        matches = extract_balanced_elements(
            html,
            tag_name,
            re.compile(rf"<{tag_name}\b([^>]*)>", re.IGNORECASE),
        )
        if matches:
            return matches[0][1]

    cleaned = re.sub(
        r"<(header|aside|footer)\b[^>]*>.*?</\1>",
        "",
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    for noise_id in ("gj-sidebar", "emotion-header"):
        div_blocks = extract_balanced_elements(
            cleaned,
            "div",
            re.compile(
                rf'<div\b([^>]*\bid=["\']{noise_id}["\'][^>]*)>',
                re.IGNORECASE,
            ),
        )
        for _, inner in div_blocks:
            if inner:
                cleaned = cleaned.replace(inner, "")
    return cleaned


def _extract_period_text(content_html: str) -> Optional[str]:
    """適用期間を表す短い日付範囲テキストを任意抽出する（過去アーカイブ誘導文は除外）。"""
    text_candidates: List[str] = []

    for cap_m in re.finditer(
        r"<figcaption\b[^>]*>(.*?)</figcaption>",
        content_html,
        re.IGNORECASE | re.DOTALL,
    ):
        text_candidates.append(clean_text(cap_m.group(1)))

    for tag_m in re.finditer(r"<(?:a|img)\b([^>]*)>", content_html, re.IGNORECASE):
        attrs = tag_m.group(1)
        for attr_name in ("data-title", "alt"):
            val = clean_text(get_attr(attrs, attr_name))
            if val:
                text_candidates.append(val)

    for tag_m in re.finditer(
        r"<(?:h[1-6]|p)\b[^>]*>(.*?)</(?:h[1-6]|p)>",
        content_html,
        re.IGNORECASE | re.DOTALL,
    ):
        text_candidates.append(clean_text(tag_m.group(1)))

    for raw_text in text_candidates:
        if not raw_text:
            continue
        norm = unicodedata.normalize("NFKC", raw_text)
        if len(norm) > 80 or _ARCHIVE_LINK_RE.search(norm):
            continue
        if _DATE_RANGE_RE.search(norm):
            return norm

    return None


def _normalize_slide_label(raw_label: str) -> str:
    """Smart Slider のスライドタイトル等を安全に正規化・長さ制限する。"""
    if not raw_label or _CONTROL_CHARS_RE.search(raw_label):
        return ""
    norm = unicodedata.normalize("NFKC", clean_text(raw_label)).strip()
    if not norm or _CONTROL_CHARS_RE.search(norm):
        return ""
    return norm[:80]


def _parse_smartslider_slides(
    content_html: str, base_url: str
) -> Tuple[List[str], List[str]]:
    """
    Smart Slider 3 (n2-ss-slider) からスライド画像 URL と各スライドの期間ラベルを抽出する。
    """
    slider_containers = extract_balanced_elements(
        content_html, "div", _SMARTSLIDER_CONTAINER_RE
    )
    if not slider_containers:
        return [], []

    images: List[str] = []
    labels: List[str] = []
    seen = set()

    for _, slider_html in slider_containers:
        label_by_id: Dict[str, str] = {}
        ordered_labels: List[str] = []

        for idx, (slide_attrs, _) in enumerate(
            extract_balanced_elements(slider_html, "div", _SMARTSLIDER_SLIDE_RE)
        ):
            label = _normalize_slide_label(get_attr(slide_attrs, "data-title"))
            ordered_labels.append(label)
            pub_id = get_attr(slide_attrs, "data-slide-public-id")
            if pub_id and pub_id not in label_by_id:
                label_by_id[pub_id] = label
            elif str(idx + 1) not in label_by_id:
                label_by_id[str(idx + 1)] = label

        bg_blocks = extract_balanced_elements(slider_html, "div", _SMARTSLIDER_BG_RE)
        for idx, (bg_attrs, bg_inner) in enumerate(bg_blocks):
            if len(images) >= _MAX_SCHEDULE_IMAGES:
                break
            pub_id = get_attr(bg_attrs, "data-public-id")
            slide_label = label_by_id.get(pub_id, "")
            if not slide_label and idx < len(ordered_labels):
                slide_label = ordered_labels[idx]

            for raw_cand in _extract_image_candidates_from_block(bg_inner):
                safe_url = sanitize_schedule_image_url(raw_cand, base_url=base_url)
                if safe_url and safe_url not in seen:
                    seen.add(safe_url)
                    images.append(safe_url)
                    labels.append(slide_label)
                    break

        if len(images) >= _MAX_SCHEDULE_IMAGES:
            break

    return images, labels


def _parse_gashima_dayori_images(
    html: str, base_url: str
) -> Tuple[List[str], List[str], Optional[str]]:
    """ガシマシネマの【ガシマシネマだより】ウィジェットから最新のスケジュール画像 URL を抽出する。"""
    widget_match = re.search(
        r'<section\b[^>]*>\s*<h2\b[^>]*>\s*【ガシマシネマだより】\s*</h2>(.*?)</section>',
        html,
        re.DOTALL | re.IGNORECASE,
    )
    if not widget_match:
        return [], [], None

    widget_html = widget_match.group(1)
    # 最新の月セクション（【YYYY.M月】または【YYYY.M月号】）以降の画像リンクを優先する
    month_headers = list(re.finditer(r"【(\d{4}\.\d{1,2}月(?:号)?)】", widget_html))
    if month_headers:
        last_header = month_headers[-1]
        target_html = widget_html[last_header.start() :]
        period_text = last_header.group(1)
    else:
        target_html = widget_html
        period_text = None

    images: List[str] = []
    seen = set()
    base_host = (urllib.parse.urlparse(base_url).hostname or "").lower()
    for a_m in re.finditer(r'<a\b([^>]*)>', target_html, re.IGNORECASE):
        href = get_attr(a_m.group(1), "href")
        if not href or "ガシマシネマだより" not in href:
            continue
        parsed = urllib.parse.urlparse(href.strip())
        if (parsed.hostname or "").lower() != base_host:
            continue
        if not parsed.path.lower().endswith(_ALLOWED_IMAGE_EXTS):
            continue
        encoded_href = urllib.parse.urlunparse(
            parsed._replace(
                scheme="https",
                path=urllib.parse.quote(parsed.path, safe="/%"),
            )
        )
        if encoded_href not in seen:
            seen.add(encoded_href)
            images.append(encoded_href)

    return images, [], period_text


def _parse_timetable_link_images(
    html: str,
    base_url: str,
    page_url: str = "",
) -> Tuple[List[str], List[str], Optional[str]]:
    """
    <a href="...jpg">タイムテーブルはこちら</a> のような画像リンク型スケジュールを抽出する。
    """
    base_parsed = urllib.parse.urlparse(page_url or base_url)
    base_dir = posixpath.dirname(base_parsed.path or "/")
    if not base_dir.endswith("/"):
        base_dir += "/"

    images: List[str] = []
    seen = set()
    for a_m in re.finditer(r"<a\b([^>]*)>(.*?)</a>", html, re.DOTALL | re.IGNORECASE):
        link_text = clean_text(a_m.group(2))
        if not any(k in link_text for k in ("タイムテーブル", "スケジュール", "時刻表")):
            continue
        raw_href = get_attr(a_m.group(1), "href")
        if not raw_href:
            continue
        trimmed = raw_href.strip()
        if _CONTROL_CHARS_RE.search(trimmed):
            continue

        parsed_href = urllib.parse.urlparse(trimmed)
        if parsed_href.scheme or parsed_href.netloc:
            candidate = trimmed
        else:
            joined_path = posixpath.normpath(posixpath.join(base_dir, parsed_href.path))
            if not joined_path.startswith("/") or "/../" in joined_path:
                continue
            candidate = urllib.parse.urlunparse(
                base_parsed._replace(path=joined_path, params="", query="", fragment="")
            )

        safe_url = sanitize_schedule_image_url(candidate, base_url=base_url)
        if safe_url and safe_url not in seen:
            seen.add(safe_url)
            images.append(safe_url)

    if not images:
        return [], [], None

    # ファイル名 (例: 26-11281225.jpg -> 11/28-12/25) 等からの簡易期間抽出は不要なら None
    return images, [], None


def parse_image_schedule_details(
    html: str,
    base_url: str,
    content_container_id: str = "content_area",
    page_url: str = "",
) -> Tuple[List[str], List[str], Optional[str]]:
    """
    画像ベースの上映スケジュールページ HTML から安全な画像 URL 一覧・画像別ラベル・期間テキストを抽出する。
    """
    if not html or not html.strip():
        return [], [], None

    gashima_images, gashima_labels, gashima_period = _parse_gashima_dayori_images(
        html, base_url=base_url
    )
    if gashima_images:
        return gashima_images, gashima_labels, gashima_period

    link_images, link_labels, link_period = _parse_timetable_link_images(
        html, base_url=base_url, page_url=page_url
    )
    if link_images:
        return link_images, link_labels, link_period

    content_html = _extract_main_content_html(html, content_container_id)

    slider_images, slider_labels = _parse_smartslider_slides(
        content_html, base_url=base_url
    )
    if slider_images:
        has_any_label = any(bool(lbl) for lbl in slider_labels)
        image_labels = slider_labels if has_any_label else []
        period_text: Optional[str] = None
        for lbl in image_labels:
            if lbl and _DATE_RANGE_RE.search(lbl):
                period_text = lbl
                break
        if not period_text:
            for lbl in image_labels:
                if lbl:
                    period_text = lbl
                    break
        if not period_text:
            period_text = _extract_period_text(content_html)
        return slider_images, image_labels, period_text

    figures = extract_balanced_elements(
        content_html,
        "figure",
        re.compile(r"<figure\b([^>]*)>", re.IGNORECASE),
    )

    blocks: List[str] = [fig_inner for _, fig_inner in figures]
    if not blocks:
        for img_m in re.finditer(r"<img\b([^>]*)>", content_html, re.IGNORECASE):
            if get_attr(img_m.group(1), "id") == "emotion-header-img":
                continue
            blocks.append(img_m.group(0))

    images: List[str] = []
    seen = set()
    for block_html in blocks:
        if len(images) >= _MAX_SCHEDULE_IMAGES:
            break
        for raw_cand in _extract_image_candidates_from_block(block_html):
            safe_url = sanitize_schedule_image_url(raw_cand, base_url=base_url)
            if safe_url and safe_url not in seen:
                seen.add(safe_url)
                images.append(safe_url)
                break

    period_text = _extract_period_text(content_html)
    return images, [], period_text


def parse_image_schedule_html(
    html: str,
    base_url: str,
    content_container_id: str = "content_area",
) -> Tuple[List[str], Optional[str]]:
    """
    画像ベースの上映スケジュールページ HTML から安全な画像 URL 一覧と期間テキストを抽出する。
    """
    images, _, period_text = parse_image_schedule_details(
        html,
        base_url=base_url,
        content_container_id=content_container_id,
    )
    return images, period_text


class ImageScheduleProvider(BaseCinemaProvider):
    """公式サイト上の画像タイムテーブルをそのまま提供する劇場向け Adapter。"""

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "image_schedule"

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "").strip()
        if not base_url:
            raise ValueError(f"Missing base_url for theater '{safe_theater}'")
        # 構造化時刻表を持たないため、横断検索時に通信を行わず空リストを返す
        return []

    def get_schedule_response(
        self, theater_id: str, target_date: date
    ) -> TheaterScheduleResponse:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        base_url = str(info.get("base_url") or "").strip()
        if not base_url:
            raise ValueError(f"Missing base_url for theater '{safe_theater}'")

        schedule_path = str(
            info.get("schedule_path") or info.get("official_url") or "/"
        ).strip()
        container_id = str(info.get("content_container_id") or "content_area").strip()

        schedule_url = build_image_schedule_page_url(base_url, schedule_path)
        if not schedule_url:
            raise UnsafeUrlError(
                f"Unsafe schedule URL for theater '{safe_theater}'"
            )

        encoding = str(info.get("encoding") or "utf-8").strip()
        html = self._fetch_html(
            schedule_url, encoding=encoding, context=safe_theater
        )
        images, image_labels, period_text = parse_image_schedule_details(
            html,
            base_url=base_url,
            content_container_id=container_id,
            page_url=schedule_url,
        )

        return TheaterScheduleResponse(
            chain_id=self.CHAIN_ID,
            theater_id=safe_theater,
            theater_name=self.get_theater_name(safe_theater),
            target_date=target_date.isoformat(),
            movies=[],
            schedule_images=images,
            schedule_image_labels=image_labels,
            schedule_period_text=period_text,
            schedule_source_url=schedule_url,
        )
