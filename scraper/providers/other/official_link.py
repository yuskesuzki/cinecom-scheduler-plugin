from datetime import date
from typing import List

from ...models import MovieSchedule, TheaterScheduleResponse
from ...sanitizer import build_safe_url, sanitize_identifier
from ..base import BaseCinemaProvider

OFFICIAL_LINK_MESSAGE = "公式ページにてスケジュールをご確認ください"


class OfficialLinkProvider(BaseCinemaProvider):
    """
    スケジュール取得を行わず、公式サイト・SNS等へのリンク案内のみを提供する汎用 Adapter。
    """

    CHAIN_ID: str = "other"
    ADAPTER_ID: str = "official_link"
    BASE_BOOKING_URL: str = ""
    OFFICIAL_LINK_MESSAGE: str = OFFICIAL_LINK_MESSAGE

    def _resolve_safe_official_url(self, safe_theater: str) -> str:
        info = self.get_theater_info(safe_theater)
        raw_url = str(info.get("official_url") or info.get("base_url") or "").strip()
        if not raw_url:
            return ""
        return build_safe_url(raw_url)

    def fetch_movies(
        self, theater_id: str, target_date: date
    ) -> List[MovieSchedule]:
        safe_theater = sanitize_identifier(theater_id)
        self._resolve_safe_official_url(safe_theater)
        return []

    def get_schedule_response(
        self, theater_id: str, target_date: date
    ) -> TheaterScheduleResponse:
        safe_theater = sanitize_identifier(theater_id)
        safe_official_url = self._resolve_safe_official_url(safe_theater)
        return TheaterScheduleResponse(
            chain_id=self.CHAIN_ID,
            theater_id=safe_theater,
            theater_name=self.get_theater_name(safe_theater),
            target_date=target_date.isoformat(),
            movies=[],
            schedule_source_url=safe_official_url or None,
            message=self.OFFICIAL_LINK_MESSAGE,
        )
