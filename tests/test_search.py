import json
import unittest
from datetime import date
from unittest.mock import patch, MagicMock

from scraper.area import (
    normalize_prefecture,
    resolve_target_prefectures,
    get_theaters_by_area,
)
from scraper.models import (
    SeatStatus,
    Screening,
    MovieSchedule,
    CrossTheaterScreening,
    CrossTheaterSearchResponse,
)
from scraper.search import clean_query_title, is_movie_match, search_cross_theater
import scraper.cli


class TestCrossTheaterSearch(unittest.TestCase):
    def test_normalize_prefecture(self):
        self.assertEqual(normalize_prefecture("東京都"), "東京都")
        self.assertEqual(normalize_prefecture("東京"), "東京都")
        self.assertEqual(normalize_prefecture("京都"), "京都府")
        self.assertEqual(normalize_prefecture("京都府"), "京都府")
        self.assertEqual(normalize_prefecture("北海道"), "北海道")
        self.assertEqual(normalize_prefecture("大阪"), "大阪府")
        self.assertEqual(normalize_prefecture("神奈川"), "神奈川県")
        self.assertIsNone(normalize_prefecture("アメリカ"))

    def test_resolve_target_prefectures(self):
        # 単一都道府県
        self.assertEqual(resolve_target_prefectures("東京都"), ["東京都"])
        self.assertEqual(resolve_target_prefectures("東京"), ["東京都"])
        # 地方ブロック
        kanto = resolve_target_prefectures("関東")
        self.assertIn("東京都", kanto)
        self.assertIn("神奈川県", kanto)
        self.assertIn("埼玉県", kanto)
        self.assertIn("千葉県", kanto)
        self.assertEqual(len(kanto), 7)

    def test_get_theaters_by_area(self):
        theaters = get_theaters_by_area("東京都")
        self.assertGreater(len(theaters), 0)
        chains = {t["chain_id"] for t in theaters}
        # 東京都には aeon, toho, united, sunshine, tjoy, 109cinemas, smt の7チェーン全てが存在する
        self.assertIn("aeon", chains)
        self.assertIn("toho", chains)
        self.assertIn("united", chains)
        self.assertIn("sunshine", chains)
        self.assertIn("tjoy", chains)
        self.assertIn("109cinemas", chains)
        self.assertIn("smt", chains)
        for t in theaters:
            self.assertEqual(t["prefecture"], "東京都")

        # 京都府に T・ジョイ京都 が含まれること
        kyoto_theaters = get_theaters_by_area("京都府")
        self.assertTrue(
            any(t["chain_id"] == "tjoy" and t["theater_id"] == "t-joy_kyoto" for t in kyoto_theaters)
        )

        # 神奈川県に 109シネマズ港北 が含まれること
        kanagawa_theaters = get_theaters_by_area("神奈川県")
        self.assertTrue(
            any(t["chain_id"] == "109cinemas" and t["theater_id"] == "kohoku" for t in kanagawa_theaters)
        )

        # 熊本県に 熊本ピカデリー が含まれること
        kumamoto_theaters = get_theaters_by_area("熊本県")
        self.assertTrue(
            any(t["chain_id"] == "smt" and t["theater_id"] == "kumamoto" for t in kumamoto_theaters)
        )

        # 大阪府に 大阪ステーションシティシネマ・なんばパークスシネマ (other) が含まれること
        osaka_theaters = get_theaters_by_area("大阪府")
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "oscc" for t in osaka_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "namba" for t in osaka_theaters)
        )

        # 北海道に 札幌シネマフロンティア・シアターキノ・シネマ太陽帯広・函館・シネマアイリス・シネマトーラス・新千歳空港シアター (other) が含まれること
        hokkaido_theaters = get_theaters_by_area("北海道")
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "sapporo_cf" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "theaterkino" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "cinema_taiyo_obihiro" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "cinema_taiyo_hakodate" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "cinema_iris" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "cinema_taurus" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "new_chitose_airport" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "urakawa_daikokuza" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "le_cinema_quatre" for t in hokkaido_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "tjoy_wakkanai" for t in hokkaido_theaters)
        )

        # 青森県に 既存シネコン3館 + 青森松竹アムゼ・シネマディクト・シネマヴィレッジ8・イオン柏 (other) が含まれること
        aomori_theaters = get_theaters_by_area("青森県")
        for expected_chain, expected_tid in (
            ("aeon", "shinaomori"),
            ("aeon", "hirosaki"),
            ("toho", "049"),
            ("other", "aomori_amze"),
            ("other", "cinemadict"),
            ("other", "cinemavillage8"),
        ):
            self.assertTrue(
                any(
                    t["chain_id"] == expected_chain and t["theater_id"] == expected_tid
                    for t in aomori_theaters
                ),
                f"Missing {expected_chain}/{expected_tid} in 青森県",
            )

        # 岩手県に 既存シネコン2館 + 中央映画劇場・盛岡ルミエール・一関シネプラザ・シネマ・デ・アエル (other) が含まれること
        iwate_theaters = get_theaters_by_area("岩手県")
        for expected_chain, expected_tid in (
            ("aeon", "ezuriko"),
            ("forum", "morioka"),
            ("other", "morioka_chugeki"),
            ("other", "morioka_lumiere"),
            ("other", "ichinoseki_cineplaza"),
            ("other", "cinema_de_aeru"),
        ):
            self.assertTrue(
                any(
                    t["chain_id"] == expected_chain and t["theater_id"] == expected_tid
                    for t in iwate_theaters
                ),
                f"Missing {expected_chain}/{expected_tid} in 岩手県",
            )

        # 秋田県に 既存シネコン2館 + AL☆VEシアター・御成座・アウトクロップ・シネマ (other) が含まれること
        akita_theaters = get_theaters_by_area("秋田県")
        for expected_chain, expected_tid in (
            ("aeon", "oomagari"),
            ("toho", "050"),
            ("other", "alve_theater"),
            ("other", "onariza"),
            ("other", "outcrop_cinema"),
        ):
            self.assertTrue(
                any(
                    t["chain_id"] == expected_chain and t["theater_id"] == expected_tid
                    for t in akita_theaters
                ),
                f"Missing {expected_chain}/{expected_tid} in 秋田県",
            )

        # 山形県に 既存シネコン6館 + MOVIE ON やまがた・鶴岡まちなかキネマ (other) が含まれること
        yamagata_theaters = get_theaters_by_area("山形県")
        for expected_chain, expected_tid in (
            ("aeon", "tendo"),
            ("aeon", "yonezawa"),
            ("aeon", "mikawa"),
            ("forum", "yamagata"),
            ("forum", "solaris"),
            ("forum", "higashine"),
            ("other", "movieon_yamagata"),
            ("other", "tsuruoka_machikine"),
        ):
            self.assertTrue(
                any(
                    t["chain_id"] == expected_chain and t["theater_id"] == expected_tid
                    for t in yamagata_theaters
                ),
                f"Missing {expected_chain}/{expected_tid} in 山形県",
            )

        # 宮城県に 既存シネコン8館 + シネマ・リオーネ古川・シアターキネマティカ (other) が含まれること
        miyagi_theaters = get_theaters_by_area("宮城県")
        for expected_chain, expected_tid in (
            ("aeon", "natori"),
            ("aeon", "rifu"),
            ("aeon", "ishinomaki"),
            ("toho", "078"),
            ("united", "ogawara"),
            ("109cinemas", "tomiya"),
            ("smt", "sendai"),
            ("forum", "sendai"),
            ("other", "cinema_rione_furukawa"),
            ("other", "theater_kinematica"),
        ):
            self.assertTrue(
                any(
                    t["chain_id"] == expected_chain and t["theater_id"] == expected_tid
                    for t in miyagi_theaters
                ),
                f"Missing {expected_chain}/{expected_tid} in 宮城県",
            )

        # 愛知県に ミッドランドスクエア シネマ / 2 (other) が含まれること
        aichi_theaters = get_theaters_by_area("愛知県")
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "midland_sq" for t in aichi_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "midland_sq2" for t in aichi_theaters)
        )

        # 兵庫県に OSシネマズミント神戸 / 神戸ハーバーランド (other) と シネ・リーブル神戸 (ttcg) が含まれること
        hyogo_theaters = get_theaters_by_area("兵庫県")
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "os_mint_kobe" for t in hyogo_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "other" and t["theater_id"] == "os_harborland" for t in hyogo_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "ttcg" and t["theater_id"] == "cinelibre_kobe" for t in hyogo_theaters)
        )

        # 愛知県に コロナワールド (korona) が含まれること
        aichi_theaters = get_theaters_by_area("愛知県")
        self.assertTrue(
            any(t["chain_id"] == "korona" and t["theater_id"] == "kom" for t in aichi_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "korona" and t["theater_id"] == "laa" for t in aichi_theaters)
        )

        # 東京都に TTCG の劇場が含まれること
        tokyo_theaters = get_theaters_by_area("東京都")
        self.assertTrue(
            any(t["chain_id"] == "ttcg" and t["theater_id"] == "theatre_shinjuku" for t in tokyo_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "ttcg" and t["theater_id"] == "human_shibuya" for t in tokyo_theaters)
        )

        # 大阪府に テアトル梅田 (ttcg) と kino cinéma心斎橋 (kinocinema) が含まれること
        osaka_theaters = get_theaters_by_area("大阪府")
        self.assertTrue(
            any(t["chain_id"] == "ttcg" and t["theater_id"] == "ttcg_umeda" for t in osaka_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "kinocinema" and t["theater_id"] == "shinsaibashi" for t in osaka_theaters)
        )

        # 千葉県・茨城県に USシネマ・千葉劇場 (uscinemas) が含まれること
        chiba_theaters = get_theaters_by_area("千葉県")
        self.assertTrue(
            any(t["chain_id"] == "uscinemas" and t["theater_id"] == "kisarazu" for t in chiba_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "uscinemas" and t["theater_id"] == "chibagekijo" for t in chiba_theaters)
        )
        ibaraki_theaters = get_theaters_by_area("茨城県")
        self.assertTrue(
            any(t["chain_id"] == "uscinemas" and t["theater_id"] == "tsukuba" for t in ibaraki_theaters)
        )

        # 宮城県・山形県に フォーラムシネマネットワーク (forum) が含まれること
        miyagi_theaters = get_theaters_by_area("宮城県")
        self.assertTrue(
            any(t["chain_id"] == "forum" and t["theater_id"] == "sendai" for t in miyagi_theaters)
        )
        yamagata_theaters = get_theaters_by_area("山形県")
        self.assertTrue(
            any(t["chain_id"] == "forum" and t["theater_id"] == "yamagata" for t in yamagata_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "forum" and t["theater_id"] == "solaris" for t in yamagata_theaters)
        )

        # 東京・神奈川・福岡に キノシネマ (kinocinema) が含まれること
        self.assertTrue(
            any(t["chain_id"] == "kinocinema" and t["theater_id"] == "shinjuku" for t in tokyo_theaters)
        )
        self.assertTrue(
            any(t["chain_id"] == "kinocinema" and t["theater_id"] == "tachikawa" for t in tokyo_theaters)
        )
        kanagawa_theaters = get_theaters_by_area("神奈川県")
        self.assertTrue(
            any(t["chain_id"] == "kinocinema" and t["theater_id"] == "minatomirai" for t in kanagawa_theaters)
        )
        fukuoka_theaters = get_theaters_by_area("福岡県")
        self.assertTrue(
            any(t["chain_id"] == "kinocinema" and t["theater_id"] == "tenjin" for t in fukuoka_theaters)
        )

    def test_clean_query_title(self):
        self.assertEqual(clean_query_title("字幕 バイオハザード"), "バイオハザード")
        self.assertEqual(clean_query_title("バイオハザード【字幕】Dolby Atmos / R15+"), "バイオハザード")
        self.assertEqual(clean_query_title("ストリートファイター／ザ・ムービー 4DX2D（吹替）"), "ストリートファイター／ザムービー")
        self.assertEqual(clean_query_title("映画ちいかわ 人魚の島のひみつ"), "映画ちいかわ人魚の島のひみつ")

    def test_is_movie_match(self):
        self.assertTrue(is_movie_match("字幕 バイオハザード", "バイオハザード"))
        self.assertTrue(is_movie_match("バイオハザード【IMAXレーザーGT字幕】", "バイオハザード"))
        self.assertTrue(is_movie_match("映画ちいかわ 人魚の島のひみつ", "ちいかわ"))
        self.assertFalse(is_movie_match("オデュッセイア", "バイオハザード"))

    def test_search_cross_theater_mocked(self):
        mock_theaters = [
            {"chain_id": "toho", "theater_id": "t1", "theater_name": "TOHO劇場A", "prefecture": "東京都"},
            {"chain_id": "aeon", "theater_id": "a1", "theater_name": "イオン劇場B", "prefecture": "東京都"},
        ]

        def fake_provider(chain_id):
            mock_p = MagicMock()
            if chain_id == "toho":
                mock_p.fetch_movies.return_value = [
                    MovieSchedule(
                        movie_id="m1",
                        movie_title="バイオハザード（字幕版）",
                        screenings=[
                            Screening(
                                event_id="e1",
                                screen_name="スクリーン1",
                                start_time="10:00",
                                end_time="11:50",
                                seat_status=SeatStatus.AVAILABLE,
                                booking_url="https://hlo.tohotheater.jp/net/ticket/t1/test",
                            )
                        ],
                    )
                ]
            else:
                mock_p.fetch_movies.return_value = [
                    MovieSchedule(
                        movie_id="m2",
                        movie_title="字幕 バイオハザード",
                        screenings=[
                            Screening(
                                event_id="e2",
                                screen_name="スクリーン2",
                                start_time="9:30",
                                end_time="11:20",
                                seat_status=SeatStatus.FEW,
                                booking_url="https://login.watatheatre.aeoncinema.com/auth?eventId=e2",
                            )
                        ],
                    )
                ]
            return mock_p

        with patch("scraper.search.get_theaters_by_area", return_value=mock_theaters), \
             patch("scraper.search.get_provider", side_effect=fake_provider):
            resp = search_cross_theater("バイオハザード", "東京都", date(2026, 10, 17))
            self.assertEqual(resp.total_screenings, 2)
            # 時刻順ソート確認: "09:30" (イオン) が "10:00" (TOHO) より前に来ること
            self.assertEqual(resp.screenings[0].start_time, "09:30")
            self.assertEqual(resp.screenings[0].theater_name, "イオン劇場B")
            self.assertEqual(resp.screenings[1].start_time, "10:00")
            self.assertEqual(resp.screenings[1].theater_name, "TOHO劇場A")

    def test_after_time_filter(self):
        mock_theaters = [
            {"chain_id": "toho", "theater_id": "t1", "theater_name": "TOHO劇場A", "prefecture": "東京都"},
        ]

        def fake_provider(chain_id):
            mock_p = MagicMock()
            mock_p.fetch_movies.return_value = [
                MovieSchedule(
                    movie_id="m1",
                    movie_title="バイオハザード",
                    screenings=[
                        Screening(
                            event_id="e1",
                            screen_name="スクリーン1",
                            start_time="09:00",
                            end_time="11:00",
                            seat_status=SeatStatus.AVAILABLE,
                            booking_url="https://hlo.tohotheater.jp/net/ticket/t1/test1",
                        ),
                        Screening(
                            event_id="e2",
                            screen_name="スクリーン1",
                            start_time="11:30",
                            end_time="13:30",
                            seat_status=SeatStatus.AVAILABLE,
                            booking_url="https://hlo.tohotheater.jp/net/ticket/t1/test2",
                        ),
                        Screening(
                            event_id="e3",
                            screen_name="スクリーン1",
                            start_time="15:00",
                            end_time="17:00",
                            seat_status=SeatStatus.AVAILABLE,
                            booking_url="https://hlo.tohotheater.jp/net/ticket/t1/test3",
                        ),
                    ],
                )
            ]
            return mock_p

        with patch("scraper.search.get_theaters_by_area", return_value=mock_theaters), \
             patch("scraper.search.get_provider", side_effect=fake_provider):
            # 11:00 以降を指定 -> 09:00 は除外され、11:30 と 15:00 の2件が残る
            resp = search_cross_theater("バイオハザード", "東京都", date(2026, 10, 17), after_time="11:00")
            self.assertEqual(resp.total_screenings, 2)
            self.assertEqual(resp.screenings[0].start_time, "11:30")
            self.assertEqual(resp.screenings[1].start_time, "15:00")

    def test_cli_search_mode_missing_args(self):
        with patch("sys.stderr"):
            # title 欠落
            code1 = scraper.cli.main(["--mode", "search", "--area", "東京都"])
            self.assertEqual(code1, 2)
            # area 欠落
            code2 = scraper.cli.main(["--mode", "search", "--title", "ちいかわ"])
            self.assertEqual(code2, 2)

    def test_cli_search_mode_success(self):
        fake_resp = CrossTheaterSearchResponse(
            query_title="テスト作品",
            area="東京都",
            target_date="2026-10-17",
            total_screenings=1,
            screenings=[
                CrossTheaterScreening(
                    chain_id="toho",
                    theater_id="009",
                    theater_name="TOHOシネマズ 新宿",
                    screen_name="スクリーン1",
                    start_time="12:00",
                    end_time="14:00",
                    seat_status=SeatStatus.AVAILABLE,
                    booking_url="https://hlo.tohotheater.jp/net/ticket/009/test",
                    movie_title="テスト作品",
                )
            ],
        )
        with patch("scraper.search.search_cross_theater", return_value=fake_resp) as mock_search, \
             patch("builtins.print") as mock_print:
            code = scraper.cli.main([
                "--mode", "search",
                "--title", "テスト作品",
                "--area", "東京都",
                "--after", "11:30",
                "--compact"
            ])
            mock_search.assert_called_once_with(
                title="テスト作品",
                area="東京都",
                target_date=date.today(),
                after_time="11:30",
                theater=None,
            )
            mock_print.assert_called_once()
            output = mock_print.call_args[0][0]
            self.assertIn('"query_title": "テスト作品"', output)
            self.assertIn('"theater_name": "TOHOシネマズ 新宿"', output)

    def test_cli_search_mode_with_theater_filter(self):
        fake_resp = CrossTheaterSearchResponse(
            query_title="テスト作品",
            area="東京都",
            target_date="2026-10-17",
            total_screenings=1,
            screenings=[],
        )
        with patch("scraper.search.search_cross_theater", return_value=fake_resp) as mock_search, \
             patch("builtins.print"):
            code = scraper.cli.main([
                "--mode", "search",
                "--title", "テスト作品",
                "--area", "東京都",
                "--theater", "新宿",
                "--compact"
            ])
            self.assertEqual(code, 0)
            mock_search.assert_called_once_with(
                title="テスト作品",
                area="東京都",
                target_date=date.today(),
                after_time=None,
                theater="新宿",
            )

        # --theter (タイポ許容) でも同じく動作することを検証
        with patch("scraper.search.search_cross_theater", return_value=fake_resp) as mock_search, \
             patch("builtins.print"):
            code = scraper.cli.main([
                "--mode", "search",
                "--title", "テスト作品",
                "--area", "東京都",
                "--theter", "新宿",
                "--compact"
            ])
            self.assertEqual(code, 0)
            mock_search.assert_called_once_with(
                title="テスト作品",
                area="東京都",
                target_date=date.today(),
                after_time=None,
                theater="新宿",
            )

    def test_theaters_index_json_integrity(self):
        """data/theaters_index.json が全チェーン合計件数と一致し、有効な都道府県を持つことを検証"""
        import glob
        from pathlib import Path
        from scraper.area import PREFECTURES

        root = Path(__file__).resolve().parents[1]
        index_path = root / "data" / "theaters_index.json"
        self.assertTrue(index_path.exists(), "data/theaters_index.json must exist")

        with open(index_path, encoding="utf-8") as f:
            index_data = json.load(f)

        theaters = index_data.get("theaters", [])
        expected_total = 0
        for p in glob.glob(str(root / "data" / "theaters" / "*.json")):
            with open(p, encoding="utf-8") as cf:
                expected_total += len(json.load(cf).get("theaters", []))

        self.assertEqual(len(theaters), expected_total)
        self.assertGreaterEqual(len(theaters), 342)
        pref_set = set(PREFECTURES)
        for entry in theaters:
            self.assertTrue(entry.get("chain_id"))
            self.assertTrue(entry.get("id"))
            self.assertTrue(entry.get("name"))
            self.assertIn(entry.get("prefecture"), pref_set)


if __name__ == "__main__":
    unittest.main()
