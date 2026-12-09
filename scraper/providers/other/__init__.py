from datetime import date
from typing import Any, Dict, List, Optional, Tuple, Type

from ...models import MovieSchedule, TheaterScheduleResponse
from ...sanitizer import sanitize_identifier
from ..base import BaseCinemaProvider
from .alve_theater import (
    AlveTheaterProvider,
    clean_alve_movie_title,
    map_alve_seat_status,
    parse_alve_schedule_json,
)
from .amayaza import (
    AmayazaProvider,
    expand_amayaza_period,
    parse_amayaza_schedule_html,
)
from .bunpaku import (
    BunpakuProvider,
    parse_bunpaku_schedule_html,
)
from .canart_hall import (
    CanartHallProvider,
    parse_canart_hall_schedule_html,
)
from .chugeki import (
    ChugekiProvider,
    is_chugeki_closed_date,
    parse_chugeki_schedule_html,
    validate_chugeki_booking_url,
)
from .cinema5 import (
    Cinema5Provider,
    parse_cinema5_schedule_html,
)
from .cine_monde import (
    CineMondeProvider,
    parse_cine_monde_schedule_html,
)
from .cinema_era import (
    CinemaEraProvider,
    parse_cinema_era_schedule_html,
)
from .cinema_frontier import (
    CinemaFrontierProvider,
    clean_cinema_frontier_title,
    map_cinema_frontier_seat_status,
    normalize_cinema_frontier_screen_name,
    parse_cinema_frontier_schedule_html,
)
from .cinema_rione import (
    CinemaRioneProvider,
    clean_cinema_rione_title,
    is_cinema_rione_closed_date,
    parse_cinema_rione_schedule_html,
)
from .cinewind import (
    CinewindProvider,
    parse_cinewind_schedule_html,
)
from .jmax import (
    JmaxProvider,
    find_jmax_daily_schedule_path,
    parse_jmax_schedule_html,
)
from .cinemadict import (
    CinemaDictProvider,
    build_cinemadict_info_url,
    is_cinemadict_closed_date,
    parse_cinemadict_schedule_html,
)
from .cinemairis import (
    CinemaIrisProvider,
    parse_cinemairis_period,
    parse_cinemairis_schedule_html,
    parse_cinemairis_schedule_index,
)
from .cinemataurus import (
    CinemaTaurusProvider,
    parse_cinemataurus_index,
    parse_cinemataurus_period,
    parse_cinemataurus_schedule_html,
)
from .cinemavillage8 import (
    CinemaVillage8Provider,
    parse_cinemavillage8_period,
    parse_cinemavillage8_schedule_html,
)
from .cinecitta import (
    CinecittaProvider,
    map_cinecitta_seat_status,
    normalize_cinecitta_screen_name,
    parse_cinecitta_schedule_html,
)
from .cineticket import (
    CineticketProvider,
    map_cineticket_seat_status,
    normalize_cineticket_screen_name,
    parse_cineticket_schedule_html,
)
from .demachiza import (
    DemachizaProvider,
    parse_demachiza_schedule_html,
)
from .cineyama import (
    CineYamaProvider,
    parse_cineyama_schedule_html,
)
from .eigaland_web import (
    EigalandWebProvider,
    map_eigaland_web_seat_status,
    normalize_eigaland_web_screen_name,
    parse_eigaland_web_schedule_json,
)
from .eurospace import (
    EurospaceProvider,
    parse_eurospace_schedule_html,
)
from .fukaya_cinema import (
    FukayaCinemaProvider,
    expand_fukaya_period,
    parse_fukaya_schedule_html,
)
from .fukui_metro import (
    FukuiMetroProvider,
    parse_fukui_metro_entry_html,
    select_fukui_metro_entry_url,
)
from .hikone_vivacity import (
    HikoneVivacityProvider,
    parse_hikone_vivacity_schedule_html,
)
from .ginsee import (
    GinseeProvider,
    map_ginsee_seat_status,
    normalize_ginsee_screen_name,
    parse_ginsee_v1_schedule_json,
    parse_ginsee_v2_schedule_json,
)
from .hall_soleil import (
    HallSoleilProvider,
    find_hall_soleil_timetable_url,
    parse_hall_soleil_schedule_html,
)
from .hondo_daiichi import (
    HondoDaiichiProvider,
    parse_hondo_daiichi_schedule_html,
)
from .kbc_cinema import (
    KbcCinemaProvider,
    parse_kbc_cinema_schedule_html,
)
from .kinema_lantern import (
    KinemaLanternProvider,
    parse_kinema_lantern_schedule_html,
)
from .nagasaki_central import (
    NagasakiCentralProvider,
    parse_nagasaki_central_schedule_html,
)
from .theater_ciema import (
    TheaterCiemaProvider,
    parse_theater_ciema_schedule_html,
)
from .theater_enya import (
    TheaterEnyaProvider,
    parse_theater_enya_schedule_html,
)
from .google_calendar_ical import (
    GoogleCalendarIcalProvider,
    parse_ical_schedule,
)
from .hotori import (
    HotoriProvider,
    parse_hotori_schedule_html,
)
from .humax import (
    HumaxProvider,
    map_humax_seat_status,
    normalize_humax_screen_name,
    parse_humax_schedule_html,
)
from .ikspiari import (
    IkspiariProvider,
    normalize_ikspiari_screen_name,
    parse_ikspiari_schedule_html,
)
from .ina_asahiza import (
    InaAsahizaProvider,
    expand_asahiza_period,
    parse_ina_asahiza_html,
)
from .ise_shintomiza import (
    IseShintomizaProvider,
    parse_ise_shintomiza_schedule_html,
)
from .jack_and_betty import (
    JackAndBettyProvider,
    parse_jack_and_betty_schedule_html,
)
from .kawasaki_ac import (
    KawasakiAcProvider,
    parse_kawasaki_ac_schedule_html,
)
from .kinboshi_cinema import (
    KinboshiCinemaProvider,
    parse_kinboshi_cinema_html,
)
from .kobe_eiga import (
    KobeEigaProvider,
    parse_kobe_eiga_schedule_html,
)
from .konandai_cinesalon import (
    KonandaiCinesalonProvider,
    map_konandai_seat_status,
    parse_konandai_cinesalon_schedule_html,
)
from .kyoto_cinema import (
    KyotoCinemaProvider,
    parse_kyoto_cinema_schedule_html,
)
from .image_forum import (
    ImageForumProvider,
    parse_image_forum_schedule_html,
)
from .image_schedule import (
    ImageScheduleProvider,
    build_image_schedule_page_url,
    parse_image_schedule_details,
    parse_image_schedule_html,
    sanitize_schedule_image_url,
)
from .lecinemaquatre import (
    LeCinemaQuatreProvider,
    build_lecinemaquatre_booking_url,
    is_lecinemaquatre_closed_date,
    parse_lecinemaquatre_movies_metadata,
    parse_lecinemaquatre_schedule_html,
)
from .maecine import (
    MaecineProvider,
    expand_maecine_period,
    normalize_maecine_screen_name,
    parse_maecine_schedule_html,
)
from .maizuru_yachiyo import (
    MaizuruYachiyoProvider,
    parse_maizuru_yachiyo_schedule_html,
)
from .morioka_lumiere import (
    MoriokaLumiereProvider,
    build_morioka_lumiere_info_url,
    is_morioka_lumiere_closed_date,
    parse_morioka_lumiere_schedule_html,
)
from .morinokoya import (
    MorinokoyaProvider,
    parse_morinokoya_schedule_html,
)
from .motomachi_cinema import (
    MotomachiCinemaProvider,
    parse_motomachi_cinema_schedule_html,
)
from .nanagei_sboticket import (
    NanageiSboticketProvider,
    parse_nanagei_sboticket_html,
)
from .odawara_cinema import (
    OdawaraCinemaProvider,
    map_odawara_seat_status,
    normalize_odawara_screen_name,
    parse_odawara_cinema_schedule_html,
)
from .official_link import (
    OFFICIAL_LINK_MESSAGE,
    OfficialLinkProvider,
)
from .okaya_scalaza import (
    OkayaScalazaProvider,
    parse_okaya_scalaza_js,
)
from .oscinemas import (
    OsCinemasProvider,
    map_oscinemas_seat_status,
    parse_oscinemas_schedule_html,
)
from .otayaza import (
    OtayazaProvider,
    parse_otayaza_events_json,
)
from .pole2hall import (
    Pole2HallProvider,
    expand_pole2hall_period,
    parse_pole2hall_schedule_html,
)
from .sboticket import (
    SboTicketProvider,
    is_sboticket_closed_date,
    map_sboticket_seat_status,
    parse_sboticket_schedule_html,
    validate_sboticket_booking_url,
)
from .sengeki import (
    SengekiProvider,
    expand_sengeki_period,
    parse_sengeki_schedule_html,
)
from .shizuoka_cine_gallery import (
    ShizuokaCineGalleryProvider,
    parse_shizuoka_cine_gallery_html,
)
from .shin_bungeiza import (
    ShinBungeizaProvider,
    parse_shin_bungeiza_schedule_html,
)
from .shochiku_amze import (
    ShochikuAmzeProvider,
    is_shochiku_amze_closed_date,
    parse_shochiku_amze_schedule_html,
    resolve_shochiku_amze_month_day,
)
from .smart_theater import (
    SmartTheaterProvider,
    determine_smart_theater_seat_status,
    normalize_smart_theater_screen_name,
    parse_smart_theater_work_schedule,
)
from .smt_legacy import (
    SmtLegacyProvider,
    map_smt_legacy_seat_status,
    parse_smt_legacy_schedule_html,
)
from .sunmall import (
    SunmallCinemaProvider,
    normalize_sunmall_screen_name,
    parse_sunmall_schedule_html,
)
from .takasaki_cc import (
    TakasakiCcProvider,
    extract_takasaki_cc_movie_ids,
    normalize_takasaki_cc_screen_name,
    parse_takasaki_cc_film_html,
)
from .tachikawa_cinemacity import (
    TachikawaCinemacityProvider,
    parse_tachikawa_cinemacity_schedule_html,
)
from .theaterkino import (
    TheaterKinoProvider,
    expand_theaterkino_dates,
    parse_theaterkino_period,
    parse_theaterkino_schedule_html,
)
from .theatre_cinq import (
    TheatreCinqProvider,
    map_theatrecinq_seat_status,
    parse_theatre_cinq_schedule_html,
)
from .tochiko import (
    TochikoProvider,
    parse_tochiko_schedule_html,
)
from .ufotable_cinema import (
    UfotableCinemaProvider,
    find_ufotable_tab_href,
    parse_ufotable_schedule_html,
)
from .tokai_souzou import (
    TokaiSouzouProvider,
    parse_tokai_souzou_schedule_html,
)
from .cinemapost import (
    CinemaPostProvider,
    parse_cinemapost_schedule_html,
)
from .merpa import (
    MerpaProvider,
    parse_merpa_schedule_html,
)
from .onozawa_cinema import (
    OnozawaCinemaProvider,
    find_onozawa_schedule_post_url,
    parse_onozawa_schedule_html,
)
from .ycam import (
    YcamProvider,
    parse_ycam_schedule_html,
)
from .xystcinema import (
    XystCinemaProvider,
    parse_xystcinema_schedule_html,
)

