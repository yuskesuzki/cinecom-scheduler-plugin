from datetime import date, datetime, timedelta, timezone
import io
import unittest
from unittest.mock import patch
import urllib.error

import scraper.cli
from scraper.models import MovieSchedule, SeatStatus, TheaterScheduleResponse
from scraper.providers import get_provider
from scraper.providers.base import BaseCinemaProvider
from scraper.providers.other import (
    ADAPTER_REGISTRY,
    AlveTheaterProvider,
    AmayazaProvider,
    BunpakuProvider,
    CanartHallProvider,
    ChugekiProvider,
    Cinema5Provider,
    CinemaDictProvider,
    CinemaEraProvider,
    CinemaFrontierProvider,
    CinemaIrisProvider,
    CinemaPostProvider,
    CinemaRioneProvider,
    CinemaTaurusProvider,
    CinemaVillage8Provider,
    CineYamaProvider,
    CineMondeProvider,
    CinecittaProvider,
    CineticketProvider,
    DemachizaProvider,
    EigalandWebProvider,
    EurospaceProvider,
    FukayaCinemaProvider,
    FukuiMetroProvider,
    GinseeProvider,
    GoogleCalendarIcalProvider,
    HallSoleilProvider,
    HondoDaiichiProvider,
    KbcCinemaProvider,
    KinemaLanternProvider,
    NagasakiCentralProvider,
    TheaterCiemaProvider,
    TheaterEnyaProvider,
    HikoneVivacityProvider,
    HotoriProvider,
    HumaxProvider,
    IkspiariProvider,
    ImageForumProvider,
    ImageScheduleProvider,
    InaAsahizaProvider,
    IseShintomizaProvider,
    JackAndBettyProvider,
    KawasakiAcProvider,
    KinboshiCinemaProvider,
    KobeEigaProvider,
    KonandaiCinesalonProvider,
    KyotoCinemaProvider,
    LeCinemaQuatreProvider,
    MaecineProvider,
    MaizuruYachiyoProvider,
    MerpaProvider,
    MoriokaLumiereProvider,
    MorinokoyaProvider,
    MotomachiCinemaProvider,
    NanageiSboticketProvider,
    OFFICIAL_LINK_MESSAGE,
    OdawaraCinemaProvider,
    OfficialLinkProvider,
    OkayaScalazaProvider,
    OnozawaCinemaProvider,
    OsCinemasProvider,
    OtayazaProvider,
    OtherCinemaProvider,
    Pole2HallProvider,
    SboTicketProvider,
    SengekiProvider,
    ShizuokaCineGalleryProvider,
    ShinBungeizaProvider,
    ShochikuAmzeProvider,
    SmartTheaterProvider,
    SmtLegacyProvider,
    SunmallCinemaProvider,
    TakasakiCcProvider,
    TachikawaCinemacityProvider,
    TheaterKinoProvider,
    TheatreCinqProvider,
    TochikoProvider,
    TokaiSouzouProvider,
    UfotableCinemaProvider,
    XystCinemaProvider,
    YcamProvider,
    build_cinemadict_info_url,
    build_image_schedule_page_url,
    build_lecinemaquatre_booking_url,
    build_morioka_lumiere_info_url,
    clean_alve_movie_title,
    clean_cinema_frontier_title,
    clean_cinema_rione_title,
    determine_smart_theater_seat_status,
    expand_theaterkino_dates,
    is_chugeki_closed_date,
    is_cinema_rione_closed_date,
    is_cinemadict_closed_date,
    is_lecinemaquatre_closed_date,
    is_morioka_lumiere_closed_date,
    is_sboticket_closed_date,
    is_shochiku_amze_closed_date,
    map_alve_seat_status,
    map_cinema_frontier_seat_status,
    map_cineticket_seat_status,
    map_oscinemas_seat_status,
    map_sboticket_seat_status,
    map_smt_legacy_seat_status,
    normalize_cinema_frontier_screen_name,
    normalize_cineticket_screen_name,
    normalize_smart_theater_screen_name,
    parse_alve_schedule_json,
    parse_amayaza_schedule_html,
    parse_chugeki_schedule_html,
    parse_cinema_frontier_schedule_html,
    parse_cinema_rione_schedule_html,
    parse_cinemadict_schedule_html,
    parse_cinemairis_period,
    parse_cinemairis_schedule_html,
    parse_cinemairis_schedule_index,
    parse_cinemataurus_index,
    parse_cinemataurus_period,
    parse_cinemataurus_schedule_html,
    parse_cinemavillage8_period,
    parse_cinemavillage8_schedule_html,
    parse_cineticket_schedule_html,
    parse_image_schedule_details,
    parse_image_schedule_html,
    parse_lecinemaquatre_movies_metadata,
    parse_lecinemaquatre_schedule_html,
    parse_morioka_lumiere_schedule_html,
    parse_oscinemas_schedule_html,
    parse_pole2hall_schedule_html,
    parse_sboticket_schedule_html,
    parse_shochiku_amze_schedule_html,
    parse_smart_theater_work_schedule,
    parse_smt_legacy_schedule_html,
    parse_theaterkino_period,
    parse_theaterkino_schedule_html,
    resolve_shochiku_amze_month_day,
    sanitize_schedule_image_url,
    validate_chugeki_booking_url,
    validate_sboticket_booking_url,
)


