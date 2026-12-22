import json
import os
import shutil
import subprocess
import tempfile
import unittest


class TestQuickShellUIComponents(unittest.TestCase):
    """
    Quickshell の実行環境を利用した QML UI コンポーネントの自動テストハーネス。
    Quickshell を一時サンドボックス環境で起動し、QML の構文、プロパティバインディング、
    フィルタリング、グルーピングロジックなどを自動検証します。
    """

    @classmethod
    def setUpClass(cls):
        cls.plugin_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        cls.components_dir = os.path.join(cls.plugin_dir, "components")

    def run_qml_test(
        self,
        qml_body: str,
        timeout_sec: float = 3.0,
        env_overrides: dict | None = None,
    ) -> str:
        """
        Quickshell のサンドボックスを作成し、qml_body を含む shell.qml を実行してログ出力を返します。
        """
        temp_dir = tempfile.mkdtemp(prefix="qs_ui_test_")
        try:
            # Omarchy の Commons / Ui モジュールをシンボリックリンク
            for mod in ["Commons", "Ui"]:
                src = os.path.join("/usr/share/omarchy/shell", mod)
                if os.path.exists(src):
                    os.symlink(src, os.path.join(temp_dir, mod))

            # components ディレクトリをシンボリックリンク
            os.symlink(self.components_dir, os.path.join(temp_dir, "components"))

            # テスト用 shell.qml を作成
            test_qml_path = os.path.join(temp_dir, "shell.qml")
            with open(test_qml_path, "w", encoding="utf-8") as f:
                f.write(qml_body)

            env = os.environ.copy()
            if env_overrides:
                env.update(env_overrides)

            # quickshell を実行して出力をキャプチャ (タイムアウトで安全に停止)
            proc = subprocess.Popen(
                ["quickshell", "-p", test_qml_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
            )
            try:
                out, err = proc.communicate(timeout=timeout_sec)
            except subprocess.TimeoutExpired:
                proc.kill()
                out, err = proc.communicate()

            return out + "\n" + err
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_settings_modal_theater_filtering(self):
        """SettingsModal での劇場絞り込み（インクリメンタルサーチ）のテスト"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  Scope {
    SettingsModal {
      id: modal
      visible: true
      allTheaters: [
        { id: "089", name: "TOHOシネマズ すすきの", region: "北海道" },
        { id: "004", name: "TOHOシネマズ 秋田", region: "秋田県" },
        { id: "009", name: "TOHOシネマズ 新宿", region: "東京都" }
      ]
    }

    Component.onCompleted: {
      // 1. 初期状態: 3件すべて表示
      if (modal.filteredTheaters.length !== 3) {
        console.log("[TEST_FAIL] Initial count expected 3, got: " + modal.filteredTheaters.length);
        return;
      }

      // 2. 「すすきの」で絞り込み: 1件
      modal.theaterSearchText = "すすきの";
      if (modal.filteredTheaters.length !== 1 || modal.filteredTheaters[0].id !== "089") {
        console.log("[TEST_FAIL] 'すすきの' search failed");
        return;
      }

      // 3. 「東京」で地域絞り込み: 新宿 1件
      modal.theaterSearchText = "東京";
      if (modal.filteredTheaters.length !== 1 || modal.filteredTheaters[0].id !== "009") {
        console.log("[TEST_FAIL] '東京' search failed");
        return;
      }

      // 4. クリア: 3件に復帰
      modal.theaterSearchText = "";
      if (modal.filteredTheaters.length !== 3) {
        console.log("[TEST_FAIL] Clear search failed");
        return;
      }

      console.log("[TEST_SETTINGS_MODAL_SUCCESS]");
    }
  }
}
"""
        output = self.run_qml_test(qml)
        self.assertIn("[TEST_SETTINGS_MODAL_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)

    def test_search_modal_validation(self):
        """SearchModal での入力必須チェックおよび検索リクエスト発火のテスト"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  Scope {
    id: testScope
    property bool searchFired: false
    property var lastSearchArgs: null

    SearchModal {
      id: searchModal
      visible: true
      queryTitle: ""
      queryArea: "東京都"
      queryDate: "today"
      queryRange: "after"
      queryTheater: ""

      onSearchRequested: function(title, area, dateVal, rangeVal, theaterVal) {
        testScope.searchFired = true;
        testScope.lastSearchArgs = {
          title: title,
          area: area,
          dateVal: dateVal,
          rangeVal: rangeVal,
          theaterVal: theaterVal
        };
      }
    }

    Component.onCompleted: {
      // 1. タイトル空文字の場合は検索が発火しないこと
      searchModal.executeSearch();
      if (testScope.searchFired) {
        console.log("[TEST_FAIL] Empty title should not fire search");
        return;
      }

      // 2. タイトル空白のみの場合も発火しないこと
      searchModal.queryTitle = "   ";
      searchModal.executeSearch();
      if (testScope.searchFired) {
        console.log("[TEST_FAIL] Whitespace-only title should not fire search");
        return;
      }

      // 3. 有効なタイトルが設定された場合は正しく発火すること
      searchModal.queryTitle = " ガンダム ";
      searchModal.executeSearch();
      if (!testScope.searchFired || !testScope.lastSearchArgs) {
        console.log("[TEST_FAIL] Valid title should fire search");
        return;
      }

      if (testScope.lastSearchArgs.title !== "ガンダム" || testScope.lastSearchArgs.area !== "東京都") {
        console.log("[TEST_FAIL] Search arguments mismatched: " + JSON.stringify(testScope.lastSearchArgs));
        return;
      }

      console.log("[TEST_SEARCH_MODAL_SUCCESS]");
    }
  }
}
"""
        output = self.run_qml_test(qml)
        self.assertIn("[TEST_SEARCH_MODAL_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)

    def test_search_result_view_grouping(self):
        """SearchResultView での上映スケジュール劇場別グルーピングロジックのテスト"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  Scope {
    SearchResultView {
      id: view
      rawScreenings: [
        {
          chain_id: "toho",
          theater_id: "089",
          theater_name: "TOHOシネマズ すすきの",
          movie_title: "機動戦士ガンダム",
          screen_name: "SCREEN 1",
          start_time: "10:00",
          end_time: "12:00",
          seat_status: "available",
          booking_url: "https://hlo.tohotheater.jp/ticket1"
        },
        {
          chain_id: "toho",
          theater_id: "089",
          theater_name: "TOHOシネマズ すすきの",
          movie_title: "機動戦士ガンダム",
          screen_name: "SCREEN 1",
          start_time: "14:00",
          end_time: "16:00",
          seat_status: "few",
          booking_url: "https://hlo.tohotheater.jp/ticket2"
        },
        {
          chain_id: "aeon",
          theater_id: "ebetsu",
          theater_name: "イオンシネマ江別",
          movie_title: "機動戦士ガンダム",
          screen_name: "スクリーン2",
          start_time: "11:30",
          end_time: "13:30",
          seat_status: "sold_out",
          booking_url: "https://reserve.aeoncinema.com/ticket3"
        }
      ]
    }

    Component.onCompleted: {
      var groups = view.groupedTheaters;
      // 2つの劇場グループに分類されていること
      if (groups.length !== 2) {
        console.log("[TEST_FAIL] Expected 2 theater groups, got: " + groups.length);
        return;
      }

      // 1つ目の劇場 (すすきの) に2回の上映があること
      if (groups[0].theaterId !== "089" || groups[0].screenings.length !== 2) {
        console.log("[TEST_FAIL] Group 0 (すすきの) mismatch");
        return;
      }

      // 2つ目の劇場 (江別) に1回の上映があること
      if (groups[1].theaterId !== "ebetsu" || groups[1].screenings.length !== 1) {
        console.log("[TEST_FAIL] Group 1 (江別) mismatch");
        return;
      }

      console.log("[TEST_SEARCH_RESULT_VIEW_SUCCESS]");
    }
  }
}
"""
        output = self.run_qml_test(qml)
        self.assertIn("[TEST_SEARCH_RESULT_VIEW_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)

    def test_search_result_view_tjoy_label(self):
        """SearchResultView で T・ジョイのグルーピングと日英チェーンラベル表示を検証"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  Scope {
    SearchResultView {
      id: view
      englishMode: false
      rawScreenings: [
        {
          chain_id: "tjoy",
          theater_id: "shinjuku_wald9",
          theater_name: "新宿バルト9",
          movie_title: "テスト映画",
          screen_name: "シアター6",
          start_time: "12:00",
          end_time: "14:00",
          seat_status: "available",
          booking_url: "https://tjoy.jp/shinjuku_wald9/reservation/index/1/2/6/2026-11-23?type=film"
        }
      ]
    }

    Component.onCompleted: {
      var groups = view.groupedTheaters;
      if (groups.length !== 1 || groups[0].chainId !== "tjoy") {
        console.log("[TEST_FAIL] Expected 1 tjoy group");
        return;
      }
      if (view.getChainLabel("tjoy") !== "T・ジョイ") {
        console.log("[TEST_FAIL] Expected Japanese label T・ジョイ, got: " + view.getChainLabel("tjoy"));
        return;
      }
      view.englishMode = true;
      if (view.getChainLabel("tjoy") !== "T-JOY") {
        console.log("[TEST_FAIL] Expected English label T-JOY, got: " + view.getChainLabel("tjoy"));
        return;
      }
      console.log("[TEST_TJOY_UI_SUCCESS]");
    }
  }
}
"""
        output = self.run_qml_test(qml)
        self.assertIn("[TEST_TJOY_UI_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)

    def test_search_result_view_109cinemas_label(self):
        """SearchResultView で 109シネマズのグルーピングと日英チェーンラベル表示を検証"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  Scope {
    SearchResultView {
      id: view
      englishMode: false
      rawScreenings: [
        {
          chain_id: "109cinemas",
          theater_id: "kiba",
          theater_name: "109シネマズ木場",
          movie_title: "テスト映画",
          screen_name: "シアター2",
          start_time: "12:00",
          end_time: "14:00",
          seat_status: "available",
          booking_url: "https://cinema.109cinemas.net/cgi-bin/pc/resv/resv_shw_ppt.cgi?ttc=53555&tsc=20&tssc=20&ymd=2026-11-22&cs=&stt=1200"
        }
      ]
    }

    Component.onCompleted: {
      var groups = view.groupedTheaters;
      if (groups.length !== 1 || groups[0].chainId !== "109cinemas") {
        console.log("[TEST_FAIL] Expected 1 109cinemas group");
        return;
      }
      if (view.getChainLabel("109cinemas") !== "109シネマズ") {
        console.log("[TEST_FAIL] Expected Japanese label 109シネマズ, got: " + view.getChainLabel("109cinemas"));
        return;
      }
      view.englishMode = true;
      if (view.getChainLabel("109cinemas") !== "109") {
        console.log("[TEST_FAIL] Expected English label 109, got: " + view.getChainLabel("109cinemas"));
        return;
      }
      console.log("[TEST_109CINEMAS_UI_SUCCESS]");
    }
  }
}
"""
        output = self.run_qml_test(qml)
        self.assertIn("[TEST_109CINEMAS_UI_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)

    def test_search_result_view_smt_label(self):
        """SearchResultView.qml が MOVIX・ピカデリー (smt) に対して日英ともに MOVIX を返すことを検証"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  Scope {
    SearchResultView {
      id: view
      englishMode: false
      rawScreenings: [
        {
          chain_id: "smt",
          theater_id: "shinjuku",
          theater_name: "新宿ピカデリー",
          movie_title: "テスト映画",
          screen_name: "シアター1",
          start_time: "12:00",
          end_time: "14:00",
          seat_status: "available",
          booking_url: "https://memberlogin.smart.smt-cinema.jp/purchase/guest?eventId=abc123"
        }
      ]

      Component.onCompleted: {
        var groups = view.groupedTheaters;
        if (groups.length !== 1 || groups[0].chainId !== "smt") {
          console.log("[TEST_FAIL] Expected 1 smt group");
          return;
        }
        if (view.getChainLabel("smt") !== "MOVIX") {
          console.log("[TEST_FAIL] Expected Japanese label MOVIX, got: " + view.getChainLabel("smt"));
          return;
        }
        view.englishMode = true;
        if (view.getChainLabel("smt") !== "MOVIX") {
          console.log("[TEST_FAIL] Expected English label MOVIX, got: " + view.getChainLabel("smt"));
          return;
        }
        console.log("[TEST_SMT_UI_SUCCESS]");
      }
    }
  }
}
"""
        output = self.run_qml_test(qml)
        self.assertIn("[TEST_SMT_UI_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)

    def test_search_result_view_other_label(self):
        """SearchResultView.qml が 共同経営・その他 (other) に対して日英ラベル（共同 / Joint）を返すことを検証"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  Scope {
    SearchResultView {
      id: view
      englishMode: false
      rawScreenings: [
        {
          chain_id: "other",
          theater_id: "oscc",
          theater_name: "大阪ステーションシティシネマ",
          movie_title: "テスト映画",
          screen_name: "スクリーン1",
          start_time: "12:00",
          end_time: "14:00",
          seat_status: "available",
          booking_url: "https://ticket.osakastationcitycinema.com/ticket/f0100.do?th=1071&mo=1&sd=20261122&pe=1&sc=01&fl=0"
        }
      ]

      Component.onCompleted: {
        var groups = view.groupedTheaters;
        if (groups.length !== 1 || groups[0].chainId !== "other") {
          console.log("[TEST_FAIL] Expected 1 other group");
          return;
        }
        if (view.getChainLabel("other") !== "共同") {
          console.log("[TEST_FAIL] Expected Japanese label 共同, got: " + view.getChainLabel("other"));
          return;
        }
        view.englishMode = true;
        if (view.getChainLabel("other") !== "Joint") {
          console.log("[TEST_FAIL] Expected English label Joint, got: " + view.getChainLabel("other"));
          return;
        }
        console.log("[TEST_OTHER_UI_SUCCESS]");
      }
    }
  }
}
"""
        output = self.run_qml_test(qml)
        self.assertIn("[TEST_OTHER_UI_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)

    def test_movie_schedule_view_text_format_security(self):
        """MovieScheduleView および各 QML コンポーネント内の動的 Text 要素に PlainText が設定されていることを静的検証"""
        import re

        files_to_check = [
            os.path.join(self.plugin_dir, "BarWidget.qml"),
            os.path.join(self.components_dir, "ImageScheduleView.qml"),
            os.path.join(self.components_dir, "MovieScheduleView.qml"),
            os.path.join(self.components_dir, "ScreenModal.qml"),
            os.path.join(self.components_dir, "SearchModal.qml"),
            os.path.join(self.components_dir, "SearchResultView.qml"),
            os.path.join(self.components_dir, "SettingsModal.qml"),
        ]

        # ImageScheduleView.qml の各動的 Text にも Text.PlainText が設定されていること
        with open(os.path.join(self.components_dir, "ImageScheduleView.qml"), encoding="utf-8") as f:
            image_view_content = f.read()
        self.assertRegex(
            image_view_content,
            r'Text\s*\{[^}]*textFormat:\s*Text\.PlainText[^}]*rootImageView\.schedulePeriodText',
            "ImageScheduleView period label must enforce Text.PlainText"
        )
        self.assertRegex(
            image_view_content,
            r'Text\s*\{[^}]*textFormat:\s*Text\.PlainText[^}]*rootImageView\.errorMessage',
            "ImageScheduleView error/fallback label must enforce Text.PlainText"
        )
        self.assertRegex(
            image_view_content,
            r'Text\s*\{[^}]*textFormat:\s*Text\.PlainText[^}]*rootImageView\.getMovieDisplayTitle',
            "ImageScheduleView movie link label must enforce Text.PlainText"
        )

        # 特に MovieScheduleView.qml の movie-filter ラベル
        with open(os.path.join(self.components_dir, "MovieScheduleView.qml"), encoding="utf-8") as f:
            movie_view_content = f.read()

        # 1. フィルター選択ボタン内の Text
        self.assertRegex(
            movie_view_content,
            r'Text\s*\{[^}]*Layout\.fillWidth:\s*true[^}]*textFormat:\s*Text\.PlainText[^}]*rootScheduleView\.selectedMovieFilter',
            "Movie filter label must enforce Text.PlainText"
        )

        # 2. フィルター選択肢ドロップダウン内の Text
        self.assertRegex(
            movie_view_content,
            r'Text\s*\{[^}]*Layout\.fillWidth:\s*true[^}]*textFormat:\s*Text\.PlainText[^}]*text:\s*modelData',
            "Movie filter dropdown option must enforce Text.PlainText"
        )

        # SettingsModal.qml の都道府県・系列横断検索関連 Text にも Text.PlainText が設定されていること
        with open(os.path.join(self.components_dir, "SettingsModal.qml"), encoding="utf-8") as f:
            settings_view_content = f.read()

        self.assertRegex(
            settings_view_content,
            r'Text\s*\{[^}]*getPrefectureChipLabel[^}]*textFormat:\s*Text\.PlainText',
            "SettingsModal prefecture chip label must enforce Text.PlainText"
        )
        self.assertRegex(
            settings_view_content,
            r'Text\s*\{[^}]*modelData\.chainName[^}]*textFormat:\s*Text\.PlainText',
            "SettingsModal chain subheading must enforce Text.PlainText"
        )
        self.assertRegex(
            settings_view_content,
            r'Text\s*\{\s*id:\s*crossChipLabel[^}]*modelData\.name[^}]*textFormat:\s*Text\.PlainText',
            "SettingsModal cross theater chip label must enforce Text.PlainText"
        )

    def test_settings_modal_close_and_chain_dropdown(self):
        """SettingsModal の閉じる処理と系列ドロップダウンの高さ上限・スクロール対応を検証"""
        settings_qml_path = os.path.join(self.components_dir, "SettingsModal.qml")
        with open(settings_qml_path, encoding="utf-8") as f:
            settings_content = f.read()

        self.assertNotIn("showSettingsPanel", settings_content)
        self.assertIn("chainDropdownFlickable", settings_content)

        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  FloatingWindow {
    id: testWindow
    implicitWidth: 440
    implicitHeight: 600
    visible: true
    property int closedCount: 0
    property real closedHeight: 0
    property real open8Height: 0

    SettingsModal {
      id: modal
      visible: true
      bar: ({ foreground: "#ffffff", background: "#111111" })
      availableChains: [
        { id: "aeon", nameJa: "イオンシネマ", nameEn: "AEON CINEMA" },
        { id: "toho", nameJa: "TOHOシネマズ", nameEn: "TOHO CINEMAS" },
        { id: "united", nameJa: "ユナイテッド・シネマ", nameEn: "UNITED CINEMAS" },
        { id: "sunshine", nameJa: "シネマサンシャイン", nameEn: "CINEMA SUNSHINE" },
        { id: "tjoy", nameJa: "T・ジョイ", nameEn: "T-JOY" },
        { id: "109cinemas", nameJa: "109シネマズ", nameEn: "109 CINEMAS" },
        { id: "smt", nameJa: "MOVIX・ピカデリー", nameEn: "MOVIX / Piccadilly" },
        { id: "other", nameJa: "共同経営・その他", nameEn: "Joint / Other" }
      ]
      onClosed: testWindow.closedCount += 1
    }

    Timer {
      id: step1Timer
      interval: 100
      running: true
      repeat: false
      onTriggered: {
        testWindow.closedHeight = modal.contentPreferredHeight;
        if (testWindow.closedHeight <= 200) {
          console.log("[TEST_FAIL] Expected realistic closedHeight > 200, got " + testWindow.closedHeight);
          Qt.quit();
          return;
        }
        modal.chainDropdownOpen = true;
        step2Timer.start();
      }
    }

    Timer {
      id: step2Timer
      interval: 100
      repeat: false
      onTriggered: {
        testWindow.open8Height = modal.contentPreferredHeight;
        if (!(testWindow.open8Height > testWindow.closedHeight)) {
          console.log("[TEST_FAIL] Expected open8Height > closedHeight, got " + testWindow.open8Height + " vs " + testWindow.closedHeight);
          Qt.quit();
          return;
        }

        var manyChains = [];
        for (var i = 0; i < 20; i++) {
          manyChains.push({ id: "chain_" + i, nameJa: "系列" + i, nameEn: "Chain " + i });
        }
        modal.availableChains = manyChains;
        step3Timer.start();
      }
    }

    Timer {
      id: step3Timer
      interval: 100
      repeat: false
      onTriggered: {
        var open20Height = modal.contentPreferredHeight;
        if (Math.abs(open20Height - testWindow.open8Height) > 0.5) {
          console.log("[TEST_FAIL] Expected dropdown height to stay capped: 8=" + testWindow.open8Height + ", 20=" + open20Height);
          Qt.quit();
          return;
        }

        modal.close();
        if (testWindow.closedCount !== 1 || modal.chainDropdownOpen !== false) {
          console.log("[TEST_FAIL] Expected close() to emit closed once and collapse dropdown");
          Qt.quit();
          return;
        }

        console.log("[TEST_SETTINGS_DROPDOWN_SUCCESS]");
        Qt.quit();
      }
    }
  }
}
"""
        output = self.run_qml_test(
            qml,
            timeout_sec=5.0,
            env_overrides={"QT_QPA_PLATFORM": "offscreen"},
        )
        self.assertIn("[TEST_SETTINGS_DROPDOWN_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)
        self.assertNotIn("Binding loop detected", output)

    def test_cinema_utils_pure_logic(self):
        """components/CinemaUtils.js の純粋JSロジック・URL検証・フィルタリングを検証"""
        qml = """import QtQuick
import Quickshell
import "./components/CinemaUtils.js" as CinemaUtils

ShellRoot {
  Scope {
    Component.onCompleted: {
      // 1. チェーン定義と表示名・短縮バッジ
      if (CinemaUtils.AVAILABLE_CHAINS.length !== 13) {
        console.log("[TEST_FAIL] Expected 13 chains, got " + CinemaUtils.AVAILABLE_CHAINS.length);
        Qt.quit();
        return;
      }
      if (CinemaUtils.getChainDisplayName("tjoy", false) !== "T・ジョイ" || CinemaUtils.getChainDisplayName("tjoy", true) !== "T-JOY") {
        console.log("[TEST_FAIL] getChainDisplayName mismatch for tjoy");
        Qt.quit();
        return;
      }
      if (CinemaUtils.getChainDisplayName("korona", false) !== "コロナワールド" || CinemaUtils.getChainDisplayName("korona", true) !== "KORONA WORLD") {
        console.log("[TEST_FAIL] getChainDisplayName mismatch for korona");
        Qt.quit();
        return;
      }
      if (CinemaUtils.getChainDisplayName("ttcg", false) !== "テアトルシネマグループ" || CinemaUtils.getChainDisplayName("ttcg", true) !== "TTCG") {
        console.log("[TEST_FAIL] getChainDisplayName mismatch for ttcg");
        Qt.quit();
        return;
      }
      if (CinemaUtils.getChainDisplayName("uscinemas", false) !== "USシネマ・千葉劇場" || CinemaUtils.getChainDisplayName("uscinemas", true) !== "US CINEMAS" ||
          CinemaUtils.getChainDisplayName("forum", false) !== "フォーラムシネマネットワーク" || CinemaUtils.getChainDisplayName("forum", true) !== "FORUM CINEMA" ||
          CinemaUtils.getChainDisplayName("kinocinema", false) !== "キノシネマ" || CinemaUtils.getChainDisplayName("kinocinema", true) !== "kino cinéma") {
        console.log("[TEST_FAIL] getChainDisplayName mismatch for Phase 3 chains");
        Qt.quit();
        return;
      }
      if (CinemaUtils.getChainDisplayName("unknown", false) !== "シネコン" || CinemaUtils.getChainDisplayName("unknown", true) !== "Cinema") {
        console.log("[TEST_FAIL] getChainDisplayName fallback mismatch");
        Qt.quit();
        return;
      }
      if (CinemaUtils.getChainBadgeLabel("united", false) !== "ユナイテッド" || CinemaUtils.getChainBadgeLabel("united", true) !== "United") {
        console.log("[TEST_FAIL] getChainBadgeLabel mismatch for united");
        Qt.quit();
        return;
      }
      if (CinemaUtils.getChainBadgeLabel("korona", false) !== "コロナ" || CinemaUtils.getChainBadgeLabel("korona", true) !== "Korona" ||
          CinemaUtils.getChainBadgeLabel("ttcg", false) !== "テアトル" || CinemaUtils.getChainBadgeLabel("ttcg", true) !== "TTCG" ||
          CinemaUtils.getChainBadgeLabel("uscinemas", false) !== "USシネマ" || CinemaUtils.getChainBadgeLabel("uscinemas", true) !== "US Cinemas" ||
          CinemaUtils.getChainBadgeLabel("forum", false) !== "フォーラム" || CinemaUtils.getChainBadgeLabel("forum", true) !== "Forum" ||
          CinemaUtils.getChainBadgeLabel("kinocinema", false) !== "キノシネマ" || CinemaUtils.getChainBadgeLabel("kinocinema", true) !== "kino cinéma") {
        console.log("[TEST_FAIL] getChainBadgeLabel mismatch for Phase 2/3 chains");
        Qt.quit();
        return;
      }
      if (CinemaUtils.getChainBadgeLabel("unknown", false) !== "イオンシネマ" || CinemaUtils.getChainBadgeLabel("unknown", true) !== "Aeon") {
        console.log("[TEST_FAIL] getChainBadgeLabel fallback mismatch");
        Qt.quit();
        return;
      }

      // 2. スクリーン名正規化・番号抽出・英訳
      if (CinemaUtils.normalizeScreenText("　ＳＣＲＥＥＮ　１２  ") !== "SCREEN 12") {
        console.log("[TEST_FAIL] normalizeScreenText mismatch");
        Qt.quit();
        return;
      }
      if (CinemaUtils.extractScreenNumber("スクリーン１") !== 1 || CinemaUtils.extractScreenNumber("SCREEN 12") !== 12 || CinemaUtils.extractScreenNumber("IMAX") !== null) {
        console.log("[TEST_FAIL] extractScreenNumber mismatch");
        Qt.quit();
        return;
      }
      if (CinemaUtils.toEnglishScreen("スクリーン7") !== "Screen 7" || CinemaUtils.toEnglishScreen("シアター３") !== "Theater 3" || CinemaUtils.getScreenDisplayName("未定", true) !== "TBD") {
        console.log("[TEST_FAIL] toEnglishScreen / getScreenDisplayName mismatch");
        Qt.quit();
        return;
      }

      // 3. 設備照合 (完全一致 / 番号一致 / キーワード一致)
      var theater = {
        id: "shinjuku",
        facility: {
          screens: [
            { name: "1スクリーン", features: [] },
            { name: "IMAXシアター", features: ["IMAX"] },
            { name: "ドルビーシネマ (Dolby Cinema)", features: ["Dolby Cinema"] },
            { name: "プラチナスクリーン", features: ["プラチナ"] }
          ]
        }
      };
      if (CinemaUtils.findScreenFacility(theater, "１スクリーン").name !== "1スクリーン") {
        console.log("[TEST_FAIL] Exact normalized screen match failed");
        Qt.quit();
        return;
      }
      if (CinemaUtils.findScreenFacility(theater, "スクリーン1").name !== "1スクリーン") {
        console.log("[TEST_FAIL] Number screen match failed");
        Qt.quit();
        return;
      }
      if (CinemaUtils.findScreenFacility(theater, "IMAXレーザー").name !== "IMAXシアター") {
        console.log("[TEST_FAIL] IMAX keyword match failed");
        Qt.quit();
        return;
      }
      if (CinemaUtils.findScreenFacility(theater, "DolbyCinema").name !== "ドルビーシネマ (Dolby Cinema)") {
        console.log("[TEST_FAIL] Dolby Cinema keyword match failed");
        Qt.quit();
        return;
      }
      if (CinemaUtils.findScreenFacility(theater, "プラチナシート").name !== "プラチナスクリーン") {
        console.log("[TEST_FAIL] Platinum keyword match failed");
        Qt.quit();
        return;
      }

      // 4. 座席行整形
      var seatRows = CinemaUtils.getSeatRows({ "通常座席": 100, "車椅子用スペース": 2, "合 計": 102, "合計": 102, "total": 102, "Total": 102 });
      if (seatRows.length !== 2 || seatRows[0].type !== "通常座席" || seatRows[1].count !== 2) {
        console.log("[TEST_FAIL] getSeatRows mismatch");
        Qt.quit();
        return;
      }

      // 5. URL検証と公式ホームページURL構築
      var validUrl = CinemaUtils.validateExternalUrl("  https://HLO.TOHOTHEATER.JP/net/schedule/009/TNPI2000J01.do ");
      if (!validUrl.ok || validUrl.hostname !== "hlo.tohotheater.jp") {
        console.log("[TEST_FAIL] Valid https URL rejected");
        Qt.quit();
        return;
      }
      if (CinemaUtils.validateExternalUrl("http://hlo.tohotheater.jp/").reason !== "non_https") {
        console.log("[TEST_FAIL] http URL should fail with non_https");
        Qt.quit();
        return;
      }
      if (CinemaUtils.validateExternalUrl("http://cinema.outcrop.jp/").reason !== "non_https") {
        console.log("[TEST_FAIL] non-legacy http URL should fail with non_https");
        Qt.quit();
        return;
      }
      var legacyHttpUrl = CinemaUtils.validateExternalUrl("http://onariza.oodate.or.jp/");
      if (!legacyHttpUrl.ok || legacyHttpUrl.hostname !== "onariza.oodate.or.jp") {
        console.log("[TEST_FAIL] Legacy http exception onariza.oodate.or.jp rejected");
        Qt.quit();
        return;
      }
      if (!CinemaUtils.validateExternalUrl("https://movieon.cineticket.jp/theater/yamagata/screen/40/select_seat_pre?date=20261204&title=1682-0&start=1120&early=0").ok ||
          !CinemaUtils.validateExternalUrl("https://movieon.jp/").ok ||
          !CinemaUtils.validateExternalUrl("https://tsuruokamachikine.sboticket.net/reserve?schedule=15195").ok ||
          !CinemaUtils.validateExternalUrl("https://www.machikine.net/").ok) {
        console.log("[TEST_FAIL] Yamagata theater URLs rejected");
        Qt.quit();
        return;
      }
      if (CinemaUtils.extractScreenNumber("キネマ3") !== 3) {
        console.log("[TEST_FAIL] Kinema screen number extraction failed");
        Qt.quit();
        return;
      }
      if (!CinemaUtils.validateExternalUrl("http://www.cinema-rione.jp/").ok ||
          !CinemaUtils.validateExternalUrl("https://www.r-ishinomaki.com/kinematica").ok ||
          CinemaUtils.validateExternalUrl("http://www.r-ishinomaki.com/kinematica").reason !== "non_https") {
        console.log("[TEST_FAIL] Miyagi theater URL validation mismatch");
        Qt.quit();
        return;
      }
      if (CinemaUtils.validateExternalUrl("https://evil.example.com/").reason !== "unauthorized_domain") {
        console.log("[TEST_FAIL] Unauthorized domain should fail");
        Qt.quit();
        return;
      }
      if (CinemaUtils.validateExternalUrl("https:///missing-host").reason !== "malformed") {
        console.log("[TEST_FAIL] Malformed URL should fail");
        Qt.quit();
        return;
      }
      if (CinemaUtils.buildTheaterHomepageUrl("other", "oscc", { official_url: "https://www.osakastationcitycinema.com/" }) !== "https://www.osakastationcitycinema.com/") {
        console.log("[TEST_FAIL] official_url priority failed");
        Qt.quit();
        return;
      }
      if (CinemaUtils.buildTheaterHomepageUrl("toho", "009", null) !== "https://hlo.tohotheater.jp/net/schedule/009/TNPI2000J01.do" ||
          CinemaUtils.buildTheaterHomepageUrl("tjoy", "shinjuku_wald9", null) !== "https://tjoy.jp/shinjuku_wald9" ||
          CinemaUtils.buildTheaterHomepageUrl("smt", "shinjuku", null) !== "https://www.smt-cinema.com/site/shinjuku/" ||
          CinemaUtils.buildTheaterHomepageUrl("korona", "kom", null) !== "https://cinema.korona.co.jp/theaters/kom/" ||
          CinemaUtils.buildTheaterHomepageUrl("ttcg", "theatre_shinjuku", null) !== "https://ttcg.jp/theatre_shinjuku/" ||
          CinemaUtils.buildTheaterHomepageUrl("uscinemas", "kisarazu", null) !== "https://uscinemas.jp/category/kisarazu/" ||
          CinemaUtils.buildTheaterHomepageUrl("forum", "sendai", null) !== "https://forum-movie.net/sendai" ||
          CinemaUtils.buildTheaterHomepageUrl("forum", "solaris", null) !== "https://forum-movie.net/yamagata" ||
          CinemaUtils.buildTheaterHomepageUrl("kinocinema", "shinjuku", null) !== "https://kinocinema.jp/shinjuku/" ||
          CinemaUtils.buildTheaterHomepageUrl("aeon", "ebetsu", null) !== "https://theater.aeoncinema.com/theaters/ebetsu/") {
        console.log("[TEST_FAIL] buildTheaterHomepageUrl template mismatch");
        Qt.quit();
        return;
      }

      // 6. 日付計算 (2026-11-23 Mon 10:00 固定)
      var baseDate = new Date(2026, 10, 23, 10, 0, 0);
      if (CinemaUtils.formatDateIso("yesterday", baseDate) !== "2026-11-22" ||
          CinemaUtils.formatDateIso("today", baseDate) !== "2026-11-23" ||
          CinemaUtils.formatDateIso("tomorrow", baseDate) !== "2026-11-24") {
        console.log("[TEST_FAIL] formatDateIso mismatch");
        Qt.quit();
        return;
      }
      if (CinemaUtils.formatDateDisplay("today", false, baseDate) !== "2026年11月23日(月)" ||
          CinemaUtils.formatDateDisplay("tomorrow", true, baseDate) !== "2026-11-24 (Tue)") {
        console.log("[TEST_FAIL] formatDateDisplay mismatch");
        Qt.quit();
        return;
      }

      // 7. 映画データ正規化・時間フィルタリング・タイトル抽出
      var rawMovies = [
        {
          movie_id: "m2",
          movie_title: "映画B",
          movie_title_en: "Movie B",
          screenings: [
            { start_time: "09:30", end_time: "11:30", screen_name: "1スクリーン", booking_url: "https://example.invalid/past" },
            { start_time: "14:00", end_time: "16:00", screen_name: "1スクリーン", booking_url: "https://example.invalid/late" }
          ]
        },
        {
          movie_id: "m1",
          movie_title: "映画A",
          movie_title_en: "Movie A",
          screenings: [
            { start_time: "11:00", end_time: "13:00", screen_name: "IMAXレーザー", booking_url: "https://example.invalid/near" }
          ]
        }
      ];
      var filteredToday = CinemaUtils.normalizeAndFilterMovies(rawMovies, {
        selectedDate: "today",
        showAllDayToday: false,
        withinHours: 3,
        theaterObj: theater,
        now: baseDate
      });
      if (filteredToday.length !== 1 || filteredToday[0].movie_id !== "m1" ||
          filteredToday[0].showtimes[0].screen_facility.name !== "IMAXシアター") {
        console.log("[TEST_FAIL] normalizeAndFilterMovies today window mismatch");
        Qt.quit();
        return;
      }
      var allDay = CinemaUtils.normalizeAndFilterMovies(rawMovies, {
        selectedDate: "today",
        showAllDayToday: true,
        withinHours: 3,
        theaterObj: theater,
        now: baseDate
      });
      if (allDay.length !== 2 || allDay[0].movie_id !== "m2" || allDay[1].movie_id !== "m1") {
        console.log("[TEST_FAIL] normalizeAndFilterMovies allDay sort mismatch");
        Qt.quit();
        return;
      }
      var titlesEn = CinemaUtils.extractUniqueMovieTitles(allDay, true);
      if (titlesEn.length !== 2 || titlesEn[0] !== "Movie A" || titlesEn[1] !== "Movie B") {
        console.log("[TEST_FAIL] extractUniqueMovieTitles mismatch");
        Qt.quit();
        return;
      }
      var byTitle = CinemaUtils.filterMoviesByTitle(allDay, "Movie A", true);
      if (byTitle.length !== 1 || byTitle[0].movie_id !== "m1") {
        console.log("[TEST_FAIL] filterMoviesByTitle mismatch");
        Qt.quit();
        return;
      }

      // 8. 都道府県正規化・解決・カウント・系列グルーピング
      if (CinemaUtils.normalizePrefecture("東京") !== "東京都" ||
          CinemaUtils.normalizePrefecture("京都") !== "京都府" ||
          CinemaUtils.normalizePrefecture("北海道") !== "北海道" ||
          CinemaUtils.normalizePrefecture("不明") !== "") {
        console.log("[TEST_FAIL] normalizePrefecture mismatch");
        Qt.quit();
        return;
      }
      if (CinemaUtils.resolveTheaterPrefecture("united", { id: "sapporo", name: "UC札幌", region: "北海道地区" }) !== "北海道" ||
          CinemaUtils.resolveTheaterPrefecture("sunshine", { id: "gdcs", name: "グランドシネマサンシャイン", area: "関東地区" }) !== "東京都" ||
          CinemaUtils.resolveTheaterPrefecture("aeon", { id: "ebetsu", name: "江別", area: "北海道" }) !== "北海道") {
        console.log("[TEST_FAIL] resolveTheaterPrefecture mismatch");
        Qt.quit();
        return;
      }
      var crossSample = [
        { chain_id: "other", id: "le_cinema_quatre", name: "ル・シネマ・キャトル", prefecture: "北海道" },
        { chain_id: "aeon", id: "ebetsu", name: "江別", prefecture: "北海道" },
        { chain_id: "toho", id: "009", name: "TOHOシネマズ 新宿", prefecture: "東京都" }
      ];
      var prefCounts = CinemaUtils.countTheatersByPrefecture(crossSample);
      if (prefCounts["北海道"] !== 2 || prefCounts["東京都"] !== 1 || prefCounts["宮崎県"] !== 0) {
        console.log("[TEST_FAIL] countTheatersByPrefecture mismatch");
        Qt.quit();
        return;
      }
      var hokkaidoGroups = CinemaUtils.groupCrossTheatersByChain(crossSample, "北海道", "", false);
      if (hokkaidoGroups.length !== 2 || hokkaidoGroups[0].chainId !== "aeon" || hokkaidoGroups[1].chainId !== "other") {
        console.log("[TEST_FAIL] groupCrossTheatersByChain order mismatch");
        Qt.quit();
        return;
      }
      var chainFilterGroups = CinemaUtils.groupCrossTheatersByChain(crossSample, "北海道", "イオン", false);
      if (chainFilterGroups.length !== 1 || chainFilterGroups[0].chainId !== "aeon" || chainFilterGroups[0].theaters[0].id !== "ebetsu") {
        console.log("[TEST_FAIL] groupCrossTheatersByChain keyword search mismatch");
        Qt.quit();
        return;
      }

      console.log("[TEST_CINEMA_UTILS_SUCCESS]");
      Qt.quit();
    }
  }
}
"""
        output = self.run_qml_test(qml, timeout_sec=4.0)
        self.assertIn("[TEST_CINEMA_UTILS_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)

    def test_allowed_domains_parity_with_python_sanitizer(self):
        """CinemaUtils.js の ALLOWED_CINEMA_DOMAINS / LEGACY_HTTP_CINEMA_DOMAINS が scraper/sanitizer.py と完全一致することを検証"""
        from scraper.sanitizer import ALLOWED_DOMAINS, LEGACY_HTTP_ALLOWED_DOMAINS

        qml = """import QtQuick
import Quickshell
import "./components/CinemaUtils.js" as CinemaUtils

ShellRoot {
  Scope {
    Component.onCompleted: {
      console.log("DOMAINS_JSON=" + JSON.stringify(CinemaUtils.ALLOWED_CINEMA_DOMAINS));
      console.log("LEGACY_HTTP_JSON=" + JSON.stringify(CinemaUtils.LEGACY_HTTP_CINEMA_DOMAINS));
      Qt.quit();
    }
  }
}
"""
        output = self.run_qml_test(qml, timeout_sec=4.0)
        self.assertIn("DOMAINS_JSON=", output)
        json_line = next(
            line for line in output.splitlines() if "DOMAINS_JSON=" in line
        )
        raw_json = json_line.split("DOMAINS_JSON=", 1)[1].strip()
        qml_domains = json.loads(raw_json)
        self.assertEqual(set(qml_domains), ALLOWED_DOMAINS)
        self.assertEqual(len(qml_domains), len(ALLOWED_DOMAINS))

        self.assertIn("LEGACY_HTTP_JSON=", output)
        legacy_line = next(
            line for line in output.splitlines() if "LEGACY_HTTP_JSON=" in line
        )
        legacy_raw = legacy_line.split("LEGACY_HTTP_JSON=", 1)[1].strip()
        qml_legacy = json.loads(legacy_raw)
        self.assertEqual(set(qml_legacy), LEGACY_HTTP_ALLOWED_DOMAINS)
        self.assertEqual(len(qml_legacy), len(LEGACY_HTTP_ALLOWED_DOMAINS))

    def test_image_schedule_view_zoom_and_url_validation(self):
        """ImageScheduleView.qml のドメイン検証・ズーム操作・複数画像切替・設備/外部URLシグナルを検証"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  FloatingWindow {
    id: testWindow
    implicitWidth: 440
    implicitHeight: 620
    visible: true
    property string lastOpenedUrl: ""
    property string lastScreenName: ""

    ImageScheduleView {
      id: view
      width: 416
      visible: true
      bar: ({ foreground: "#ffffff", background: "#111111" })
      scheduleImages: [
        "https://image.jimcdn.com/app/cms/image/transf/none/path/s78/image/test1/version/1/image.jpg",
        "https://evil.example.com/malicious.jpg",
        "https://saihoku-cinema.com/wp-content/uploads/2021/04/20261125152448_00001-scaled.jpg"
      ]
      scheduleImageLabels: [
        "11/28(土)〜12/4(金)",
        "",
        "12/5(土)〜12/11(金)"
      ]
      schedulePeriodText: "11/28(土)〜12/4(金)"
      scheduleSourceUrl: "https://www.daikokuza.com/%E4%B8%8A%E6%98%A0%E4%BA%88%E5%AE%9A-%E3%82%BF%E3%82%A4%E3%83%A0%E3%83%86%E3%83%BC%E3%83%96%E3%83%AB"
      theaterObj: ({
        id: "urakawa_daikokuza",
        name: "浦河大黒座",
        adapter: "image_schedule",
        facility: {
          screens: [{ name: "スクリーン1", features: [], total_seats: 48, seats: { "一般座席": 48 } }]
        }
      })
      openExternalUrl: function(url) { testWindow.lastOpenedUrl = url; }
      onScreenDetailsRequested: function(screenName, facilityData) {
        testWindow.lastScreenName = screenName;
      }
    }

    Timer {
      id: verifyTimer
      interval: 120
      running: true
      repeat: false
      onTriggered: {
        // 1. 許可ドメインの1枚目画像・公式ソースURLが受理されること
        if (view.safeCurrentImageUrl !== view.scheduleImages[0]) {
          console.log("[TEST_FAIL] Expected safeCurrentImageUrl to match image 0, got: " + view.safeCurrentImageUrl);
          Qt.quit();
          return;
        }
        if (view.safeScheduleSourceUrl !== view.scheduleSourceUrl) {
          console.log("[TEST_FAIL] Expected safeScheduleSourceUrl mismatch");
          Qt.quit();
          return;
        }

        // 2. ズームイン・ズームアウト・リセット
        if (view.zoomFactor !== 1.0) {
          console.log("[TEST_FAIL] Initial zoomFactor should be 1.0");
          Qt.quit();
          return;
        }
        view.zoomIn();
        if (Math.abs(view.zoomFactor - 1.5) > 0.01) {
          console.log("[TEST_FAIL] Expected zoomFactor 1.5, got: " + view.zoomFactor);
          Qt.quit();
          return;
        }
        view.zoomIn();
        view.zoomOut();
        if (Math.abs(view.zoomFactor - 1.5) > 0.01) {
          console.log("[TEST_FAIL] Expected zoomFactor 1.5 after out, got: " + view.zoomFactor);
          Qt.quit();
          return;
        }
        view.resetZoom();
        if (view.zoomFactor !== 1.0) {
          console.log("[TEST_FAIL] Expected resetZoom to restore 1.0");
          Qt.quit();
          return;
        }

        // 3. 許可外ドメイン画像は safeCurrentImageUrl で拒否されること
        view.currentImageIndex = 1;
        if (view.safeCurrentImageUrl !== "") {
          console.log("[TEST_FAIL] Evil domain image should be blocked, got: " + view.safeCurrentImageUrl);
          Qt.quit();
          return;
        }
        if (view.activeSlidePeriodText !== "") {
          console.log("[TEST_FAIL] Empty label for index 1 should produce empty activeSlidePeriodText");
          Qt.quit();
          return;
        }

        // 4. 3枚目 (saihoku-cinema.com) は許可され、スライド別ラベルが切り替わること + 外部URL・設備シグナル発火確認
        view.currentImageIndex = 2;
        if (view.safeCurrentImageUrl !== view.scheduleImages[2]) {
          console.log("[TEST_FAIL] Valid saihoku-cinema image should be accepted");
          Qt.quit();
          return;
        }
        if (view.activeSlidePeriodText !== "12/5(土)〜12/11(金)") {
          console.log("[TEST_FAIL] Expected activeSlidePeriodText to switch to 12/5(土)〜12/11(金), got: " + view.activeSlidePeriodText);
          Qt.quit();
          return;
        }
        view.openExternalUrl(view.safeCurrentImageUrl);
        if (testWindow.lastOpenedUrl !== view.scheduleImages[2]) {
          console.log("[TEST_FAIL] openExternalUrl callback failed");
          Qt.quit();
          return;
        }
        view.screenDetailsRequested("スクリーン1", view.theaterObj.facility.screens[0]);
        if (testWindow.lastScreenName !== "スクリーン1") {
          console.log("[TEST_FAIL] screenDetailsRequested signal failed");
          Qt.quit();
          return;
        }

        console.log("[TEST_IMAGE_SCHEDULE_VIEW_SUCCESS]");
        Qt.quit();
      }
    }
  }
}
"""
        output = self.run_qml_test(
            qml,
            timeout_sec=5.0,
            env_overrides={"QT_QPA_PLATFORM": "offscreen"},
        )
        self.assertIn("[TEST_IMAGE_SCHEDULE_VIEW_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)
        self.assertNotIn("Binding loop detected", output)

    def test_movie_schedule_view_closed_day_message(self):
        """MovieScheduleView.qml で payloadMessage='休館日です' の日英表示切替を検証"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  FloatingWindow {
    id: testWindow
    implicitWidth: 440
    implicitHeight: 520
    visible: true

    MovieScheduleView {
      id: view
      width: 416
      visible: true
      bar: ({ foreground: "#ffffff", background: "#111111" })
      englishMode: false
      selectedDate: "today"
      loading: false
      errorMessage: ""
      payloadMessage: "休館日です"
      moviesData: []
      filteredMovies: []
    }

    function hasVisibleText(item, expected) {
      if (!item || !item.visible || item.height <= 0) return false;
      if (item.text === expected) return true;
      var kids = item.children || [];
      for (var i = 0; i < kids.length; i++) {
        if (hasVisibleText(kids[i], expected)) return true;
      }
      return false;
    }

    Timer {
      id: checkTimer
      interval: 100
      running: true
      repeat: false
      onTriggered: {
        if (view.implicitHeight < 150) {
          console.log("[TEST_FAIL] Expected view.implicitHeight >= 150, got: " + view.implicitHeight);
          Qt.quit();
          return;
        }
        if (!testWindow.hasVisibleText(view, "休館日です")) {
          console.log("[TEST_FAIL] Expected visible Japanese closed-day message '休館日です'");
          Qt.quit();
          return;
        }
        view.englishMode = true;
        if (!testWindow.hasVisibleText(view, "Closed")) {
          console.log("[TEST_FAIL] Expected visible English closed-day message 'Closed'");
          Qt.quit();
          return;
        }
        console.log("[TEST_CLOSED_DAY_MESSAGE_SUCCESS]");
        Qt.quit();
      }
    }
  }
}
"""
        output = self.run_qml_test(
            qml,
            timeout_sec=5.0,
            env_overrides={"QT_QPA_PLATFORM": "offscreen"},
        )
        self.assertIn("[TEST_CLOSED_DAY_MESSAGE_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)
        self.assertNotIn("Binding loop detected", output)

    def test_settings_modal_prefecture_mode(self):
        """SettingsModal の都道府県別・系列横断探索モードの同期・グルーピング・地方切替・検索・選択を検証"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  FloatingWindow {
    id: testWindow
    implicitWidth: 440
    implicitHeight: 620
    visible: true
    property var lastCrossSelection: null

    SettingsModal {
      id: modal
      visible: false
      bar: ({ foreground: "#ffffff", background: "#111111" })
      filterMode: "prefecture"
      selectedChain: "other"
      selectedTheater: "le_cinema_quatre"
      allCrossTheaters: [
        { chain_id: "other", id: "le_cinema_quatre", name: "ル・シネマ・キャトル", prefecture: "北海道" },
        { chain_id: "aeon", id: "asahikawa", name: "旭川駅前", prefecture: "北海道" },
        { chain_id: "united", id: "asahikawa", name: "シネプレックス旭川", prefecture: "北海道" },
        { chain_id: "toho", id: "009", name: "TOHOシネマズ 新宿", prefecture: "東京都" },
        { chain_id: "ttcg", id: "theatre_shinjuku", name: "テアトル新宿", prefecture: "東京都" }
      ]
      onCrossTheaterSelected: function(chainId, theaterId, theaterName) {
        testWindow.lastCrossSelection = { chainId: chainId, theaterId: theaterId, theaterName: theaterName };
      }
    }

    function collectSelectedChipNames(item, outList) {
      if (!item) return;
      if (item.isSelected === true && item.children) {
        for (var i = 0; i < item.children.length; i++) {
          var child = item.children[i];
          if (child && child.objectName === "" && typeof child.text === "string" && child.text.indexOf("(") === -1 &&
              child.text !== "📍 都道府県から探す" && child.text !== "🏢 系列から探す") {
            outList.push(child.text);
          }
        }
      }
      var kids = item.children || [];
      for (var j = 0; j < kids.length; j++) {
        collectSelectedChipNames(kids[j], outList);
      }
    }

    Timer {
      id: step1Timer
      interval: 100
      running: true
      repeat: false
      onTriggered: {
        // 1. 現在選択中劇場 (other / le_cinema_quatre) に応じて北海道・北海道東北ブロックが自動選択されること
        modal.visible = true;
        step2Timer.start();
      }
    }

    Timer {
      id: step2Timer
      interval: 100
      repeat: false
      onTriggered: {
        if (modal.selectedPrefecture !== "北海道" || modal.selectedRegion !== "hokkaido_tohoku") {
          console.log("[TEST_FAIL] Expected 北海道/hokkaido_tohoku, got " + modal.selectedPrefecture + "/" + modal.selectedRegion);
          Qt.quit();
          return;
        }

        // 2. groupedCrossTheaters が AVAILABLE_CHAINS 順 (aeon -> united -> other) でグルーピングされること
        var groups = modal.groupedCrossTheaters;
        if (groups.length !== 3 || groups[0].chainId !== "aeon" || groups[1].chainId !== "united" || groups[2].chainId !== "other") {
          console.log("[TEST_FAIL] Unexpected group order: " + JSON.stringify(groups));
          Qt.quit();
          return;
        }

        // 3. 同一ID (aeon/asahikawa vs united/asahikawa) で別チェーンのチップが誤って選択扱いにならないこと
        modal.selectedChain = "aeon";
        modal.selectedTheater = "asahikawa";
        step3Timer.start();
      }
    }

    Timer {
      id: step3Timer
      interval: 100
      repeat: false
      onTriggered: {
        var selectedNames = [];
        testWindow.collectSelectedChipNames(modal, selectedNames);
        if (selectedNames.indexOf("旭川駅前") === -1 || selectedNames.indexOf("シネプレックス旭川") !== -1) {
          console.log("[TEST_FAIL] Duplicate ID highlight collision detected: " + JSON.stringify(selectedNames));
          Qt.quit();
          return;
        }

        // 4. 関東ブロックへ切り替えると東京都が自動選択されること
        modal.selectRegionBlock("kanto");
        if (modal.selectedRegion !== "kanto" || modal.selectedPrefecture !== "東京都") {
          console.log("[TEST_FAIL] Expected kanto/東京都, got " + modal.selectedRegion + "/" + modal.selectedPrefecture);
          Qt.quit();
          return;
        }

        // 5. 選択都道府県内でキーワード絞り込みができること (テアトル -> ttcg のみ)
        modal.theaterSearchText = "テアトル";
        if (modal.groupedCrossTheaters.length !== 1 || modal.groupedCrossTheaters[0].chainId !== "ttcg") {
          console.log("[TEST_FAIL] Cross theater keyword search failed");
          Qt.quit();
          return;
        }

        // 6. crossTheaterSelected シグナルの検証
        modal.crossTheaterSelected("ttcg", "theatre_shinjuku", "テアトル新宿");
        if (!testWindow.lastCrossSelection ||
            testWindow.lastCrossSelection.chainId !== "ttcg" ||
            testWindow.lastCrossSelection.theaterId !== "theatre_shinjuku" ||
            testWindow.lastCrossSelection.theaterName !== "テアトル新宿") {
          console.log("[TEST_FAIL] crossTheaterSelected signal mismatch");
          Qt.quit();
          return;
        }

        console.log("[TEST_PREFECTURE_MODE_SUCCESS]");
        Qt.quit();
      }
    }
  }
}
"""
        output = self.run_qml_test(
            qml,
            timeout_sec=5.0,
            env_overrides={"QT_QPA_PLATFORM": "offscreen"},
        )
        self.assertIn("[TEST_PREFECTURE_MODE_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)
        self.assertNotIn("Binding loop detected", output)

    def test_movie_schedule_view_official_link_mode(self):
        """MovieScheduleView.qml で公式リンク案内専用モードのUI表示・URL検証・スクリーン詳細発火を検証"""
        qml = """import QtQuick
import Quickshell
import "./components"

ShellRoot {
  FloatingWindow {
    id: testWindow
    implicitWidth: 440
    implicitHeight: 520
    visible: true
    property string lastOpenedUrl: ""
    property string lastScreenName: ""

    MovieScheduleView {
      id: view
      width: 416
      visible: true
      bar: ({ foreground: "#ffffff", background: "#111111" })
      englishMode: false
      isOfficialLinkMode: true
      scheduleSourceUrl: "https://www.cinemadeaeru.com/"
      payloadMessage: "公式ページにてスケジュールをご確認ください"
      theaterObj: ({
        id: "cinema_de_aeru",
        name: "シネマ・デ・アエル",
        adapter: "official_link",
        official_url: "https://www.cinemadeaeru.com/",
        facility: {
          screens: [{ name: "スクリーン1", features: [], total_seats: 40, seats: { "一般座席": 40 } }]
        }
      })
      loading: false
      errorMessage: ""
      moviesData: []
      filteredMovies: []
      openExternalUrl: function(url) { testWindow.lastOpenedUrl = url; }
      onScreenDetailsRequested: function(screenName, facilityData) {
        testWindow.lastScreenName = screenName;
      }
    }

    function hasVisibleText(item, expected) {
      if (!item || !item.visible || item.height <= 0) return false;
      if (item.text === expected) return true;
      var kids = item.children || [];
      for (var i = 0; i < kids.length; i++) {
        if (hasVisibleText(kids[i], expected)) return true;
      }
      return false;
    }

    Timer {
      id: checkTimer
      interval: 100
      running: true
      repeat: false
      onTriggered: {
        if (view.safeOfficialLinkUrl !== "https://www.cinemadeaeru.com/") {
          console.log("[TEST_FAIL] Unexpected safeOfficialLinkUrl: " + view.safeOfficialLinkUrl);
          Qt.quit();
          return;
        }
        if (!testWindow.hasVisibleText(view, "公式ページにてスケジュールをご確認ください") ||
            !testWindow.hasVisibleText(view, "🔗 公式ページを開く")) {
          console.log("[TEST_FAIL] Missing Japanese official link message or button");
          Qt.quit();
          return;
        }

        view.englishMode = true;
        if (!testWindow.hasVisibleText(view, "Please check the official page for showtimes.") ||
            !testWindow.hasVisibleText(view, "🔗 Open Official Page")) {
          console.log("[TEST_FAIL] Missing English official link message or button");
          Qt.quit();
          return;
        }

        view.openExternalUrl(view.safeOfficialLinkUrl);
        if (testWindow.lastOpenedUrl !== "https://www.cinemadeaeru.com/") {
          console.log("[TEST_FAIL] openExternalUrl failed");
          Qt.quit();
          return;
        }

        view.screenDetailsRequested("スクリーン1", view.theaterObj.facility.screens[0]);
        if (testWindow.lastScreenName !== "スクリーン1") {
          console.log("[TEST_FAIL] screenDetailsRequested failed");
          Qt.quit();
          return;
        }

        // 不正ドメインはブロックされること
        view.scheduleSourceUrl = "https://evil.example.com/bad";
        if (view.safeOfficialLinkUrl !== "") {
          console.log("[TEST_FAIL] Unauthorized official link should be blocked, got: " + view.safeOfficialLinkUrl);
          Qt.quit();
          return;
        }

        console.log("[TEST_OFFICIAL_LINK_MODE_SUCCESS]");
        Qt.quit();
      }
    }
  }
}
"""
        output = self.run_qml_test(
            qml,
            timeout_sec=5.0,
            env_overrides={"QT_QPA_PLATFORM": "offscreen"},
        )
        self.assertIn("[TEST_OFFICIAL_LINK_MODE_SUCCESS]", output)
        self.assertNotIn("Failed to load configuration", output)
        self.assertNotIn("Binding loop detected", output)

    def test_bar_widget_closes_popup_after_opening_external_url(self):
        """BarWidget.qml の openExternalUrl が有効URLを開いた後に close() を呼ぶこと"""
        import re

        bar_widget_path = os.path.join(self.plugin_dir, "BarWidget.qml")
        with open(bar_widget_path, encoding="utf-8") as f:
            content = f.read()

        match = re.search(
            r"function\s+openExternalUrl\s*\(\s*url\s*\)\s*\{(?P<body>[\s\S]*?)^  \}",
            content,
            re.MULTILINE,
        )
        self.assertIsNotNone(match, "openExternalUrl(url) function not found in BarWidget.qml")
        body = match.group("body")
        self.assertRegex(
            body,
            r"if\s*\(\s*!res\.ok\s*\)\s*\{[\s\S]*?\breturn\b",
            "openExternalUrl must return early without closing on invalid URL",
        )
        self.assertRegex(
            body,
            r"Qt\.openUrlExternally\s*\(\s*res\.url\s*\)\s*\n\s*close\s*\(\s*\)",
            "openExternalUrl must call close() after Qt.openUrlExternally(res.url)",
        )


if __name__ == "__main__":
    unittest.main()