ADAPTER_REGISTRY: Dict[str, Type[BaseCinemaProvider]] = {
    SmtLegacyProvider.ADAPTER_ID: SmtLegacyProvider,
    CinemaFrontierProvider.ADAPTER_ID: CinemaFrontierProvider,
    OsCinemasProvider.ADAPTER_ID: OsCinemasProvider,
    TheaterKinoProvider.ADAPTER_ID: TheaterKinoProvider,
    CineticketProvider.ADAPTER_ID: CineticketProvider,
    CinemaIrisProvider.ADAPTER_ID: CinemaIrisProvider,
    CinemaTaurusProvider.ADAPTER_ID: CinemaTaurusProvider,
    SmartTheaterProvider.ADAPTER_ID: SmartTheaterProvider,
    ImageScheduleProvider.ADAPTER_ID: ImageScheduleProvider,
    LeCinemaQuatreProvider.ADAPTER_ID: LeCinemaQuatreProvider,
    ShochikuAmzeProvider.ADAPTER_ID: ShochikuAmzeProvider,
    CinemaDictProvider.ADAPTER_ID: CinemaDictProvider,
    CinemaVillage8Provider.ADAPTER_ID: CinemaVillage8Provider,
    ChugekiProvider.ADAPTER_ID: ChugekiProvider,
    MoriokaLumiereProvider.ADAPTER_ID: MoriokaLumiereProvider,
    OfficialLinkProvider.ADAPTER_ID: OfficialLinkProvider,
    AlveTheaterProvider.ADAPTER_ID: AlveTheaterProvider,
    SboTicketProvider.ADAPTER_ID: SboTicketProvider,
    CinemaRioneProvider.ADAPTER_ID: CinemaRioneProvider,
    CinewindProvider.ADAPTER_ID: CinewindProvider,
    JmaxProvider.ADAPTER_ID: JmaxProvider,
    AmayazaProvider.ADAPTER_ID: AmayazaProvider,
    Pole2HallProvider.ADAPTER_ID: Pole2HallProvider,
    GinseeProvider.ADAPTER_ID: GinseeProvider,
    EigalandWebProvider.ADAPTER_ID: EigalandWebProvider,
    HumaxProvider.ADAPTER_ID: HumaxProvider,
    IkspiariProvider.ADAPTER_ID: IkspiariProvider,
    SunmallCinemaProvider.ADAPTER_ID: SunmallCinemaProvider,
    MorinokoyaProvider.ADAPTER_ID: MorinokoyaProvider,
    TakasakiCcProvider.ADAPTER_ID: TakasakiCcProvider,
    MaecineProvider.ADAPTER_ID: MaecineProvider,
    GoogleCalendarIcalProvider.ADAPTER_ID: GoogleCalendarIcalProvider,
    FukayaCinemaProvider.ADAPTER_ID: FukayaCinemaProvider,
    OkayaScalazaProvider.ADAPTER_ID: OkayaScalazaProvider,
    InaAsahizaProvider.ADAPTER_ID: InaAsahizaProvider,
    SengekiProvider.ADAPTER_ID: SengekiProvider,
    HotoriProvider.ADAPTER_ID: HotoriProvider,
    OtayazaProvider.ADAPTER_ID: OtayazaProvider,
    CineYamaProvider.ADAPTER_ID: CineYamaProvider,
    CinecittaProvider.ADAPTER_ID: CinecittaProvider,
    OdawaraCinemaProvider.ADAPTER_ID: OdawaraCinemaProvider,
    KawasakiAcProvider.ADAPTER_ID: KawasakiAcProvider,
    KonandaiCinesalonProvider.ADAPTER_ID: KonandaiCinesalonProvider,
    JackAndBettyProvider.ADAPTER_ID: JackAndBettyProvider,
    CineMondeProvider.ADAPTER_ID: CineMondeProvider,
    TheatreCinqProvider.ADAPTER_ID: TheatreCinqProvider,
    FukuiMetroProvider.ADAPTER_ID: FukuiMetroProvider,
    HikoneVivacityProvider.ADAPTER_ID: HikoneVivacityProvider,
    TochikoProvider.ADAPTER_ID: TochikoProvider,
    ShizuokaCineGalleryProvider.ADAPTER_ID: ShizuokaCineGalleryProvider,
    KinboshiCinemaProvider.ADAPTER_ID: KinboshiCinemaProvider,
    CinemaEraProvider.ADAPTER_ID: CinemaEraProvider,
    XystCinemaProvider.ADAPTER_ID: XystCinemaProvider,
    NanageiSboticketProvider.ADAPTER_ID: NanageiSboticketProvider,
    TokaiSouzouProvider.ADAPTER_ID: TokaiSouzouProvider,
    IseShintomizaProvider.ADAPTER_ID: IseShintomizaProvider,
    KyotoCinemaProvider.ADAPTER_ID: KyotoCinemaProvider,
    DemachizaProvider.ADAPTER_ID: DemachizaProvider,
    BunpakuProvider.ADAPTER_ID: BunpakuProvider,
    MaizuruYachiyoProvider.ADAPTER_ID: MaizuruYachiyoProvider,
    MotomachiCinemaProvider.ADAPTER_ID: MotomachiCinemaProvider,
    CanartHallProvider.ADAPTER_ID: CanartHallProvider,
    KobeEigaProvider.ADAPTER_ID: KobeEigaProvider,
    MerpaProvider.ADAPTER_ID: MerpaProvider,
    OnozawaCinemaProvider.ADAPTER_ID: OnozawaCinemaProvider,
    CinemaPostProvider.ADAPTER_ID: CinemaPostProvider,
    YcamProvider.ADAPTER_ID: YcamProvider,
    UfotableCinemaProvider.ADAPTER_ID: UfotableCinemaProvider,
    HallSoleilProvider.ADAPTER_ID: HallSoleilProvider,
    KbcCinemaProvider.ADAPTER_ID: KbcCinemaProvider,
    TheaterCiemaProvider.ADAPTER_ID: TheaterCiemaProvider,
    TheaterEnyaProvider.ADAPTER_ID: TheaterEnyaProvider,
    NagasakiCentralProvider.ADAPTER_ID: NagasakiCentralProvider,
    HondoDaiichiProvider.ADAPTER_ID: HondoDaiichiProvider,
    KinemaLanternProvider.ADAPTER_ID: KinemaLanternProvider,
    Cinema5Provider.ADAPTER_ID: Cinema5Provider,
    TachikawaCinemacityProvider.ADAPTER_ID: TachikawaCinemacityProvider,
    ShinBungeizaProvider.ADAPTER_ID: ShinBungeizaProvider,
    EurospaceProvider.ADAPTER_ID: EurospaceProvider,
    ImageForumProvider.ADAPTER_ID: ImageForumProvider,
}