class TestOtherCinemaProvider(unittest.TestCase):
    def test_other_provider_registration_and_cli_security(self):
        provider = get_provider("other")
        self.assertIsInstance(provider, OtherCinemaProvider)
        self.assertEqual(provider.CHAIN_ID, "other")

        with patch("sys.argv", ["scraper.cli", "--chain", "other", "--theater", "oscc;malicious"]):
            with patch("sys.stderr"):
                exit_code = scraper.cli.main()
                self.assertEqual(exit_code, 2)

    def test_adapter_registry_and_dispatch(self):
        self.assertIn("smt_legacy", ADAPTER_REGISTRY)
        self.assertIn("cinema_frontier", ADAPTER_REGISTRY)
        self.assertIn("oscinemas", ADAPTER_REGISTRY)
        self.assertIn("theaterkino", ADAPTER_REGISTRY)
        self.assertIn("cineticket", ADAPTER_REGISTRY)
        self.assertIn("cinemairis", ADAPTER_REGISTRY)
        self.assertIn("cinemataurus", ADAPTER_REGISTRY)
        self.assertIn("smart_theater", ADAPTER_REGISTRY)
        self.assertIn("image_schedule", ADAPTER_REGISTRY)
        self.assertIn("lecinemaquatre", ADAPTER_REGISTRY)
        self.assertIn("shochiku_amze", ADAPTER_REGISTRY)
        self.assertIn("cinemadict", ADAPTER_REGISTRY)
        self.assertIn("cinemavillage8", ADAPTER_REGISTRY)
        self.assertIn("chugeki", ADAPTER_REGISTRY)
        self.assertIn("morioka_lumiere", ADAPTER_REGISTRY)
        self.assertIn("official_link", ADAPTER_REGISTRY)
        self.assertIn("alve_theater", ADAPTER_REGISTRY)
        self.assertIn("sboticket", ADAPTER_REGISTRY)
        self.assertIn("cinema_rione", ADAPTER_REGISTRY)
        self.assertIs(ADAPTER_REGISTRY["smt_legacy"], SmtLegacyProvider)
        self.assertIs(ADAPTER_REGISTRY["cinema_frontier"], CinemaFrontierProvider)
        self.assertIs(ADAPTER_REGISTRY["oscinemas"], OsCinemasProvider)
        self.assertIs(ADAPTER_REGISTRY["theaterkino"], TheaterKinoProvider)
        self.assertIs(ADAPTER_REGISTRY["cineticket"], CineticketProvider)
        self.assertIs(ADAPTER_REGISTRY["cinemairis"], CinemaIrisProvider)
        self.assertIs(ADAPTER_REGISTRY["cinemataurus"], CinemaTaurusProvider)
        self.assertIs(ADAPTER_REGISTRY["smart_theater"], SmartTheaterProvider)
        self.assertIs(ADAPTER_REGISTRY["image_schedule"], ImageScheduleProvider)
        self.assertIs(ADAPTER_REGISTRY["lecinemaquatre"], LeCinemaQuatreProvider)
        self.assertIs(ADAPTER_REGISTRY["shochiku_amze"], ShochikuAmzeProvider)
        self.assertIs(ADAPTER_REGISTRY["cinemadict"], CinemaDictProvider)
        self.assertIs(ADAPTER_REGISTRY["cinemavillage8"], CinemaVillage8Provider)
        self.assertIs(ADAPTER_REGISTRY["chugeki"], ChugekiProvider)
        self.assertIs(ADAPTER_REGISTRY["morioka_lumiere"], MoriokaLumiereProvider)
        self.assertIs(ADAPTER_REGISTRY["official_link"], OfficialLinkProvider)
        self.assertIs(ADAPTER_REGISTRY["alve_theater"], AlveTheaterProvider)
        self.assertIs(ADAPTER_REGISTRY["sboticket"], SboTicketProvider)
        self.assertIs(ADAPTER_REGISTRY["cinema_rione"], CinemaRioneProvider)
        for cls in ADAPTER_REGISTRY.values():
            self.assertTrue(issubclass(cls, BaseCinemaProvider))

        provider = OtherCinemaProvider()
        oscc_info, oscc_provider = provider._resolve_provider("oscc")
        self.assertEqual(oscc_info["adapter"], "smt_legacy")
        self.assertIsInstance(oscc_provider, SmtLegacyProvider)

        namba_info, namba_provider = provider._resolve_provider("namba")
        self.assertEqual(namba_info["adapter"], "smt_legacy")
        self.assertIs(namba_provider, oscc_provider)

        cf_info, cf_provider = provider._resolve_provider("sapporo_cf")
        self.assertEqual(cf_info["adapter"], "cinema_frontier")
        self.assertIsInstance(cf_provider, CinemaFrontierProvider)

        m1_info, m1_provider = provider._resolve_provider("midland_sq")
        self.assertEqual(m1_info["adapter"], "smt_legacy")
        self.assertIs(m1_provider, oscc_provider)

        m2_info, m2_provider = provider._resolve_provider("midland_sq2")
        self.assertEqual(m2_info["adapter"], "smt_legacy")
        self.assertIs(m2_provider, oscc_provider)

        for os_tid in ("os_mint_kobe", "os_harborland"):
            os_info, os_provider = provider._resolve_provider(os_tid)
            self.assertEqual(os_info["adapter"], "oscinemas")
            self.assertIsInstance(os_provider, OsCinemasProvider)

        kino_info, kino_provider = provider._resolve_provider("theaterkino")
        self.assertEqual(kino_info["adapter"], "theaterkino")
        self.assertIsInstance(kino_provider, TheaterKinoProvider)

        for ct_tid in ("cinema_taiyo_obihiro", "cinema_taiyo_hakodate"):
            ct_info, ct_provider = provider._resolve_provider(ct_tid)
            self.assertEqual(ct_info["adapter"], "cineticket")
            self.assertIsInstance(ct_provider, CineticketProvider)

        iris_info, iris_provider = provider._resolve_provider("cinema_iris")
        self.assertEqual(iris_info["adapter"], "cinemairis")
        self.assertIsInstance(iris_provider, CinemaIrisProvider)

        taurus_info, taurus_provider = provider._resolve_provider("cinema_taurus")
        self.assertEqual(taurus_info["adapter"], "cinemataurus")
        self.assertIsInstance(taurus_provider, CinemaTaurusProvider)

        cts_info, cts_provider = provider._resolve_provider("new_chitose_airport")
        self.assertEqual(cts_info["adapter"], "smart_theater")
        self.assertIsInstance(cts_provider, SmartTheaterProvider)

        daikoku_info, daikoku_provider = provider._resolve_provider("urakawa_daikokuza")
        self.assertEqual(daikoku_info["adapter"], "image_schedule")
        self.assertIsInstance(daikoku_provider, ImageScheduleProvider)

        wakkanai_info, wakkanai_provider = provider._resolve_provider("tjoy_wakkanai")
        self.assertEqual(wakkanai_info["adapter"], "image_schedule")
        self.assertIsInstance(wakkanai_provider, ImageScheduleProvider)

        lcq_info, lcq_provider = provider._resolve_provider("le_cinema_quatre")
        self.assertEqual(lcq_info["adapter"], "lecinemaquatre")
        self.assertIsInstance(lcq_provider, LeCinemaQuatreProvider)

        amze_info, amze_provider = provider._resolve_provider("aomori_amze")
        self.assertEqual(amze_info["adapter"], "shochiku_amze")
        self.assertIsInstance(amze_provider, ShochikuAmzeProvider)

        dict_info, dict_provider = provider._resolve_provider("cinemadict")
        self.assertEqual(dict_info["adapter"], "cinemadict")
        self.assertIsInstance(dict_provider, CinemaDictProvider)

        cv8_info, cv8_provider = provider._resolve_provider("cinemavillage8")
        self.assertEqual(cv8_info["adapter"], "cinemavillage8")
        self.assertIsInstance(cv8_provider, CinemaVillage8Provider)

        chugeki_info, chugeki_provider = provider._resolve_provider("morioka_chugeki")
        self.assertEqual(chugeki_info["adapter"], "chugeki")
        self.assertIsInstance(chugeki_provider, ChugekiProvider)

        lumiere_info, lumiere_provider = provider._resolve_provider("morioka_lumiere")
        self.assertEqual(lumiere_info["adapter"], "morioka_lumiere")
        self.assertIsInstance(lumiere_provider, MoriokaLumiereProvider)

        for ol_tid in (
            "ichinoseki_cineplaza",
            "cinema_de_aeru",
            "onariza",
            "outcrop_cinema",
        ):
            ol_info, ol_provider = provider._resolve_provider(ol_tid)
            self.assertEqual(ol_info["adapter"], "official_link")
            self.assertIsInstance(ol_provider, OfficialLinkProvider)

        alve_info, alve_provider = provider._resolve_provider("alve_theater")
        self.assertEqual(alve_info["adapter"], "alve_theater")
        self.assertIsInstance(alve_provider, AlveTheaterProvider)

    def test_unsupported_adapter_raises_value_error(self):
        provider = OtherCinemaProvider()
        with patch.object(
            provider,
            "get_theater_info",
            return_value={"id": "unknown_mini", "adapter": "nonexistent_adapter"},
        ):
            with self.assertRaises(ValueError):
                provider.fetch_movies("unknown_mini", date(2026, 11, 22))
            with self.assertRaises(ValueError):
                provider.build_booking_url("unknown_mini", "ev1")
            with self.assertRaises(ValueError):
                provider.build_movie_info_url("unknown_mini", "/movie/1")
            with self.assertRaises(ValueError):
                provider.get_schedule_response("unknown_mini", date(2026, 11, 22))

    def test_base_provider_default_booking_url_for_non_booking_minitheater(self):
        class MiniTheaterProvider(BaseCinemaProvider):
            CHAIN_ID = "other"
            ADAPTER_ID = "mini_theater"

            def fetch_movies(self, theater_id, target_date):
                return [
                    MovieSchedule(
                        movie_id="mini_1",
                        movie_title="独立系上映作品",
                        screenings=[],
                        info_url=self.resolve_movie_info_url(theater_id, "/movies/mini_1"),
                    )
                ]

        class CustomResponseMiniProvider(MiniTheaterProvider):
            def get_schedule_response(self, theater_id, target_date):
                resp = super().get_schedule_response(theater_id, target_date)
                return TheaterScheduleResponse(
                    chain_id=resp.chain_id,
                    theater_id=resp.theater_id,
                    theater_name=f"{resp.theater_name}(カスタム)",
                    target_date=resp.target_date,
                    movies=resp.movies,
                )

        fake_theater = {
            "id": "sapporo_mini",
            "name": "札幌ミニシアター",
            "adapter": "mini_theater",
            "base_url": "https://www.cinemafrontier.net",
            "official_url": "https://www.cinemafrontier.net/cgi-bin/pc/index.cgi",
        }
        provider = OtherCinemaProvider(
            adapter_registry={"mini_theater": MiniTheaterProvider}
        )
        with patch.object(
            provider, "_load_theaters_master", return_value={"sapporo_mini": fake_theater}
        ):
            # 予約非対応ミニシアター向け Provider ではデフォルトが空文字を返すこと
            self.assertEqual(provider.build_booking_url("sapporo_mini", "ev1"), "")
            movies = provider.fetch_movies("sapporo_mini", date(2026, 11, 22))
            self.assertEqual(len(movies), 1)
            self.assertEqual(
                movies[0].info_url,
                "https://www.cinemafrontier.net/movies/mini_1",
            )
            self.assertEqual(
                provider.build_movie_info_url("sapporo_mini", "https://evil.example.com/x"),
                "https://www.cinemafrontier.net/cgi-bin/pc/index.cgi",
            )
            resp = provider.get_schedule_response("sapporo_mini", date(2026, 11, 22))
            self.assertEqual(resp.chain_id, "other")
            self.assertEqual(resp.theater_id, "sapporo_mini")
            self.assertEqual(resp.theater_name, "札幌ミニシアター")
            self.assertEqual(len(resp.movies), 1)

        custom_provider = OtherCinemaProvider(
            adapter_registry={"mini_theater": CustomResponseMiniProvider}
        )
        with patch.object(
            custom_provider,
            "_load_theaters_master",
            return_value={"sapporo_mini": fake_theater},
        ):
            custom_resp = custom_provider.get_schedule_response(
                "sapporo_mini", date(2026, 11, 22)
            )
            self.assertEqual(custom_resp.theater_name, "札幌ミニシアター(カスタム)")

    def test_package_reexports(self):
        import scraper.providers.other as other_pkg
        from scraper.providers.other.cinema_frontier import (
            parse_cinema_frontier_schedule_html as direct_cf_parse,
        )
        from scraper.providers.other.oscinemas import (
            parse_oscinemas_schedule_html as direct_os_parse,
        )
        from scraper.providers.other.smt_legacy import (
            parse_smt_legacy_schedule_html as direct_smt_parse,
        )
        from scraper.providers.other.theaterkino import (
            parse_theaterkino_schedule_html as direct_kino_parse,
        )
        from scraper.providers.other.cineticket import (
            parse_cineticket_schedule_html as direct_ct_parse,
        )
        from scraper.providers.other.cinemairis import (
            parse_cinemairis_schedule_html as direct_iris_parse,
        )
        from scraper.providers.other.cinemataurus import (
            parse_cinemataurus_schedule_html as direct_taurus_parse,
        )
        from scraper.providers.other.smart_theater import (
            parse_smart_theater_work_schedule as direct_smart_parse,
        )

        self.assertIs(other_pkg.parse_cinema_frontier_schedule_html, direct_cf_parse)
        self.assertIs(other_pkg.parse_oscinemas_schedule_html, direct_os_parse)
        self.assertIs(other_pkg.parse_smt_legacy_schedule_html, direct_smt_parse)
        self.assertIs(other_pkg.parse_theaterkino_schedule_html, direct_kino_parse)
        self.assertIs(other_pkg.parse_cineticket_schedule_html, direct_ct_parse)
        self.assertIs(other_pkg.parse_cinemairis_schedule_html, direct_iris_parse)
        self.assertIs(other_pkg.parse_cinemataurus_schedule_html, direct_taurus_parse)
        self.assertIs(other_pkg.parse_smart_theater_work_schedule, direct_smart_parse)
        for name in other_pkg.__all__:
            self.assertTrue(hasattr(other_pkg, name), f"Missing export: {name}")
        for removed in (
            "BaseOtherStrategy",
            "STRATEGY_REGISTRY",
            "SmtLegacyStrategy",
            "CinemaFrontierStrategy",
            "OsCinemasStrategy",
        ):
            self.assertFalse(hasattr(other_pkg, removed), f"Unexpected legacy export: {removed}")

    def test_other_helpers(self):
        self.assertEqual(
            clean_cinema_frontier_title("[字幕]アザー・マミー[R15+]<span>R15+</span>"),
            "[字幕]アザー・マミー[R15+]",
        )
        self.assertEqual(
            clean_cinema_frontier_title("呪いのスマホ（PG12）<span>PG12</span>"),
            "呪いのスマホ（PG12）",
        )
        self.assertEqual(normalize_cinema_frontier_screen_name("スクリーン０５"), "スクリーン5")
        self.assertEqual(normalize_cinema_frontier_screen_name("スクリーン１０"), "スクリーン10")

        self.assertEqual(map_smt_legacy_seat_status("01.png", "余裕あり"), SeatStatus.AVAILABLE)
        self.assertEqual(map_smt_legacy_seat_status("02.png", "残りわずか"), SeatStatus.FEW)
        self.assertEqual(map_smt_legacy_seat_status("03.png", "販売終了"), SeatStatus.UNSOLD)
        self.assertEqual(map_smt_legacy_seat_status("04.png", "販売前"), SeatStatus.UNSOLD)
        self.assertEqual(map_smt_legacy_seat_status("03.png", "満席"), SeatStatus.FULL)

        self.assertEqual(map_cinema_frontier_seat_status("item status1", "購入する"), SeatStatus.AVAILABLE)
        self.assertEqual(map_cinema_frontier_seat_status("item status2", "購入する"), SeatStatus.FEW)
        self.assertEqual(map_cinema_frontier_seat_status("item status3", "販売終了"), SeatStatus.UNSOLD)
        self.assertEqual(map_cinema_frontier_seat_status("item status4", "窓口販売のみ"), SeatStatus.UNSOLD)
        self.assertEqual(map_cinema_frontier_seat_status("item status3", "満席"), SeatStatus.FULL)

    def test_other_movie_info_urls(self):
        other = OtherCinemaProvider()
        self.assertEqual(
            other.build_movie_info_url(
                "oscc",
                "https://www.osakastationcitycinema.com/site/oscc/detail.html?cinemaid=A0004785",
            ),
            "https://www.osakastationcitycinema.com/site/oscc/detail.html?cinemaid=A0004785",
        )
        self.assertEqual(
            other.build_movie_info_url("namba", "https://evil.example.com/bad"),
            "https://www.parkscinema.com/site/namba/",
        )
        self.assertEqual(
            other.build_movie_info_url("sapporo_cf", "/cgi-bin/pc/ttl/det.cgi?ttc=55406"),
            "https://www.cinemafrontier.net/cgi-bin/pc/ttl/det.cgi?ttc=55406",
        )
        self.assertEqual(
            other.build_movie_info_url("sapporo_cf", "https://evil.example.com/bad"),
            "https://www.cinemafrontier.net/cgi-bin/pc/index.cgi",
        )
        self.assertEqual(
            other.build_movie_info_url("theaterkino", "https://www.theaterkino.net/?news=seisyun"),
            "https://www.theaterkino.net/?news=seisyun",
        )
        self.assertEqual(
            other.build_movie_info_url("theaterkino", "sakuhin.html#buryugeru"),
            "https://theaterkino.net/tt.html",
        )
        self.assertEqual(
            other.build_movie_info_url("theaterkino", "https://evil.example.com/bad"),
            "https://theaterkino.net/tt.html",
        )
        self.assertEqual(
            other.build_movie_info_url("cinema_taiyo_obihiro", None),
            "https://cinema-taiyo.com/obihiro/",
        )
        self.assertEqual(
            other.build_movie_info_url("cinema_taiyo_hakodate", "https://evil.example.com/bad"),
            "https://cinema-taiyo.com/hakodate/",
        )
        self.assertEqual(
            other.build_movie_info_url("cinema_iris", "/movie/見上げてごらん"),
            "https://www.cinemairis.com/movie/%E8%A6%8B%E4%B8%8A%E3%81%92%E3%81%A6%E3%81%94%E3%82%89%E3%82%93",
        )
        self.assertEqual(
            other.build_movie_info_url("cinema_iris", "https://evil.example.com/bad"),
            "https://www.cinemairis.com/schedule",
        )
        self.assertEqual(
            other.build_movie_info_url("cinema_taurus", "https://cinema-taurus.info/timetable/topic_d.php?id=631"),
            "https://cinema-taurus.info/timetable/topic_d.php?id=631",
        )
        self.assertEqual(
            other.build_movie_info_url("cinema_taurus", "https://evil.example.com/bad"),
            "https://cinema-taurus.info/",
        )
        self.assertEqual(
            other.build_movie_info_url(
                "new_chitose_airport",
                "/theaters/new-chitose-airport/movies/70/",
            ),
            "https://cts-theater.hokkaido-airports.com/theaters/new-chitose-airport/movies/70/",
        )
        self.assertEqual(
            other.build_movie_info_url("new_chitose_airport", "https://evil.example.com/bad"),
            "https://cts-theater.hokkaido-airports.com/theaters/new-chitose-airport/",
        )

    def test_parse_smt_legacy_schedule_html(self):
        oscc_html = """
        <div class="scheduleBox">
          <div class="MvTtl clearfix">
            <div class="MovieTitle1">
              <h2><a href="https://www.osakastationcitycinema.com/site/oscc/detail.html?cinemaid=T0032222&type=0100&screendate=20261122">テスト映画【Dolby Atmos】</a><span><img src="../../images/icon/txt04.gif" alt="NEW"></span></h2>
            </div>
            <div class="totalTime"><p>（本編：100分）</p></div>
          </div>
          <table>
            <tr>
              <th rowspan="100"><a href="https://www.osakastationcitycinema.com/site/oscc/detail.html?cinemaid=T0032222">img</a></th>
              <td>
                <p>スクリーン１</p>
                <table><tr><td><img src="../../images/icon/03.png" alt="販売終了"></td><td><span class="strong fontXL">9:10</span><br>～11:00</td></tr></table>
              </td>
              <td onclick="var win = window.open('https://ticket.osakastationcitycinema.com/ticket/f0100.do?th=1071&mo=49424&sd=20261122&pe=4&sc=11&fl=0', 'purchase');win.focus();">
                <p>スクリーン１１</p>
                <table><tr><td><img src="../../images/icon/02.png" alt="残りわずか"></td><td><span class="strong fontXL">13:30</span><br>～15:20</td></tr></table>
              </td>
              <td>&nbsp;</td>
            </tr>
          </table>
        </div>
        """
        provider = OtherCinemaProvider()
        movies = parse_smt_legacy_schedule_html(
            html=oscc_html,
            theater_id="oscc",
            base_url="https://www.osakastationcitycinema.com",
            ticket_host="ticket.osakastationcitycinema.com",
            booking_url_builder=provider.build_booking_url,
            info_url_builder=provider.build_movie_info_url,
        )
        self.assertEqual(len(movies), 1)
        m = movies[0]
        self.assertEqual(m.movie_id, "T0032222")
        self.assertEqual(len(m.screenings), 2)
        s0, s1 = m.screenings
        self.assertEqual(s0.screen_name, "スクリーン1")
        self.assertEqual(s0.start_time, "09:10")
        self.assertEqual(s0.end_time, "11:00")
        self.assertEqual(s0.seat_status, SeatStatus.UNSOLD)
        self.assertEqual(s0.booking_url, "")
        self.assertEqual(s0.tags, ["Dolby Atmos"])
        self.assertEqual(s1.screen_name, "スクリーン11")
        self.assertEqual(s1.seat_status, SeatStatus.FEW)
        self.assertEqual(
            s1.booking_url,
            "https://ticket.osakastationcitycinema.com/ticket/f0100.do?th=1071&mo=49424&sd=20261122&pe=4&sc=11&fl=0",
        )

        namba_html = """
        <div class="scheduleBox">
          <div class="MvTtl clearfix">
            <div class="MovieTitle1">
              <h2><a href="https://www.parkscinema.com/site/namba/detail.html?cinemaid=T0032379">テスト映画C</a></h2>
            </div>
          </div>
          <table>
            <tr>
              <th rowspan="100">img</th>
              <td onclick="var win = window.open('https://ticket.parkscinema.com/ticket/f0100.do?th=1070&mo=49440&sd=20261122&pe=4&sc=09&fl=0', 'purchase');">
                <p>シアター９</p>
                <table><tr><td><img src="../../images/icon/01.png" alt="余裕あり"></td><td><span>15:35</span>～17:40</td></tr></table>
              </td>
              <td>
                <p>シアター１</p>
                <table><tr><td><img src="../../images/icon/04.png" alt="販売前"></td><td><span>19:00</span>～21:05</td></tr></table>
              </td>
            </tr>
          </table>
        </div>
        """
        n_movies = parse_smt_legacy_schedule_html(
            html=namba_html,
            theater_id="namba",
            base_url="https://www.parkscinema.com",
            ticket_host="ticket.parkscinema.com",
            booking_url_builder=provider.build_booking_url,
            info_url_builder=provider.build_movie_info_url,
        )
        self.assertEqual(len(n_movies), 1)
        ns0, ns1 = n_movies[0].screenings
        self.assertEqual(ns0.screen_name, "シアター9")
        self.assertEqual(ns0.seat_status, SeatStatus.AVAILABLE)
        self.assertEqual(
            ns0.booking_url,
            "https://ticket.parkscinema.com/ticket/f0100.do?th=1070&mo=49440&sd=20261122&pe=4&sc=09&fl=0",
        )
        self.assertEqual(ns1.seat_status, SeatStatus.UNSOLD)
        self.assertEqual(ns1.booking_url, "")

        # 404時は空リスト
        http_404 = urllib.error.HTTPError(
            "https://www.osakastationcitycinema.com/404",
            404,
            "Not Found",
            {},
            io.BytesIO(b""),
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                self.assertEqual(provider.fetch_movies("oscc", date(2026, 12, 31)), [])
        finally:
            http_404.close()

    def test_parse_cinema_frontier_schedule_html(self):
        cf_html = """
        <div class="sc-item clearfix">
          <div class="sc-item-head clearfix">
            <h3 class="title">[字幕]テスト作品D[R15+]<span>R15+</span></h3>
            <h4 class="en-title">[Sub]Test Film D</h4>
            <a href="/cgi-bin/pc/ttl/det.cgi?ttc=55407" class="link">作品詳細</a>
          </div>
          <div class="sc-item-body clearfix">
            <div class="items clearfix">
              <div class="item status3">
                <p class="time">9:00<span>〜11:00</span></p>
                <p class="screen">スクリーン０５</p>
                <p class="status"><span class="icon"></span>販売終了</p>
              </div>
              <a href="https://www.cinemafrontier.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=55407&amp;tsc=1&amp;tssc=8&amp;ymd=2026-11-22&amp;cs=5" class="item status1">
                <p class="time">12:00<span>〜14:00</span></p>
                <p class="screen">スクリーン０８</p>
                <p class="status"><span class="icon"></span>購入する</p>
              </a>
              <a href="https://www.cinemafrontier.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=55407&amp;tsc=1&amp;tssc=7&amp;ymd=2026-11-22&amp;cs=4" class="item status2">
                <p class="time">15:45<span>〜17:45</span></p>
                <p class="screen">スクリーン０７</p>
                <p class="status"><span class="icon"></span>購入する</p>
              </a>
              <div class="item status4">
                <p class="time">19:00<span>〜21:00</span></p>
                <p class="screen">スクリーン０１</p>
                <p class="status"><span class="icon"></span>窓口販売のみ</p>
              </div>
            </div>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        movies = parse_cinema_frontier_schedule_html(
            html=cf_html,
            theater_id="sapporo_cf",
            booking_url_builder=provider.build_booking_url,
            info_url_builder=provider.build_movie_info_url,
        )
        self.assertEqual(len(movies), 1)
        m = movies[0]
        self.assertEqual(m.movie_id, "55407")
        self.assertEqual(m.movie_title, "[字幕]テスト作品D[R15+]")
        self.assertEqual(m.movie_title_en, "[Sub]Test Film D")
        self.assertEqual(
            m.info_url,
            "https://www.cinemafrontier.net/cgi-bin/pc/ttl/det.cgi?ttc=55407",
        )
        self.assertEqual(len(m.screenings), 4)

        s0, s1, s2, s3 = m.screenings
        self.assertEqual(s0.start_time, "09:00")
        self.assertEqual(s0.screen_name, "スクリーン5")
        self.assertEqual(s0.seat_status, SeatStatus.UNSOLD)
        self.assertEqual(s0.booking_url, "")
        self.assertEqual(s0.tags, [])

        self.assertEqual(s1.screen_name, "スクリーン8")
        self.assertEqual(s1.seat_status, SeatStatus.AVAILABLE)
        self.assertEqual(
            s1.booking_url,
            "https://www.cinemafrontier.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=55407&tsc=1&tssc=8&ymd=2026-11-22&cs=5",
        )

        self.assertEqual(s2.screen_name, "スクリーン7")
        self.assertEqual(s2.seat_status, SeatStatus.FEW)
        self.assertTrue(
            s2.booking_url.startswith(
                "https://www.cinemafrontier.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?"
            )
        )

        self.assertEqual(s3.screen_name, "スクリーン1")
        self.assertEqual(s3.seat_status, SeatStatus.UNSOLD)
        self.assertEqual(s3.booking_url, "")

        # 未公開日（sc-item 0件）時は空リスト
        empty_html = '<div class="contents"><h2 class="sc-head"><span>2026</span> 12/22 <span>(火)</span></h2></div>'
        self.assertEqual(
            parse_cinema_frontier_schedule_html(
                empty_html, "sapporo_cf", provider.build_booking_url
            ),
            [],
        )

        # status1 の <a class="item status1"> のみ1枠で sc-item-body 内に他の div.item が無いケース（ハイフン境界誤爆防止）
        single_a_html = """
        <div class="sc-item clearfix">
          <div class="sc-item-head clearfix">
            <h3 class="title">単独販売中テスト<span></span></h3>
            <a href="/cgi-bin/pc/ttl/det.cgi?ttc=55407" class="link">作品詳細</a>
          </div>
          <div class="sc-item-body clearfix">
            <div class="items clearfix">
              <a href="https://www.cinemafrontier.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=55407&amp;tsc=1&amp;tssc=8&amp;ymd=2026-11-22&amp;cs=5" class="item status1">
                <p class="time">16:00<span>〜19:15</span></p>
                <p class="screen">スクリーン０８</p>
                <p class="status"><span class="icon"></span>購入する</p>
              </a>
            </div>
          </div>
        </div>
        """
        single_movies = parse_cinema_frontier_schedule_html(
            html=single_a_html,
            theater_id="sapporo_cf",
            booking_url_builder=provider.build_booking_url,
            info_url_builder=provider.build_movie_info_url,
        )
        self.assertEqual(len(single_movies), 1)
        self.assertEqual(len(single_movies[0].screenings), 1)
        self.assertEqual(
            single_movies[0].screenings[0].booking_url,
            "https://www.cinemafrontier.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=55407&tsc=1&tssc=8&ymd=2026-11-22&cs=5",
        )

    def test_parse_midland_schedule_split_by_building(self):
        """ミッドランドスクエア シネマ(SC1〜7)とシネマ2(SC8〜14)の分離抽出と施設タグを検証"""
        provider = OtherCinemaProvider()
        midland_html = """
        <div class="scheduleBox">
          <div class="MvTtl clearfix">
            <div class="MovieTitle1">
              <h2>テスト作品E<span><img src="../images/icon/17.gif" alt="DOLBY CINEMA"></span></h2>
            </div>
            <div class="totalTime"><p>（本編：120分）</p></div>
          </div>
          <table>
            <tr>
              <td onclick="var win = window.open('https://ticket.midlandcinema.jp/ticket/f0100.do?th=0201&mo=1001&sd=20261123&pe=1&sc=05&fl=0', 'purchase');win.focus();">
                <p class="ScreenGroup1 ">Sc5　DolbyCinema</p>
                <table><tr><td><img src="../images/icon/01.png" alt="余裕あり"></td><td><span>10:30</span><br>～12:30</td></tr></table>
              </td>
              <td onclick="var win = window.open('https://ticket.midlandcinema.jp/ticket/f0100.do?th=0201&mo=1001&sd=20261123&pe=2&sc=08&fl=0', 'purchase');win.focus();">
                <p class="ScreenGroup2 ">スクリーン8【粋】鼓動　sound</p>
                <table><tr><td><img src="../images/icon/02.png" alt="残りわずか"></td><td><span>14:00</span><br>～16:00</td></tr></table>
              </td>
              <td>
                <p class="night2">スクリーン14</p>
                <table><tr><td><img src="../images/icon/03.png" alt="販売終了"></td><td><span>19:00</span><br>～21:00</td></tr></table>
              </td>
            </tr>
          </table>
        </div>
        """

        m1_movies = parse_smt_legacy_schedule_html(
            html=midland_html,
            theater_id="midland_sq",
            base_url="https://www.midland-sq-cinema.jp",
            ticket_host="ticket.midlandcinema.jp",
            booking_url_builder=provider.build_booking_url,
            info_url_builder=provider.build_movie_info_url,
            screen_min=1,
            screen_max=7,
        )
        self.assertEqual(len(m1_movies), 1)
        self.assertEqual(len(m1_movies[0].screenings), 1)
        s1 = m1_movies[0].screenings[0]
        self.assertEqual(s1.screen_name, "スクリーン5 Dolby Cinema")
        self.assertIn("Dolby Cinema", s1.tags)
        self.assertEqual(s1.seat_status, SeatStatus.AVAILABLE)
        self.assertEqual(
            s1.booking_url,
            "https://ticket.midlandcinema.jp/ticket/f0100.do?th=0201&mo=1001&sd=20261123&pe=1&sc=05&fl=0",
        )

        m2_movies = parse_smt_legacy_schedule_html(
            html=midland_html,
            theater_id="midland_sq2",
            base_url="https://www.midland-sq-cinema.jp",
            ticket_host="ticket.midlandcinema.jp",
            booking_url_builder=provider.build_booking_url,
            info_url_builder=provider.build_movie_info_url,
            screen_min=8,
            screen_max=14,
        )
        self.assertEqual(len(m2_movies), 1)
        self.assertEqual(len(m2_movies[0].screenings), 2)
        s2_a, s2_b = m2_movies[0].screenings
        self.assertEqual(s2_a.screen_name, "スクリーン8【粋】鼓動 sound")
        self.assertEqual(s2_a.seat_status, SeatStatus.FEW)
        self.assertEqual(
            s2_a.booking_url,
            "https://ticket.midlandcinema.jp/ticket/f0100.do?th=0201&mo=1001&sd=20261123&pe=2&sc=08&fl=0",
        )
        self.assertEqual(s2_b.screen_name, "スクリーン14")
        self.assertEqual(s2_b.seat_status, SeatStatus.UNSOLD)
        self.assertEqual(s2_b.booking_url, "")

        # fetch_movies のパス組み立て・building 分離（モック）
        mock_resp = unittest.mock.MagicMock()
        mock_resp.read.return_value = midland_html.encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False
        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
            fetched = provider.fetch_movies("midland_sq", date(2026, 11, 23))
            req_url = mock_open.call_args[0][0].full_url
            self.assertEqual(
                req_url,
                "https://ticket.midlandcinema.jp/schedule/schedule/pc/s0100_0201_20261123-1.html",
            )
            self.assertEqual(len(fetched), 1)
            self.assertEqual(len(fetched[0].screenings), 1)

    def test_parse_oscinemas_schedule_and_strategy(self):
        """OSシネマズのステータス判定・HTMLパース・予約/作品URL生成・POST EUC-JP取得を検証"""
        self.assertEqual(map_oscinemas_seat_status("item", ["icon", "circle"]), SeatStatus.AVAILABLE)
        self.assertEqual(map_oscinemas_seat_status("item", ["icon", "triangle"]), SeatStatus.FEW)
        self.assertEqual(map_oscinemas_seat_status("item status2", ["icon", "hyphen"]), SeatStatus.UNSOLD)
        self.assertEqual(map_oscinemas_seat_status("item status4", ["icon"]), SeatStatus.FULL)
        self.assertEqual(map_oscinemas_seat_status("item", ["icon", "cross"]), SeatStatus.FULL)
        self.assertEqual(map_oscinemas_seat_status("item", []), SeatStatus.UNKNOWN)

        provider = OtherCinemaProvider()
        os_html = """
        <div class="com-head1 clearfix"><h3>2026年11月23日 上映作品一覧</h3></div>
        <div class="com-item-select1 clearfix">
          <div class="head">
            <h3 class="title"><a href="/cgi-bin/pc/ttl/det.cgi?ttc=15917">OSテスト作品F【IMAX】</a></h3>
          </div>
          <div class="body">
            <div class="block1 acc-body-sp1">
              <a href="/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=15917&amp;tsc=21120&amp;tssc=279&amp;ymd=2026-11-23&amp;cs=1" class="item status2">
                <div class="ds">
                  <div class="time">09:20<span class="small">〜11:45</span></div>
                  <div class="screen">スクリーン９</div>
                </div>
                <div class="icons"><span class="icon hyphen"></span></div>
              </a>
              <a href="/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=15917&amp;tsc=21120&amp;tssc=279&amp;ymd=2026-11-23&amp;cs=4" class="item">
                <div class="ds">
                  <div class="time">14:10<span class="small">〜16:35</span></div>
                  <div class="screen">スクリーン９</div>
                </div>
                <div class="icons"><span class="icon circle"></span></div>
              </a>
              <a href="/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=15917&amp;tsc=21120&amp;tssc=279&amp;ymd=2026-11-23&amp;cs=7" class="item status3">
                <div class="ds">
                  <div class="time">20:00<span class="small">〜22:25</span></div>
                  <div class="screen">スクリーン９</div>
                </div>
                <div class="icons"><span class="icon triangle"></span><span class="icon moon"></span></div>
              </a>
            </div>
          </div>
        </div>
        """

        movies = parse_oscinemas_schedule_html(
            html=os_html,
            theater_id="os_harborland",
            booking_url_builder=provider.build_booking_url,
            info_url_builder=provider.build_movie_info_url,
        )
        self.assertEqual(len(movies), 1)
        m = movies[0]
        self.assertEqual(m.movie_id, "15917")
        self.assertEqual(m.movie_title, "OSテスト作品F【IMAX】")
        self.assertEqual(m.info_url, "https://www.oscinemas.net/cgi-bin/pc/ttl/det.cgi?ttc=15917")
        self.assertEqual(len(m.screenings), 3)

        s0, s1, s2 = m.screenings
        self.assertEqual(s0.start_time, "09:20")
        self.assertEqual(s0.screen_name, "スクリーン9")
        self.assertEqual(s0.seat_status, SeatStatus.UNSOLD)
        self.assertEqual(s0.booking_url, "")
        self.assertIn("IMAX", s0.tags)

        self.assertEqual(s1.seat_status, SeatStatus.AVAILABLE)
        self.assertEqual(
            s1.booking_url,
            "https://www.oscinemas.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=15917&tsc=21120&tssc=279&ymd=2026-11-23&cs=4",
        )
        self.assertEqual(s2.seat_status, SeatStatus.FEW)
        self.assertTrue(s2.booking_url.startswith("https://www.oscinemas.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?"))

        # POST + EUC-JP デコード検証
        mock_resp = unittest.mock.MagicMock()
        mock_resp.read.return_value = os_html.encode("euc-jp")
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False
        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
            fetched = provider.fetch_movies("os_mint_kobe", date(2026, 11, 23))
            req_obj = mock_open.call_args[0][0]
            self.assertEqual(req_obj.full_url, "https://www.oscinemas.net/cgi-bin/api/get-top-schedule.cgi")
            self.assertEqual(req_obj.data, b"site_c=21080&target_ymd=2026-11-23")
            self.assertEqual(len(fetched), 1)

        # 404時は空リスト
        http_404 = urllib.error.HTTPError(
            "https://www.oscinemas.net/404", 404, "Not Found", {}, io.BytesIO(b"")
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                self.assertEqual(provider.fetch_movies("os_harborland", date(2026, 12, 31)), [])
        finally:
            http_404.close()

    def test_parse_theaterkino_period_and_year_rollover(self):
        html_nov = '<div id="days"><h2>11/21(土)～11/27(金)</h2></div>'
        self.assertEqual(
            parse_theaterkino_period(html_nov, date(2026, 11, 24)),
            (date(2026, 11, 21), date(2026, 11, 27)),
        )

        html_year_end = '<div id="days"><h2>１２/２６(土)～１/１(金)</h2></div>'
        self.assertEqual(
            parse_theaterkino_period(html_year_end, date(2026, 12, 28)),
            (date(2026, 12, 26), date(2027, 1, 1)),
        )
        self.assertEqual(
            parse_theaterkino_period(html_year_end, date(2027, 1, 1)),
            (date(2026, 12, 26), date(2027, 1, 1)),
        )
        self.assertIsNone(parse_theaterkino_period("<html><body>no days</body></html>", date(2026, 11, 24)))

    def test_expand_theaterkino_dates(self):
        self.assertEqual(
            expand_theaterkino_dates("11/21(土)・24(火)～27(金)", date(2026, 11, 21), date(2026, 11, 27)),
            {
                date(2026, 11, 21),
                date(2026, 11, 24),
                date(2026, 11, 25),
                date(2026, 11, 26),
                date(2026, 11, 27),
            },
        )
        self.assertEqual(
            expand_theaterkino_dates("11/28(土)～12/1(火)・3(木)", date(2026, 11, 28), date(2026, 12, 4)),
            {
                date(2026, 11, 28),
                date(2026, 11, 29),
                date(2026, 11, 30),
                date(2026, 12, 1),
                date(2026, 12, 3),
            },
        )
        self.assertEqual(
            expand_theaterkino_dates("11/23(月・祝)", date(2026, 11, 21), date(2026, 11, 27)),
            {date(2026, 11, 23)},
        )

    def test_parse_theaterkino_schedule_html_patterns(self):
        provider = OtherCinemaProvider()
        kino_html = """
        <div id="mainl">
          <div id="days"><h2>11/21(土)～11/27(金)</h2></div>

          <div id="sakuhin">
            <div id="sakuhinphoto"><a href="sakuhin.html#buryugeru"><img src="2026/a.jpg"></a></div>
            <div id="sakuhintxt">
              <p class="ttl">■毎日共通作品</p>
              <table width="100%">
                <tr><td width="100%" class="start">9:20</td></tr>
                <tr><td class="end">(終11:04)</td></tr>
              </table>
            </div>
          </div>

          <div id="sakuhin">
            <div id="sakuhinphoto"><a href="sakuhin.html#buryugeru"><img src="2026/b.jpg"></a></div>
            <div id="sakuhintxt">
              <p class="ttl">■複数枠・日付指定作品</p>
              <table width="100%">
                <tr>
                  <td rowspan="2" class="start">11/21(土)・24(火)～27(金)</td>
                  <td class="start">9:20</td>
                  <td class="start">17:50</td>
                </tr>
                <tr>
                  <td>(終11:19)</td>
                  <td>(終19:45/予告2分)</td>
                </tr>
              </table>
              <table width="100%">
                <tr>
                  <td rowspan="2" class="start">11/23(月・祝)</td>
                  <td class="start">上映なし</td>
                </tr>
                <tr>
                  <td>----</td>
                </tr>
              </table>
            </div>
          </div>

          <div id="sakuhin">
            <div id="sakuhinphoto"><a href="sakuhin.html#buryugeru"><img src="2026/c.jpg"></a></div>
            <div id="sakuhintxt">
              <p class="ttl">■＜11/23(月・祝)＞<br>『特別上映作品』</p>
              <table width="100%">
                <tr>
                  <td rowspan="2" class="start">11/23(月・祝)</td>
                  <td class="start">15:50</td>
                </tr>
                <tr>
                  <td>(上映＆トーク終了18:10/予告なし)</td>
                </tr>
              </table>
              <p><a href="https://www.theaterkino.net/?news=seisyun">&gt;&gt;詳細</a></p>
            </div>
          </div>

          <div id="sakuhin">
            <div id="sakuhinphoto"><a href="sakuhin.html#buryugeru"><img src="2026/d.jpg"></a></div>
            <div id="sakuhintxt">
              <p class="ttl">■特集上映</p>
              <table width="100%">
                <tr>
                  <td rowspan="2" class="start">11/24(火)</td>
                  <td rowspan="2" class="start">『パターソン』</td>
                  <td class="start">19:25</td>
                </tr>
                <tr>
                  <td>(本編・Q＆A終了21:29/予告2分)</td>
                </tr>
                <tr>
                  <td rowspan="2" class="start">11/23(月)</td>
                  <td rowspan="2" class="start">上映なし</td>
                  <td class="start">----</td>
                </tr>
                <tr>
                  <td>----</td>
                </tr>
              </table>
              <p><a href="https://www.theaterkino.net/?news=at_the_bench>&gt;&gt;詳細</a></p>
            </div>
          </div>
        </div>
        """

        movies_24 = parse_theaterkino_schedule_html(
            html=kino_html,
            target_date=date(2026, 11, 24),
            theater_id="theaterkino",
            info_url_builder=provider.build_movie_info_url,
        )
        titles_24 = [m.movie_title for m in movies_24]
        self.assertEqual(
            titles_24,
            ["毎日共通作品", "複数枠・日付指定作品", "特集上映 『パターソン』"],
        )

        multi = movies_24[1]
        self.assertEqual(multi.info_url, "https://theaterkino.net/tt.html")
        self.assertEqual([(s.start_time, s.end_time) for s in multi.screenings], [("09:20", "11:19"), ("17:50", "19:45")])
        for s in multi.screenings:
            self.assertEqual(s.screen_name, "スクリーン未定")
            self.assertEqual(s.seat_status, SeatStatus.UNKNOWN)
            self.assertEqual(s.booking_url, "")

        # 閉じクォート欠損のリンクも抽出できること
        tokushu = movies_24[2]
        self.assertEqual(tokushu.info_url, "https://www.theaterkino.net/?news=at_the_bench")
        self.assertEqual(tokushu.screenings[0].end_time, "21:29")

        # 11/23 は「複数枠・日付指定作品」(上映なし) と「特集上映」(上映なし) が除外され、特別上映が含まれること
        movies_23 = parse_theaterkino_schedule_html(
            html=kino_html,
            target_date=date(2026, 11, 23),
            theater_id="theaterkino",
            info_url_builder=provider.build_movie_info_url,
        )
        self.assertEqual(
            [m.movie_title for m in movies_23],
            ["毎日共通作品", "＜11/23(月・祝)＞ 『特別上映作品』"],
        )
        self.assertEqual(movies_23[1].info_url, "https://www.theaterkino.net/?news=seisyun")
        self.assertEqual(movies_23[1].screenings[0].end_time, "18:10")

        # 期間外の日付では空リスト
        self.assertEqual(
            parse_theaterkino_schedule_html(
                html=kino_html,
                target_date=date(2026, 11, 28),
                theater_id="theaterkino",
            ),
            [],
        )

    def test_theaterkino_info_url_resolution(self):
        other = OtherCinemaProvider()
        self.assertEqual(other.build_booking_url("theaterkino", "ev1"), "")
        self.assertEqual(
            other.build_movie_info_url("theaterkino", None),
            "https://theaterkino.net/tt.html",
        )
        self.assertEqual(
            other.build_movie_info_url("theaterkino", "/sakuhin.html"),
            "https://theaterkino.net/sakuhin.html",
        )
        self.assertEqual(
            other.build_movie_info_url("theaterkino", "https://www.theaterkino.net/?post_type=advance"),
            "https://www.theaterkino.net/?post_type=advance",
        )

    def test_theaterkino_fetch_movies_fallback_and_404(self):
        provider = OtherCinemaProvider()
        tt_a = '<div id="days"><h2>11/21(土)～11/27(金)</h2></div><div id="sakuhin"><p class="ttl">■今週作品</p><table><tr><td class="start">10:00</td></tr><tr><td>(終11:30)</td></tr></table></div>'
        tt_b = '<div id="days"><h2>11/14(土)～11/20(金)</h2></div><div id="sakuhin"><p class="ttl">■前週作品</p><table><tr><td class="start">12:00</td></tr><tr><td>(終13:40)</td></tr></table></div>'

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        # ttA.html が対象日付に一致したら ttB.html を取得せず即返すこと
        with patch("urllib.request.urlopen", side_effect=[make_resp(tt_a)]) as mock_open:
            movies = provider.fetch_movies("theaterkino", date(2026, 11, 24))
            self.assertEqual(mock_open.call_count, 1)
            self.assertEqual(mock_open.call_args[0][0].full_url, "https://theaterkino.net/ttA.html")
            self.assertEqual([m.movie_title for m in movies], ["今週作品"])

        # ttA.html が別期間なら ttB.html を取得して返すこと
        with patch("urllib.request.urlopen", side_effect=[make_resp(tt_a), make_resp(tt_b)]) as mock_open:
            movies = provider.fetch_movies("theaterkino", date(2026, 11, 18))
            self.assertEqual(mock_open.call_count, 2)
            self.assertEqual(
                [c[0][0].full_url for c in mock_open.call_args_list],
                ["https://theaterkino.net/ttA.html", "https://theaterkino.net/ttB.html"],
            )
            self.assertEqual([m.movie_title for m in movies], ["前週作品"])

        # 404 や期間外日付時は空リスト
        http_404 = urllib.error.HTTPError(
            "https://theaterkino.net/ttA.html", 404, "Not Found", {}, io.BytesIO(b"")
        )
        try:
            with patch("urllib.request.urlopen", side_effect=[http_404, make_resp(tt_b)]):
                self.assertEqual(provider.fetch_movies("theaterkino", date(2026, 12, 31)), [])
        finally:
            http_404.close()

    def test_cineticket_status_and_screen_normalization(self):
        self.assertEqual(normalize_cineticket_screen_name("シアター１"), "シアター1")
        self.assertEqual(normalize_cineticket_screen_name("シネマ３"), "シネマ3")
        self.assertEqual(normalize_cineticket_screen_name("  "), "スクリーン未定")

        self.assertEqual(map_cineticket_seat_status(None), (SeatStatus.UNKNOWN, False))
        self.assertEqual(
            map_cineticket_seat_status({"in_time": "", "is_not_sell": "1"}),
            (SeatStatus.UNSOLD, False),
        )
        self.assertEqual(
            map_cineticket_seat_status({"in_time": "1", "is_empty": "1"}),
            (SeatStatus.FULL, False),
        )
        self.assertEqual(
            map_cineticket_seat_status({"in_time": "1", "is_few": "1", "is_window": ""}),
            (SeatStatus.FEW, True),
        )
        self.assertEqual(
            map_cineticket_seat_status({"in_time": "1", "is_window": "1"}),
            (SeatStatus.AVAILABLE, False),
        )
        self.assertEqual(
            map_cineticket_seat_status({"in_time": "1", "is_member_only": 1}),
            (SeatStatus.AVAILABLE, True),
        )
        self.assertEqual(
            map_cineticket_seat_status({"in_time": "1", "is_not_sell": "1"}),
            (SeatStatus.UNSOLD, False),
        )

    def test_parse_cineticket_schedule_html(self):
        provider = OtherCinemaProvider()
        sample_html = """
        <div class="hidden" id="dateJouei20261201">
          <div class="panel panel-default movie-panel">
            <div class="panel-heading">
              <div class="title-jp">テスト作品B</div>
              <div class="title-eng">Test Movie B</div>
              <div class="title-biko">IMAX特別上映</div>
            </div>
            <div class="panel-collapse collapse in">
              <div class="row movie-schedule-list">
                <div class="col-md-2">
                  <div class="movie-schedule" data-screen="10" data-date="20261201" data-title-full="209-0" data-start="1740">
                    <div class="row movie-schedule-content">
                      <span class="movie-schedule-begin">17:40</span>
                      <span class="movie-schedule-end">～19:50</span>
                      <span class="screen-name">シアター１</span>
                    </div>
                  </div>
                </div>
                <div class="col-md-2">
                  <div class="movie-schedule" data-screen="20" data-date="20261201" data-title-full="209-0" data-start="1125">
                    <div class="row movie-schedule-content">
                      <span class="movie-schedule-begin">11:25</span>
                      <span class="movie-schedule-end">～13:35</span>
                      <span class="screen-name">シアター２</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <div class="panel panel-default movie-panel">
            <div class="panel-heading">
              <div class="title-jp">テスト作品A</div>
              <div class="title-eng">&nbsp;</div>
              <div class="title-biko"></div>
            </div>
            <div class="panel-collapse collapse in">
              <div class="row movie-schedule-list">
                <div class="col-md-2">
                  <div class="movie-schedule" data-screen="30" data-date="20261201" data-title-full="201-0" data-start="0840">
                    <div class="row movie-schedule-content">
                      <span class="movie-schedule-begin">08:40</span>
                      <span class="movie-schedule-end">～10:40</span>
                      <span class="screen-name">シアター３</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
        """
        avail = [
            {
                "screen_code": 10,
                "date_jouei": "20261201",
                "title_full": "209-0",
                "time_begin": "1740",
                "in_time": "1",
                "is_empty": "",
                "is_few": "",
                "is_not_sell": "",
                "is_window": "",
                "is_member_only": 0,
            },
            {
                "screen_code": 20,
                "date_jouei": "20261201",
                "title_full": "209-0",
                "time_begin": "1125",
                "in_time": "1",
                "is_empty": "",
                "is_few": "1",
                "is_not_sell": "",
                "is_window": "1",
                "is_member_only": 0,
            },
            {
                "screen_code": 30,
                "date_jouei": "20261201",
                "title_full": "201-0",
                "time_begin": "0840",
                "in_time": "",
                "is_empty": "",
                "is_few": "",
                "is_not_sell": "1",
                "is_window": "",
                "is_member_only": "",
            },
        ]

        movies = parse_cineticket_schedule_html(
            html=sample_html,
            target_date=date(2026, 12, 1),
            theater_id="cinema_taiyo_obihiro",
            availability_items=avail,
            booking_url_builder=provider.build_booking_url,
            info_url="https://cinema-taiyo.com/obihiro/",
        )
        self.assertEqual([m.movie_title for m in movies], ["テスト作品A", "テスト作品B"])

        m_a, m_b = movies
        self.assertIsNone(m_a.movie_title_en)
        self.assertEqual(m_a.movie_id, "201-0")
        self.assertEqual(m_a.screenings[0].screen_name, "シアター3")
        self.assertEqual(m_a.screenings[0].seat_status, SeatStatus.UNSOLD)
        self.assertEqual(m_a.screenings[0].booking_url, "")

        self.assertEqual(m_b.movie_title_en, "Test Movie B")
        self.assertEqual(m_b.info_url, "https://cinema-taiyo.com/obihiro/")
        self.assertEqual([(s.start_time, s.screen_name) for s in m_b.screenings], [("11:25", "シアター2"), ("17:40", "シアター1")])
        s_win, s_avail = m_b.screenings
        self.assertEqual(s_win.seat_status, SeatStatus.FEW)
        self.assertEqual(s_win.booking_url, "")
        self.assertEqual(s_avail.seat_status, SeatStatus.AVAILABLE)
        self.assertEqual(
            s_avail.booking_url,
            "https://taiyo.cineticket.jp/oh/theater/obihiro/screen/10/select_seat_pre?date=20261201&title=209-0&start=1740&early=0",
        )
        self.assertIn("IMAX", s_avail.tags)

    def test_cineticket_fetch_movies_and_errors(self):
        provider = OtherCinemaProvider()
        hako_html = """
        <div id="dateJouei20261201">
          <div class="panel movie-panel">
            <div class="title-jp">函館テスト</div>
            <div class="title-eng"></div>
            <div class="title-biko"></div>
            <div class="movie-schedule" data-screen="20" data-date="20261201" data-title-full="179-0" data-start="1810">
              <span class="movie-schedule-begin">18:10</span>
              <span class="movie-schedule-end">～20:15</span>
              <span class="screen-name">シネマ２</span>
            </div>
          </div>
        </div>
        """
        avail_json = '{"has_error": 0, "contents": [{"screen_code": 20, "date_jouei": "20261201", "title_full": "179-0", "time_begin": "1810", "in_time": "1", "is_empty": "", "is_few": "", "is_not_sell": "", "is_window": ""}]}'

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        with patch("urllib.request.urlopen", side_effect=[make_resp(hako_html), make_resp(avail_json)]) as mock_open:
            movies = provider.fetch_movies("cinema_taiyo_hakodate", date(2026, 12, 1))
            self.assertEqual(mock_open.call_count, 2)
            self.assertEqual(
                [c[0][0].full_url for c in mock_open.call_args_list],
                [
                    "https://taiyo.cineticket.jp/hd/theater/hakodate/schedule",
                    "https://taiyo.cineticket.jp/hd/theater/hakodate/schedule_check_available?selected_date=20261201",
                ],
            )
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].screenings[0].screen_name, "シネマ2")
            self.assertEqual(movies[0].screenings[0].seat_status, SeatStatus.AVAILABLE)
            self.assertEqual(
                movies[0].screenings[0].booking_url,
                "https://taiyo.cineticket.jp/hd/theater/hakodate/screen/20/select_seat_pre?date=20261201&title=179-0&start=1810&early=0",
            )

        # 対象日ブロックが無い場合は API を呼ばずに空リスト
        with patch("urllib.request.urlopen", side_effect=[make_resp(hako_html)]) as mock_open:
            self.assertEqual(provider.fetch_movies("cinema_taiyo_hakodate", date(2026, 12, 20)), [])
            self.assertEqual(mock_open.call_count, 1)

        # 空席 API 失敗時は UNKNOWN フォールバックで上映時間は取得できること
        with patch("urllib.request.urlopen", side_effect=[make_resp(hako_html), make_resp("not-json")]):
            fallback_movies = provider.fetch_movies("cinema_taiyo_hakodate", date(2026, 12, 1))
            self.assertEqual(len(fallback_movies), 1)
            self.assertEqual(fallback_movies[0].screenings[0].seat_status, SeatStatus.UNKNOWN)
            self.assertEqual(fallback_movies[0].screenings[0].booking_url, "")

        # 404時は空リスト
        http_404 = urllib.error.HTTPError(
            "https://taiyo.cineticket.jp/oh/theater/obihiro/schedule", 404, "Not Found", {}, io.BytesIO(b"")
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                self.assertEqual(provider.fetch_movies("cinema_taiyo_obihiro", date(2026, 12, 1)), [])
        finally:
            http_404.close()

    def test_cinemairis_url_safety_and_period(self):
        other = OtherCinemaProvider()
        self.assertEqual(other.build_booking_url("cinema_iris", "ev1"), "")
        self.assertEqual(
            other.build_movie_info_url("cinema_iris", "/movie/眺めのいい部屋-4k"),
            "https://www.cinemairis.com/movie/%E7%9C%BA%E3%82%81%E3%81%AE%E3%81%84%E3%81%84%E9%83%A8%E5%B1%8B-4k",
        )
        self.assertEqual(
            other.build_movie_info_url("cinema_iris", "/schedule/../etc/passwd"),
            "https://www.cinemairis.com/schedule",
        )
        self.assertEqual(
            other.build_movie_info_url("cinema_iris", "javascript:alert(1)"),
            "https://www.cinemairis.com/schedule",
        )

        self.assertEqual(
            parse_cinemairis_period("11/27(金)～12/3(木)", date(2026, 12, 1)),
            (date(2026, 11, 27), date(2026, 12, 3)),
        )
        self.assertEqual(
            parse_cinemairis_period("12/26(金)～1/1(木)", date(2026, 12, 28)),
            (date(2026, 12, 26), date(2027, 1, 1)),
        )
        self.assertEqual(
            parse_cinemairis_period("12/26(金)～1/1(木)", date(2027, 1, 1)),
            (date(2026, 12, 26), date(2027, 1, 1)),
        )

    def test_parse_cinemairis_schedule_index_and_html(self):
        provider = OtherCinemaProvider()
        index_html = """
        <div role="main">
          <a href="/schedule/1127金123木">11/27(金)～12/3(木)</a>
          <a href="/schedule/次の火曜日にスケジュール確定">12/4(金)～12/10(木)</a>
          <a href="/theater-guide">劇場案内</a>
        </div>
        """
        entries = parse_cinemairis_schedule_index(index_html, date(2026, 12, 1))
        self.assertEqual(
            entries,
            [
                (date(2026, 11, 27), date(2026, 12, 3), "/schedule/1127金123木"),
                (date(2026, 12, 4), date(2026, 12, 10), "/schedule/次の火曜日にスケジュール確定"),
            ],
        )

        sub_html = """
        <div role="main">
          <section><h2><a href="#h1"></a>11/27(金)～12/3(木)</h2></section>
          <section>
            <h3><a href="#h2"><svg></svg></a>眺めのいい部屋 4K ※R15+</h3>
            <p>11/27(金)～12/3(木)</p>
            <p>9:00～11:00 ※朝割1400円</p>
            <p>上映時間：117分</p>
            <p><a href="/movie/眺めのいい部屋-4k">作品情報</a></p>
          </section>
          <section>
            <h3><a href="#h3"></a>RYUJI 竜二 ※PG12</h3>
            <p>11/27(金)～12/3(木)</p>
            <p>12:55～14:30</p>
            <p>19:30～21:05 ※29(日)上映なし</p>
            <p><a href="/movie/ryuji-竜二">作品情報</a></p>
          </section>
        </div>
        """

        movies_sun = parse_cinemairis_schedule_html(
            html=sub_html,
            target_date=date(2026, 11, 29),
            theater_id="cinema_iris",
            info_url_builder=provider.build_movie_info_url,
        )
        self.assertEqual([m.movie_title for m in movies_sun], ["眺めのいい部屋 4K ※R15+", "RYUJI 竜二 ※PG12"])
        self.assertEqual(
            movies_sun[0].info_url,
            "https://www.cinemairis.com/movie/%E7%9C%BA%E3%82%81%E3%81%AE%E3%81%84%E3%81%84%E9%83%A8%E5%B1%8B-4k",
        )
        self.assertEqual([(s.start_time, s.end_time) for s in movies_sun[1].screenings], [("12:55", "14:30")])
        self.assertEqual(movies_sun[0].screenings[0].screen_name, "スクリーン1")
        self.assertEqual(movies_sun[0].screenings[0].seat_status, SeatStatus.UNKNOWN)
        self.assertEqual(movies_sun[0].screenings[0].booking_url, "")

        movies_tue = parse_cinemairis_schedule_html(
            html=sub_html,
            target_date=date(2026, 12, 1),
            theater_id="cinema_iris",
            info_url_builder=provider.build_movie_info_url,
        )
        self.assertEqual(
            [(s.start_time, s.end_time) for s in movies_tue[1].screenings],
            [("12:55", "14:30"), ("19:30", "21:05")],
        )

        # 未確定週ページは空リスト
        unconfirmed_html = '<div role="main"><section><p>スケジュールは、次の火曜日夜に更新予定です</p></section></div>'
        self.assertEqual(
            parse_cinemairis_schedule_html(unconfirmed_html, date(2026, 12, 5), "cinema_iris"),
            [],
        )

    def test_cinemairis_fetch_movies_and_404(self):
        provider = OtherCinemaProvider()
        index_html = '<div role="main"><a href="/schedule/1127金123木">11/27(金)～12/3(木)</a></div>'
        sub_html = """
        <div role="main">
          <section><h2>11/27(金)～12/3(木)</h2></section>
          <section>
            <h3>見上げてごらん</h3>
            <p>11/27(金)～12/3(木)</p>
            <p>11:00～12:55</p>
            <p><a href="/movie/見上げてごらん">作品情報</a></p>
          </section>
        </div>
        """

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        with patch("urllib.request.urlopen", side_effect=[make_resp(index_html), make_resp(sub_html)]) as mock_open:
            movies = provider.fetch_movies("cinema_iris", date(2026, 12, 1))
            self.assertEqual(mock_open.call_count, 2)
            self.assertEqual(
                [c[0][0].full_url for c in mock_open.call_args_list],
                [
                    "https://www.cinemairis.com/schedule",
                    "https://www.cinemairis.com/schedule/1127%E9%87%91123%E6%9C%A8",
                ],
            )
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "見上げてごらん")

        # 対象日不在時はサブページ取得せず空リスト
        with patch("urllib.request.urlopen", side_effect=[make_resp(index_html)]) as mock_open:
            self.assertEqual(provider.fetch_movies("cinema_iris", date(2026, 12, 20)), [])
            self.assertEqual(mock_open.call_count, 1)

        http_404 = urllib.error.HTTPError(
            "https://www.cinemairis.com/schedule", 404, "Not Found", {}, io.BytesIO(b"")
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                self.assertEqual(provider.fetch_movies("cinema_iris", date(2026, 12, 1)), [])
        finally:
            http_404.close()

    def test_cinemataurus_period_and_index(self):
        self.assertEqual(
            parse_cinemataurus_period("１１月２８日(土)～１２月４日(金)", date(2026, 12, 1)),
            (date(2026, 11, 28), date(2026, 12, 4)),
        )
        self.assertEqual(
            parse_cinemataurus_period("１２月２６日(土)～１月１日(金)", date(2026, 12, 30)),
            (date(2026, 12, 26), date(2027, 1, 1)),
        )
        index_html = """
        <ul id="newsList">
          <li><span class="title"><a href="./timetable/topic_d.php?id=631">１１月２８日(土)～１２月４日(金)</a></span></li>
          <li><span class="title"><a href="./timetable/topic_d.php?id=630">１１月２１日(土)～１１月２７日(金)</a></span></li>
        </ul>
        """
        self.assertEqual(
            parse_cinemataurus_index(index_html, date(2026, 12, 1)),
            [
                (date(2026, 11, 28), date(2026, 12, 4), "631"),
                (date(2026, 11, 21), date(2026, 11, 27), "630"),
            ],
        )

    def test_parse_cinemataurus_schedule_html_patterns(self):
        html_631 = """
        <h2>１１月２８日(土)～１２月４日(金)</h2>
        <div id="detail">
          <div class="detailText">
            <p>　＊１１月２８日(土)～１２月４日(金)タイムスケジュール</p>
            <p>　★＊「京都ALS患者嘱託殺人事件」【日本語字幕版上映】　１２月１１日(金)までの上映です。</p>
            <p>　　９：００～１０：４０　　１６：３０～１８：１０</p>
            <p>　＊(注)今週は１１月３０日(月)が休館日となります。</p>
            <p>　★「限定イベント作品」　１１月２９日(日)までの上映となります。</p>
            <p>　　１３：００～１４：３２</p>
            <p>　★「日付切替作品」　１２月４日(金)までの上映です。</p>
            <p>　＊１１月２８日(土)～２９日(日))　１４：３５～１６：２７</p>
            <p>　＊１２月１日(火)～４日(金)　１４：３５～１６：２７　　１８：１５～１９：４７</p>
          </div>
        </div>
        """
        # 休館日 11/30 は全件空リスト
        self.assertEqual(
            parse_cinemataurus_schedule_html(html_631, date(2026, 11, 30), "cinema_taurus"),
            [],
        )

        # 11/29 は限定イベント作品が含まれ、日付切替作品は1回のみ
        m_29 = parse_cinemataurus_schedule_html(
            html_631,
            date(2026, 11, 29),
            "cinema_taurus",
            info_url="https://cinema-taurus.info/timetable/topic_d.php?id=631",
        )
        self.assertEqual(
            [m.movie_title for m in m_29],
            ["京都ALS患者嘱託殺人事件", "限定イベント作品", "日付切替作品"],
        )
        self.assertEqual([(s.start_time, s.end_time) for s in m_29[0].screenings], [("09:00", "10:40"), ("16:30", "18:10")])
        self.assertEqual([(s.start_time, s.end_time) for s in m_29[2].screenings], [("14:35", "16:27")])

        # 12/1 は途中終了の限定イベント作品が除外され、日付切替作品が2回になること
        m_01 = parse_cinemataurus_schedule_html(html_631, date(2026, 12, 1), "cinema_taurus")
        self.assertEqual([m.movie_title for m in m_01], ["京都ALS患者嘱託殺人事件", "日付切替作品"])
        self.assertEqual(
            [(s.start_time, s.end_time) for s in m_01[1].screenings],
            [("14:35", "16:27"), ("18:15", "19:47")],
        )
        for s in m_01[0].screenings:
            self.assertEqual(s.screen_name, "スクリーン1")
            self.assertEqual(s.seat_status, SeatStatus.UNKNOWN)
            self.assertEqual(s.booking_url, "")

    def test_cinemataurus_fetch_movies_and_404(self):
        provider = OtherCinemaProvider()
        self.assertEqual(provider.build_booking_url("cinema_taurus", "ev1"), "")

        index_html = '<ul id="newsList"><li><a href="./timetable/topic_d.php?id=631">１１月２８日(土)～１２月４日(金)</a></li></ul>'
        detail_html = """
        <h2>１１月２８日(土)～１２月４日(金)</h2>
        <div class="detailText">
          <p>☆「見上げてごらん」　１２月４日(金)までの上映です。</p>
          <p>１４：３５～１６：２７</p>
        </div>
        """

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        with patch("urllib.request.urlopen", side_effect=[make_resp(index_html), make_resp(detail_html)]) as mock_open:
            movies = provider.fetch_movies("cinema_taurus", date(2026, 12, 1))
            self.assertEqual(mock_open.call_count, 2)
            self.assertEqual(
                [c[0][0].full_url for c in mock_open.call_args_list],
                [
                    "https://cinema-taurus.info/timeiframe.php",
                    "https://cinema-taurus.info/timetable/topic_d.php?id=631",
                ],
            )
            self.assertEqual([m.movie_title for m in movies], ["見上げてごらん"])
            self.assertEqual(movies[0].info_url, "https://cinema-taurus.info/timetable/topic_d.php?id=631")

        # 期間外日付は detail を取得せず空リスト
        with patch("urllib.request.urlopen", side_effect=[make_resp(index_html)]) as mock_open:
            self.assertEqual(provider.fetch_movies("cinema_taurus", date(2026, 12, 20)), [])
            self.assertEqual(mock_open.call_count, 1)

        http_404 = urllib.error.HTTPError(
            "https://cinema-taurus.info/timeiframe.php", 404, "Not Found", {}, io.BytesIO(b"")
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                self.assertEqual(provider.fetch_movies("cinema_taurus", date(2026, 12, 1)), [])
        finally:
            http_404.close()

    def test_smart_theater_screen_normalization_and_booking_url(self):
        self.assertEqual(normalize_smart_theater_screen_name("シアター1(指定席)"), "シアター1")
        self.assertEqual(normalize_smart_theater_screen_name("シアター２（自由席）"), "シアター2")
        self.assertEqual(normalize_smart_theater_screen_name("   "), "スクリーン未定")

        provider = OtherCinemaProvider()
        self.assertEqual(
            provider.build_booking_url("new_chitose_airport", "6b051a58da31569909c5e14f"),
            "https://reserve.smart-theater.com/projects/newchitosetheater-production/purchase/transaction/6b051a58da31569909c5e14f",
        )
        with self.assertRaises(Exception):
            provider.build_booking_url("new_chitose_airport", "../bad")

    def test_parse_smart_theater_work_schedule(self):
        provider = OtherCinemaProvider()
        theater_info = provider.get_theater_info("new_chitose_airport")
        now_utc = datetime(2026, 12, 1, 13, 0, tzinfo=timezone.utc)  # 22:00 JST

        work_json = {
            "1000": {
                "001": {
                    "id": "ev_past",
                    "startDate": "2026-12-01T01:00:00.000Z",  # 10:00 JST
                    "endDate": "2026-12-01T03:20:00.000Z",    # 12:20 JST
                    "name": {"ja": "テスト映画CTS"},
                    "maximumAttendeeCapacity": 231,
                    "remainingAttendeeCapacity": 200,
                    "location": {"name": {"ja": "シアター1(指定席)"}},
                    "offers": {
                        "validFrom": "2026-11-28T15:00:00.000Z",
                        "validThrough": "2026-12-01T00:50:00.000Z",
                    },
                    "superEvent": {
                        "id": "se_1",
                        "description": {"ja": "■Dolby Atmos"},
                    },
                }
            },
            "2300": {
                "002": {
                    "id": "ev_avail",
                    "startDate": "2026-12-01T14:00:00.000Z",  # 23:00 JST
                    "endDate": "2026-12-01T16:10:00.000Z",    # 01:10 JST
                    "name": {"ja": "テスト映画CTS"},
                    "maximumAttendeeCapacity": 73,
                    "remainingAttendeeCapacity": 50,
                    "location": {"name": {"ja": "シアター2(指定席)"}},
                    "offers": {
                        "validFrom": "2026-11-28T15:00:00.000Z",
                        "validThrough": "2026-12-01T13:50:00.000Z",
                    },
                    "superEvent": {
                        "id": "se_1",
                        "description": {"ja": "■Dolby Atmos"},
                    },
                },
                "002_dup": {
                    "id": "ev_avail",
                    "startDate": "2026-12-01T14:00:00.000Z",
                    "endDate": "2026-12-01T16:10:00.000Z",
                    "name": {"ja": "テスト映画CTS"},
                    "maximumAttendeeCapacity": 73,
                    "remainingAttendeeCapacity": 50,
                    "location": {"name": {"ja": "シアター2(指定席)"}},
                    "offers": {
                        "validFrom": "2026-11-28T15:00:00.000Z",
                        "validThrough": "2026-12-01T13:50:00.000Z",
                    },
                    "superEvent": {"id": "se_1"},
                },
            },
            "2330": {
                "003": {
                    "id": "ev_full",
                    "startDate": "2026-12-01T14:30:00.000Z",
                    "endDate": "2026-12-01T16:00:00.000Z",
                    "name": {"ja": "テスト映画CTS"},
                    "maximumAttendeeCapacity": 73,
                    "remainingAttendeeCapacity": 0,
                    "location": {"name": {"ja": "シアター3(指定席)"}},
                    "offers": {
                        "validFrom": "2026-11-28T15:00:00.000Z",
                        "validThrough": "2026-12-01T14:20:00.000Z",
                    },
                    "superEvent": {"id": "se_1"},
                }
            },
        }

        self.assertEqual(
            determine_smart_theater_seat_status(work_json["1000"]["001"], now_utc=now_utc),
            SeatStatus.UNSOLD,
        )
        self.assertEqual(
            determine_smart_theater_seat_status(work_json["2300"]["002"], now_utc=now_utc),
            SeatStatus.AVAILABLE,
        )
        self.assertEqual(
            determine_smart_theater_seat_status(work_json["2330"]["003"], now_utc=now_utc),
            SeatStatus.FULL,
        )

        parsed = parse_smart_theater_work_schedule(
            work_json=work_json,
            theater_info=theater_info,
            booking_builder=lambda eid: provider.build_booking_url("new_chitose_airport", eid),
            info_url="https://cts-theater.hokkaido-airports.com/theaters/new-chitose-airport/",
            now_utc=now_utc,
        )
        self.assertIn("se_1", parsed)
        m = parsed["se_1"]
        self.assertEqual(len(m.screenings), 3)
        s0, s1, s2 = m.screenings
        self.assertEqual((s0.screen_name, s0.start_time, s0.end_time, s0.seat_status, s0.booking_url), ("シアター1", "10:00", "12:20", SeatStatus.UNSOLD, ""))
        self.assertIn("Dolby Atmos", s0.tags)
        self.assertEqual((s1.screen_name, s1.start_time, s1.end_time, s1.seat_status), ("シアター2", "23:00", "01:10", SeatStatus.AVAILABLE))
        self.assertEqual(
            s1.booking_url,
            "https://reserve.smart-theater.com/projects/newchitosetheater-production/purchase/transaction/ev_avail",
        )
        self.assertEqual((s2.screen_name, s2.seat_status, s2.booking_url), ("シアター3", SeatStatus.FULL, ""))

    def test_smart_theater_fetch_movies_and_404(self):
        provider = OtherCinemaProvider()
        index_json = '{"000214": {"001": {"20261202": {"1000": []}}}, "000201": {"001": {"20261202": {"0925": []}}}, "999999": {"002": {"20261202": {"1000": []}}}}'
        work_214 = '{"1000": {"001": {"id": "ev214", "startDate": "2026-12-02T01:00:00.000Z", "endDate": "2026-12-02T03:20:00.000Z", "name": {"ja": "ゴジラ"}, "maximumAttendeeCapacity": 231, "remainingAttendeeCapacity": 220, "location": {"name": {"ja": "シアター1(指定席)"}}, "offers": {"validFrom": "2026-11-28T15:00:00.000Z", "validThrough": "2099-12-02T00:50:00.000Z"}, "superEvent": {"id": "se214"}}}}'

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        http_404_work = urllib.error.HTTPError(
            "https://cts-theater.hokkaido-airports.com/schedule/data/000201/001/20261202.json",
            404,
            "Not Found",
            {},
            io.BytesIO(b""),
        )

        def side_effect(req, timeout=15):
            url = req.full_url
            if "/schedule/data/schedule.json" in url:
                return make_resp(index_json)
            if "/schedule/data/000214/001/20261202.json" in url:
                return make_resp(work_214)
            raise http_404_work

        try:
            with patch("urllib.request.urlopen", side_effect=side_effect) as mock_open:
                movies = provider.fetch_movies("new_chitose_airport", date(2026, 12, 2))
                self.assertEqual(mock_open.call_count, 3)  # index + 000214 + 000201 (999999はbranch=002のみなので取得しない)
                self.assertEqual([m.movie_title for m in movies], ["ゴジラ"])
                self.assertEqual(movies[0].screenings[0].screen_name, "シアター1")
                self.assertEqual(
                    movies[0].info_url,
                    "https://cts-theater.hokkaido-airports.com/theaters/new-chitose-airport/",
                )
        finally:
            http_404_work.close()

        # 対象日不在時はインデックスのみ取得し空リスト
        with patch("urllib.request.urlopen", side_effect=[make_resp(index_json)]) as mock_open:
            self.assertEqual(provider.fetch_movies("new_chitose_airport", date(2026, 12, 20)), [])
            self.assertEqual(mock_open.call_count, 1)

        # インデックス404時は空リスト
        http_404_idx = urllib.error.HTTPError(
            "https://cts-theater.hokkaido-airports.com/schedule/data/schedule.json",
            404,
            "Not Found",
            {},
            io.BytesIO(b""),
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404_idx):
                self.assertEqual(provider.fetch_movies("new_chitose_airport", date(2026, 12, 2)), [])
        finally:
            http_404_idx.close()

    def test_image_schedule_url_sanitization_and_html_parsing(self):
        # ページ URL 構築（日本語パスエンコード + パストラバーサル拒否）
        self.assertEqual(
            build_image_schedule_page_url("https://www.daikokuza.com", "上映予定-タイムテーブル"),
            "https://www.daikokuza.com/%E4%B8%8A%E6%98%A0%E4%BA%88%E5%AE%9A-%E3%82%BF%E3%82%A4%E3%83%A0%E3%83%86%E3%83%BC%E3%83%96%E3%83%AB",
        )
        self.assertEqual(
            build_image_schedule_page_url("https://www.daikokuza.com", "/schedule/../etc/passwd"),
            "",
        )
        self.assertEqual(
            build_image_schedule_page_url("https://www.daikokuza.com", "https://evil.example.com/x"),
            "",
        )

        # 画像 URL サニタイズ
        valid_img = "https://image.jimcdn.com/app/cms/image/transf/none/path/s78ecfd1d864bb046/image/ibbf4b183701a0d89/version/1793834808/image.jpg"
        self.assertEqual(sanitize_schedule_image_url(valid_img), valid_img)
        self.assertEqual(sanitize_schedule_image_url("//image.jimcdn.com/path/test.png"), "https://image.jimcdn.com/path/test.png")
        self.assertEqual(sanitize_schedule_image_url("http://image.jimcdn.com/path/test.jpg"), "")
        self.assertEqual(sanitize_schedule_image_url("https://evil.example.com/test.jpg"), "")
        self.assertEqual(sanitize_schedule_image_url("https://image.jimcdn.com/path/script.js"), "")
        self.assertEqual(sanitize_schedule_image_url("https://image.jimcdn.com/path/%2e%2e/secret.jpg"), "")

        # Jimdo CMS HTML パース（ヘッダー・サイドバー除外 & srcset 最大解像度選択 & 期間テキスト抽出）
        jimdo_html = """
        <html>
          <body>
            <div id="emotion-header">
              <img id="emotion-header-img" src="https://u.jimcdn.com/cms/o/s78ecfd1d864bb046/emotion/crop/header.jpg" />
            </div>
            <div id="content_area">
              <div id="cc-matrix-1">
                <h1>上映予定 / タイムテーブル</h1>
                <p>上映期間: 11/28(土)〜12/4(金)</p>
                <figure class="cc-imagewrapper">
                  <a href="javascript:;" rel="lightbox" data-href="https://image.jimcdn.com/app/cms/image/transf/dimension=origxorig:format=jpg/path/s78ecfd1d864bb046/image/ibbf4b183701a0d89/version/1793834808/image.jpg">
                    <img
                      srcset="https://image.jimcdn.com/app/cms/image/transf/dimension=320x10000:format=jpg/path/s78ecfd1d864bb046/image/ibbf4b183701a0d89/version/1793834808/image.jpg 320w,
                              https://image.jimcdn.com/app/cms/image/transf/none/path/s78ecfd1d864bb046/image/ibbf4b183701a0d89/version/1793834808/image.jpg 1117w"
                      src="https://image.jimcdn.com/app/cms/image/transf/dimension=600x10000:format=jpg/path/s78ecfd1d864bb046/image/ibbf4b183701a0d89/version/1793834808/image.jpg" />
                  </a>
                </figure>
                <p>→2025年の上映スケジュールはコチラから。</p>
              </div>
            </div>
            <div id="gj-sidebar">
              <h3>大黒座の感染症対策</h3>
              <figure>
                <img src="https://image.jimcdn.com/app/cms/image/transf/dimension=220x10000:format=jpg/path/s78ecfd1d864bb046/image/i26cad9407780f37a/version/1598547439/image.jpg" />
              </figure>
            </div>
          </body>
        </html>
        """
        images, period_text = parse_image_schedule_html(
            jimdo_html, base_url="https://www.daikokuza.com"
        )
        self.assertEqual(images, [valid_img])
        self.assertEqual(period_text, "上映期間: 11/28(土)〜12/4(金)")

    def test_image_schedule_provider_response_and_404(self):
        provider = OtherCinemaProvider()
        html = """
        <div id="content_area">
          <figure>
            <img srcset="https://image.jimcdn.com/app/cms/image/transf/dimension=320x10000:format=jpg/path/s78/image/test/version/1/image.jpg 320w, https://image.jimcdn.com/app/cms/image/transf/none/path/s78/image/test/version/1/image.jpg 1117w"
                 src="https://image.jimcdn.com/app/cms/image/transf/dimension=600x10000:format=jpg/path/s78/image/test/version/1/image.jpg" />
          </figure>
        </div>
        """

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        # fetch_movies は横断検索時に HTTP 通信せず空リストを返すこと
        with patch("urllib.request.urlopen") as mock_open:
            self.assertEqual(provider.fetch_movies("urakawa_daikokuza", date(2026, 12, 1)), [])
            self.assertEqual(mock_open.call_count, 0)

        with patch("urllib.request.urlopen", side_effect=[make_resp(html)]) as mock_open:
            resp = provider.get_schedule_response("urakawa_daikokuza", date(2026, 12, 1))
            self.assertEqual(mock_open.call_count, 1)
            self.assertEqual(
                mock_open.call_args[0][0].full_url,
                "https://www.daikokuza.com/%E4%B8%8A%E6%98%A0%E4%BA%88%E5%AE%9A-%E3%82%BF%E3%82%A4%E3%83%A0%E3%83%86%E3%83%BC%E3%83%96%E3%83%AB",
            )
            self.assertEqual(resp.chain_id, "other")
            self.assertEqual(resp.theater_id, "urakawa_daikokuza")
            self.assertEqual(resp.theater_name, "浦河大黒座")
            self.assertEqual(resp.movies, [])
            self.assertEqual(
                resp.schedule_images,
                ["https://image.jimcdn.com/app/cms/image/transf/none/path/s78/image/test/version/1/image.jpg"],
            )
            self.assertEqual(
                resp.schedule_source_url,
                "https://www.daikokuza.com/%E4%B8%8A%E6%98%A0%E4%BA%88%E5%AE%9A-%E3%82%BF%E3%82%A4%E3%83%A0%E3%83%86%E3%83%BC%E3%83%96%E3%83%AB",
            )

        # 404 時は schedule_images が空リストになること
        http_404 = urllib.error.HTTPError(
            "https://www.daikokuza.com/%E4%B8%8A%E6%98%A0%E4%BA%88%E5%AE%9A-%E3%82%BF%E3%82%A4%E3%83%A0%E3%83%86%E3%83%BC%E3%83%96%E3%83%AB",
            404,
            "Not Found",
            {},
            io.BytesIO(b""),
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                resp_404 = provider.get_schedule_response("urakawa_daikokuza", date(2026, 12, 1))
                self.assertEqual(resp_404.schedule_images, [])
        finally:
            http_404.close()

    def test_tjoy_wakkanai_smartslider_image_schedule(self):
        """T・ジョイ稚内の Smart Slider 3 画像・期間ラベル抽出とその他画像除外を検証"""
        saihoku_html = """
        <html>
          <body>
            <header><img src="https://saihoku-cinema.com/wp-content/uploads/2021/04/logo_wakkanai-2.gif" /></header>
            <article class="group post-2277 page">
              <div class="n2-ss-slider" id="n2-ss-2">
                <div class="n2-ss-slide-backgrounds">
                  <div class="n2-ss-slide-background" data-public-id="1">
                    <div class="n2-ss-slide-background-image">
                      <picture><img src="//saihoku-cinema.com/wp-content/uploads/2021/04/20261125152448_00001-scaled.jpg" /></picture>
                    </div>
                  </div>
                  <div class="n2-ss-slide-background" data-public-id="2">
                    <div class="n2-ss-slide-background-image">
                      <picture><img src="//saihoku-cinema.com/wp-content/uploads/2021/04/20261201222422_00001-scaled.jpg" /></picture>
                    </div>
                  </div>
                </div>
                <div class="n2-ss-slider-4">
                  <div class="n2-ss-slide" data-slide-public-id="1" data-title="11月27日(金)～12月3日(木)"></div>
                  <div class="n2-ss-slide" data-slide-public-id="2" data-title="12月4日(金)～12月10日(木)"></div>
                </div>
                <div class="n2-ss-slider-controls">
                  <img src="data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=" />
                </div>
              </div>
              <figure class="wp-block-image">
                <img src="https://saihoku-cinema.com/wp-content/uploads/2021/04/%E3%81%8A%E5%BE%97%E8%A1%A8-.gif" />
              </figure>
            </article>
          </body>
        </html>
        """

        images, labels, period_text = parse_image_schedule_details(
            saihoku_html, base_url="https://saihoku-cinema.com"
        )
        self.assertEqual(
            images,
            [
                "https://saihoku-cinema.com/wp-content/uploads/2021/04/20261125152448_00001-scaled.jpg",
                "https://saihoku-cinema.com/wp-content/uploads/2021/04/20261201222422_00001-scaled.jpg",
            ],
        )
        self.assertEqual(labels, ["11月27日(金)~12月3日(木)", "12月4日(金)~12月10日(木)"])
        self.assertEqual(period_text, "11月27日(金)~12月3日(木)")

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        provider = OtherCinemaProvider()
        with patch("urllib.request.urlopen", side_effect=[make_resp(saihoku_html)]) as mock_open:
            resp = provider.get_schedule_response("tjoy_wakkanai", date(2026, 12, 2))
            self.assertEqual(mock_open.call_count, 1)
            self.assertEqual(
                mock_open.call_args[0][0].full_url,
                "https://saihoku-cinema.com/cinemaschedule",
            )
            self.assertEqual(resp.chain_id, "other")
            self.assertEqual(resp.theater_id, "tjoy_wakkanai")
            self.assertEqual(resp.theater_name, "T・ジョイ稚内")
            self.assertEqual(resp.movies, [])
            self.assertEqual(resp.schedule_images, images)
            self.assertEqual(resp.schedule_image_labels, labels)
            self.assertEqual(resp.schedule_period_text, "11月27日(金)~12月3日(木)")
            self.assertEqual(resp.schedule_source_url, "https://saihoku-cinema.com/cinemaschedule")

    def test_lecinemaquatre_booking_url_and_metadata(self):
        # Google フォーム予約 URL の正規化（クエリ除去）と不正パス/ドメイン拒否
        self.assertEqual(
            build_lecinemaquatre_booking_url(
                "https://docs.google.com/forms/d/e/1FAIpQLSeTestFormId123/viewform?usp=dialog"
            ),
            "https://docs.google.com/forms/d/e/1FAIpQLSeTestFormId123/viewform",
        )
        self.assertEqual(
            build_lecinemaquatre_booking_url(
                "https://docs.google.com/document/d/12345/edit"
            ),
            "",
        )
        self.assertEqual(
            build_lecinemaquatre_booking_url(
                "http://docs.google.com/forms/d/e/1FAIpQLSeTestFormId123/viewform"
            ),
            "",
        )
        self.assertEqual(
            build_lecinemaquatre_booking_url(
                "https://docs.google.com/forms/d/e/../secret/viewform"
            ),
            "",
        )
        self.assertEqual(
            build_lecinemaquatre_booking_url("https://evil.example.com/viewform"),
            "",
        )
        self.assertEqual(build_lecinemaquatre_booking_url("#schedule"), "")

        sample_html = """
        <section id="movie">
          <div class="movie-item">
            <div class="movie-title-area title-add-info">
              <p class="movie-title">愛し合ってるかい？<br><span>忌野清志郎が教えてくれた</span></p>
              <img class="special-screening-film" src="/images/special-screening-film.png" alt="特別興行作品">
            </div>
            <div class="movie-text">
              <p class="movie-text-extra-top">特別興行作品</p>
              <ul class="movie-details">
                <li>2025年／日本／124分</li>
              </ul>
              <a href="https://docs.google.com/forms/d/e/1FAIpQLSeKiyoshiro/viewform?usp=dialog" class="btn btn-reserve">予約</a>
            </div>
          </div>
          <div class="movie-item">
            <p class="movie-title">スクール・オブ・ロック</p>
            <ul class="movie-details">
              <li>2003年／108分／アメリカ</li>
              <li>原題：School of Rock</li>
            </ul>
            <a href="https://docs.google.com/forms/d/e/1FAIpQLSeSchoolOfRock/viewform" class="btn btn-reserve">予約</a>
          </div>
          <div class="movie-item">
            <p class="movie-title">海辺の一日</p>
            <ul class="movie-details">
              <li>1983年／167分／台湾</li>
              <li>原題：海灘的一天</li>
            </ul>
            <a href="https://docs.google.com/forms/d/e/1FAIpQLSeBeach/viewform" class="btn btn-reserve">予約</a>
          </div>
          <div class="movie-item">
            <p class="movie-title">恐怖分子</p>
            <ul class="movie-details">
              <li>1986年／香港・台湾／109分</li>
              <li>英題：The Terrorizers</li>
            </ul>
            <a href="https://docs.google.com/forms/d/e/1FAIpQLSeTerrorizers/viewform" class="btn btn-reserve">予約</a>
          </div>
        </section>
        """
        by_key, by_url = parse_lecinemaquatre_movies_metadata(sample_html)
        kiyoshiro = by_key["愛し合ってるかい?忌野清志郎が教えてくれた"]
        self.assertEqual(kiyoshiro["runtime_minutes"], 124)
        self.assertEqual(kiyoshiro["extra_tags"], ["特別興行"])
        self.assertIsNone(kiyoshiro["movie_title_en"])
        self.assertEqual(
            kiyoshiro["booking_url"],
            "https://docs.google.com/forms/d/e/1FAIpQLSeKiyoshiro/viewform",
        )
        self.assertEqual(by_key["スクール・オブ・ロック"]["movie_title_en"], "School of Rock")
        self.assertIsNone(by_key["海辺の一日"]["movie_title_en"])
        self.assertEqual(by_key["恐怖分子"]["movie_title_en"], "The Terrorizers")
        self.assertIn(
            "https://docs.google.com/forms/d/e/1FAIpQLSeTerrorizers/viewform",
            by_url,
        )

    def test_parse_lecinemaquatre_schedule_html_and_cutoff(self):
        sample_html = """
        <section id="movie">
          <div class="movie-item">
            <p class="movie-title">愛し合ってるかい？<br><span>忌野清志郎が教えてくれた</span></p>
            <img class="special-screening-film" src="/images/special-screening-film.png" alt="特別興行作品">
            <ul class="movie-details"><li>2025年／日本／124分</li></ul>
          </div>
          <div class="movie-item">
            <p class="movie-title">恐怖分子</p>
            <ul class="movie-details">
              <li>1986年／香港・台湾／109分</li>
              <li>英題：The Terrorizers</li>
            </ul>
          </div>
        </section>
        <section id="schedule">
          <table class="schedule-table">
            <thead><tr><th>Date</th><th></th><th>Time</th><th>Title</th><th>Reserve</th></tr></thead>
            <tbody>
              <tr data-date="2026-11-30">
                <td data-title="Date">11/30</td>
                <td data-title="Day-of-week">月</td>
                <td data-title="Time">15:30〜</td>
                <td data-title="Title">ハンナ・アーレント</td>
                <td data-title="Reserve"><a href="https://docs.google.com/forms/d/e/1FAIpQLScHannah/viewform">予約フォーム</a></td>
              </tr>
              <tr data-date="2026-12-01">
                <td data-title="Date">12/1</td>
                <td data-title="Day-of-week">火</td>
                <td data-title="Time">10:00〜</td>
                <td data-title="Title">愛し合ってるかい？　<br class="sp-only">忌野清志郎が教えてくれた<span>※トークイベント</span></td>
                <td data-title="Reserve"><a href="https://docs.google.com/forms/d/e/1FAIpQLSeKiyoshiro/viewform?usp=dialog">予約フォーム</a></td>
              </tr>
              <tr data-date="2026-12-01">
                <td data-title="Date">12/1</td>
                <td data-title="Day-of-week">火</td>
                <td data-title="Time">13:30〜</td>
                <td data-title="Title">恐怖分子<span>残席わずか</span></td>
                <td data-title="Reserve"><a href="https://docs.google.com/forms/d/e/1FAIpQLSeTerrorizers/viewform">予約フォーム</a></td>
              </tr>
              <tr data-date="2026-12-01">
                <td data-title="Date">12/1</td>
                <td data-title="Day-of-week">火</td>
                <td data-title="Time">16:45〜</td>
                <td data-title="Title">恐怖分子<span>満席</span></td>
                <td data-title="Reserve"><a href="https://docs.google.com/forms/d/e/1FAIpQLSeTerrorizers/viewform">予約フォーム</a></td>
              </tr>
            </tbody>
          </table>
        </section>
        """
        jst = timezone(timedelta(hours=9))
        # 12/1 10:00 の回は 08:00 以降なので締切 (booking_url=""), 13:30 の回は 11:30 前なので予約可能
        now_1030 = datetime(2026, 12, 1, 10, 30, tzinfo=jst)
        movies = parse_lecinemaquatre_schedule_html(
            html=sample_html,
            target_date=date(2026, 12, 1),
            now_jst=now_1030,
        )
        self.assertEqual([m.movie_title for m in movies], ["愛し合ってるかい？ 忌野清志郎が教えてくれた", "恐怖分子"])

        m_kiyoshiro, m_terror = movies
        self.assertEqual(m_kiyoshiro.info_url, "https://lecinemaquatre.com/")
        self.assertEqual(m_kiyoshiro.screenings[0].start_time, "10:00")
        self.assertEqual(m_kiyoshiro.screenings[0].end_time, "12:04")
        self.assertEqual(m_kiyoshiro.screenings[0].booking_url, "")
        self.assertIn("特別興行", m_kiyoshiro.screenings[0].tags)
        self.assertIn("トークイベント", m_kiyoshiro.screenings[0].tags)

        self.assertEqual(m_terror.movie_title_en, "The Terrorizers")
        self.assertEqual(len(m_terror.screenings), 2)
        s_few, s_full = m_terror.screenings
        self.assertEqual((s_few.start_time, s_few.end_time, s_few.seat_status), ("13:30", "15:19", SeatStatus.FEW))
        self.assertEqual(
            s_few.booking_url,
            "https://docs.google.com/forms/d/e/1FAIpQLSeTerrorizers/viewform",
        )
        self.assertEqual((s_full.start_time, s_full.end_time, s_full.seat_status, s_full.booking_url), ("16:45", "18:34", SeatStatus.FULL, ""))

        # #movie 未掲載の過去作品でも時刻計算失敗せず end_time="" で返ること
        movies_past = parse_lecinemaquatre_schedule_html(
            html=sample_html,
            target_date=date(2026, 11, 30),
            now_jst=datetime(2026, 11, 30, 10, 0, tzinfo=jst),
        )
        self.assertEqual(len(movies_past), 1)
        self.assertEqual(movies_past[0].movie_title, "ハンナ・アーレント")
        self.assertEqual(movies_past[0].screenings[0].end_time, "")
        self.assertEqual(
            movies_past[0].screenings[0].booking_url,
            "https://docs.google.com/forms/d/e/1FAIpQLScHannah/viewform",
        )

        # 公開月内の休映日は message="休館日です"、上映日/未公開将来月/HTTP 404 は message=None
        self.assertTrue(is_lecinemaquatre_closed_date(sample_html, date(2026, 12, 2)))
        self.assertFalse(is_lecinemaquatre_closed_date(sample_html, date(2027, 6, 1)))
        self.assertEqual(
            parse_lecinemaquatre_schedule_html(html=sample_html, target_date=date(2026, 12, 2), now_jst=now_1030),
            [],
        )

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        provider = OtherCinemaProvider()
        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            closed_resp = provider.get_schedule_response("le_cinema_quatre", date(2026, 12, 2))
            self.assertEqual(closed_resp.movies, [])
            self.assertEqual(closed_resp.message, "休館日です")

        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            open_resp = provider.get_schedule_response("le_cinema_quatre", date(2026, 12, 1))
            self.assertEqual(len(open_resp.movies), 2)
            self.assertIsNone(open_resp.message)

        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            future_resp = provider.get_schedule_response("le_cinema_quatre", date(2027, 6, 1))
            self.assertEqual(future_resp.movies, [])
            self.assertIsNone(future_resp.message)

        http_404 = urllib.error.HTTPError(
            "https://lecinemaquatre.com/", 404, "Not Found", {}, io.BytesIO(b"")
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                resp_404 = provider.get_schedule_response("le_cinema_quatre", date(2026, 12, 1))
                self.assertEqual(resp_404.movies, [])
                self.assertIsNone(resp_404.message)
        finally:
            http_404.close()


class TestAomoriTheaters(unittest.TestCase):
    def test_shochiku_amze_schedule_and_year_rollover(self):
        # 年またぎ解決
        self.assertEqual(
            resolve_shochiku_amze_month_day(1, 2, date(2026, 12, 29)),
            date(2027, 1, 2),
        )
        self.assertEqual(
            resolve_shochiku_amze_month_day(12, 30, date(2027, 1, 2)),
            date(2026, 12, 30),
        )

        sample_html = """
        <html><body>
          <table border="1"><tbody>
            <tr><td><b><a href="#12/3">12/3<br>(木)</a></b></td><td><b><a href="#12/4">12/4<br>(金)</a></b></td></tr>
            <tr><td>レディースデー</td><td>ファーストデー</td></tr>
          </tbody></table>
          <table border="1"><tbody>
            <tr><td><a name="12/3" id="12/3">12月3日(木)</a></td></tr>
          </tbody></table>
          <table border="1"><tbody>
            <tr><td colspan="3">ハウスメイド<br><span>※12/7(月)～招待券解禁</span></td></tr>
            <tr>
              <td rowspan="3"><img src="housemade.jpg"></td>
              <td rowspan="3">本編131分<br><img src="ic_jimaku_000.gif"></td>
              <td>　10:20～12:35</td>
            </tr>
            <tr><td>　15:20～17:35</td></tr>
            <tr><td>　19:05～21:20</td></tr>
          </tbody></table>
          <table border="1"><tbody>
            <tr><td colspan="3">サッカー日本代表<br>ONE CREATURE 2nd Leg</td></tr>
            <tr><td colspan="3">※特別興行につき、一般2,200円</td></tr>
            <tr><td colspan="3">☆入場者特典 オリジナルステッカー</td></tr>
            <tr>
              <td rowspan="2"><img src="one.jpg"></td>
              <td rowspan="2">本編124分</td>
              <td>14:35～16:45</td>
            </tr>
            <tr><td></td></tr>
          </tbody></table>
          <table border="1"><tbody>
            <tr><td><a name="12/4" id="12/4">12月4日(金)</a></td></tr>
          </tbody></table>
          <table border="1"><tbody>
            <tr><td colspan="3">VIVANT<br><span>※12/14(月)～招待券解禁</span></td></tr>
            <tr>
              <td rowspan="2"><img src="vivant.jpg"></td>
              <td rowspan="2">本編148分</td>
              <td>　8:00～10:35</td>
            </tr>
            <tr><td>　18:40～21:15</td></tr>
          </tbody></table>
          <table border="1"><tbody>
            <tr><td colspan="3">ビリーと魔法のはじまり<br><span>※招待券・ポイント無料のご利用はできません。</span></td></tr>
            <tr>
              <td rowspan="2"><img src="billy.jpg"></td>
              <td rowspan="2">本編110分<br><img src="ic_fukikae_002.gif"></td>
              <td>10:10～12:05</td>
            </tr>
            <tr><td></td></tr>
          </tbody></table>
          <table border="1"><tbody>
            <tr><td><a name="12/5" id="12/5">12月5日(土)</a></td></tr>
          </tbody></table>
          <table border="1"><tbody>
            <tr><td colspan="3">本日は休館日です。</td></tr>
          </tbody></table>
        </body></html>
        """

        dec3_movies = parse_shochiku_amze_schedule_html(
            sample_html, date(2026, 12, 3)
        )
        self.assertEqual(
            [m.movie_title for m in dec3_movies],
            ["ハウスメイド（字幕）", "サッカー日本代表 ONE CREATURE 2nd Leg"],
        )
        self.assertEqual(
            [(s.start_time, s.end_time) for s in dec3_movies[0].screenings],
            [("10:20", "12:35"), ("15:20", "17:35"), ("19:05", "21:20")],
        )
        self.assertEqual(
            dec3_movies[0].info_url, "https://www.s-cinema.com/sakuhin.html"
        )
        self.assertEqual(dec3_movies[1].screenings[0].screen_name, "シアター未定")

        dec4_movies = parse_shochiku_amze_schedule_html(
            sample_html, date(2026, 12, 4)
        )
        self.assertEqual(
            [m.movie_title for m in dec4_movies],
            ["VIVANT", "ビリーと魔法のはじまり（吹替）"],
        )
        self.assertEqual(
            [(s.start_time, s.end_time) for s in dec4_movies[0].screenings],
            [("08:00", "10:35"), ("18:40", "21:15")],
        )

        self.assertTrue(is_shochiku_amze_closed_date(sample_html, date(2026, 12, 5)))
        self.assertFalse(is_shochiku_amze_closed_date(sample_html, date(2026, 12, 6)))

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        provider = OtherCinemaProvider()
        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            closed_resp = provider.get_schedule_response("aomori_amze", date(2026, 12, 5))
            self.assertEqual(closed_resp.movies, [])
            self.assertEqual(closed_resp.message, "休館日です")

        http_404 = urllib.error.HTTPError(
            "https://www.s-cinema.com/nowplaying.html",
            404,
            "Not Found",
            {},
            io.BytesIO(b""),
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                self.assertEqual(
                    provider.fetch_movies("aomori_amze", date(2026, 12, 3)), []
                )
        finally:
            http_404.close()

    def test_cinemadict_schedule_closed_day_and_url_sanitizer(self):
        # 日本語スラッグの再構築および外部/不正URLの拒否
        self.assertEqual(
            build_cinemadict_info_url(
                "https://www.cinemadict.com",
                "https://www.cinemadict.com/films/%e3%82%a2%e3%83%a1%e3%83%aa/",
                fallback="https://www.cinemadict.com/",
            ),
            "https://www.cinemadict.com/films/%E3%82%A2%E3%83%A1%E3%83%AA/",
        )
        self.assertEqual(
            build_cinemadict_info_url(
                "https://www.cinemadict.com",
                "https://evil.example.com/films/test/",
                fallback="https://www.cinemadict.com/",
            ),
            "https://www.cinemadict.com/",
        )
        self.assertEqual(
            build_cinemadict_info_url(
                "https://www.cinemadict.com",
                "https://www.cinemadict.com/films/../secret/",
                fallback="https://www.cinemadict.com/",
            ),
            "https://www.cinemadict.com/",
        )

        sample_html = """
        <section class="card">
          <div class="card-head"><h2>本日上映（12/3）</h2></div>
          <div class="card-body"><div class="note"><strong>本日は休館日です。</strong></div></div>
        </section>
        <section class="card" id="front-week-this">
          <div class="schedList">
            <article class="schedCard" id="film-693">
              <div class="schedTitle">CBGB ニューヨーク、PUNKが生まれた場所</div>
              <div class="weekgrid">
                <div class="day is-closed" data-date="2026-12-03">
                  <div class="d">12/03（木）</div>
                  <div class="times"><span class="time closed">休館日</span></div>
                </div>
                <div class="day" data-date="2026-12-04">
                  <div class="d">12/04（金）</div>
                  <div class="times"><span class="time">13:15</span><span class="time">17:25</span></div>
                </div>
              </div>
              <div class="schedMetaRow"><span class="badge">115分</span></div>
              <div class="schedActions">
                <a class="kbtn primary" href="https://cbgb-film.com/">オフィシャルサイト</a>
                <a class="kbtn" href="https://www.cinemadict.com/films/cbgb-%e3%83%8b%e3%83%a5%e3%83%bc%e3%83%a8%e3%83%bc%e3%82%af/">作品詳細</a>
              </div>
              <div class="caution"><p>舞台挨拶あり</p></div>
            </article>
          </div>
        </section>
        <section class="card" id="front-week-next">
          <div class="schedList">
            <article class="schedCard" id="film-720">
              <div class="schedTitle">アメリ</div>
              <div class="weekgrid">
                <div class="day" data-date="2026-12-05">
                  <div class="d">12/05（土）</div>
                  <div class="times"><span class="time">23:10</span></div>
                </div>
              </div>
              <div class="schedMetaRow"></div>
              <div class="schedActions">
                <a class="kbtn primary" href="https://www.albatros-film.com/movie/amelie-film/">オフィシャルサイト</a>
                <a class="kbtn" href="https://www.cinemadict.com/films/%e3%82%a2%e3%83%a1%e3%83%aa/">作品詳細</a>
              </div>
            </article>
          </div>
        </section>
        """

        self.assertEqual(
            parse_cinemadict_schedule_html(sample_html, date(2026, 12, 3)), []
        )
        self.assertTrue(is_cinemadict_closed_date(sample_html, date(2026, 12, 3)))
        self.assertFalse(is_cinemadict_closed_date(sample_html, date(2026, 12, 4)))
        self.assertFalse(is_cinemadict_closed_date(sample_html, date(2027, 6, 1)))

        dec4_movies = parse_cinemadict_schedule_html(sample_html, date(2026, 12, 4))
        self.assertEqual(len(dec4_movies), 1)
        m_cbgb = dec4_movies[0]
        self.assertEqual(m_cbgb.movie_title, "CBGB ニューヨーク、PUNKが生まれた場所")
        self.assertEqual(
            [(s.start_time, s.end_time) for s in m_cbgb.screenings],
            [("13:15", "15:10"), ("17:25", "19:20")],
        )
        self.assertIn("舞台挨拶", m_cbgb.screenings[0].tags)
        self.assertEqual(
            m_cbgb.info_url,
            "https://www.cinemadict.com/films/cbgb-%E3%83%8B%E3%83%A5%E3%83%BC%E3%83%A8%E3%83%BC%E3%82%AF/",
        )

        # 来週作品（分数記載なしでも start_time 抽出・end_time="" となること）
        dec5_movies = parse_cinemadict_schedule_html(sample_html, date(2026, 12, 5))
        self.assertEqual(len(dec5_movies), 1)
        self.assertEqual(dec5_movies[0].movie_title, "アメリ")
        self.assertEqual(dec5_movies[0].screenings[0].start_time, "23:10")
        self.assertEqual(dec5_movies[0].screenings[0].end_time, "")
        self.assertEqual(
            dec5_movies[0].info_url,
            "https://www.cinemadict.com/films/%E3%82%A2%E3%83%A1%E3%83%AA/",
        )

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        provider = OtherCinemaProvider()
        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            closed_resp = provider.get_schedule_response("cinemadict", date(2026, 12, 3))
            self.assertEqual(closed_resp.movies, [])
            self.assertEqual(closed_resp.message, "休館日です")

        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            open_resp = provider.get_schedule_response("cinemadict", date(2026, 12, 4))
            self.assertEqual(len(open_resp.movies), 1)
            self.assertIsNone(open_resp.message)

        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            future_resp = provider.get_schedule_response("cinemadict", date(2027, 6, 1))
            self.assertEqual(future_resp.movies, [])
            self.assertIsNone(future_resp.message)

    def test_cinemavillage8_schedule_cp932_and_two_weeks(self):
        self.assertEqual(
            parse_cinemavillage8_period(
                "１１/２７（金）～１２/３（木）", date(2026, 12, 3)
            ),
            (date(2026, 11, 27), date(2026, 12, 3)),
        )
        # 月を持たない「4日～6日」の注記文にはマッチしないこと
        self.assertIsNone(
            parse_cinemavillage8_period(
                "★ ４日（金）～６日（日）の３日間のみ、朝９時開店 ★",
                date(2026, 12, 4),
            )
        )
        # 年またぎ
        self.assertEqual(
            parse_cinemavillage8_period(
                "１２/２８（月）～１/３（日）", date(2027, 1, 1)
            ),
            (date(2026, 12, 28), date(2027, 1, 3)),
        )

        sample_html = """
        <html><body>
        <table width="740"><tr><td align="center">
          <table width="645"><tbody>
            <tr><td class="week-main"><p>１１/２７（金）～１２/３（木）</p></td></tr>
            <tr><td class="week-main"><p>★９時３０分開店★</p></td></tr>
          </tbody></table>
          <table width="645" border="1"><tbody>
            <tr>
              <td><strong><img src="images/01 new red.gif"><br>君の話</strong></td>
              <td>125分</td>
              <td>10:10/12:05/<img src="images/03 kirahosi.gif">18:15
                <p><img src="images/03 sankaku.gif">招待券は１２/７（月）からご利用できます</p>
              </td>
            </tr>
            <tr>
              <td><strong>ヴェリティ 真実 <img src="images/retedr15.jpg"><br><img src="images/02 ic_fukikae.gif"></strong></td>
              <td>100分</td>
              <td><img src="images/03 kirahosi.gif">18:15</td>
            </tr>
            <tr>
              <td><strong>ヴェリティ 真実 <img src="images/retedr15.jpg"><br><img src="images/02 ic_jimaku.gif"></strong></td>
              <td>100分</td>
              <td>10:00</td>
            </tr>
          </tbody></table>
          <table width="645"><tbody>
            <tr><td class="week-main"><p>１２/４（金）～１２/１０（木）</p></td></tr>
            <tr><td class="week-main"><p>★ ４日（金）～６日（日）の３日間のみ、朝９時開店 ★</p></td></tr>
          </tbody></table>
          <table width="645" border="1"><tbody>
            <tr>
              <td><strong><img src="images/01 new red.gif"><br>VIVANT</strong></td>
              <td>160分</td>
              <td>9:50/12:20/13:00/<br>15:00/<img src="images/03 kirahosi.gif">22:30</td>
            </tr>
          </tbody></table>
        </td></tr></table>
        </body></html>
        """

        dec3_movies = parse_cinemavillage8_schedule_html(
            sample_html, date(2026, 12, 3)
        )
        self.assertEqual(
            [m.movie_title for m in dec3_movies],
            ["ヴェリティ 真実（字幕）", "君の話", "ヴェリティ 真実（吹替）"],
        )
        self.assertEqual(
            [(s.start_time, s.end_time) for s in dec3_movies[1].screenings],
            [("10:10", "12:15"), ("12:05", "14:10"), ("18:15", "20:20")],
        )

        dec4_movies = parse_cinemavillage8_schedule_html(
            sample_html, date(2026, 12, 4)
        )
        self.assertEqual(len(dec4_movies), 1)
        self.assertEqual(dec4_movies[0].movie_title, "VIVANT")
        self.assertEqual(
            [(s.start_time, s.end_time) for s in dec4_movies[0].screenings],
            [
                ("09:50", "12:30"),
                ("12:20", "15:00"),
                ("13:00", "15:40"),
                ("15:00", "17:40"),
                ("22:30", "01:10"),
            ],
        )

        # cp932 (Shift_JIS) バイト列からの読み込み検証
        def make_cp932_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("cp932")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        provider = OtherCinemaProvider()
        with patch("urllib.request.urlopen", side_effect=[make_cp932_resp(sample_html)]):
            resp = provider.get_schedule_response("cinemavillage8", date(2026, 12, 3))
            self.assertEqual(resp.theater_name, "シネマヴィレッジ8・イオン柏")
            self.assertEqual(len(resp.movies), 3)

        http_404 = urllib.error.HTTPError(
            "https://www.cinemavillage8.com/timetable/timetable.html",
            404,
            "Not Found",
            {},
            io.BytesIO(b""),
        )
        try:
            with patch("urllib.request.urlopen", side_effect=http_404):
                self.assertEqual(
                    provider.fetch_movies("cinemavillage8", date(2026, 12, 3)), []
                )
        finally:
            http_404.close()


class TestIwateTheaters(unittest.TestCase):
    def test_chugeki_schedule_booking_and_closed_days(self):
        self.assertEqual(
            validate_chugeki_booking_url(
                "https://app.eigaland.com/booking?&scheduleId=6b0cd1cf31a52422e254c06f"
            ),
            "https://app.eigaland.com/booking?scheduleId=6b0cd1cf31a52422e254c06f",
        )
        self.assertEqual(
            validate_chugeki_booking_url("https://evil.example.com/booking?scheduleId=abc"),
            "",
        )
        self.assertEqual(validate_chugeki_booking_url("#"), "")

        sample_html = """
        <div class="panel tab-0 is-show">
          <h3 id="day0">2026/12/03(木)</h3>
          <div>只今システムの調整中です。</div>
        </div>
        <div class="panel tab-1">
          <h3 id="day1">2026/12/04(金)</h3>
          <div>
            <div>
              <h4 id="6b0cd1cf" class="movietitle">侍タイムスリッパー</h4>
              <p class="min">上映時間：132分</p>
              <ul class="timetable">
                <li><div><span class="starttime">14:30</span> ～ <span class="endtime">16:45</span></div>
                    <div><a class="ticketbtn ticketbtn1" href="https://app.eigaland.com/booking?&scheduleId=6b0cd1cf31a52422e254c06f">チケット購入</a></div>
                </li>
              </ul>
              <h4 id="6b0cd2b1" class="movietitle">アメリカン・ユートピア</h4>
              <p class="min">上映時間：106分</p>
              <ul class="timetable">
                <li><div><span class="starttime">18:45</span> ～ <span class="endtime">20:35</span></div>
                    <div>【字幕】<a class="ticketbtn ticketbtn1" href="https://app.eigaland.com/booking?&scheduleId=6b0cd2b13cbf37648cfa437b">チケット購入</a></div>
                </li>
                <li><div><span class="starttime">20:45</span> ～ <span class="endtime">22:50</span></div>
                    <div>【字幕】<a class="ticketbtn ticketbtn2" href="#">販売時間外</a></div>
                </li>
              </ul>
            </div>
          </div>
        </div>
        <div class="panel tab-2">
          <h3 id="day2">2026/12/05(土)</h3>
          <div>本日は休館日です。</div>
        </div>
        """

        # システム調整中日は休館扱いせず movies=[], message=None
        self.assertEqual(
            parse_chugeki_schedule_html(sample_html, date(2026, 12, 3)), []
        )
        self.assertFalse(is_chugeki_closed_date(sample_html, date(2026, 12, 3)))

        # 明示的休館日
        self.assertTrue(is_chugeki_closed_date(sample_html, date(2026, 12, 5)))

        # 上映日 (12/4): 予約URL、販売時間外(UNSOLD)、【字幕】タイトル付与を検証
        dec4 = parse_chugeki_schedule_html(sample_html, date(2026, 12, 4))
        self.assertEqual(
            [m.movie_title for m in dec4],
            ["侍タイムスリッパー", "アメリカン・ユートピア（字幕）"],
        )
        m_samurai, m_utopia = dec4
        self.assertEqual(m_samurai.info_url, "https://chugeki.jp/")
        self.assertEqual(
            m_samurai.screenings[0].booking_url,
            "https://app.eigaland.com/booking?scheduleId=6b0cd1cf31a52422e254c06f",
        )
        self.assertEqual(m_samurai.screenings[0].seat_status, SeatStatus.UNKNOWN)

        self.assertEqual(len(m_utopia.screenings), 2)
        self.assertEqual(
            m_utopia.screenings[0].booking_url,
            "https://app.eigaland.com/booking?scheduleId=6b0cd2b13cbf37648cfa437b",
        )
        self.assertEqual(m_utopia.screenings[1].seat_status, SeatStatus.UNSOLD)
        self.assertEqual(m_utopia.screenings[1].booking_url, "")

        def make_resp(text):
            r = unittest.mock.MagicMock()
            r.read.return_value = text.encode("utf-8")
            r.__enter__.return_value = r
            r.__exit__.return_value = False
            return r

        provider = OtherCinemaProvider()
        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            closed_resp = provider.get_schedule_response("morioka_chugeki", date(2026, 12, 5))
            self.assertEqual(closed_resp.movies, [])
            self.assertEqual(closed_resp.message, "休館日です")

        with patch("urllib.request.urlopen", side_effect=[make_resp(sample_html)]):
            adj_resp = provider.get_schedule_response("morioka_chugeki", date(2026, 12, 3))
            self.assertEqual(adj_resp.movies, [])
            self.assertIsNone(adj_resp.message)

    def test_morioka_lumiere_schedule_en_dash_and_url_sanitizer(self):
        self.assertEqual(
            build_morioka_lumiere_info_url(
                "https://nanbukogyo.jp",
                "https://nanbukogyo.jp/morioka/movie/movie-6511/",
                fallback="https://nanbukogyo.jp/morioka/",
            ),
            "https://nanbukogyo.jp/morioka/movie/movie-6511/",
        )
        self.assertEqual(
            build_morioka_lumiere_info_url(
                "https://nanbukogyo.jp",
                "https://evil.example.com/movie-6511/",
                fallback="https://nanbukogyo.jp/morioka/",
            ),
            "https://nanbukogyo.jp/morioka/",
        )

        sample_html = """
        <div class="sche-box">
          <h3>
            <span class="sc-new">NEW!!</span>
            <a href="https://nanbukogyo.jp/morioka/movie/movie-6511/">NOFX：40 Years of Fuckin’ Up<span class="movie-kubun">R15+</span></a>
          </h3>
          <p class="mv-hbn cf">
            <span class="m-rumi">盛岡ルミエール1</span>
            <span class="mv-maintime">＜上映時間126分＞</span>
          </p>
          <div class="sc-list-wrap">
            <ul class="sc-list cf">
              <li>
                <div class="days"><div class="days-in">12/3<span>(木)</span></div></div>
                <div class="thanks"><span>休館日</span></div>
              </li>
              <li>
                <div class="days"><div class="days-in">12/4<span>(金)</span></div></div>
                <div class="thanks"></div>
                <ul class="time">
                  <li>12:20 &#8211; <span>14:30</span></li>
                  <li>14:50 &#8211; <span>17:00</span></li>
                </ul>
              </li>
            </ul>
          </div>
        </div>
        <div class="sche-box">
          <h3>
            <a href="https://nanbukogyo.jp/morioka/movie/movie-6657/">【小西晴子監督舞台挨拶】ロンガの海<span class="movie-kubun">G</span></a>
          </h3>
          <p class="mv-hbn cf">
            <span class="m-rumi-2">盛岡ルミエール2</span>
            <span class="mv-maintime">＜上映時間83分＞</span>
          </p>
          <p class="mv-text">※12/5（土）小西晴子監督 舞台挨拶付上映</p>
          <div class="sc-list-wrap">
            <ul class="sc-list cf">
              <li>
                <div class="days"><div class="days-in">12/3<span>(木)</span></div></div>
                <div class="thanks"></div>
                <ul class="time">
                  <li>14:10 &#8211; <span>15:40</span></li>
                </ul>
              </li>
              <li>
                <div class="days"><div class="days-in">12/4<span>(金)</span></div></div>
                <div class="thanks"></div>
              </li>
            </ul>
          </div>
        </div>
        """

        dec3 = parse_morioka_lumiere_schedule_html(sample_html, date(2026, 12, 3))
        self.assertEqual(len(dec3), 1)
        self.assertEqual(dec3[0].movie_title, "【小西晴子監督舞台挨拶】ロンガの海")
        self.assertEqual(dec3[0].screenings[0].screen_name, "盛岡ルミエール2")
        self.assertEqual(
            (dec3[0].screenings[0].start_time, dec3[0].screenings[0].end_time),
            ("14:10", "15:40"),
        )
        self.assertIn("舞台挨拶", dec3[0].screenings[0].tags)

        dec4 = parse_morioka_lumiere_schedule_html(sample_html, date(2026, 12, 4))
        self.assertEqual(len(dec4), 1)
        self.assertEqual(dec4[0].movie_title, "NOFX：40 Years of Fuckin’ Up")
        self.assertEqual(dec4[0].screenings[0].screen_name, "盛岡ルミエール1")
        self.assertEqual(
            [(s.start_time, s.end_time) for s in dec4[0].screenings],
            [("12:20", "14:30"), ("14:50", "17:00")],
        )
        self.assertEqual(
            dec4[0].info_url, "https://nanbukogyo.jp/morioka/movie/movie-6511/"
        )

        # 全ボックスが特定日で休館表記のみなら休館判定されること
        closed_html = sample_html.split('<div class="sche-box">', 2)[1]
        closed_only = '<div class="sche-box">' + closed_html
        self.assertTrue(is_morioka_lumiere_closed_date(closed_only, date(2026, 12, 3)))
        self.assertFalse(is_morioka_lumiere_closed_date(closed_only, date(2026, 12, 4)))

    def test_official_link_provider_no_network_calls(self):
        provider = OtherCinemaProvider()
        with patch(
            "urllib.request.urlopen",
            side_effect=AssertionError("OfficialLinkProvider must not perform network requests"),
        ):
            self.assertEqual(
                provider.fetch_movies("ichinoseki_cineplaza", date(2026, 12, 3)), []
            )
            self.assertEqual(
                provider.fetch_movies("cinema_de_aeru", date(2026, 12, 3)), []
            )

            resp_ichinoseki = provider.get_schedule_response(
                "ichinoseki_cineplaza", date(2026, 12, 3)
            )
            self.assertEqual(resp_ichinoseki.movies, [])
            self.assertEqual(
                resp_ichinoseki.schedule_source_url, "https://x.com/339kWJ7OsjUkGns"
            )
            self.assertEqual(resp_ichinoseki.message, OFFICIAL_LINK_MESSAGE)

            resp_aeru = provider.get_schedule_response(
                "cinema_de_aeru", date(2026, 12, 3)
            )
            self.assertEqual(resp_aeru.movies, [])
            self.assertEqual(
                resp_aeru.schedule_source_url, "https://www.cinemadeaeru.com/"
            )
            self.assertEqual(resp_aeru.message, OFFICIAL_LINK_MESSAGE)


class TestAkitaTheaters(unittest.TestCase):
    def test_alve_theater_json_parsing_and_seat_statuses(self):
        import json as json_lib
        from scraper.sanitizer import UnsafeUrlError, build_safe_url

        self.assertEqual(
            clean_alve_movie_title("隣人たち【2026年12月3日 終了予定】"),
            "隣人たち",
        )
        self.assertEqual(
            map_alve_seat_status("◯ 余裕あり", True, 50), SeatStatus.AVAILABLE
        )
        self.assertEqual(
            map_alve_seat_status("△ 残少", True, 5), SeatStatus.FEW
        )
        self.assertEqual(
            map_alve_seat_status("× 満席", False, 0), SeatStatus.FULL
        )
        self.assertEqual(
            map_alve_seat_status("◯ 余裕あり", True, 0), SeatStatus.FULL
        )
        self.assertEqual(
            map_alve_seat_status("- 販売対象外", False, 120), SeatStatus.UNSOLD
        )

        sample_payload = [
            {
                "movieDetail": {
                    "movieId": "6acd7dd36241f60c82f77603",
                    "movieName": "隣人たち【2026年12月3日 終了予定】",
                    "originalName": "MOTHERS' INSTINCT",
                },
                "houseList": [
                    {
                        "houseName": "シアター 1",
                        "versions": "2D",
                        "showList": [
                            {
                                "showId": "show_unsold",
                                "startTime": "2026-12-03T09:00:00+09:00",
                                "endTime": "2026-12-03T10:40:00+09:00",
                                "version": "2D",
                                "version2": "字幕",
                                "version3": [],
                                "screenName": "シアター 1",
                                "ticketingUrl": "https://app.eigaland.com/booking?&scheduleId=show_unsold",
                                "remainingSeat": 125,
                                "congestionStatus": "- 販売対象外",
                                "purchasable": False,
                            },
                            {
                                "showId": "show_few",
                                "startTime": "2026-12-03T13:15:00+09:00",
                                "endTime": "2026-12-03T14:55:00+09:00",
                                "version": "2D",
                                "version2": "字幕",
                                "version3": [],
                                "screenName": "シアター 2",
                                "ticketingUrl": "https://app.eigaland.com/booking?&scheduleId=show_few",
                                "remainingSeat": 3,
                                "congestionStatus": "△ 残少",
                                "purchasable": True,
                            },
                            {
                                "showId": "show_full",
                                "startTime": "2026-12-03T18:00:00+09:00",
                                "endTime": "2026-12-03T19:40:00+09:00",
                                "version": "2D",
                                "version2": "吹替",
                                "version3": [],
                                "screenName": "シアター 3",
                                "ticketingUrl": "https://app.eigaland.com/booking?&scheduleId=show_full",
                                "remainingSeat": 0,
                                "congestionStatus": "× 満席",
                                "purchasable": False,
                            },
                        ],
                    }
                ],
            },
            {
                "movieDetail": {
                    "movieId": "6acd7e476241f60c82f77604",
                    "movieName": "君の話",
                    "originalName": "",
                },
                "houseList": [
                    {
                        "houseName": "シアター 1",
                        "versions": "2D",
                        "showList": [
                            {
                                "showId": "show_avail",
                                "startTime": "2026-12-03T10:15:00+09:00",
                                "endTime": "2026-12-03T12:20:00+09:00",
                                "version": "2D",
                                "version2": "なし",
                                "version3": [],
                                "screenName": "シアター 1",
                                "ticketingUrl": "https://app.eigaland.com/booking?&scheduleId=show_avail",
                                "remainingSeat": 100,
                                "congestionStatus": "◯ 余裕あり",
                                "purchasable": True,
                            }
                        ],
                    }
                ],
            },
        ]

        movies = parse_alve_schedule_json(
            json_lib.dumps(sample_payload), date(2026, 12, 3)
        )
        self.assertEqual(
            [m.movie_title for m in movies],
            ["隣人たち（字幕）", "君の話", "隣人たち（吹替）"],
        )

        m_sub = movies[0]
        self.assertEqual(m_sub.movie_title_en, "MOTHERS' INSTINCT")
        self.assertEqual(
            m_sub.info_url,
            "https://alvetheater.com/showing/6acd7dd36241f60c82f77603",
        )
        self.assertEqual(len(m_sub.screenings), 2)
        s0, s1 = m_sub.screenings
        self.assertEqual((s0.screen_name, s0.start_time, s0.end_time, s0.seat_status, s0.booking_url), ("シアター1", "09:00", "10:40", SeatStatus.UNSOLD, ""))
        self.assertEqual(
            (s1.screen_name, s1.start_time, s1.end_time, s1.seat_status, s1.booking_url),
            (
                "シアター2",
                "13:15",
                "14:55",
                SeatStatus.FEW,
                "https://app.eigaland.com/booking?scheduleId=show_few",
            ),
        )

        m_kimi = movies[1]
        self.assertIsNone(m_kimi.movie_title_en)
        self.assertEqual(m_kimi.screenings[0].seat_status, SeatStatus.AVAILABLE)
        self.assertEqual(
            m_kimi.screenings[0].booking_url,
            "https://app.eigaland.com/booking?scheduleId=show_avail",
        )

        m_dub = movies[2]
        self.assertEqual(m_dub.screenings[0].seat_status, SeatStatus.FULL)
        self.assertEqual(m_dub.screenings[0].booking_url, "")

        self.assertEqual(parse_alve_schedule_json("", date(2026, 12, 3)), [])

        # レガシーHTTP例外 (onariza.oodate.or.jp のみ許可、他ドメイン http:// は拒否)
        self.assertEqual(
            build_safe_url("http://onariza.oodate.or.jp/"),
            "http://onariza.oodate.or.jp/",
        )
        with self.assertRaises(UnsafeUrlError):
            build_safe_url("http://alvetheater.com/")

    def test_akita_official_link_theaters_no_network_calls(self):
        provider = OtherCinemaProvider()
        with patch(
            "urllib.request.urlopen",
            side_effect=AssertionError("OfficialLinkProvider must not perform network requests"),
        ):
            self.assertEqual(provider.fetch_movies("onariza", date(2026, 12, 3)), [])
            self.assertEqual(
                provider.fetch_movies("outcrop_cinema", date(2026, 12, 3)), []
            )

            resp_onariza = provider.get_schedule_response("onariza", date(2026, 12, 3))
            self.assertEqual(resp_onariza.movies, [])
            self.assertEqual(
                resp_onariza.schedule_source_url, "http://onariza.oodate.or.jp/"
            )
            self.assertEqual(resp_onariza.message, OFFICIAL_LINK_MESSAGE)

            resp_outcrop = provider.get_schedule_response(
                "outcrop_cinema", date(2026, 12, 3)
            )
            self.assertEqual(resp_outcrop.movies, [])
            self.assertEqual(
                resp_outcrop.schedule_source_url, "https://cinema.outcrop.jp/"
            )
            self.assertEqual(resp_outcrop.message, OFFICIAL_LINK_MESSAGE)


class TestYamagataTheaters(unittest.TestCase):
    def test_movieon_yamagata_cineticket_dispatch_and_mx4d_tags(self):
        provider = OtherCinemaProvider()
        info, sub_provider = provider._resolve_provider("movieon_yamagata")
        self.assertEqual(info["adapter"], "cineticket")
        self.assertEqual(info["base_url"], "https://movieon.cineticket.jp")
        self.assertEqual(info["schedule_path_prefix"], "theater/yamagata")
        self.assertIsInstance(sub_provider, CineticketProvider)
        self.assertEqual(
            sub_provider.resolve_movie_info_url("movieon_yamagata"),
            "https://movieon.jp/",
        )

        sample_html = """
        <div id="dateJouei20261204">
          <div class="movie-panel">
            <div class="title-jp">【4D】ゴジラ-0.0</div>
            <div class="movie-schedule" data-screen="20" data-date="20261204" data-title-full="1742-0" data-start="1735">
              <span class="movie-schedule-begin">17:35</span>
              <span class="movie-schedule-end">19:45</span>
              <span class="screen-name">シアター２</span>
            </div>
            <div class="movie-schedule" data-screen="100" data-date="20261204" data-title-full="1742-1" data-start="2010">
              <span class="movie-schedule-begin">20:10</span>
              <span class="movie-schedule-end">22:20</span>
              <span class="screen-name">シアタｰ10</span>
            </div>
          </div>
        </div>
        """
        availability = [
            {
                "screen_code": 20,
                "date_jouei": "20261204",
                "title_full": "1742-0",
                "time_begin": "1735",
                "in_time": "1",
                "is_empty": "",
                "is_window": "",
                "is_few": "",
                "is_not_sell": "",
            },
            {
                "screen_code": 100,
                "date_jouei": "20261204",
                "title_full": "1742-1",
                "time_begin": "2010",
                "in_time": "1",
                "is_empty": "",
                "is_window": "",
                "is_few": "1",
                "is_not_sell": "",
            },
        ]

        movies = parse_cineticket_schedule_html(
            html=sample_html,
            target_date=date(2026, 12, 4),
            theater_id="movieon_yamagata",
            availability_items=availability,
            booking_url_builder=sub_provider.build_booking_url,
            info_url=sub_provider.resolve_movie_info_url("movieon_yamagata"),
            theater_info=info,
        )
        self.assertEqual(len(movies), 1)
        m = movies[0]
        self.assertEqual(m.info_url, "https://movieon.jp/")
        self.assertEqual(len(m.screenings), 2)

        s_mx4d, s_t10 = m.screenings
        self.assertEqual(s_mx4d.screen_name, "シアター2")
        self.assertIn("MX4D", s_mx4d.tags)
        self.assertEqual(s_mx4d.seat_status, SeatStatus.AVAILABLE)
        self.assertEqual(
            s_mx4d.booking_url,
            "https://movieon.cineticket.jp/theater/yamagata/screen/20/select_seat_pre?date=20261204&title=1742-0&start=1735&early=0",
        )

        self.assertEqual(s_t10.screen_name, "シアター10")
        self.assertNotIn("MX4D", s_t10.tags)
        self.assertEqual(s_t10.seat_status, SeatStatus.FEW)
        self.assertEqual(
            s_t10.booking_url,
            "https://movieon.cineticket.jp/theater/yamagata/screen/100/select_seat_pre?date=20261204&title=1742-1&start=2010&early=0",
        )

    def test_sboticket_parsing_statuses_security_and_closed_days(self):
        base_url = "https://tsuruokamachikine.sboticket.net"

        # ステータス判定網羅
        self.assertEqual(
            map_sboticket_seat_status(
                '<span>◎</span><a href="https://tsuruokamachikine.sboticket.net/reserve?schedule=15195">購入する</a>'
            ),
            (
                SeatStatus.AVAILABLE,
                True,
                "https://tsuruokamachikine.sboticket.net/reserve?schedule=15195",
            ),
        )
        self.assertEqual(
            map_sboticket_seat_status(
                '<span>○</span><a href="/reserve?schedule=15196">購入する</a>'
            ),
            (SeatStatus.AVAILABLE, True, "/reserve?schedule=15196"),
        )
        self.assertEqual(
            map_sboticket_seat_status(
                '<span>△</span><a href="/reserve?schedule=15197">購入する</a>'
            ),
            (SeatStatus.FEW, True, "/reserve?schedule=15197"),
        )
        self.assertEqual(
            map_sboticket_seat_status(
                '<span>◎</span><span class="counterSales">窓口販売</span>'
            ),
            (SeatStatus.AVAILABLE, False, ""),
        )
        self.assertEqual(
            map_sboticket_seat_status(
                '<span>×</span><span class="counterSales">販売終了</span>'
            ),
            (SeatStatus.FULL, False, ""),
        )
        self.assertEqual(
            map_sboticket_seat_status("<span></span>"),
            (SeatStatus.UNSOLD, False, ""),
        )

        # URLサニタイズ検証
        self.assertEqual(
            validate_sboticket_booking_url(
                base_url,
                "https://tsuruokamachikine.sboticket.net/reserve?schedule=15195",
            ),
            (
                "https://tsuruokamachikine.sboticket.net/reserve?schedule=15195",
                "15195",
            ),
        )
        self.assertEqual(
            validate_sboticket_booking_url(
                base_url, "https://evil.example.com/reserve?schedule=1"
            ),
            ("", ""),
        )
        self.assertEqual(
            validate_sboticket_booking_url(
                base_url, "http://tsuruokamachikine.sboticket.net/reserve?schedule=1"
            ),
            ("", ""),
        )
        self.assertEqual(
            validate_sboticket_booking_url(base_url, "/reserve?schedule=../bad"),
            ("", ""),
        )

        sample_html = """
        <article id="schedule">
          <div id="scheduleByDay">
            <div class="content" data-date="20261203">
              <h3 data-content-id="1" data-date="20261203" data-day="木">12/3(木)</h3>
              <div data-content-id="1">
                <section>
                  <div class="title_rating">わたしの知らない子どもたち</div>
                  <div class="title_rating_area"><p class="rating_icon">PG12</p></div>
                  <ul class="time">
                    <li>
                      <div class="timeTxt">09:10 〜 11:44 </div>
                      <div class="ticket"><span></span></div>
                    </li>
                    <li>
                      <div class="timeTxt">18:55 〜 20:34 </div>
                      <div class="ticket">
                        <span>◎</span>
                        <a href="https://tsuruokamachikine.sboticket.net/reserve?schedule=15195">購入する</a>
                      </div>
                    </li>
                  </ul>
                </section>
              </div>
              <div data-content-id="1">
                <section>
                  <div class="title">またまたあぶない刑事 4Kデジタルリマスター</div>
                  <ul class="time">
                    <li>
                      <div class="timeTxt">11:20 〜 12:59 </div>
                      <div class="ticket">
                        <span>◎</span>
                        <span class="counterSales">窓口販売</span>
                      </div>
                    </li>
                  </ul>
                </section>
              </div>
            </div>
            <div class="content" data-date="20261208">
              <h3 data-content-id="6" data-date="20261208" data-day="火">12/8(火)</h3>
              <div data-content-id="6" class="emp"></div>
            </div>
            <div class="content" data-date="20261209">
              <h3 data-content-id="7" data-date="20261209" data-day="水">12/9(水)</h3>
              <div data-content-id="7">
                <section>
                  <div class="title">クイーン：ブダペスト</div>
                  <ul class="time">
                    <li>
                      <div class="timeTxt">13:10 〜 14:49 </div>
                      <div class="ticket">
                        <span>△</span>
                        <a href="https://tsuruokamachikine.sboticket.net/reserve?schedule=15210">購入する</a>
                      </div>
                    </li>
                  </ul>
                </section>
              </div>
            </div>
            <div class="content" data-date="20261215">
              <h3 data-content-id="13" data-date="20261215" data-day="火">12/15(火)</h3>
              <div data-content-id="13" class="emp"></div>
            </div>
          </div>
        </article>
        """

        movies_dec3 = parse_sboticket_schedule_html(
            html=sample_html,
            target_date=date(2026, 12, 3),
            theater_id="tsuruoka_machikine",
            base_url=base_url,
            info_url="https://www.machikine.net/",
        )
        self.assertEqual(
            [m.movie_title for m in movies_dec3],
            [
                "わたしの知らない子どもたち",
                "またまたあぶない刑事 4Kデジタルリマスター",
            ],
        )
        self.assertEqual(movies_dec3[0].info_url, "https://www.machikine.net/")
        s_unsold, s_buy = movies_dec3[0].screenings
        self.assertEqual(
            (s_unsold.start_time, s_unsold.end_time, s_unsold.seat_status, s_unsold.booking_url),
            ("09:10", "11:44", SeatStatus.UNSOLD, ""),
        )
        self.assertEqual(
            (s_buy.start_time, s_buy.end_time, s_buy.seat_status, s_buy.booking_url),
            (
                "18:55",
                "20:34",
                SeatStatus.AVAILABLE,
                "https://tsuruokamachikine.sboticket.net/reserve?schedule=15195",
            ),
        )
        s_counter = movies_dec3[1].screenings[0]
        self.assertEqual(
            (s_counter.seat_status, s_counter.booking_url, s_counter.screen_name),
            (SeatStatus.AVAILABLE, "", "スクリーン未定"),
        )

        # 休館日判定 (公開範囲内の火曜 12/8 は休館日、範囲外未発表 12/15 は非休館日)
        self.assertTrue(
            is_sboticket_closed_date(sample_html, date(2026, 12, 8), [1])
        )
        self.assertFalse(
            is_sboticket_closed_date(sample_html, date(2026, 12, 9), [1])
        )
        self.assertFalse(
            is_sboticket_closed_date(sample_html, date(2026, 12, 15), [1])
        )

        provider = OtherCinemaProvider()
        with patch.object(
            SboTicketProvider, "_fetch_html", return_value=sample_html
        ):
            resp_closed = provider.get_schedule_response(
                "tsuruoka_machikine", date(2026, 12, 8)
            )
            self.assertEqual(resp_closed.movies, [])
            self.assertEqual(resp_closed.message, "休館日です")

            resp_open = provider.get_schedule_response(
                "tsuruoka_machikine", date(2026, 12, 9)
            )
            self.assertEqual(len(resp_open.movies), 1)
            self.assertIsNone(resp_open.message)
            self.assertEqual(resp_open.movies[0].screenings[0].seat_status, SeatStatus.FEW)

            resp_unannounced = provider.get_schedule_response(
                "tsuruoka_machikine", date(2026, 12, 15)
            )
            self.assertEqual(resp_unannounced.movies, [])
            self.assertIsNone(resp_unannounced.message)


class TestMiyagiTheaters(unittest.TestCase):
    def test_cinema_rione_schedule_parsing_multi_screen_and_legacy_http(self):
        from scraper.sanitizer import UnsafeUrlError, build_safe_url

        self.assertEqual(
            clean_cinema_rione_title("汝、星のごとく&lt;PG12&gt;"),
            "汝、星のごとく",
        )
        self.assertEqual(
            clean_cinema_rione_title("バイオハザード&lt;R15＋&gt;【吹替】"),
            "バイオハザード【吹替】",
        )

        # ネストした <table><tr>...</tr></table> を2列目に含む view_today.cgi HTML + 複数スクリーン統合
        sample_html = """
        <table width="800"><tr><td>
          <table width="100%" cellspacing="1" cellpadding="0">
            <tr><td colspan="7"><font size="4">12月 3日（木）</font></td></tr>
            <tr><td bgcolor="#bbbbff"><font size="3">ゴジラ-0.0</font> <font size="2">(140分)</font></td></tr>
            <tr>
              <td align="center">1</td>
              <td><table border="0"><tr><td><img src="./data/a.jpg"></td><td><a href="https://godzilla.example/">info</a></td></tr></table></td>
              <td colspan="5">
                <div><font size="2">9:50<br>～12:10</font></div>
                <div><font size="2">15:10<br>～17:30</font></div>
              </td>
            </tr>
            <tr><td bgcolor="#bbbbff"><font size="3">汝、星のごとく&lt;PG12&gt;</font> <font size="2">(140分)</font></td></tr>
            <tr>
              <td align="center">3</td>
              <td><table border="0"><tr><td><img src="./data/b.jpg"></td></tr></table></td>
              <td colspan="5">
                <div><font size="2">12:25<br>～14:45</font></div>
              </td>
            </tr>
            <tr><td bgcolor="#bbbbff"><font size="3">ゴジラ-0.0</font> <font size="2">(140分)</font></td></tr>
            <tr>
              <td align="center">5</td>
              <td><table border="0"><tr><td><img src="./data/a.jpg"></td></tr></table></td>
              <td colspan="5">
                <div><font size="2">10:50<br>～13:10</font></div>
              </td>
            </tr>
            <tr><td bgcolor="#bbbbff"><font size="3">バイオハザード&lt;R15＋&gt;【吹替】</font> <font size="2">(100分)</font></td></tr>
            <tr>
              <td align="center">4</td>
              <td><table border="0"><tr><td><img src="./data/c.jpg"></td></tr></table></td>
              <td colspan="5">
                <div><font size="2">21:05<br>～22:45</font></div>
              </td>
            </tr>
          </table>
        </td></tr></table>
        """

        movies = parse_cinema_rione_schedule_html(
            html=sample_html,
            target_date=date(2026, 12, 3),
            theater_id="cinema_rione_furukawa",
            info_url="http://www.cinema-rione.jp/",
        )
        self.assertEqual(
            [m.movie_title for m in movies],
            ["ゴジラ-0.0", "汝、星のごとく", "バイオハザード【吹替】"],
        )
        m_godzilla = movies[0]
        self.assertEqual(m_godzilla.info_url, "http://www.cinema-rione.jp/")
        self.assertEqual(
            [(s.screen_name, s.start_time, s.end_time, s.seat_status, s.booking_url) for s in m_godzilla.screenings],
            [
                ("シアター1", "09:50", "12:10", SeatStatus.UNKNOWN, ""),
                ("シアター5", "10:50", "13:10", SeatStatus.UNKNOWN, ""),
                ("シアター1", "15:10", "17:30", SeatStatus.UNKNOWN, ""),
            ],
        )
        self.assertEqual(movies[1].screenings[0].screen_name, "シアター3")
        self.assertEqual(movies[2].screenings[0].screen_name, "シアター4")

        # 日付ヘッダ不一致時は空リスト
        self.assertEqual(
            parse_cinema_rione_schedule_html(sample_html, date(2026, 12, 4)),
            [],
        )

        # 元旦等のネスト <font color=#ff0000> ヘッダでも日付抽出できること
        holiday_html = """
        <table width="100%">
          <tr><td colspan="7"><font size="4">1月<font color="#ff0000"> 1日（金）</font></font></td></tr>
          <tr><td bgcolor="#bbbbff"><font size="3">特別上映作品</font> <font size="2">(90分)</font></td></tr>
          <tr><td>2</td><td><table border="0"><tr><td>x</td></tr></table></td><td colspan="5">10:00 ～ 11:30</td></tr>
        </table>
        """
        holiday_movies = parse_cinema_rione_schedule_html(
            holiday_html, date(2026, 1, 1)
        )
        self.assertEqual(len(holiday_movies), 1)
        self.assertEqual(
            (holiday_movies[0].screenings[0].screen_name, holiday_movies[0].screenings[0].start_time),
            ("シアター2", "10:00"),
        )

        # 未発表の空スケジュール日 vs 明示的な休館日表記の切り分け
        unannounced_html = """
        <table width="100%">
          <tr><td colspan="7"><font size="4">12月25日（金）</font></td></tr>
        </table>
        """
        closed_html = """
        <table width="100%">
          <tr><td colspan="7"><font size="4">12月25日（金）</font></td></tr>
          <tr><td colspan="7">本日は法定点検のため休館日となります。</td></tr>
        </table>
        """
        self.assertFalse(is_cinema_rione_closed_date(unannounced_html, date(2026, 12, 25)))
        self.assertTrue(is_cinema_rione_closed_date(closed_html, date(2026, 12, 25)))

        provider = OtherCinemaProvider()
        with patch.object(CinemaRioneProvider, "_fetch_html", return_value=closed_html):
            resp_closed = provider.get_schedule_response(
                "cinema_rione_furukawa", date(2026, 12, 25)
            )
            self.assertEqual(resp_closed.movies, [])
            self.assertEqual(resp_closed.message, "休館日です")

        with patch.object(
            CinemaRioneProvider, "_fetch_html", return_value=unannounced_html
        ):
            resp_empty = provider.get_schedule_response(
                "cinema_rione_furukawa", date(2026, 12, 25)
            )
            self.assertEqual(resp_empty.movies, [])
            self.assertIsNone(resp_empty.message)

        # レガシーHTTP例外は www.cinema-rione.jp のみ許可、r-ishinomaki.com の http:// は拒否
        self.assertEqual(
            build_safe_url(
                "http://www.cinema-rione.jp/main/view_today.cgi",
                query_params={"date": "20261203"},
            ),
            "http://www.cinema-rione.jp/main/view_today.cgi?date=20261203",
        )
        with self.assertRaises(UnsafeUrlError):
            build_safe_url("http://www.r-ishinomaki.com/kinematica")

    def test_theater_kinematica_official_link_no_network_calls(self):
        provider = OtherCinemaProvider()
        with patch(
            "urllib.request.urlopen",
            side_effect=AssertionError("OfficialLinkProvider must not perform network requests"),
        ):
            self.assertEqual(
                provider.fetch_movies("theater_kinematica", date(2026, 12, 3)), []
            )
            resp = provider.get_schedule_response(
                "theater_kinematica", date(2026, 12, 3)
            )
            self.assertEqual(resp.movies, [])
            self.assertEqual(
                resp.schedule_source_url, "https://www.r-ishinomaki.com/kinematica"
            )
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)


class TestIbarakiTheaters(unittest.TestCase):
    def test_amayaza_schedule_parsing_and_provider(self):
        sample_html = """
        <div class="amz">
          <div class="amz-sec">
            <div class="amz-head"><div class="amz-period">2026/12/5（<span class="amz-sat">土</span>）・12/7（月）〜 12/11（金）</div><span class="amz-tag">水曜定休</span></div>
            <div class="amz-list">
              <div class="amz-row"><div class="amz-time"><b>10:05</b><span>〜11:35</span></div><div class="amz-title">『<a href="https://amaya-za.com/2013/12/01/post-10167/">NAZA ナザ</a>』</div></div>
            </div>
          </div>
          <div class="amz-sec">
            <div class="amz-head"><div class="amz-period">2026/12/6（<span class="amz-sun">日</span>）</div><span class="amz-tag">舞台挨拶あり</span></div>
            <div class="amz-list">
              <div class="amz-row amz-limited"><div class="amz-time"><b>10:05</b><span>〜11:20</span></div><div><div class="amz-only">舞台挨拶付き上映</div><div class="amz-title">『<a href="https://amaya-za.com/2013/12/01/post-10164/">あふれた..</a>』</div></div></div>
            </div>
          </div>
          <div class="amz-sec">
            <div class="amz-head"><div class="amz-period">2026/12/19（<span class="amz-sat">土</span>）〜 12/25（金）</div><span class="amz-tag">水曜定休</span></div>
            <div class="amz-list">
              <div class="amz-row amz-retro"><div class="amz-time"><b>17:15</b><span>〜</span></div><div><div class="amz-series"><a href="https://amaya-za.com/2013/12/01/post-10214/">特集</a></div><div class="amz-days">
                <div class="amz-li"><span class="amz-d">12/19（<span class="amz-sat">土</span>）・25（金）</span><span class="amz-title">『ストレンジャー・ザン・パラダイス』</span></div>
                <div class="amz-li"><span class="amz-d">12/20（<span class="amz-sun">日</span>）</span><span class="amz-title">『ダウン・バイ・ロー』</span></div>
              </div></div></div>
            </div>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(AmayazaProvider, "_fetch_html", return_value=sample_html):
            movies_sun = provider.fetch_movies("amaya_za", date(2026, 12, 6))
            self.assertEqual(len(movies_sun), 1)
            self.assertEqual(movies_sun[0].movie_title, "あふれた..")
            self.assertEqual(movies_sun[0].screenings[0].tags, ["舞台挨拶付き上映"])
            self.assertEqual(
                movies_sun[0].info_url,
                "https://amaya-za.com/2013/12/01/post-10164/",
            )

            # 12/9 は水曜定休のため 0 件
            self.assertEqual(provider.fetch_movies("amaya_za", date(2026, 12, 9)), [])

            # 日替わり特集（12/19 と 12/20 で別作品、12/23 は水曜定休）
            movies_19 = provider.fetch_movies("amaya_za", date(2026, 12, 19))
            self.assertEqual(movies_19[0].movie_title, "ストレンジャー・ザン・パラダイス")
            self.assertEqual(movies_19[0].screenings[0].start_time, "17:15")
            self.assertEqual(movies_19[0].screenings[0].end_time, "")
            movies_20 = provider.fetch_movies("amaya_za", date(2026, 12, 20))
            self.assertEqual(movies_20[0].movie_title, "ダウン・バイ・ロー")
            self.assertEqual(provider.fetch_movies("amaya_za", date(2026, 12, 23)), [])

    def test_pole2hall_schedule_parsing_and_provider(self):
        sample_html = """
        <div>
          <h4 class="elementor-heading-title elementor-size-default">映画『Michael／マイケル』</h4>
          <p>12月4日（金）～12月10日（木）<br />10:15～12:27<br />15:10～17:22</p>
          <h4 class="elementor-heading-title elementor-size-default">『スパイダーマン　ブランド・ニューデイ（吹替版）』\u200b</h4>
          <p>12月4日（金）～12月10日（木）<br />16:00～18:28</p>
          <h2>上映予定作品</h2>
          <h4 class="elementor-heading-title elementor-size-default">映画『次回作』</h4>
          <p>12月11日（金）～</p>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(Pole2HallProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("pole2hall", date(2026, 12, 7))
            self.assertEqual(len(movies), 2)
            self.assertEqual(movies[0].movie_title, "Michael／マイケル")
            self.assertEqual(len(movies[0].screenings), 2)
            self.assertEqual(movies[0].screenings[0].screen_name, "スクリーン未定")
            self.assertEqual(movies[0].screenings[0].start_time, "10:15")
            self.assertEqual(movies[0].screenings[0].end_time, "12:27")
            self.assertEqual(
                movies[1].movie_title, "スパイダーマン ブランド・ニューデイ（吹替版）"
            )
            self.assertEqual(provider.fetch_movies("pole2hall", date(2026, 12, 11)), [])

    def test_ibaraki_cineticket_and_image_schedule_theaters(self):
        provider = OtherCinemaProvider()
        booking_url = provider.build_booking_url(
            "cinema_sunrise",
            "evt1",
            {
                "screen": "100",
                "date": "20261207",
                "title": "20355-0",
                "start": "1030",
            },
        )
        self.assertEqual(
            booking_url,
            "https://cinemasunrise.cineticket.jp/theater/hitachi/screen/100/select_seat_pre"
            "?date=20261207&title=20355-0&start=1030&early=0",
        )

        sample_tc_html = """
        <main id="content_area">
          <figure class="wp-block-image">
            <img src="https://tsuchiura-central.jp/wp-content/uploads/2026/11/11281218-1.png" />
          </figure>
        </main>
        """
        with patch.object(ImageScheduleProvider, "_fetch_html", return_value=sample_tc_html):
            resp = provider.get_schedule_response("tsuchiura_central", date(2026, 12, 7))
            self.assertEqual(resp.movies, [])
            self.assertEqual(
                resp.schedule_images,
                ["https://tsuchiura-central.jp/wp-content/uploads/2026/11/11281218-1.png"],
            )
            self.assertEqual(
                resp.schedule_source_url,
                "https://tsuchiura-central.jp/%E4%B8%8A%E6%98%A0%E6%99%82%E9%96%93",
            )


class TestTochigiTheaters(unittest.TestCase):
    def test_ginsee_v1_schedule_parsing_and_provider(self):
        v1_payload = {
            "theaterName": "小山シネマハーヴェスト",
            "inMaintenance": False,
            "schedules": [
                {
                    "date": "2026-12-07",
                    "events": [],
                    "movies": [
                        {
                            "code": "1418",
                            "branch": "0",
                            "title": "お姉ちゃんの翠くん",
                            "times": [
                                {
                                    "startTime": "8:35",
                                    "endTime": "10:40",
                                    "screen": "5",
                                    "status": "afford",
                                    "url": "https://ginsee.cineticket.jp/ch/theater/cinemaharvest/screen/50/select_seat_pre?date=20261207&title=1418-0&start=0835&early=0",
                                },
                                {
                                    "startTime": "13:25",
                                    "endTime": "15:30",
                                    "screen": "5",
                                    "status": "little",
                                    "url": "https://evil.example.com/phish",
                                },
                            ],
                        }
                    ],
                }
            ],
        }
        import json

        provider = OtherCinemaProvider()
        with patch.object(GinseeProvider, "_fetch_html", return_value=json.dumps(v1_payload)):
            movies = provider.fetch_movies("oyama_cinema_harvest", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "お姉ちゃんの翠くん")
            self.assertEqual(movies[0].movie_id, "1418-0")
            self.assertEqual(len(movies[0].screenings), 2)
            s0, s1 = movies[0].screenings
            self.assertEqual(s0.screen_name, "スクリーン5")
            self.assertEqual(s0.start_time, "08:35")
            self.assertEqual(s0.end_time, "10:40")
            self.assertEqual(s0.seat_status, SeatStatus.AVAILABLE)
            self.assertTrue(s0.booking_url.startswith("https://ginsee.cineticket.jp/"))
            self.assertEqual(s1.seat_status, SeatStatus.FEW)
            self.assertEqual(s1.booking_url, "")

            # 休館日（schedules に日付なし）
            self.assertEqual(provider.fetch_movies("oyama_cinema_roble", date(2026, 12, 8)), [])

    def test_ginsee_v2_schedule_parsing_and_provider(self):
        v2_payload = {
            "theaterName": "宇都宮ヒカリ座",
            "inMaintenance": False,
            "movies": [
                {"id": 1440, "name": "【字幕】アングスト/不安 4K"},
            ],
            "schedules": [
                {
                    "screeningDate": "2026-12-07",
                    "movieId": 1440,
                    "screeningTimes": [
                        {"screenId": 28, "screenName": "2", "beginTime": "16:50", "endTime": "18:20"}
                    ],
                },
                {
                    "screeningDate": "2026-12-07",
                    "movieId": 1440,
                    "screeningTimes": [
                        {"screenId": 29, "screenName": "3", "beginTime": "19:00", "endTime": "20:30"}
                    ],
                },
            ],
        }
        import json

        provider = OtherCinemaProvider()
        with patch.object(GinseeProvider, "_fetch_html", return_value=json.dumps(v2_payload)):
            movies = provider.fetch_movies("utsunomiya_hikariza", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "【字幕】アングスト/不安 4K")
            self.assertEqual(len(movies[0].screenings), 2)
            self.assertEqual(movies[0].screenings[0].screen_name, "スクリーン2")
            self.assertEqual(movies[0].screenings[0].seat_status, SeatStatus.UNKNOWN)
            self.assertEqual(movies[0].screenings[1].screen_name, "スクリーン3")
            self.assertEqual(provider.fetch_movies("utsunomiya_hikariza", date(2026, 12, 8)), [])


class TestChibaTheaters(unittest.TestCase):
    def test_keisei_rosa10_cineticket_booking_url(self):
        provider = OtherCinemaProvider()
        url = provider.build_booking_url(
            "keisei_rosa10",
            "evt1",
            {
                "screen": "40",
                "date": "20261207",
                "title": "1001-0",
                "start": "0900",
            },
        )
        self.assertEqual(
            url,
            "https://rosa10.cineticket.jp/theater/keisei/screen/40/select_seat_pre"
            "?date=20261207&title=1001-0&start=0900&early=0",
        )

    def test_eigaland_web_kinejun_provider(self):
        import json

        payload = [
            {
                "movieDetail": {"movieId": "m100", "movieName": "テスト映画"},
                "houseList": [
                    {
                        "houseName": "スクリーン３",
                        "showList": [
                            {
                                "showId": "sh1",
                                "startTime": "2026-12-07T09:40:00+09:00",
                                "endTime": "2026-12-07T11:25:00+09:00",
                                "version": "2D",
                                "screenName": "スクリーン３",
                                "ticketingUrl": "https://app.eigaland.com/booking?&scheduleId=sh1",
                                "remainingSeat": 100,
                                "congestionStatus": "◯ 余裕あり",
                                "purchasable": True,
                            },
                            {
                                "showId": "sh2",
                                "startTime": "2026-12-07T14:00:00+09:00",
                                "endTime": "2026-12-07T15:45:00+09:00",
                                "version": "2D",
                                "screenName": "スクリーン３",
                                "ticketingUrl": "https://evil.example.com/phish",
                                "remainingSeat": 5,
                                "congestionStatus": "△ 残りわずか",
                                "purchasable": True,
                            },
                        ],
                    }
                ],
            }
        ]
        provider = OtherCinemaProvider()
        with patch.object(EigalandWebProvider, "_fetch_html", return_value=json.dumps(payload)):
            movies = provider.fetch_movies("kinejun_theater", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "テスト映画")
            s0, s1 = movies[0].screenings
            self.assertEqual(s0.screen_name, "スクリーン3")
            self.assertEqual(s0.start_time, "09:40")
            self.assertEqual(s0.end_time, "11:25")
            self.assertEqual(s0.seat_status, SeatStatus.AVAILABLE)
            self.assertTrue(s0.booking_url.startswith("https://app.eigaland.com/"))
            self.assertEqual(s1.seat_status, SeatStatus.FEW)
            self.assertEqual(s1.booking_url, "")

    def test_humax_narita_provider(self):
        sample_html = """
        <div class="schedule-content" data-tab-content="schedule" data-schedule-date="2026-12-07">
          <h3 class="schedule-movie-information-title">[IMAX]VIVANT</h3>
          <ul class="schedule-showtime-list">
            <li class="schedule-showtime-item">
              <a href="https://login.member.humax-cinema.co.jp/purchase/guest?eventId=ev1" class="schedule-showtime-link">
                <span class="schedule-showtime-time"><span class="schedule-showtime-time-start">11:55</span>〜14:30</span>
                <span class="schedule-showtime-screen">IMAX</span>
                <span class="schedule-showtime-status">購入</span>
              </a>
            </li>
            <li class="schedule-showtime-item disabled ended">
              <a href="#" class="schedule-showtime-link">
                <span class="schedule-showtime-time"><span class="schedule-showtime-time-start">08:30</span>〜11:05</span>
                <span class="schedule-showtime-screen">スクリーン１</span>
                <span class="schedule-showtime-status ended">販売終了</span>
              </a>
            </li>
          </ul>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(HumaxProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("narita_humax", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            s_ended, s_avail = movies[0].screenings
            self.assertEqual(s_ended.start_time, "08:30")
            self.assertEqual(s_ended.end_time, "11:05")
            self.assertEqual(s_ended.screen_name, "スクリーン1")
            self.assertEqual(s_ended.seat_status, SeatStatus.UNSOLD)
            self.assertEqual(s_ended.booking_url, "")
            self.assertEqual(s_avail.screen_name, "IMAX")
            self.assertEqual(s_avail.seat_status, SeatStatus.AVAILABLE)
            self.assertIn("IMAX", s_avail.tags)
            self.assertTrue(s_avail.booking_url.startswith("https://login.member.humax-cinema.co.jp/"))

    def test_ikspiari_provider(self):
        sample_html = """
        <ul class="schedule-tab">
          <li>
            <span class="js-cinema-schedule-date-title-month">12</span>/<span class="js-cinema-schedule-date-title-day">7</span>
            <div class="schedule-day__movie__lst__box02">
              <p class="schedule-day__movie__lst__box02__ttl"><span class="schedule-day__movie__lst__box02__ttl__name">VIVANT</span></p>
              <p class="schedule-day__movie__lst__box02__ttl__en">VIVANT</p>
              <div class="schedule-day__movie__lst__box02__theater">
                <p class="schedule-day__movie__lst__box02__theater__num">シアター No.5</p>
                <div class="schedule-day__movie__lst__box02__theater__show">
                  <ul><li><p>8:30〜</p></li></ul>
                </div>
              </div>
            </div>
            <div class="schedule-day__movie__lst__box02">
              <p class="schedule-day__movie__lst__box02__ttl"><span class="schedule-day__movie__lst__box02__ttl__name">VIVANT</span></p>
              <div class="schedule-day__movie__lst__box02__theater">
                <p class="schedule-day__movie__lst__box02__theater__num">シアター No.12</p>
                <div class="schedule-day__movie__lst__box02__theater__show">
                  <ul><li><p>10:30〜</p></li></ul>
                </div>
              </div>
            </div>
          </li>
        </ul>
        """
        provider = OtherCinemaProvider()
        with patch.object(IkspiariProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("cinema_ikspiari", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "VIVANT")
            self.assertEqual(len(movies[0].screenings), 2)
            self.assertEqual(movies[0].screenings[0].screen_name, "スクリーン5")
            self.assertEqual(movies[0].screenings[0].start_time, "08:30")
            self.assertEqual(movies[0].screenings[1].screen_name, "スクリーン12")

    def test_sunmall_and_morinokoya_providers(self):
        sunmall_html = """
        <div class="schedule-panel" id="panel-2026-12-07">
          <div class="movie-item">
            <h3 class="movie-title"><a href="https://www.sunmall.jp/movie/2840/">VIVANT</a></h3>
            <div class="screening-item">
              <span class="time"><span class="start-time">9:30</span><span class="end-time">～12:08</span></span>
              <span class="screen">スクリーン1</span>
            </div>
          </div>
        </div>
        """
        morinokoya_html = """
        <script type="application/ld+json">
        {"@context":"https://schema.org","@graph":[
          {"@type":"Movie","@id":"https://morinokoya.jp/#movie-1","name":"ロンガの海"},
          {"@type":"ScreeningEvent","name":"映画『ロンガの海』上映","startDate":"2026-12-07T11:00:00+09:00","workPresented":{"@id":"https://morinokoya.jp/#movie-1"},"eventStatus":"https://schema.org/EventScheduled"}
        ]}
        </script>
        """
        provider = OtherCinemaProvider()
        with patch.object(SunmallCinemaProvider, "_fetch_html", return_value=sunmall_html):
            ms = provider.fetch_movies("sunmall_cinema", date(2026, 12, 7))
            self.assertEqual(len(ms), 1)
            self.assertEqual(ms[0].movie_title, "VIVANT")
            self.assertEqual(ms[0].info_url, "https://www.sunmall.jp/movie/2840/")
            self.assertEqual(ms[0].screenings[0].start_time, "09:30")
            self.assertEqual(ms[0].screenings[0].end_time, "12:08")

        with patch.object(MorinokoyaProvider, "_fetch_html", return_value=morinokoya_html):
            ms2 = provider.fetch_movies("morinokoya", date(2026, 12, 7))
            self.assertEqual(len(ms2), 1)
            self.assertEqual(ms2[0].movie_title, "ロンガの海")
            self.assertEqual(ms2[0].screenings[0].screen_name, "スクリーン1")
            self.assertEqual(ms2[0].screenings[0].start_time, "11:00")


class TestGunmaTheaters(unittest.TestCase):
    def test_takasaki_cc_provider(self):
        index_html = """
        <a href="./films/?movieId=2048">『となりのとらんす少女ちゃん』</a>
        """
        film_html = """
        <ul class="p-schedule__movies__ul" data-screen-schedule-date="2026-12-07">
          <li class="p-schedule__movies__li" data-screen-schedule-movie-id="2048">
            <h3 class="ttl">『となりのとらんす少女ちゃん』</h3>
            <div class="p-schedule__movies__time-table">
              <div class="p-schedule__movies__time-table__left">
                <div class="time">18:45-20:05</div>
                <span class="screen-name id-1">スクリーン1</span>
              </div>
              <a href="https://theaterpass.net/movie/2048/2" class="ticket-status available">購入する</a>
            </div>
          </li>
        </ul>
        """

        def fake_fetch(self_obj, url, **kwargs):
            if "movieId=2048" in url:
                return film_html
            return index_html

        provider = OtherCinemaProvider()
        with patch.object(TakasakiCcProvider, "_fetch_html", new=fake_fetch):
            movies = provider.fetch_movies("cinematheque_takasaki", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "となりのとらんす少女ちゃん")
            s = movies[0].screenings[0]
            self.assertEqual(s.screen_name, "スクリーン1")
            self.assertEqual(s.start_time, "18:45")
            self.assertEqual(s.end_time, "20:05")
            self.assertEqual(s.seat_status, SeatStatus.AVAILABLE)
            self.assertEqual(s.booking_url, "https://theaterpass.net/movie/2048/2")

    def test_maecine_provider(self):
        sample_html = """
        <ul class="detailBox">
          <li class="img"><a href="https://maecine.com/films/16922"><img src="x.jpg" /></a></li>
          <li class="title textBold">Michael／マイケル</li>
          <li class="screen"><span class="screen2 alphabet_bold">THEATER１</span></li>
          <li class="alphabet_bold hiduke">12/5(土)～12/11(金)</li>
          <li class="time alphabet_bold">[ 1 ] 13:00-15:20</li>
          <li class="alphabet_bold hiduke hiduke2">※休館日・毎週火曜日</li>
        </ul>
        """
        provider = OtherCinemaProvider()
        with patch.object(MaecineProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("maebashi_cinema_house", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "Michael／マイケル")
            self.assertEqual(movies[0].info_url, "https://maecine.com/films/16922")
            self.assertEqual(movies[0].screenings[0].screen_name, "THEATER1")
            self.assertEqual(movies[0].screenings[0].start_time, "13:00")
            self.assertEqual(movies[0].screenings[0].end_time, "15:20")
            # 火曜休館日は0件
            self.assertEqual(provider.fetch_movies("maebashi_cinema_house", date(2026, 12, 8)), [])

    def test_google_calendar_ical_takasaki_denkikan(self):
        sample_ics = "\r\n".join([
            "BEGIN:VCALENDAR",
            "BEGIN:VEVENT",
            "DTSTART;VALUE=DATE:20261212",
            "SUMMARY:休館日ではない終日メモ",
            "END:VEVENT",
            "BEGIN:VEVENT",
            "DTSTART:20261212T013000Z",
            "DTEND:20261212T025900Z",
            "STATUS:CONFIRMED",
            "SUMMARY:《定員につき受付終了》パウ・パトロール",
            "END:VEVENT",
            "BEGIN:VEVENT",
            "DTSTART:20261212T065000Z",
            "DTEND:20261212T085300Z",
            "STATUS:CONFIRMED",
            "SUMMARY:ノッティングヒルの恋人",
            "END:VEVENT",
            "END:VCALENDAR",
        ])
        provider = OtherCinemaProvider()
        with patch.object(GoogleCalendarIcalProvider, "_fetch_html", return_value=sample_ics):
            movies = provider.fetch_movies("takasaki_denkikan", date(2026, 12, 12))
            self.assertEqual(len(movies), 2)
            self.assertEqual(movies[0].movie_title, "パウ・パトロール")
            self.assertEqual(movies[0].screenings[0].start_time, "10:30")
            self.assertEqual(movies[0].screenings[0].end_time, "11:59")
            self.assertEqual(movies[0].screenings[0].seat_status, SeatStatus.FULL)
            self.assertEqual(movies[1].movie_title, "ノッティングヒルの恋人")
            self.assertEqual(movies[1].screenings[0].start_time, "15:50")
            self.assertEqual(movies[1].screenings[0].seat_status, SeatStatus.UNKNOWN)


class TestSaitamaTheaters(unittest.TestCase):
    def test_ct21_kumagaya_cineticket_booking_url(self):
        provider = OtherCinemaProvider()
        url = provider.build_booking_url(
            "ct21_kumagaya",
            "evt1",
            {
                "screen": "70",
                "date": "20261207",
                "title": "1001-0",
                "start": "0945",
            },
        )
        self.assertEqual(
            url,
            "https://ct-21.cineticket.jp/theater/kumagaya/screen/70/select_seat_pre"
            "?date=20261207&title=1001-0&start=0945&early=0",
        )

    def test_fukaya_cinema_provider_and_http_legacy(self):
        sample_html = """
        <p><font size="4"><b>12月6日(日)〜12日（土）</b></font><br />
        <a href="http://fukayacinema.jp/?eid=2192"><b>『ハワの手習い』</b><br />9:30</a></p>
        <p><a href="http://fukayacinema.jp/?eid=2194"><b>『セブン』4K版</b><br />13:10</a></p>
        <hr />
        """
        provider = OtherCinemaProvider()
        with patch.object(FukayaCinemaProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("fukaya_cinema", date(2026, 12, 7))
            self.assertEqual(len(movies), 2)
            self.assertEqual(movies[0].movie_title, "ハワの手習い")
            self.assertEqual(movies[0].screenings[0].start_time, "09:30")
            self.assertEqual(movies[1].movie_title, "セブン 4K版")
            self.assertEqual(movies[1].screenings[0].start_time, "13:10")
            self.assertEqual(provider.fetch_movies("fukaya_cinema", date(2026, 12, 13)), [])

        # レガシーHTTP許可確認
        from scraper.sanitizer import build_safe_url
        self.assertEqual(build_safe_url("http://fukayacinema.jp/"), "http://fukayacinema.jp/")

    def test_kawagoe_scalaza_image_schedule_link(self):
        sample_html = """
        <html><body>
          <img src="../screeningheader.jpg" alt="上映作品" />
          <a href="../schedule/26-11281225.jpg" target="_blank">タイムテーブルはこちら</a>
        </body></html>
        """
        provider = OtherCinemaProvider()
        with patch.object(ImageScheduleProvider, "_fetch_html", return_value=sample_html):
            resp = provider.get_schedule_response("kawagoe_scalaza", date(2026, 12, 7))
            self.assertEqual(resp.movies, [])
            self.assertEqual(
                resp.schedule_images,
                ["https://k-scalaza.com/schedule/26-11281225.jpg"],
            )
            self.assertEqual(
                resp.schedule_source_url,
                "https://k-scalaza.com/screening/screening.html",
            )

    def test_otto_omiya_official_link_no_network_calls(self):
        provider = OtherCinemaProvider()
        with patch(
            "urllib.request.urlopen",
            side_effect=AssertionError("OfficialLinkProvider must not perform network requests"),
        ):
            self.assertEqual(provider.fetch_movies("otto_omiya", date(2026, 12, 7)), [])
            resp = provider.get_schedule_response("otto_omiya", date(2026, 12, 7))
            self.assertEqual(resp.movies, [])
            self.assertEqual(resp.schedule_source_url, "https://otto-extended.com/cinema")
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)


class TestNaganoTheaters(unittest.TestCase):
    def test_nagano_cineticket_booking_urls(self):
        provider = OtherCinemaProvider()
        url_ng = provider.build_booking_url(
            "nagano_grand_cinemas",
            "evt1",
            {"screen": "10", "date": "20261207", "title": "1001-0", "start": "0900"},
        )
        self.assertEqual(
            url_ng,
            "https://grandcinemas.cineticket.jp/theater/nagano/screen/10/select_seat_pre"
            "?date=20261207&title=1001-0&start=0900&early=0",
        )
        url_mt = provider.build_booking_url(
            "matsumoto_cinemalights8",
            "evt2",
            {"screen": "80", "date": "20261207", "title": "2002-0", "start": "1000"},
        )
        self.assertEqual(
            url_mt,
            "https://cinema-lights8.cineticket.jp/theater/matsumoto/screen/80/select_seat_pre"
            "?date=20261207&title=2002-0&start=1000&early=0",
        )

    def test_okaya_scalaza_provider(self):
        sample_js = """
        const contentData = [
            {
                cd_date: "2026/12/07",
                content: [
                    {
                        title: "VIVANT",
                        threed: "",
                        timetable: "９：５０<br>１２：４５<br>",
                        timetable_late: "",
                    },
                    {
                        title: "VIVANT",
                        threed: "",
                        timetable: "１０：０５<br>",
                        timetable_late: "",
                    }
                ]
            }
        ];
        """
        provider = OtherCinemaProvider()
        with patch.object(OkayaScalazaProvider, "_fetch_html", return_value=sample_js):
            movies = provider.fetch_movies("okaya_scalaza", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "VIVANT")
            self.assertEqual([s.start_time for s in movies[0].screenings], ["09:50", "10:05", "12:45"])
            self.assertEqual(provider.fetch_movies("okaya_scalaza", date(2026, 12, 8)), [])

    def test_ina_asahiza_provider(self):
        sample_html = """
        <img src="../title/asahiza1.gif">
        <td class="jyouei-day"><p>12月4日（金）～1月9日（土）</p></td>
        <table border="1">
          <tr>
            <td class="jyouei-text-3"><p>AM10:00<br>|<br>PM0:15</p></td>
          </tr>
          <tr><td bgcolor="#BEA43A" class="jyouei-day"><p>ゴジラ－0.0</p></td></tr>
        </table>
        <img src="../title/asahiza2.gif">
        <td class="jyouei-day"><p>12月4日（金）～1月9日（土）</p></td>
        <table border="1">
          <tr>
            <td class="jyouei-text-4"><p>AM9:30<br>|<br>PM0:00</p></td>
            <td class="jyouei-text-4"><p>PM0:15<br>|<br>PM2:45</p></td>
          </tr>
          <tr><td bgcolor="#BEA43A" class="jyouei-day"><p>VIVANT</p></td></tr>
        </table>
        """
        provider = OtherCinemaProvider()
        with patch.object(InaAsahizaProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("ina_asahiza", date(2026, 12, 7))
            self.assertEqual(len(movies), 2)
            self.assertEqual(movies[0].movie_title, "ゴジラ－0.0")
            self.assertEqual(movies[0].screenings[0].screen_name, "旭座1")
            self.assertEqual(movies[0].screenings[0].start_time, "10:00")
            self.assertEqual(movies[0].screenings[0].end_time, "12:15")
            self.assertEqual(movies[1].movie_title, "VIVANT")
            self.assertEqual(movies[1].screenings[0].screen_name, "旭座2")
            self.assertEqual(movies[1].screenings[0].start_time, "09:30")
            self.assertEqual(movies[1].screenings[0].end_time, "12:00")
            self.assertEqual(movies[1].screenings[1].start_time, "12:15")
            self.assertEqual(movies[1].screenings[1].end_time, "14:45")

    def test_iida_sengeki_provider(self):
        sample_html = """
        <td>12月4日（金）～12月9日（水）</td>
        <table>
          <tr>
            <td bgcolor="#ffcd69"><strong>ビリーと魔法のはじまり</strong></td>
            <td bgcolor="#d7d7c3">10:00~<br>12:05</td>
            <td bgcolor="#d7d7c3">金土日 13:00~<br>15:05</td>
          </tr>
        </table>
        定休日/毎週木曜日
        """
        provider = OtherCinemaProvider()
        with patch.object(SengekiProvider, "_fetch_html", return_value=sample_html):
            # 月曜 (12/7): 10:00 のみ（金土日の 13:00 は除外）
            movies_mon = provider.fetch_movies("iida_sengeki", date(2026, 12, 7))
            self.assertEqual(len(movies_mon), 1)
            self.assertEqual([s.start_time for s in movies_mon[0].screenings], ["10:00"])
            # 日曜 (12/6): 両方
            movies_sun = provider.fetch_movies("iida_sengeki", date(2026, 12, 6))
            self.assertEqual([s.start_time for s in movies_sun[0].screenings], ["10:00", "13:00"])
            # 木曜 (12/10): 0件
            self.assertEqual(provider.fetch_movies("iida_sengeki", date(2026, 12, 10)), [])

    def test_nagano_image_schedule_legacy_http_sengoku(self):
        sample_html = """
        <html><body>
          <img src="12071210hp.jpg" alt="上映時間" />
        </body></html>
        """
        provider = OtherCinemaProvider()
        with patch.object(ImageScheduleProvider, "_fetch_html", return_value=sample_html):
            resp = provider.get_schedule_response("nagano_sengoku", date(2026, 12, 7))
            self.assertEqual(resp.movies, [])
            self.assertEqual(
                resp.schedule_images,
                ["http://www.sengokugekijyou.com/12071210hp.jpg"],
            )
            self.assertEqual(
                resp.schedule_source_url,
                "http://www.sengokugekijyou.com/newpage2.html",
            )

    def test_nagano_official_link_theaters_no_network_calls(self):
        provider = OtherCinemaProvider()
        with patch(
            "urllib.request.urlopen",
            side_effect=AssertionError("OfficialLinkProvider must not perform network requests"),
        ):
            for tid, expected_url in (
                ("icity_cinema", "https://www.inouedp.co.jp/icitycinema/timetable/"),
                ("nagano_aioiza", "http://www.naganoaioiza.com/"),
            ):
                self.assertEqual(provider.fetch_movies(tid, date(2026, 12, 7)), [])
                resp = provider.get_schedule_response(tid, date(2026, 12, 7))
                self.assertEqual(resp.movies, [])
                self.assertEqual(resp.schedule_source_url, expected_url)
                self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)


class TestToyamaTheaters(unittest.TestCase):
    def test_jmax_toyama_eigaland_web_provider(self):
        import json

        payload = [
            {
                "movieDetail": {"movieId": "m200", "movieName": "テスト映画"},
                "houseList": [
                    {
                        "houseName": "シアター　3",
                        "showList": [
                            {
                                "showId": "sh_toyama_1",
                                "startTime": "2026-12-07T09:30:00+09:00",
                                "endTime": "2026-12-07T11:35:00+09:00",
                                "version": "2D",
                                "screenName": "シアター　3",
                                "ticketingUrl": "https://app.eigaland.com/booking?&scheduleId=sh_toyama_1",
                                "remainingSeat": 100,
                                "congestionStatus": "◯ 余裕あり",
                                "purchasable": True,
                            }
                        ],
                    }
                ],
            }
        ]
        provider = OtherCinemaProvider()
        with patch.object(EigalandWebProvider, "_fetch_html", return_value=json.dumps(payload)):
            movies = provider.fetch_movies("jmax_toyama", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "テスト映画")
            s = movies[0].screenings[0]
            self.assertEqual(s.screen_name, "シアター3")
            self.assertEqual(s.start_time, "09:30")
            self.assertEqual(s.end_time, "11:35")
            self.assertEqual(s.seat_status, SeatStatus.AVAILABLE)

    def test_hotori_za_provider(self):
        sample_html = """
        <article class="schedule-card">
          <header class="schedule-card_hd">
            <h3 class="schedule-card_hd_ttl_text">わたしの知らない子どもたち</h3>
          </header>
          <ul class="schedule-card_settion_list">
            <li class="schedule-card_settion_item -soldout">
              <span class="schedule-card_settion_item_time"><em>10:00</em> 〜 12:35 </span>
              <span class="schedule-card_settion_item_screen">シネマホール</span>
              <span class="schedule-card_settion_item_btn">× 販売終了</span>
            </li>
            <li class="schedule-card_settion_item">
              <span class="schedule-card_settion_item_time"><em>14:00</em> 〜 16:35 </span>
              <span class="schedule-card_settion_item_screen">シネマホール</span>
              <a class="schedule-card_settion_item_btn" href="https://hotori.jp/reserve/1">購入</a>
            </li>
          </ul>
          <a class="schedule-card_link button" href="https://hotori.jp/movies/1632">作品情報</a>
        </article>
        """
        provider = OtherCinemaProvider()
        with patch.object(HotoriProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("hotori_za", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_id, "1632")
            self.assertEqual(movies[0].info_url, "https://hotori.jp/movies/1632")
            s0, s1 = movies[0].screenings
            self.assertEqual(s0.start_time, "10:00")
            self.assertEqual(s0.end_time, "12:35")
            self.assertEqual(s0.screen_name, "シネマホール")
            self.assertEqual(s0.seat_status, SeatStatus.UNSOLD)
            self.assertEqual(s0.booking_url, "")
            self.assertEqual(s1.seat_status, SeatStatus.AVAILABLE)
            self.assertEqual(s1.booking_url, "https://hotori.jp/reserve/1")

    def test_otayaza_provider(self):
        import json

        payload = [
            {
                "title": "レンタル家族",
                "url": "https://otayatomos.jp/events/event/event-153724/",
                "allDay": False,
                "start": "2026-12-07T13:00:00",
                "end": "2026-12-07T14:30:00",
            },
            {
                "title": "【追加上映なし】",
                "url": "https://otayatomos.jp/events/event/event-153769/",
                "allDay": False,
                "start": "2026-12-07T16:00:00",
                "end": "2026-12-07T18:00:00",
            },
        ]
        provider = OtherCinemaProvider()
        with patch.object(OtayazaProvider, "_fetch_html", return_value=json.dumps(payload)):
            movies = provider.fetch_movies("otayaza", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "レンタル家族")
            self.assertEqual(movies[0].info_url, "https://otayatomos.jp/events/event/event-153724/")
            self.assertEqual(movies[0].screenings[0].start_time, "13:00")
            self.assertEqual(movies[0].screenings[0].end_time, "14:30")


class TestYamanashiTheaters(unittest.TestCase):
    def test_cineyama_provider(self):
        sample_html = """
        <div class="cy-schedule">
          <div class="cy-schedule-day">
            <div><div class="cy-schedule-date">12月 7</div><div class="cy-schedule-date-meta">月</div></div>
            <div class="cy-showings">
              <a class="cy-show-row" href="/films/amlie">
                <div class="cy-show-left">
                  <span class="cy-show-time">10:30</span>
                  <div class="cy-show-body"><span class="cy-show-title">アメリ 公開25周年記念上映</span></div>
                </div>
              </a>
              <a class="cy-show-row" href="/films/se7en">
                <div class="cy-show-left">
                  <span class="cy-show-time">13:15</span>
                  <div class="cy-show-body"><span class="cy-show-title">『セブン』4K版</span></div>
                </div>
              </a>
            </div>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(CineYamaProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("cineyama", date(2026, 12, 7))
            self.assertEqual(len(movies), 2)
            self.assertEqual(movies[0].movie_title, "アメリ 公開25周年記念上映")
            self.assertEqual(movies[0].info_url, "https://www.cineyama.com/films/amlie")
            self.assertEqual(movies[0].screenings[0].screen_name, "スクリーン1")
            self.assertEqual(movies[0].screenings[0].start_time, "10:30")
            self.assertEqual(movies[1].movie_title, "『セブン』4K版")
            self.assertEqual(provider.fetch_movies("cineyama", date(2026, 12, 8)), [])


class TestKanagawaTheaters(unittest.TestCase):
    def test_cinecitta_provider(self):
        sample_html = """
        <div class="sche_tabart active" data-date="2026-12-08">
          <div class="sche_cine_list_block">
            <p class="sche_cine_list_title">テスト映画A</p>
            <li class="sche_cine_list_time_list_item">
              <div class="sche_cine_list_time_list_link">
                <p class="time font_jost ring 0.9"><span class="time_cine">CINE8</span> 10:00<br><span class="small">~12:10</span></p>
              </div>
              <a href="https://reserve.smart-theater.com/projects/cinecitta-production/purchase/transaction/abc" class="sche_cine_list_pop_nologin">購入</a>
            </li>
            <li class="sche_cine_list_time_list_item">
              <div class="sche_cine_list_time_list_link dark">
                <p class="time font_jost cross 0"><span class="time_cine">CINE10</span> 14:15<br><span class="small">~15:40</span></p>
              </div>
            </li>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(CinecittaProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("cinecitta", date(2026, 12, 8))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "テスト映画A")
            self.assertEqual(len(movies[0].screenings), 2)
            self.assertEqual(movies[0].screenings[0].screen_name, "CINE8")
            self.assertEqual(movies[0].screenings[0].start_time, "10:00")
            self.assertEqual(movies[0].screenings[0].end_time, "12:10")
            self.assertEqual(movies[0].screenings[0].seat_status, SeatStatus.AVAILABLE)
            self.assertEqual(
                movies[0].screenings[0].booking_url,
                "https://reserve.smart-theater.com/projects/cinecitta-production/purchase/transaction/abc",
            )
            self.assertEqual(movies[0].screenings[1].seat_status, SeatStatus.UNSOLD)
            self.assertEqual(provider.fetch_movies("cinecitta", date(2026, 12, 9)), [])

    def test_odawara_cinema_provider(self):
        sample_html = """
        <ul class="schedule__container">
          <li class="time_schedule -day20261207 -current">
            <div class="schedule">
              <h4 class="movie-title">竜とそばかすの姫</h4>
              <ul class="showtimes__bytitle">
                <li class="abc -close">
                  <div class="show-time">
                    <time class="start-time">10:00</time>-<time class="end-time">12:04</time>
                  </div>
                  <div class="screen-name"><em>スクリーン1（43席）</em></div>
                  <div class="status">販売終了</div>
                </li>
              </ul>
            </div>
          </li>
        </ul>
        """
        provider = OtherCinemaProvider()
        with patch.object(OdawaraCinemaProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("odawara_cinema", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "竜とそばかすの姫")
            self.assertEqual(movies[0].screenings[0].screen_name, "スクリーン1")
            self.assertEqual(movies[0].screenings[0].start_time, "10:00")
            self.assertEqual(movies[0].screenings[0].end_time, "12:04")
            self.assertEqual(movies[0].screenings[0].seat_status, SeatStatus.UNSOLD)
            self.assertEqual(provider.fetch_movies("odawara_cinema", date(2026, 12, 8)), [])

    def test_kawasaki_ac_provider(self):
        sample_html = """
        <table>
          <tr>
            <th class="date close"><p><span>12/</span>7(月)<br><span>休映</span></p></th>
            <th class="date"><p><span>12/</span>8(火)</p></th>
          </tr>
          <tr>
            <td></td>
            <td>
              <p class="time">10:00</p>
              <p class="ttl"><a href="/movie/theater/detail/index.php?id=002539">ブルネロ</a></p>
              <p class="showtime">[2h07]</p>
            </td>
          </tr>
        </table>
        """
        provider = OtherCinemaProvider()
        with patch.object(KawasakiAcProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("kawasaki_ac", date(2026, 12, 8))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "ブルネロ")
            self.assertEqual(
                movies[0].info_url,
                "https://kawasaki-ac.jp/movie/theater/detail/index.php?id=002539",
            )
            self.assertEqual(movies[0].screenings[0].screen_name, "アルテリオ映像館")
            self.assertEqual(movies[0].screenings[0].start_time, "10:00")
            self.assertEqual(movies[0].screenings[0].end_time, "12:07")
            self.assertEqual(provider.fetch_movies("kawasaki_ac", date(2026, 12, 7)), [])

    def test_konandai_cinesalon_provider(self):
        sample_html = """
        <div class="mv">
          <p class="mv_ttl">ゴジラ-0.0</p>
          <p class="mv_md">12月4日(金)～10日(木)の上映開始時間</p>
          <table class="mv_tv">
            <tr class="heading"><th>10:10</th><th>00:00</th></tr>
            <tr><td data-label="10:10">◯</td><td data-label="00:00"></td></tr>
          </table>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(KonandaiCinesalonProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("konandai_cinesalon", date(2026, 12, 8))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "ゴジラ-0.0")
            self.assertEqual(len(movies[0].screenings), 1)
            self.assertEqual(movies[0].screenings[0].start_time, "10:10")
            self.assertEqual(movies[0].screenings[0].seat_status, SeatStatus.AVAILABLE)
            self.assertEqual(provider.fetch_movies("konandai_cinesalon", date(2026, 12, 11)), [])

    def test_jack_and_betty_provider(self):
        sample_html = """
        <div class="mtitle"><a href="/cinema/detail/4087/">ちっぽけな僕の、おおきな世界</a></div>
        <table class="mtj mb10">
          <tr><th>12月05日(土)〜12月11日(金)</th><td>11:10〜13:30</td></tr>
        </table>
        <div class="mtitle"><a href="/cinema/detail/4099/">百姓、わらう。</a></div>
        <table class="mtb mb10">
          <tr><th>12月06日(日)〜12月08日(火)</th><td>11:00〜13:25</td></tr>
        </table>
        """
        provider = OtherCinemaProvider()
        with patch.object(JackAndBettyProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("jack_and_betty", date(2026, 12, 8))
            self.assertEqual(len(movies), 2)
            self.assertEqual(movies[0].screenings[0].screen_name, "シネマ・ジャック")
            self.assertEqual(movies[0].screenings[0].start_time, "11:10")
            self.assertEqual(movies[0].screenings[0].end_time, "13:30")
            self.assertEqual(movies[1].screenings[0].screen_name, "シネマ・ベティ")
            self.assertEqual(movies[1].screenings[0].start_time, "11:00")
            self.assertEqual(movies[1].screenings[0].end_time, "13:25")

    def test_kanagawa_official_link_theaters(self):
        provider = OtherCinemaProvider()
        for tid, expected_url in (
            ("cinekoya", "https://cinekoya.com/"),
            ("yokohama_cinemarine", "https://cinemarine.co.jp/schedule/"),
            ("cinema_amigo", "https://cinema-amigo.com/schedule/"),
            ("kamakura_kawakita", "https://kamakura-kawakita.org/screening00/tobescreened/"),
        ):
            resp = provider.get_schedule_response(tid, date(2026, 12, 8))
            self.assertEqual(resp.movies, [])
            self.assertEqual(resp.schedule_source_url, expected_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)


class TestChubuAndShigaTheaters(unittest.TestCase):
    def test_cine_monde_provider(self):
        sample_html = """
        <table>
          <tr><th>2026年12月</th></tr>
          <tr>
            <td>12/6(日)</td>
            <td rowspan="3">55 番号で呼ばれた少年 ［1h41］ 10:15</td>
            <td rowspan="3">HEEL ヒール ［1h50］ 14:30</td>
          </tr>
          <tr><td>7(月)</td></tr>
          <tr><td>8(火)</td></tr>
        </table>
        """
        provider = OtherCinemaProvider()
        with patch.object(CineMondeProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("cine_monde", date(2026, 12, 8))
            self.assertEqual(len(movies), 2)
            self.assertEqual(movies[0].movie_title, "55 番号で呼ばれた少年")
            self.assertEqual(movies[0].screenings[0].start_time, "10:15")
            self.assertEqual(movies[1].movie_title, "HEEL ヒール")
            self.assertEqual(movies[1].screenings[0].start_time, "14:30")

    def test_theatre_cinq_provider(self):
        sample_html = """
        <div class="oneMovie">
          <div class="oneMovieTop">
            <p class="movieTtl">VIVANT [本編148分]</p>
            <a href="https://www.theatrecinq.jp/movie/entry-3419.html">作品の詳細を見る</a>
          </div>
          <div class="oneMovieBottom">
            <div class="oneScreen">
              <p class="screenNum">スクリーン1</p>
              <ul>
                <li>
                  <a href="https://app.eigaland.com/booking?&amp;scheduleId=123">
                    <div class="txt"><p class="dayTxt3"><span>10:20</span> 〜 12:52</p><div class="mark">◯ 販売中</div></div>
                  </a>
                </li>
              </ul>
            </div>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(TheatreCinqProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("theatre_cinq", date(2026, 12, 9))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "VIVANT")
            self.assertEqual(movies[0].screenings[0].start_time, "10:20")
            self.assertEqual(movies[0].screenings[0].end_time, "12:52")
            self.assertEqual(movies[0].screenings[0].seat_status, SeatStatus.AVAILABLE)

    def test_fukui_metro_provider(self):
        cat_html = '<a href="https://fukuimetro.jp/blog-entry-1990.html">上映時間表 12月2026年</a>'
        entry_html = """
        <table class="metro-table">
          <tbody>
            <tr><th>12/8(火)</th><th>9(水)</th></tr>
            <tr>
              <td colspan="2"><span class="t">10:30</span> <a href="https://fukuimetro.jp/blog-entry-1.html">特集上映</a></td>
            </tr>
            <tr>
              <td>パターソン</td>
              <td>ダウン・バイ・ロー</td>
            </tr>
          </tbody>
        </table>
        """
        provider = OtherCinemaProvider()
        with patch.object(FukuiMetroProvider, "_fetch_html", side_effect=[cat_html, entry_html]):
            movies = provider.fetch_movies("fukui_metro", date(2026, 12, 9))
            self.assertEqual(len(movies), 2)
            self.assertEqual(movies[0].movie_title, "特集上映")
            self.assertEqual(movies[1].movie_title, "ダウン・バイ・ロー")
            self.assertEqual(movies[1].screenings[0].start_time, "10:30")

    def test_hikone_vivacity_provider(self):
        sample_html = """
        <table class="schedule">
          <thead><tr><th colspan="2">12/4（金）～12/10（木）</th></tr></thead>
          <tbody>
            <tr><th colspan="2"><a href="https://www.vivacitycinema.co.jp/vivant/">VIVANT</a></th></tr>
            <tr><td><strong>10:40</strong><span class="gray">~13:15</span></td><td></td></tr>
          </tbody>
        </table>
        """
        provider = OtherCinemaProvider()
        with patch.object(HikoneVivacityProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("hikone_vivacity", date(2026, 12, 9))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "VIVANT")
            self.assertEqual(movies[0].screenings[0].start_time, "10:40")
            self.assertEqual(movies[0].screenings[0].end_time, "13:15")

    def test_tochiko_provider(self):
        sample_html = """
        <table>
          <tr><td colspan="3">12月5日（土）～12月11日（金）</td></tr>
          <tr>
            <td class="place">CINEX</td>
            <td class="title">アユラ 12/18（金）迄</td>
            <td>11:50 ～12:10</td>
          </tr>
          <tr>
            <td class="place">ロイヤル劇場</td>
            <td class="title">大河の一滴</td>
            <td>10:00 ～11:53</td>
          </tr>
        </table>
        """
        provider = OtherCinemaProvider()
        with patch.object(TochikoProvider, "_fetch_html", return_value=sample_html):
            cinex = provider.fetch_movies("gifu_cinex", date(2026, 12, 9))
            self.assertEqual(len(cinex), 1)
            self.assertEqual(cinex[0].movie_title, "アユラ")
            self.assertEqual(cinex[0].screenings[0].start_time, "11:50")
            royal = provider.fetch_movies("royal_theater", date(2026, 12, 9))
            self.assertEqual(len(royal), 1)
            self.assertEqual(royal[0].movie_title, "大河の一滴")
            self.assertEqual(royal[0].screenings[0].start_time, "10:00")

    def test_shizuoka_html_providers(self):
        cg_html = """
        <a href="cinema/2026/06/test.html">テスト作品</a>
        <b>12/4（金）～12/10（木）まで</b><br>①9：50～11：40<br>
        <a href="cinema/2026/06/test.html" class="btn-learn">さらに詳しく</a>
        """
        kb_html = """
        <table><tbody>
          <tr><td colspan="2"><strong>12/9(水)-12/13(日)</strong></td></tr>
          <tr><td><strong>10:00</strong>〜11:47</td><td><strong>13:00</strong>〜15:00</td></tr>
          <tr><td>『真珠の耳飾りの少女』</td><td>『アメリ』</td></tr>
        </tbody></table>
        """
        era_html = """
        <h4><a href="https://example.com/">眺めのいい部屋</a></h4>
        <b>12月4日（金）～12月10日（木）<br>①9：30～11：30</b><hr>
        """
        provider = OtherCinemaProvider()
        with patch.object(ShizuokaCineGalleryProvider, "_fetch_html", return_value=cg_html):
            cg = provider.fetch_movies("shizuoka_cine_gallery", date(2026, 12, 9))
            self.assertEqual(len(cg), 1)
            self.assertEqual(cg[0].screenings[0].start_time, "09:50")
            self.assertEqual(cg[0].screenings[0].end_time, "11:40")
        with patch.object(KinboshiCinemaProvider, "_fetch_html", return_value=kb_html):
            kb = provider.fetch_movies("kinboshi_cinema", date(2026, 12, 9))
            self.assertEqual(len(kb), 2)
            self.assertEqual(kb[0].movie_title, "真珠の耳飾りの少女")
        with patch.object(CinemaEraProvider, "_fetch_html", return_value=era_html):
            era = provider.fetch_movies("cinema_era", date(2026, 12, 9))
            self.assertEqual(len(era), 1)
            self.assertEqual(era[0].screenings[0].start_time, "09:30")

    def test_chubu_shiga_official_link_theaters(self):
        provider = OtherCinemaProvider()
        for tid, expected_url in (
            ("sabae_alex", "https://schedule.alex-cinemas.com/schedules/004"),
            ("tsuruga_alex", "https://schedule.alex-cinemas.com/schedules/002"),
            ("minakuchi_alex", "https://schedule.alex-cinemas.com/schedules/001"),
            ("shizuoka_toho", "https://schedule.eigaland.com/schedule?webKey=10231199-348e-4b65-99ad-8c5eab8c66ca"),
            ("fujieda_cineprego", "https://schedule.eigaland.com/schedule?webKey=037c8f6e-fe5c-4751-a0d5-2ce560f9e0b2"),
            ("joyland_mishima", "https://joyland.jp/contents/cinema/calendar.html"),
        ):
            resp = provider.get_schedule_response(tid, date(2026, 12, 9))
            self.assertEqual(resp.movies, [])
            self.assertEqual(resp.schedule_source_url, expected_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)


class TestKinkiAndAichiTheaters(unittest.TestCase):
    def test_tokai_souzou_provider(self):
        sample_html = """
        <div class="date-detail">
          <h3 class="time-box-ttl">12月7日（月）</h3>
          <div class="time-item">
            <h4 class="time-item-ttl">映像ホール１（100席）</h4>
            <a href="https://tokai-souzou.jp/archives/p7323/"><time>9:10〜</time><p class="ttl">白鳥とコウモリ</p></a>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(TokaiSouzouProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("tokai_souzou", date(2026, 12, 7))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "白鳥とコウモリ")
            self.assertEqual(movies[0].screenings[0].screen_name, "映像ホール1")
            self.assertEqual(movies[0].screenings[0].start_time, "09:10")

    def test_ise_shintomiza_provider(self):
        sample_html = """
        <table>
          <tr><td colspan="3"><font size="+2"><a href="https://example.com">男ともだち</a></font></td></tr>
          <tr><td rowspan="2"><img src="a.jpg"></td><td>12/8(火)</td><td>12/9(水)</td></tr>
          <tr><td><p>09:45 ～12:00</p></td><td><p>15:00 ～17:15</p></td></tr>
        </table>
        """
        provider = OtherCinemaProvider()
        with patch.object(IseShintomizaProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("ise_shintomiza", date(2026, 12, 9))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].movie_title, "男ともだち")
            self.assertEqual(movies[0].screenings[0].start_time, "15:00")
            self.assertEqual(movies[0].screenings[0].end_time, "17:15")

    def test_xystcinema_provider(self):
        sample_html = """
        <div id="theater_wakayama" class="search-theater_wrap">
          <div class="search-theater_date_item" data-target="d1">
            <p class="search-theater_date_item_day">12/9</p>
          </div>
          <div id="d1" class="search-theater_datawrap_date_box">
            <div class="search-theater_dataitem">
              <p class="search-theater_dataitem_tit">VIVANT</p>
              <div class="search-theater_dataitem_schduleitem">
                <p class="search-theater_dataitem_theater-num">シネマ9</p>
                <p class="search-theater_dataitem_start">09:30～</p>
                <p class="search-theater_dataitem_end">12:10</p>
                <p class="search-theater_dataitem_ticket"><span>○</span></p>
              </div>
            </div>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(XystCinemaProvider, "_fetch_html", return_value=sample_html):
            movies = provider.fetch_movies("xyst_wakayama", date(2026, 12, 9))
            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].screenings[0].screen_name, "シネマ9")
            self.assertEqual(movies[0].screenings[0].start_time, "09:30")
            self.assertEqual(movies[0].screenings[0].seat_status, SeatStatus.AVAILABLE)

    def test_nanagei_sboticket_provider(self):
        sample_html = """
        <div id="scheduleByDay">
          <h3 data-content-id="3" data-date="20261209">12/9(水)</h3>
          <div data-content-id="3" class="">
            <section>
              <div class="title">作品A</div>
              <ul class="time"><li><div class="timeTxt"><span class="logoIcon logoNanagei">ナナゲイ</span>10:00 〜 11:30</div><div class="ticket"><a href="/reserve?schedule=111">購入</a></div></li></ul>
            </section>
          </div>
          <div data-content-id="3" class="">
            <section>
              <div class="title">作品B</div>
              <ul class="time"><li><div class="timeTxt"><span class="logoIcon logoTheater7">セブン</span>11:50 〜 13:40</div><div class="ticket"><a href="/reserve?schedule=222">購入</a></div></li></ul>
            </section>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(NanageiSboticketProvider, "_fetch_html", return_value=sample_html):
            m_n = provider.fetch_movies("nanagei", date(2026, 12, 9))
            self.assertEqual(len(m_n), 1)
            self.assertEqual(m_n[0].movie_title, "作品A")
            m_7 = provider.fetch_movies("theater_seven", date(2026, 12, 9))
            self.assertEqual(len(m_7), 1)
            self.assertEqual(m_7[0].movie_title, "作品B")

    def test_kyoto_and_hyogo_html_providers(self):
        kc_html = """
        <ul class="main-movie-tab"><li>12.9 (水)</li></ul>
        <ul class="main-movie-content"><li class="main-movie-content-once">
          <div class="main-movie-once">
            <h2 class="main-movie-title">ピリオン</h2>
            <a href="https://www.kyotocinema.jp/movie/1/">詳細</a>
            <table><tr><td>14:20 <span>(-16:15)</span></td></tr></table>
          </div>
        </li></ul>
        """
        dm_html = """
        <h3 class="schedule-item-date"><span class="schedule-date-title">12/9<span>(水)</span></span></h3>
        <div class="schedule-program-item">
          <a href="https://demachiza.com/movies/1"><h4 class="schedule-program-title">男ともだち</h4>
          <ul class="schedule-program-times"><li>08:55 - 11:06</li></ul></a>
        </div>
        """
        bp_html = """
        <h4><div><p>12月9日（水）</p><span>13：30〜</span></div></h4>
        <div class="film_item"><h5>『血煙高田の馬場』</h5></div>
        """
        my_html = """
        <div class="week-container"><h3>▶ 12月4日(金)</h3>
          <div class="movie"><div class="title"><span>VIVANT</span></div>
          <ul class="time"><li>① 9:20～11:50</li></ul></div>
        </div>
        """
        mt_html = """
        <h6 class="term"><span>2026.</span>12.5-12.11</h6>
        <ul><li><div class="today_ymd">10:00</div><span class="today_ttl">さよなら、私のロシア</span></li></ul>
        """
        cn_html = """
        <div class="movie_Box"><h4 class="movie_ttl">『Michael マイケル』</h4>
          <dt>カナートホール<br>上映予定時間</dt><dd>2027年1月8日（金）～1月14日（木）<br>②12:45～14:55</dd>
        </div>
        """
        kb_html = """
        <a rel="prev" href="/1/">2026年11月</a></li><li><a href="/2/">2026年12月</a>
        <div class="date">7日（月 ）</div><div class="txt"><p>16：00 <a href="https://kobe-eiga.net/programs/2591/">『刺青』</a></p></div>
        """
        provider = OtherCinemaProvider()
        with patch.object(KyotoCinemaProvider, "_fetch_html", return_value=kc_html):
            self.assertEqual(provider.fetch_movies("kyoto_cinema", date(2026, 12, 9))[0].movie_title, "ピリオン")
        with patch.object(DemachizaProvider, "_fetch_html", return_value=dm_html):
            self.assertEqual(provider.fetch_movies("demachiza", date(2026, 12, 9))[0].movie_title, "男ともだち")
        with patch.object(BunpakuProvider, "_fetch_html", return_value=bp_html):
            self.assertEqual(provider.fetch_movies("bunpaku_film", date(2026, 12, 9))[0].movie_title, "血煙高田の馬場")
        with patch.object(MaizuruYachiyoProvider, "_fetch_html", return_value=my_html):
            self.assertEqual(provider.fetch_movies("maizuru_yachiyo", date(2026, 12, 4))[0].screenings[0].start_time, "09:20")
        with patch.object(MotomachiCinemaProvider, "_fetch_html", return_value=mt_html):
            self.assertEqual(provider.fetch_movies("motomachi_cinema", date(2026, 12, 9))[0].movie_title, "さよなら、私のロシア")
        with patch.object(CanartHallProvider, "_fetch_html", return_value=cn_html):
            self.assertEqual(provider.fetch_movies("canart_hall", date(2027, 1, 10))[0].movie_title, "Michael マイケル")
        with patch.object(KobeEigaProvider, "_fetch_html", return_value=kb_html):
            self.assertEqual(provider.fetch_movies("kobe_eiga", date(2026, 12, 7))[0].movie_title, "刺青")

    def test_kinki_aichi_official_link_theaters(self):
        provider = OtherCinemaProvider()
        for tid in (
            "theater_cafe", "cinema_skhole", "mitsukoshi_eigagekijo",
            "cinema203", "fukuchiyama_cinema", "abeno_apollo", "takatsuki_alex",
            "ogimachi_kinema", "theater_aimyou", "planet_plus_one", "cine_nouveau",
            "cine_nouveau_x", "pal_cinema", "cine_pipia", "toyooka_gekijo",
            "cinema_kobe", "sumoto_orion", "plat_ako_cinema", "earth_cinemas_himeji",
        ):
            resp = provider.get_schedule_response(tid, date(2026, 12, 9))
            self.assertEqual(resp.movies, [])
            self.assertTrue(resp.schedule_source_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)

    def test_shikoku_html_and_official_link_theaters(self):
        ufo_html = """
        <div class="scheduledate"><ul><li><a href="schedule.html">12/7(月)～12/10(木)</a></li></ul></div>
        <table class="type1">
          <thead><tr><th><a href="title/mahoyo.html">魔法使いの夜</a></th></tr></thead>
          <tbody><tr><td class="theater">シアター1</td><td class="start">10：20<br><div class="end">～12：35</div></td></tr></tbody>
        </table>
        """
        sol_idx = '<a href="https://kagawa-soleil.co.jp/36080">12/4(金)～12/10(木) 上映時間早見表</a>'
        sol_post = """
        <table><tbody>
          <tr><td><strong>ホール・ソレイユ(4F)</strong></td><td><strong>ソレイユ・2(地下)</strong></td></tr>
          <tr><td><a href="https://kagawa-soleil.co.jp/35611">本当にあった話（の話）</a> (本編120分)</td><td>ちっぽけな僕の、おおきな世界 (本編131分)</td></tr>
          <tr><td>①10:00～12:12</td><td>①9:30～11:49</td></tr>
        </tbody></table>
        """
        provider = OtherCinemaProvider()
        with patch.object(UfotableCinemaProvider, "_fetch_html", return_value=ufo_html):
            res = provider.fetch_movies("ufotable_cinema", date(2026, 12, 8))
            self.assertEqual(res[0].movie_title, "魔法使いの夜")
            self.assertEqual(res[0].screenings[0].screen_name, "シアター1")
            self.assertEqual(res[0].screenings[0].start_time, "10:20")
            self.assertEqual(res[0].screenings[0].end_time, "12:35")
        with patch.object(HallSoleilProvider, "_fetch_html", side_effect=[sol_idx, sol_post]):
            res = provider.fetch_movies("hall_soleil", date(2026, 12, 8))
            self.assertEqual(len(res), 2)
            self.assertEqual(res[0].screenings[0].start_time, "09:30")
            self.assertEqual(res[1].screenings[0].start_time, "10:00")

        for tid in ("kinema_m", "tosapic_theater", "daishin_gekijo"):
            resp = provider.get_schedule_response(tid, date(2026, 12, 8))
            self.assertEqual(resp.movies, [])
            self.assertTrue(resp.schedule_source_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)

    def test_kyushu_okinawa_html_cineticket_and_official_link_theaters(self):
        kbc_html = """
        <div>
          <h2><a href="/pages/movies/sample">サンプル映画</a></h2>
          <ol><li class="id_2026-12-08 ticket"><a href="/products/sample__2026-12-08__14-20-16-20"><strong>14:20</strong> ~ <span>16:20</span></a></li></ol>
        </div>
        """
        ciema_html = """
        <table><tbody>
          <tr><td>映画A</td><td>100分</td><td>9:35～(終了時刻11:27)｜※12/8(火)・10(木)は11:40～に変更</td><td></td></tr>
          <tr><td>映画B</td><td>90分</td><td>14:00～(終了時刻15:30)｜※12/8(火)は休映</td><td></td></tr>
        </tbody></table>
        """
        enya_html = """
        <div class="c-tab-display__content js-tab-content">
          <h3 class="c-tab-display__content__heading"><span class="c-tab-display__content__heading__date">12/08</span></h3>
          <dl class="c-list--schedule">
            <dd><h4 class="c-list--schedule__title"><a href="https://theater-enya.com/films/test">テスト映画</a></h4>
            <div class="c-list--schedule__item"><p>10:00 - <span>11:52</span></p><a href="https://app.eigaland.com/booking?scheduleId=abc">チケット購入</a></div></dd>
          </dl>
        </div>
        """
        nagasaki_html = """
        <p><strong>12/4～12/10 上映時間</strong></p>
        <table class="wp-block-table"><tbody>
          <tr><td><strong>作品X</strong></td><td>10:35 終映12:20</td><td>17:05 終映18:50</td></tr>
        </tbody></table>
        """
        hondo_html = """
        <table><tbody>
          <tr><td>火</td><td>12/8</td><td><span>10:30</span><br><a href="https://daiichieigeki.com/1/">作品Y</a><br><span>19:20</span><br><a href="https://daiichieigeki.com/1/">作品Y</a></td></tr>
        </tbody></table>
        """
        lantern_html = """
        <div class="date-panel" data-date-panel="2026-12-08">
          <article class="movie-item">
            <h2 class="movie-item__title"><span class="movie-item__title-text">骨なし灯籠</span></h2>
            <a href="https://kinema-lantern.com/movies/1945/">作品情報</a>
            <div class="movie-item__body"><ul class="schedule-list"><li class="schedule-item"><span class="time">10:00〜</span></li></ul></div>
          </article>
        </div>
        <div class="date-panel" data-date-panel="2026-12-09"><div>休館日</div></div>
        """

        provider = OtherCinemaProvider()
        target = date(2026, 12, 8)

        with patch.object(KbcCinemaProvider, "_fetch_html", return_value=kbc_html):
            res = provider.fetch_movies("kbc_cinema", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "サンプル映画")
            self.assertEqual(res[0].screenings[0].start_time, "14:20")
            self.assertEqual(res[0].screenings[0].end_time, "16:20")

        with patch.object(TheaterCiemaProvider, "_fetch_html", return_value=ciema_html):
            res = provider.fetch_movies("theater_ciema", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "映画A")
            self.assertEqual(res[0].screenings[0].start_time, "11:40")

        with patch.object(TheaterEnyaProvider, "_fetch_html", return_value=enya_html):
            res = provider.fetch_movies("theater_enya", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "テスト映画")
            self.assertEqual(res[0].screenings[0].start_time, "10:00")
            self.assertEqual(res[0].screenings[0].end_time, "11:52")

        with patch.object(NagasakiCentralProvider, "_fetch_html", return_value=nagasaki_html):
            res = provider.fetch_movies("nagasaki_central", target)
            self.assertEqual(len(res), 1)
            self.assertEqual([s.start_time for s in res[0].screenings], ["10:35", "17:05"])

        with patch.object(HondoDaiichiProvider, "_fetch_html", return_value=hondo_html):
            res = provider.fetch_movies("hondo_daiichi", target)
            self.assertEqual(len(res), 1)
            self.assertEqual([s.start_time for s in res[0].screenings], ["10:30", "19:20"])

        with patch.object(KinemaLanternProvider, "_fetch_html", return_value=lantern_html):
            res = provider.fetch_movies("kinema_lantern", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "骨なし灯籠")
            self.assertEqual(provider.fetch_movies("kinema_lantern", date(2026, 12, 9)), [])

        cinema5_html = """
        <div id="01"></div>
        <div>12月5日(土)〜12月11日(金)</div>
        <img src="images/access01.png" alt="シネマ5">
        <div class="itembox"><div class="iteminl">
          <span class="text_eigatitle">見上げてごらん</span>
          <h4>昼11:30<span class="small">〜1:27</h4>
          <h4>■9日(水)<br>のみ夜追加<br>夜7:50<span class="small">〜9:47</h4>
          ＊12月12日(土)より時間変更
        </div><div class="iteminr"></div></div>
        <img src="images/access02.png" alt="シネマ5">
        <div class="itembox"><div class="iteminl">
          <span class="text_eigatitle">ピリオン</span>
          <h4>昼12:35<span class="small">〜2:28</h4>
          <h4>夜7:50<span class="small">〜9:43<br>※8日(火)夜の回休映</h4>
        </div><div class="iteminr"></div></div>
        <div class="itembox"><div class="iteminl">
          <span class="text_eigatitle">レトロスペクティブ</span>
          <h4>■8日(火)<br>夕4:00<span class="small">〜5:30</span><br>「作品A」</h4>
          <h4>■9日(水)<br>夕4:00<span class="small">〜5:40</span><br>「作品B」</h4>
        </div><div class="iteminr"></div></div>
        """
        with patch.object(Cinema5Provider, "_fetch_html", return_value=cinema5_html):
            res_tue = provider.fetch_movies("cinema5", date(2026, 12, 8))
            self.assertEqual([m.movie_title for m in res_tue], ["見上げてごらん", "ピリオン", "レトロスペクティブ「作品A」"])
            self.assertEqual([(s.screen_name, s.start_time, s.end_time) for s in res_tue[0].screenings], [("シネマ5", "11:30", "13:27")])
            self.assertEqual([(s.screen_name, s.start_time, s.end_time) for s in res_tue[1].screenings], [("シネマ5bis", "12:35", "14:28")])
            self.assertEqual([(s.screen_name, s.start_time, s.end_time) for s in res_tue[2].screenings], [("シネマ5bis", "16:00", "17:30")])

            res_wed = provider.fetch_movies("cinema5", date(2026, 12, 9))
            self.assertEqual([(s.screen_name, s.start_time, s.end_time) for s in res_wed[0].screenings], [("シネマ5", "11:30", "13:27"), ("シネマ5", "19:50", "21:47")])
            self.assertEqual([s.start_time for s in res_wed[1].screenings], ["12:35", "19:50"])
            self.assertEqual(res_wed[2].movie_title, "レトロスペクティブ「作品B」")

        # Cineticket 5館
        cineticket_sample = """
        <div id="dateJouei20261208">
          <div class="movie-panel">
            <div class="title-jp">テスト作品</div>
            <div class="movie-schedule" data-screen="01" data-date="20261208" data-title-full="T1" data-start="0930">
              <span class="movie-schedule-begin">09:30</span><span class="screen-name">スクリーン1</span>
            </div>
          </div>
        </div>
        """
        for tid in (
            "sasebo_cinema_box_taiyo",
            "central_cinema_sanko",
            "central_cinema_miyazaki",
            "wonder_attic_cinema",
            "tenpara",
        ):
            with patch.object(CineticketProvider, "_fetch_html", side_effect=[cineticket_sample, ""]):
                res = provider.fetch_movies(tid, target)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0].screenings[0].start_time, "09:30")

        # official_link 23館
        for tid in (
            "central_cinema_omuta",
            "kokura_showakan",
            "okawa_cinema_hall",
            "fukuoka_cinela",
            "denkikan",
            "beppu_bluebird",
            "hita_liberte",
            "tamatsu_totenko",
            "miyazaki_kinema",
            "gardens_cinema",
            "rina_theater",
            "cinema_panic_amami",
            "star_cinema_q",
            "star_cinema_rycom",
            "star_mihama7plex",
            "star_southern_plex",
            "star_cinema_palette",
            "star_cinema_plazahouse",
            "faminchu_theater",
            "sakurazaka_theater",
            "theater_donut",
            "panipani_cinema",
        ):
            resp = provider.get_schedule_response(tid, target)
            self.assertEqual(resp.movies, [])
            self.assertTrue(resp.schedule_source_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)

    def test_tokyo_html_existing_and_official_link_theaters(self):
        tachi_html = """
        <span class="schedule-movie-title"><a href="/TicketReserver/studio/movie/4031">VIVANT</a></span>
        <span class="schedule-studio-name">f studio</span>
        <span class="start-time">09:00</span><span class="end-time">(11:38)</span>
        """
        shin_html = """
        <h2><em>12/1</em>（火）</h2>
        <div class="schedule-program"><p>長江哀歌</p><ul><li>16:15</li></ul></div>
        <h2><em>9</em>（水）</h2>
        <div class="schedule-program"><p>セブン 4K版</p><ul><li><a href="https://app.eigaland.com/booking?scheduleId=abc">19:00</a></li></ul></div>
        """
        euro_html = """
        <h3>2026年12月09日（水）</h3>
        スクリーン1
        <table><tr class="time"><td>10:10</td></tr><tr><td><a href="/works/detail.php?w_id=1">巡る世界</a><br>〜12：25</td></tr></table>
        """
        imfo_html = """
        <div class="schedule-day-box">
          <h2 class="schedule-day-title">12/9のスケジュール</h2>
          <table><caption><img alt="シアター１（1F／64席）"></caption>
            <tr><td class="schebox"><a href="/theatre/movies/1/"><div>10:30</div><p>カンダハール</p><span>〜12:00</span></a></td></tr>
          </table>
        </div>
        """
        provider = OtherCinemaProvider()
        target = date(2026, 12, 9)

        with patch.object(TachikawaCinemacityProvider, "_fetch_html", return_value=tachi_html):
            res = provider.fetch_movies("tachikawa_cinemacity", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "VIVANT")
            self.assertEqual(res[0].screenings[0].screen_name, "f studio")
            self.assertEqual(res[0].screenings[0].start_time, "09:00")

        with patch.object(ShinBungeizaProvider, "_fetch_html", return_value=shin_html):
            res = provider.fetch_movies("shin_bungeiza", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "セブン 4K版")
            self.assertEqual(res[0].screenings[0].start_time, "19:00")

        with patch.object(EurospaceProvider, "_fetch_html", return_value=euro_html):
            res = provider.fetch_movies("eurospace", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "巡る世界")
            self.assertEqual(res[0].screenings[0].end_time, "12:25")

        with patch.object(ImageForumProvider, "_fetch_html", return_value=imfo_html):
            res = provider.fetch_movies("image_forum", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "カンダハール")
            self.assertEqual(res[0].screenings[0].screen_name, "シアター1")

        humax_html = """
        <div data-schedule-date="2026-12-09">
          <h3 class="schedule-movie-information-title">テスト映画</h3>
          <ul class="schedule-showtime-list"><li class="schedule-showtime-item"><a href="https://humax-cinema.co.jp/book">
            <span class="schedule-showtime-time">11:00 ~ 13:00</span>
            <span class="schedule-showtime-screen">シネマ1</span>
            <span class="schedule-showtime-status">購入</span>
          </a></li></ul>
        </div>
        """
        for tid in ("shibuya_humax", "ikebukuro_humax"):
            with patch.object(HumaxProvider, "_fetch_html", return_value=humax_html):
                res = provider.fetch_movies(tid, target)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0].screenings[0].start_time, "11:00")

        cineticket_html = """
        <div id="dateJouei20261209"><div class="movie-panel"><div class="title-jp">作品C</div>
          <div class="movie-schedule" data-screen="01" data-date="20261209" data-title-full="T" data-start="1000">
            <span class="movie-schedule-begin">10:00</span><span class="screen-name">スクリーン1</span>
          </div></div></div>
        """
        for tid in ("space_part3", "white_cinequinto", "cinemart_shinjuku", "kichijoji_odeon"):
            with patch.object(CineticketProvider, "_fetch_html", side_effect=[cineticket_html, ""]):
                res = provider.fetch_movies(tid, target)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0].screenings[0].start_time, "10:00")

        eigaland_json = '[{"movieDetail":{"movieId":"1","movieName":"作品E"},"houseList":[{"houseName":"スクリーン1","showList":[{"startTime":"2026-12-09T12:00:00+09:00","endTime":"2026-12-09T13:40:00+09:00","purchasable":true}]}]}]'
        for tid in ("cinema_rosa", "funabori_cinepal", "meguro_cinema"):
            with patch.object(EigalandWebProvider, "_fetch_html", return_value=eigaland_json):
                res = provider.fetch_movies(tid, target)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0].screenings[0].start_time, "12:00")

        for tid in (
            "cinemavera_shibuya", "ks_cinema", "lumiarc_ginza", "cinemalice",
            "uplink_kichijoji", "waseda_shochiku", "laputa_asagaya", "shimotakaido_cinema",
            "cinema_chupki_tabata", "top_museum", "institut_francais_tokyo",
            "shinjuku_musashino", "kadokawa_yurakucho", "shimokita_k2", "tollywood",
            "pole2_higashinakano", "stranger_tokyo", "bunkamura_lecinema",
            "theater_guild_daikanyama", "theater_guild_shimokitazawa", "cinema_novecento_machida",
            "jinbocho_theater", "morc_asagaya", "cinema_neko", "nfaj",
            "athenee_francais", "cinema_bluestudio", "cinemahouse_otsuka",
        ):
            resp = provider.get_schedule_response(tid, target)
            self.assertEqual(resp.movies, [])
            self.assertTrue(resp.schedule_source_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)

    def test_chugoku_html_providers(self):
        merpa_html = """
        <p class="wp-block-paragraph"><strong><span class="swl-fz u-fz-l">戦場のボヘミアン</span></strong></p>
        <div class="swell-block-tab">
          <ul class="c-tabList"><li class="c-tabList__item">12/8(火)~12/10(木)</li></ul>
          <div class="c-tabBody"><div class="c-tabBody__item">①　9：05 ～ 10：37</div></div>
        </div>
        """
        onozawa_cat = '<a href="https://onozawacinema.com/schedule/2026/11/8358/">12月9日(水)～12月13日(日) 上映スケジュール</a>'
        onozawa_post = '<h2 class="wp-block-heading">　Michael マイケル　9:50~12:00</h2>'
        post_html = """
        <h2 class="entry-title"><a href="https://cinemapost.jp/movies/naza.html">NAZA ナザ＜12月5日(土)ー11日(金)＞</a></h2>
        <div class="acms-entry"><p>上映時間：1時間20分</p></div>
        """
        ycam_html = """
        <div id="day20261212"><article class="unit unitMovie">
          <a href="/cinema/2026/sample/"><time class="time"><span class="start">10:30</span><small class="end">〜12:06</small></time>
          <p class="title">乾いた花</p></a>
        </article></div>
        """
        provider = OtherCinemaProvider()
        with patch.object(MerpaProvider, "_fetch_html", return_value=merpa_html):
            res = provider.fetch_movies("merpa", date(2026, 12, 9))
            self.assertEqual(res[0].movie_title, "戦場のボヘミアン")
            self.assertEqual(res[0].screenings[0].start_time, "09:05")
        with patch.object(OnozawaCinemaProvider, "_fetch_html", side_effect=[onozawa_cat, onozawa_post]):
            res = provider.fetch_movies("onozawa_cinema", date(2026, 12, 10))
            self.assertEqual(res[0].movie_title, "Michael マイケル")
            self.assertEqual(res[0].screenings[0].start_time, "09:50")
        with patch.object(CinemaPostProvider, "_fetch_html", return_value=post_html):
            res = provider.fetch_movies("cinemapost", date(2026, 12, 8))
            self.assertEqual(res[0].movie_title, "NAZA ナザ")
            self.assertEqual([s.start_time for s in res[0].screenings], ["10:30", "13:30", "16:30", "19:30"])
        with patch.object(YcamProvider, "_fetch_html", return_value=ycam_html):
            res = provider.fetch_movies("ycam", date(2026, 12, 12))
            self.assertEqual(res[0].movie_title, "乾いた花")
            self.assertEqual(res[0].screenings[0].start_time, "10:30")

    def test_chugoku_cineticket_screen_filter(self):
        cineticket_html = """
        <div id="dateJouei20261209">
          <div class="movie-panel">
            <div class="title-jp">月がみている</div>
            <div class="movie-schedule" data-screen="01" data-date="20261209" data-title-full="T1" data-start="1000">
              <span class="movie-schedule-begin">10:00</span><span class="screen-name">八丁座 弐</span>
            </div>
            <div class="movie-schedule" data-screen="03" data-date="20261209" data-title-full="T1" data-start="1430">
              <span class="movie-schedule-begin">14:30</span><span class="screen-name">サロンシネマ2</span>
            </div>
          </div>
        </div>
        """
        provider = OtherCinemaProvider()
        with patch.object(CineticketProvider, "_fetch_html", side_effect=[cineticket_html, ""]):
            res_h = provider.fetch_movies("hacchoza", date(2026, 12, 9))
            self.assertEqual(len(res_h), 1)
            self.assertEqual([s.screen_name for s in res_h[0].screenings], ["八丁座 弐"])
        with patch.object(CineticketProvider, "_fetch_html", side_effect=[cineticket_html, ""]):
            res_s = provider.fetch_movies("salon_cinema", date(2026, 12, 9))
            self.assertEqual(len(res_s), 1)
            self.assertEqual([s.screen_name for s in res_s[0].screenings], ["サロンシネマ2"])

    def test_chugoku_image_and_official_link_theaters(self):
        provider = OtherCinemaProvider()
        for tid, img_url in (
            ("tottori_cinema", "https://tottoricinema.com/wp-content/uploads/2026/12/20261204.jpg"),
            ("jig_theater", "https://jigtheater.com/wp/wp-content/uploads/2026/11/sample.jpg"),
            ("hagi_twincinema", "https://hagi-twincinema.org/wp-content/uploads/2026/11/Scan.jpg"),
        ):
            img_html = f'<main><figure><img src="{img_url}" /></figure></main>'
            with patch.object(ImageScheduleProvider, "_fetch_html", return_value=img_html):
                resp = provider.get_schedule_response(tid, date(2026, 12, 9))
                self.assertEqual(resp.schedule_images, [img_url])

        for tid in (
            "cinema_clair", "victory_theater", "cine_marumusubi",
            "kurayoshi_cinema_epoch", "cinema_door",
            "yokogawa_cinema", "cinema_onomichi", "kure_popolo", "hiroshima_eizoubunka",
            "cinema_square7", "cinema_nouvelle",
        ):
            resp = provider.get_schedule_response(tid, date(2026, 12, 9))
            self.assertEqual(resp.movies, [])
            self.assertTrue(resp.schedule_source_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)

    def test_shikoku_html_and_official_link_theaters(self):
        ufo_html = """
        <div class="scheduledate"><ul><li><a href="schedule.html">12/7(月)～12/10(木)</a></li></ul></div>
        <table class="type1">
          <thead><tr><th><a href="title/mahoyo.html">魔法使いの夜</a></th></tr></thead>
          <tbody><tr><td class="theater">シアター1</td><td class="start">10：20<br><div class="end">～12：35</div></td></tr></tbody>
        </table>
        """
        sol_idx = '<a href="https://kagawa-soleil.co.jp/36080">12/4(金)～12/10(木) 上映時間早見表</a>'
        sol_post = """
        <table><tbody>
          <tr><td><strong>ホール・ソレイユ(4F)</strong></td><td><strong>ソレイユ・2(地下)</strong></td></tr>
          <tr><td><a href="https://kagawa-soleil.co.jp/35611">本当にあった話（の話）</a> (本編120分)</td><td>ちっぽけな僕の、おおきな世界 (本編131分)</td></tr>
          <tr><td>①10:00～12:12</td><td>①9:30～11:49</td></tr>
        </tbody></table>
        """
        provider = OtherCinemaProvider()
        with patch.object(UfotableCinemaProvider, "_fetch_html", return_value=ufo_html):
            res = provider.fetch_movies("ufotable_cinema", date(2026, 12, 8))
            self.assertEqual(res[0].movie_title, "魔法使いの夜")
            self.assertEqual(res[0].screenings[0].screen_name, "シアター1")
            self.assertEqual(res[0].screenings[0].start_time, "10:20")
            self.assertEqual(res[0].screenings[0].end_time, "12:35")
        with patch.object(HallSoleilProvider, "_fetch_html", side_effect=[sol_idx, sol_post]):
            res = provider.fetch_movies("hall_soleil", date(2026, 12, 8))
            self.assertEqual(len(res), 2)
            self.assertEqual(res[0].screenings[0].start_time, "09:30")
            self.assertEqual(res[1].screenings[0].start_time, "10:00")

        for tid in ("kinema_m", "tosapic_theater", "daishin_gekijo"):
            resp = provider.get_schedule_response(tid, date(2026, 12, 8))
            self.assertEqual(resp.movies, [])
            self.assertTrue(resp.schedule_source_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)

    def test_kyushu_okinawa_html_cineticket_and_official_link_theaters(self):
        kbc_html = """
        <div>
          <h2><a href="/pages/movies/sample">サンプル映画</a></h2>
          <ol><li class="id_2026-12-08 ticket"><a href="/products/sample__2026-12-08__14-20-16-20"><strong>14:20</strong> ~ <span>16:20</span></a></li></ol>
        </div>
        """
        ciema_html = """
        <table><tbody>
          <tr><td>映画A</td><td>100分</td><td>9:35～(終了時刻11:27)｜※12/8(火)・10(木)は11:40～に変更</td><td></td></tr>
          <tr><td>映画B</td><td>90分</td><td>14:00～(終了時刻15:30)｜※12/8(火)は休映</td><td></td></tr>
        </tbody></table>
        """
        enya_html = """
        <div class="c-tab-display__content js-tab-content">
          <h3 class="c-tab-display__content__heading"><span class="c-tab-display__content__heading__date">12/08</span></h3>
          <dl class="c-list--schedule">
            <dd><h4 class="c-list--schedule__title"><a href="https://theater-enya.com/films/test">テスト映画</a></h4>
            <div class="c-list--schedule__item"><p>10:00 - <span>11:52</span></p><a href="https://app.eigaland.com/booking?scheduleId=abc">チケット購入</a></div></dd>
          </dl>
        </div>
        """
        nagasaki_html = """
        <p><strong>12/4～12/10 上映時間</strong></p>
        <table class="wp-block-table"><tbody>
          <tr><td><strong>作品X</strong></td><td>10:35 終映12:20</td><td>17:05 終映18:50</td></tr>
        </tbody></table>
        """
        hondo_html = """
        <table><tbody>
          <tr><td>火</td><td>12/8</td><td><span>10:30</span><br><a href="https://daiichieigeki.com/1/">作品Y</a><br><span>19:20</span><br><a href="https://daiichieigeki.com/1/">作品Y</a></td></tr>
        </tbody></table>
        """
        lantern_html = """
        <div class="date-panel" data-date-panel="2026-12-08">
          <article class="movie-item">
            <h2 class="movie-item__title"><span class="movie-item__title-text">骨なし灯籠</span></h2>
            <a href="https://kinema-lantern.com/movies/1945/">作品情報</a>
            <div class="movie-item__body"><ul class="schedule-list"><li class="schedule-item"><span class="time">10:00〜</span></li></ul></div>
          </article>
        </div>
        <div class="date-panel" data-date-panel="2026-12-09"><div>休館日</div></div>
        """

        provider = OtherCinemaProvider()
        target = date(2026, 12, 8)

        with patch.object(KbcCinemaProvider, "_fetch_html", return_value=kbc_html):
            res = provider.fetch_movies("kbc_cinema", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "サンプル映画")
            self.assertEqual(res[0].screenings[0].start_time, "14:20")
            self.assertEqual(res[0].screenings[0].end_time, "16:20")

        with patch.object(TheaterCiemaProvider, "_fetch_html", return_value=ciema_html):
            res = provider.fetch_movies("theater_ciema", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "映画A")
            self.assertEqual(res[0].screenings[0].start_time, "11:40")

        with patch.object(TheaterEnyaProvider, "_fetch_html", return_value=enya_html):
            res = provider.fetch_movies("theater_enya", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "テスト映画")
            self.assertEqual(res[0].screenings[0].start_time, "10:00")
            self.assertEqual(res[0].screenings[0].end_time, "11:52")

        with patch.object(NagasakiCentralProvider, "_fetch_html", return_value=nagasaki_html):
            res = provider.fetch_movies("nagasaki_central", target)
            self.assertEqual(len(res), 1)
            self.assertEqual([s.start_time for s in res[0].screenings], ["10:35", "17:05"])

        with patch.object(HondoDaiichiProvider, "_fetch_html", return_value=hondo_html):
            res = provider.fetch_movies("hondo_daiichi", target)
            self.assertEqual(len(res), 1)
            self.assertEqual([s.start_time for s in res[0].screenings], ["10:30", "19:20"])

        with patch.object(KinemaLanternProvider, "_fetch_html", return_value=lantern_html):
            res = provider.fetch_movies("kinema_lantern", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "骨なし灯籠")
            self.assertEqual(provider.fetch_movies("kinema_lantern", date(2026, 12, 9)), [])

        cinema5_html = """
        <div id="01"></div>
        <div>12月5日(土)〜12月11日(金)</div>
        <img src="images/access01.png" alt="シネマ5">
        <div class="itembox"><div class="iteminl">
          <span class="text_eigatitle">見上げてごらん</span>
          <h4>昼11:30<span class="small">〜1:27</h4>
          <h4>■9日(水)<br>のみ夜追加<br>夜7:50<span class="small">〜9:47</h4>
          ＊12月12日(土)より時間変更
        </div><div class="iteminr"></div></div>
        <img src="images/access02.png" alt="シネマ5">
        <div class="itembox"><div class="iteminl">
          <span class="text_eigatitle">ピリオン</span>
          <h4>昼12:35<span class="small">〜2:28</h4>
          <h4>夜7:50<span class="small">〜9:43<br>※8日(火)夜の回休映</h4>
        </div><div class="iteminr"></div></div>
        <div class="itembox"><div class="iteminl">
          <span class="text_eigatitle">レトロスペクティブ</span>
          <h4>■8日(火)<br>夕4:00<span class="small">〜5:30</span><br>「作品A」</h4>
          <h4>■9日(水)<br>夕4:00<span class="small">〜5:40</span><br>「作品B」</h4>
        </div><div class="iteminr"></div></div>
        """
        with patch.object(Cinema5Provider, "_fetch_html", return_value=cinema5_html):
            res_tue = provider.fetch_movies("cinema5", date(2026, 12, 8))
            self.assertEqual([m.movie_title for m in res_tue], ["見上げてごらん", "ピリオン", "レトロスペクティブ「作品A」"])
            self.assertEqual([(s.screen_name, s.start_time, s.end_time) for s in res_tue[0].screenings], [("シネマ5", "11:30", "13:27")])
            self.assertEqual([(s.screen_name, s.start_time, s.end_time) for s in res_tue[1].screenings], [("シネマ5bis", "12:35", "14:28")])
            self.assertEqual([(s.screen_name, s.start_time, s.end_time) for s in res_tue[2].screenings], [("シネマ5bis", "16:00", "17:30")])

            res_wed = provider.fetch_movies("cinema5", date(2026, 12, 9))
            self.assertEqual([(s.screen_name, s.start_time, s.end_time) for s in res_wed[0].screenings], [("シネマ5", "11:30", "13:27"), ("シネマ5", "19:50", "21:47")])
            self.assertEqual([s.start_time for s in res_wed[1].screenings], ["12:35", "19:50"])
            self.assertEqual(res_wed[2].movie_title, "レトロスペクティブ「作品B」")

        # Cineticket 5館
        cineticket_sample = """
        <div id="dateJouei20261208">
          <div class="movie-panel">
            <div class="title-jp">テスト作品</div>
            <div class="movie-schedule" data-screen="01" data-date="20261208" data-title-full="T1" data-start="0930">
              <span class="movie-schedule-begin">09:30</span><span class="screen-name">スクリーン1</span>
            </div>
          </div>
        </div>
        """
        for tid in (
            "sasebo_cinema_box_taiyo",
            "central_cinema_sanko",
            "central_cinema_miyazaki",
            "wonder_attic_cinema",
            "tenpara",
        ):
            with patch.object(CineticketProvider, "_fetch_html", side_effect=[cineticket_sample, ""]):
                res = provider.fetch_movies(tid, target)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0].screenings[0].start_time, "09:30")

        # official_link 23館
        for tid in (
            "central_cinema_omuta",
            "kokura_showakan",
            "okawa_cinema_hall",
            "fukuoka_cinela",
            "denkikan",
            "beppu_bluebird",
            "hita_liberte",
            "tamatsu_totenko",
            "miyazaki_kinema",
            "gardens_cinema",
            "rina_theater",
            "cinema_panic_amami",
            "star_cinema_q",
            "star_cinema_rycom",
            "star_mihama7plex",
            "star_southern_plex",
            "star_cinema_palette",
            "star_cinema_plazahouse",
            "faminchu_theater",
            "sakurazaka_theater",
            "theater_donut",
            "panipani_cinema",
        ):
            resp = provider.get_schedule_response(tid, target)
            self.assertEqual(resp.movies, [])
            self.assertTrue(resp.schedule_source_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)

    def test_tokyo_html_existing_and_official_link_theaters(self):
        tachi_html = """
        <span class="schedule-movie-title"><a href="/TicketReserver/studio/movie/4031">VIVANT</a></span>
        <span class="schedule-studio-name">f studio</span>
        <span class="start-time">09:00</span><span class="end-time">(11:38)</span>
        """
        shin_html = """
        <h2><em>12/1</em>（火）</h2>
        <div class="schedule-program"><p>長江哀歌</p><ul><li>16:15</li></ul></div>
        <h2><em>9</em>（水）</h2>
        <div class="schedule-program"><p>セブン 4K版</p><ul><li><a href="https://app.eigaland.com/booking?scheduleId=abc">19:00</a></li></ul></div>
        """
        euro_html = """
        <h3>2026年12月09日（水）</h3>
        スクリーン1
        <table><tr class="time"><td>10:10</td></tr><tr><td><a href="/works/detail.php?w_id=1">巡る世界</a><br>〜12：25</td></tr></table>
        """
        imfo_html = """
        <div class="schedule-day-box">
          <h2 class="schedule-day-title">12/9のスケジュール</h2>
          <table><caption><img alt="シアター１（1F／64席）"></caption>
            <tr><td class="schebox"><a href="/theatre/movies/1/"><div>10:30</div><p>カンダハール</p><span>〜12:00</span></a></td></tr>
          </table>
        </div>
        """
        provider = OtherCinemaProvider()
        target = date(2026, 12, 9)

        with patch.object(TachikawaCinemacityProvider, "_fetch_html", return_value=tachi_html):
            res = provider.fetch_movies("tachikawa_cinemacity", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "VIVANT")
            self.assertEqual(res[0].screenings[0].screen_name, "f studio")
            self.assertEqual(res[0].screenings[0].start_time, "09:00")

        with patch.object(ShinBungeizaProvider, "_fetch_html", return_value=shin_html):
            res = provider.fetch_movies("shin_bungeiza", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "セブン 4K版")
            self.assertEqual(res[0].screenings[0].start_time, "19:00")

        with patch.object(EurospaceProvider, "_fetch_html", return_value=euro_html):
            res = provider.fetch_movies("eurospace", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "巡る世界")
            self.assertEqual(res[0].screenings[0].end_time, "12:25")

        with patch.object(ImageForumProvider, "_fetch_html", return_value=imfo_html):
            res = provider.fetch_movies("image_forum", target)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].movie_title, "カンダハール")
            self.assertEqual(res[0].screenings[0].screen_name, "シアター1")

        humax_html = """
        <div data-schedule-date="2026-12-09">
          <h3 class="schedule-movie-information-title">テスト映画</h3>
          <ul class="schedule-showtime-list"><li class="schedule-showtime-item"><a href="https://humax-cinema.co.jp/book">
            <span class="schedule-showtime-time">11:00 ~ 13:00</span>
            <span class="schedule-showtime-screen">シネマ1</span>
            <span class="schedule-showtime-status">購入</span>
          </a></li></ul>
        </div>
        """
        for tid in ("shibuya_humax", "ikebukuro_humax"):
            with patch.object(HumaxProvider, "_fetch_html", return_value=humax_html):
                res = provider.fetch_movies(tid, target)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0].screenings[0].start_time, "11:00")

        cineticket_html = """
        <div id="dateJouei20261209"><div class="movie-panel"><div class="title-jp">作品C</div>
          <div class="movie-schedule" data-screen="01" data-date="20261209" data-title-full="T" data-start="1000">
            <span class="movie-schedule-begin">10:00</span><span class="screen-name">スクリーン1</span>
          </div></div></div>
        """
        for tid in ("space_part3", "white_cinequinto", "cinemart_shinjuku", "kichijoji_odeon"):
            with patch.object(CineticketProvider, "_fetch_html", side_effect=[cineticket_html, ""]):
                res = provider.fetch_movies(tid, target)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0].screenings[0].start_time, "10:00")

        eigaland_json = '[{"movieDetail":{"movieId":"1","movieName":"作品E"},"houseList":[{"houseName":"スクリーン1","showList":[{"startTime":"2026-12-09T12:00:00+09:00","endTime":"2026-12-09T13:40:00+09:00","purchasable":true}]}]}]'
        for tid in ("cinema_rosa", "funabori_cinepal", "meguro_cinema"):
            with patch.object(EigalandWebProvider, "_fetch_html", return_value=eigaland_json):
                res = provider.fetch_movies(tid, target)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0].screenings[0].start_time, "12:00")

        for tid in (
            "cinemavera_shibuya", "ks_cinema", "lumiarc_ginza", "cinemalice",
            "uplink_kichijoji", "waseda_shochiku", "laputa_asagaya", "shimotakaido_cinema",
            "cinema_chupki_tabata", "top_museum", "institut_francais_tokyo",
            "shinjuku_musashino", "kadokawa_yurakucho", "shimokita_k2", "tollywood",
            "pole2_higashinakano", "stranger_tokyo", "bunkamura_lecinema",
            "theater_guild_daikanyama", "theater_guild_shimokitazawa", "cinema_novecento_machida",
            "jinbocho_theater", "morc_asagaya", "cinema_neko", "nfaj",
            "athenee_francais", "cinema_bluestudio", "cinemahouse_otsuka",
        ):
            resp = provider.get_schedule_response(tid, target)
            self.assertEqual(resp.movies, [])
            self.assertTrue(resp.schedule_source_url)
            self.assertEqual(resp.message, OFFICIAL_LINK_MESSAGE)


if __name__ == "__main__":
    unittest.main()