class OtherCinemaProvider(BaseCinemaProvider):
    """
    共同経営・独立系劇場（other）向け統合 Provider。
    劇場マスタの 'adapter' 属性に応じて ADAPTER_REGISTRY から適切な Provider へ委譲する。
    """

    CHAIN_ID: str = "other"

    def __init__(
        self,
        timeout: int = 15,
        adapter_registry: Optional[Dict[str, Type[BaseCinemaProvider]]] = None,
    ):
        super().__init__(timeout=timeout)
        self.adapter_registry: Dict[str, Type[BaseCinemaProvider]] = dict(
            adapter_registry
            if adapter_registry is not None
            else ADAPTER_REGISTRY
        )
        self._providers: Dict[str, BaseCinemaProvider] = {}

    def _resolve_provider(
        self, theater_id: str
    ) -> Tuple[Dict[str, Any], BaseCinemaProvider]:
        safe_theater = sanitize_identifier(theater_id)
        info = self.get_theater_info(safe_theater)
        adapter = str(info.get("adapter") or "").strip()
        provider_cls = self.adapter_registry.get(adapter)
        if provider_cls is None:
            raise ValueError(
                f"Unsupported adapter '{adapter}' for theater '{safe_theater}'"
            )

        if adapter not in self._providers:
            self._providers[adapter] = provider_cls(timeout=self.timeout)
        provider = self._providers[adapter]
        if self._theaters_cache is not None:
            provider._theaters_cache = self._theaters_cache
        else:
            merged = dict(provider._theaters_cache or {})
            merged[safe_theater] = info
            provider._theaters_cache = merged
        return info, provider

    def build_booking_url(
        self,
        theater_id: str,
        event_id: str,
        extra_params: Optional[Dict[str, str]] = None,
    ) -> str:
        _, provider = self._resolve_provider(theater_id)
        return provider.build_booking_url(theater_id, event_id, extra_params)

    def build_movie_info_url(
        self, theater_id: str, raw_href: Optional[str]
    ) -> str:
        _, provider = self._resolve_provider(theater_id)
        return provider.resolve_movie_info_url(theater_id, raw_href)

    def fetch_movies(self, theater_id: str, target_date: date) -> List[MovieSchedule]:
        _, provider = self._resolve_provider(theater_id)
        return provider.fetch_movies(theater_id, target_date)

    def get_schedule_response(
        self, theater_id: str, target_date: date
    ) -> TheaterScheduleResponse:
        _, provider = self._resolve_provider(theater_id)
        return provider.get_schedule_response(theater_id, target_date)


__all__ = [
    "ADAPTER_REGISTRY",
    "AlveTheaterProvider",
    "AmayazaProvider",
    "BunpakuProvider",
    "CanartHallProvider",
    "ChugekiProvider",
    "CinemaDictProvider",
    "CinemaEraProvider",
    "CinemaFrontierProvider",
    "CinemaIrisProvider",
    "CinemaRioneProvider",
    "CinemaTaurusProvider",
    "CinemaVillage8Provider",
    "CinecittaProvider",
    "CineticketProvider",
    "DemachizaProvider",
    "CineYamaProvider",
    "CineMondeProvider",
    "EigalandWebProvider",
    "FukayaCinemaProvider",
    "FukuiMetroProvider",
    "GinseeProvider",
    "GoogleCalendarIcalProvider",
    "HikoneVivacityProvider",
    "HotoriProvider",
    "HumaxProvider",
    "IkspiariProvider",
    "ImageScheduleProvider",
    "InaAsahizaProvider",
    "IseShintomizaProvider",
    "JackAndBettyProvider",
    "KawasakiAcProvider",
    "KinboshiCinemaProvider",
    "KobeEigaProvider",
    "KonandaiCinesalonProvider",
    "KyotoCinemaProvider",
    "LeCinemaQuatreProvider",
    "MaecineProvider",
    "MaizuruYachiyoProvider",
    "MoriokaLumiereProvider",
    "MorinokoyaProvider",
    "MotomachiCinemaProvider",
    "NanageiSboticketProvider",
    "OFFICIAL_LINK_MESSAGE",
    "OdawaraCinemaProvider",
    "OfficialLinkProvider",
    "OkayaScalazaProvider",
    "OsCinemasProvider",
    "OtayazaProvider",
    "OtherCinemaProvider",
    "Pole2HallProvider",
    "SboTicketProvider",
    "SengekiProvider",
    "ShizuokaCineGalleryProvider",
    "ShochikuAmzeProvider",
    "SmartTheaterProvider",
    "SmtLegacyProvider",
    "SunmallCinemaProvider",
    "TakasakiCcProvider",
    "TheaterKinoProvider",
    "TheatreCinqProvider",
    "TochikoProvider",
    "TokaiSouzouProvider",
    "XystCinemaProvider",
    "build_cinemadict_info_url",
    "build_image_schedule_page_url",
    "build_lecinemaquatre_booking_url",
    "build_morioka_lumiere_info_url",
    "clean_alve_movie_title",
    "clean_cinema_frontier_title",
    "clean_cinema_rione_title",
    "determine_smart_theater_seat_status",
    "expand_theaterkino_dates",
    "is_chugeki_closed_date",
    "is_cinema_rione_closed_date",
    "is_cinemadict_closed_date",
    "is_lecinemaquatre_closed_date",
    "is_morioka_lumiere_closed_date",
    "is_sboticket_closed_date",
    "is_shochiku_amze_closed_date",
    "map_alve_seat_status",
    "map_cinema_frontier_seat_status",
    "map_cineticket_seat_status",
    "map_oscinemas_seat_status",
    "map_sboticket_seat_status",
    "map_smt_legacy_seat_status",
    "normalize_cinema_frontier_screen_name",
    "normalize_cineticket_screen_name",
    "normalize_smart_theater_screen_name",
    "parse_alve_schedule_json",
    "parse_chugeki_schedule_html",
    "parse_cinema_frontier_schedule_html",
    "parse_cinema_rione_schedule_html",
    "parse_cinemadict_schedule_html",
    "parse_cinemairis_period",
    "parse_cinemairis_schedule_html",
    "parse_cinemairis_schedule_index",
    "parse_cinemataurus_index",
    "parse_cinemataurus_period",
    "parse_cinemataurus_schedule_html",
    "parse_cinemavillage8_period",
    "parse_cinemavillage8_schedule_html",
    "parse_cineticket_schedule_html",
    "parse_image_schedule_details",
    "parse_image_schedule_html",
    "parse_lecinemaquatre_movies_metadata",
    "parse_lecinemaquatre_schedule_html",
    "parse_morioka_lumiere_schedule_html",
    "parse_oscinemas_schedule_html",
    "parse_sboticket_schedule_html",
    "parse_shochiku_amze_schedule_html",
    "parse_smart_theater_work_schedule",
    "parse_smt_legacy_schedule_html",
    "parse_theaterkino_period",
    "parse_theaterkino_schedule_html",
    "resolve_shochiku_amze_month_day",
    "sanitize_schedule_image_url",
    "validate_chugeki_booking_url",
    "parse_xystcinema_schedule_html",
    "MerpaProvider",
    "parse_merpa_schedule_html",
    "OnozawaCinemaProvider",
    "find_onozawa_schedule_post_url",
    "parse_onozawa_schedule_html",
    "CinemaPostProvider",
    "parse_cinemapost_schedule_html",
    "YcamProvider",
    "parse_ycam_schedule_html",
    "UfotableCinemaProvider",
    "find_ufotable_tab_href",
    "parse_ufotable_schedule_html",
    "HallSoleilProvider",
    "find_hall_soleil_timetable_url",
    "parse_hall_soleil_schedule_html",
    "KbcCinemaProvider",
    "parse_kbc_cinema_schedule_html",
    "TheaterCiemaProvider",
    "parse_theater_ciema_schedule_html",
    "TheaterEnyaProvider",
    "parse_theater_enya_schedule_html",
    "NagasakiCentralProvider",
    "parse_nagasaki_central_schedule_html",
    "HondoDaiichiProvider",
    "parse_hondo_daiichi_schedule_html",
    "KinemaLanternProvider",
    "parse_kinema_lantern_schedule_html",
    "Cinema5Provider",
    "parse_cinema5_schedule_html",
    "TachikawaCinemacityProvider",
    "parse_tachikawa_cinemacity_schedule_html",
    "ShinBungeizaProvider",
    "parse_shin_bungeiza_schedule_html",
    "EurospaceProvider",
    "parse_eurospace_schedule_html",
    "ImageForumProvider",
    "parse_image_forum_schedule_html",
]
