import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import qs.Commons
import qs.Ui
import "CinemaUtils.js" as CinemaUtils

Rectangle {
  id: rootSettingsModal
  visible: false
  anchors.fill: parent
  color: Util.alpha(Color.background, 0.85)
  z: 60

  property var bar: null
  property bool englishMode: false
  property string filterMode: "chain" // "prefecture" or "chain"
  property string selectedChain: "aeon"
  property string selectedTheater: ""
  property real withinHours: 3.0
  property string selectedDate: "today"
  property bool chainDropdownOpen: false
  property string theaterSearchText: ""
  property var availableChains: []
  property var allTheaters: []
  property var allCrossTheaters: []
  property string selectedRegion: "hokkaido_tohoku"
  property string selectedPrefecture: "北海道"
  property bool _hasInitialPrefSync: false

  readonly property var regionBlocks: CinemaUtils.REGION_BLOCKS
  readonly property var prefectureCounts: CinemaUtils.countTheatersByPrefecture(rootSettingsModal.allCrossTheaters)
  readonly property var currentRegionPrefectures: {
    for (var i = 0; i < rootSettingsModal.regionBlocks.length; i++) {
      if (rootSettingsModal.regionBlocks[i].id === rootSettingsModal.selectedRegion) {
        return rootSettingsModal.regionBlocks[i].prefectures
      }
    }
    return rootSettingsModal.regionBlocks.length > 0 ? rootSettingsModal.regionBlocks[0].prefectures : []
  }
  readonly property var groupedCrossTheaters: CinemaUtils.groupCrossTheatersByChain(
    rootSettingsModal.allCrossTheaters,
    rootSettingsModal.selectedPrefecture,
    rootSettingsModal.theaterSearchText,
    rootSettingsModal.englishMode
  )
  readonly property int filteredCrossTheaterCount: {
    var total = 0
    for (var i = 0; i < rootSettingsModal.groupedCrossTheaters.length; i++) {
      total += rootSettingsModal.groupedCrossTheaters[i].theaters.length
    }
    return total
  }

  readonly property var filteredTheaters: {
    var list = []
    var filter = (rootSettingsModal.theaterSearchText || "").trim().toLowerCase()
    for (var i = 0; i < rootSettingsModal.allTheaters.length; i++) {
      var t = rootSettingsModal.allTheaters[i]
      if (!t) continue
      var areaStr = (t.prefecture || t.region || t.area || "").toLowerCase()
      var nameStr = (t.name || "").toLowerCase()
      var idStr = (t.id || "").toLowerCase()
      if (filter === "" ||
          nameStr.indexOf(filter) !== -1 ||
          idStr.indexOf(filter) !== -1 ||
          (areaStr && areaStr.indexOf(filter) !== -1)) {
        list.push(t)
      }
    }
    return list
  }

  property var getChainDisplayName: function() { return "" }
  readonly property real contentPreferredHeight: settingsModalCol.implicitHeight + Style.space(44)

  signal modeSelected(string mode)
  signal chainSelected(string chainId)
  signal theaterSelected(string theaterId, string theaterName)
  signal crossTheaterSelected(string chainId, string theaterId, string theaterName)
  signal hoursSelected(real hours)
  signal closed()

  function syncPrefectureFromCurrentTheater() {
    var currentObj = CinemaUtils.findTheaterById(rootSettingsModal.allTheaters, rootSettingsModal.selectedTheater)
    var pref = CinemaUtils.findPrefectureForSelection(
      rootSettingsModal.allCrossTheaters,
      rootSettingsModal.selectedChain,
      rootSettingsModal.selectedTheater,
      currentObj
    )
    if (pref) {
      rootSettingsModal.selectedPrefecture = pref
      rootSettingsModal.selectedRegion = CinemaUtils.findRegionIdByPrefecture(pref)
      rootSettingsModal._hasInitialPrefSync = true
    }
  }

  function selectRegionBlock(regionId) {
    rootSettingsModal.selectedRegion = regionId
    var prefs = []
    for (var i = 0; i < rootSettingsModal.regionBlocks.length; i++) {
      if (rootSettingsModal.regionBlocks[i].id === regionId) {
        prefs = rootSettingsModal.regionBlocks[i].prefectures
        break
      }
    }
    if (prefs.length === 0) return
    if (prefs.indexOf(rootSettingsModal.selectedPrefecture) !== -1) return

    var counts = rootSettingsModal.prefectureCounts
    for (var j = 0; j < prefs.length; j++) {
      if ((counts[prefs[j]] || 0) > 0) {
        rootSettingsModal.selectedPrefecture = prefs[j]
        return
      }
    }
    rootSettingsModal.selectedPrefecture = prefs[0]
  }

  function close() {
    rootSettingsModal.chainDropdownOpen = false
    rootSettingsModal.closed()
  }

  onAllCrossTheatersChanged: {
    if (visible || !rootSettingsModal._hasInitialPrefSync) {
      rootSettingsModal.syncPrefectureFromCurrentTheater()
    }
  }

  onVisibleChanged: {
    if (visible) {
      rootSettingsModal.syncPrefectureFromCurrentTheater()
      Qt.callLater(function() {
        if (typeof searchInput !== "undefined" && searchInput) {
          searchInput.forceActiveFocus()
        }
      })
    } else {
      if (typeof searchInput !== "undefined" && searchInput) {
        searchInput.text = ""
      }
      rootSettingsModal.theaterSearchText = ""
      rootSettingsModal.chainDropdownOpen = false
    }
  }
  MouseArea {
    anchors.fill: parent
    onClicked: rootSettingsModal.close()
  }

  Rectangle {
    id: settingsModalCard
    anchors.centerIn: parent
    width: Math.min(parent.width - Style.space(24), Style.space(400))
    implicitHeight: settingsModalCol.implicitHeight + Style.space(28)
    height: (parent && parent.height > Style.space(64))
      ? Math.min(implicitHeight, parent.height - Style.space(16))
      : implicitHeight
    clip: true
    radius: Style.space(8)
    color: (typeof Color.surface !== "undefined" && Color.surface) ? Color.surface : (rootSettingsModal.bar ? rootSettingsModal.bar.background : Color.background)
    border.color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.18)
    border.width: 1

    MouseArea {
      // カード内部クリックの伝播を防止
      anchors.fill: parent
      onClicked: function(mouse) { mouse.accepted = true }
    }

    Flickable {
      id: settingsCardFlickable
      anchors.fill: parent
      anchors.margins: Style.space(14)
      contentWidth: width
      contentHeight: settingsModalCol.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      interactive: contentHeight > height

      ScrollBar.vertical: ScrollBar {
        policy: settingsCardFlickable.contentHeight > settingsCardFlickable.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
      }

      Column {
        id: settingsModalCol
        width: parent.width
        spacing: Style.space(12)

      // 1. ヘッダー: タイトル & ✕閉じるボタン
      RowLayout {
        width: parent.width

        RowLayout {
          spacing: Style.space(6)
          Text {
            text: "⚙"
            font.pixelSize: Style.font ? Style.font.title : 16
          }
          Text {
            text: rootSettingsModal.englishMode ? "Theater Settings" : "劇場・抽出設定"
            color: rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground
            font.pixelSize: Style.font ? Style.font.title : 15
            font.bold: true
          }
        }

        Item { Layout.fillWidth: true }

        Rectangle {
          radius: Style.space(4)
          color: closeSettingsHover.containsMouse ? Util.alpha(Color.accent, 0.2) : "transparent"
          implicitWidth: Style.space(24)
          implicitHeight: Style.space(24)

          Text {
            anchors.centerIn: parent
            text: "✕"
            color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.7)
            font.pixelSize: Style.font ? Style.font.caption : 12
            font.bold: true
          }

          MouseArea {
            id: closeSettingsHover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: rootSettingsModal.close()
          }
        }
      }

      // 区切り線
      Rectangle {
        width: parent.width
        height: 1
        color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.1)
      }

      // 1.5 探索モード切替タブ (都道府県から探す / 系列から探す)
      RowLayout {
        width: parent.width
        spacing: Style.space(6)

        Repeater {
          model: [
            { id: "prefecture", labelJa: "📍 都道府県から探す", labelEn: "📍 By Prefecture" },
            { id: "chain",      labelJa: "🏢 系列から探す",     labelEn: "🏢 By Chain" }
          ]

          delegate: Rectangle {
            id: modeTabBtn
            Layout.fillWidth: true
            radius: Style.space(4)
            property bool isActive: rootSettingsModal.filterMode === modelData.id
            color: isActive
              ? Color.accent
              : (modeTabHover.containsMouse
                  ? Util.alpha(Color.accent, 0.15)
                  : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.08))
            border.color: isActive
              ? Color.accent
              : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.18)
            border.width: 1
            implicitHeight: Style.space(28)

            Text {
              anchors.centerIn: parent
              text: rootSettingsModal.englishMode ? modelData.labelEn : modelData.labelJa
              textFormat: Text.PlainText
              color: modeTabBtn.isActive ? Color.background : (rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground)
              font.pixelSize: Style.font ? Style.font.caption : 11
              font.bold: modeTabBtn.isActive
            }

            MouseArea {
              id: modeTabHover
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onClicked: {
                if (rootSettingsModal.filterMode !== modelData.id) {
                  rootSettingsModal.filterMode = modelData.id
                  rootSettingsModal.chainDropdownOpen = false
                  if (modelData.id === "prefecture" && !rootSettingsModal.selectedPrefecture) {
                    rootSettingsModal.syncPrefectureFromCurrentTheater()
                  }
                  rootSettingsModal.modeSelected(modelData.id)
                }
              }
            }
          }
        }
      }

      // 2. シネコン系列選択 (系列モード)
      Column {
        width: parent.width
        spacing: Style.space(4)
        visible: rootSettingsModal.filterMode === "chain"

        Text {
          text: rootSettingsModal.englishMode ? "Select Cinema Chain:" : "シネコン系列を選択:"
          color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.8)
          font.pixelSize: Style.font ? Style.font.caption : 11
          font.bold: true
        }

        // セレクトボックス (トリガーボタン)
        Rectangle {
          id: chainSelectTrigger
          width: parent.width
          implicitHeight: Style.space(30)
          radius: Style.space(4)
          color: chainTriggerHover.containsMouse || rootSettingsModal.chainDropdownOpen
            ? Util.alpha(Color.accent, 0.12)
            : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.08)
          border.color: rootSettingsModal.chainDropdownOpen
            ? Color.accent
            : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.25)
          border.width: 1

          RowLayout {
            anchors.fill: parent
            anchors.leftMargin: Style.space(10)
            anchors.rightMargin: Style.space(10)
            spacing: Style.space(6)

            Text {
              Layout.fillWidth: true
              text: rootSettingsModal.getChainDisplayName()
              textFormat: Text.PlainText
              color: rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground
              font.pixelSize: Style.font ? Style.font.caption : 12
              font.bold: true
              elide: Text.ElideRight
            }

            Text {
              text: rootSettingsModal.chainDropdownOpen ? "▲" : "▼"
              color: rootSettingsModal.chainDropdownOpen ? Color.accent : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.6)
              font.pixelSize: Style.font ? Style.font.caption : 10
            }
          }

          MouseArea {
            id: chainTriggerHover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
              rootSettingsModal.chainDropdownOpen = !rootSettingsModal.chainDropdownOpen
            }
          }
        }

        // 展開時の選択肢
        Rectangle {
          id: chainDropdownList
          width: parent.width
          visible: rootSettingsModal.chainDropdownOpen
          radius: Style.space(4)
          color: (typeof Color.surface !== "undefined" && Color.surface) ? Color.surface : (rootSettingsModal.bar ? rootSettingsModal.bar.background : Color.background)
          border.color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.2)
          border.width: 1
          implicitHeight: Math.min(Style.space(156), chainOptionsCol.implicitHeight + Style.space(4))
          clip: true

          Flickable {
            id: chainDropdownFlickable
            anchors.fill: parent
            anchors.topMargin: Style.space(2)
            anchors.bottomMargin: Style.space(2)
            contentWidth: width
            contentHeight: chainOptionsCol.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.VerticalFlick
            interactive: contentHeight > height

            ScrollBar.vertical: ScrollBar {
              policy: chainDropdownFlickable.contentHeight > chainDropdownFlickable.height ? ScrollBar.AlwaysOn : ScrollBar.AsNeeded
            }

            Column {
              id: chainOptionsCol
              width: parent.width
              spacing: 0

              Repeater {
                model: rootSettingsModal.availableChains

                delegate: Rectangle {
                  id: chainOptionItem
                  width: chainOptionsCol.width
                  implicitHeight: Style.space(28)
                  radius: Style.space(3)
                  property bool isSelected: rootSettingsModal.selectedChain === modelData.id
                  color: {
                    if (isSelected) return Color.accent
                    if (optionHover.containsMouse) return Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.08)
                    return "transparent"
                  }

                  RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: Style.space(10)
                    anchors.rightMargin: Style.space(10)
                    spacing: Style.space(6)

                    Text {
                      Layout.fillWidth: true
                      text: rootSettingsModal.englishMode ? modelData.nameEn : modelData.nameJa
                      textFormat: Text.PlainText
                      color: chainOptionItem.isSelected
                        ? Color.background
                        : (rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground)
                      font.pixelSize: Style.font ? Style.font.caption : 11
                      font.bold: chainOptionItem.isSelected
                    }

                    Text {
                      visible: chainOptionItem.isSelected
                      text: "✓"
                      color: Color.background
                      font.pixelSize: Style.font ? Style.font.caption : 11
                      font.bold: true
                    }
                  }

                  MouseArea {
                    id: optionHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                      rootSettingsModal.chainDropdownOpen = false
                      rootSettingsModal.chainSelected(modelData.id)
                    }
                  }
                }
              }
            }
          }
        }
      }

      // 2b. 地方・都道府県選択 (都道府県モード)
      Column {
        width: parent.width
        spacing: Style.space(6)
        visible: rootSettingsModal.filterMode === "prefecture"

        Text {
          text: rootSettingsModal.englishMode ? "Region & Prefecture:" : "地方・都道府県を選択:"
          textFormat: Text.PlainText
          color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.8)
          font.pixelSize: Style.font ? Style.font.caption : 11
          font.bold: true
        }

        // 地方ピル (6ブロック)
        Flow {
          id: regionPillsFlow
          width: parent.width
          spacing: Style.space(4)

          Repeater {
            model: rootSettingsModal.regionBlocks

            delegate: Rectangle {
              id: regionPill
              radius: Style.space(4)
              property bool isSelected: rootSettingsModal.selectedRegion === modelData.id
              color: isSelected
                ? Color.accent
                : (regionHover.containsMouse
                    ? Util.alpha(Color.accent, 0.16)
                    : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.08))
              border.color: isSelected
                ? Color.accent
                : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.15)
              border.width: 1
              implicitWidth: regionLabel.implicitWidth + Style.space(10)
              implicitHeight: Style.space(22)

              Text {
                id: regionLabel
                anchors.centerIn: parent
                text: rootSettingsModal.englishMode ? modelData.labelEn : modelData.labelJa
                textFormat: Text.PlainText
                color: regionPill.isSelected ? Color.background : (rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground)
                font.pixelSize: Style.font ? Style.font.caption : 10
                font.bold: regionPill.isSelected
              }

              MouseArea {
                id: regionHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: rootSettingsModal.selectRegionBlock(modelData.id)
              }
            }
          }
        }

        // 選択中地方の都道府県チップ (館数付き)
        Flow {
          id: prefectureChipsFlow
          width: parent.width
          spacing: Style.space(4)

          Repeater {
            model: rootSettingsModal.currentRegionPrefectures

            delegate: Rectangle {
              id: prefChip
              radius: Style.space(4)
              property int theaterCount: rootSettingsModal.prefectureCounts[modelData] || 0
              property bool isDisabled: rootSettingsModal.allCrossTheaters.length > 0 && theaterCount === 0
              property bool isSelected: rootSettingsModal.selectedPrefecture === modelData
              opacity: isDisabled ? 0.38 : 1.0
              color: isSelected
                ? Color.accent
                : (!isDisabled && prefHover.containsMouse
                    ? Util.alpha(Color.accent, 0.16)
                    : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.1))
              implicitWidth: prefLabel.implicitWidth + Style.space(10)
              implicitHeight: Style.space(22)

              Text {
                id: prefLabel
                anchors.centerIn: parent
                text: CinemaUtils.getPrefectureChipLabel(modelData, prefChip.theaterCount, rootSettingsModal.englishMode)
                textFormat: Text.PlainText
                color: prefChip.isSelected ? Color.background : (rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground)
                font.pixelSize: Style.font ? Style.font.caption : 10
                font.bold: prefChip.isSelected
              }

              MouseArea {
                id: prefHover
                anchors.fill: parent
                enabled: !prefChip.isDisabled
                hoverEnabled: !prefChip.isDisabled
                cursorShape: prefChip.isDisabled ? Qt.ArrowCursor : Qt.PointingHandCursor
                onClicked: rootSettingsModal.selectedPrefecture = modelData
              }
            }
          }
        }
      }

      // 3. 劇場検索 & 選択
      Column {
        width: parent.width
        spacing: Style.space(6)

        RowLayout {
          width: parent.width
          spacing: Style.space(6)

          Text {
            text: rootSettingsModal.englishMode ? "Select Theater:" : "劇場を選択:"
            textFormat: Text.PlainText
            color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.8)
            font.pixelSize: Style.font ? Style.font.caption : 11
            font.bold: true
          }

          Item { Layout.fillWidth: true }

          Text {
            visible: rootSettingsModal.filterMode === "prefecture"
            text: CinemaUtils.getPrefectureFullLabel(rootSettingsModal.selectedPrefecture, rootSettingsModal.englishMode)
              + " (" + rootSettingsModal.filteredCrossTheaterCount + (rootSettingsModal.englishMode ? ")" : "館)")
            textFormat: Text.PlainText
            color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.65)
            font.pixelSize: Style.font ? Style.font.caption : 10
            font.bold: true
          }
        }

        // 検索ボックス
        RowLayout {
          width: parent.width
          spacing: Style.space(6)

          TextField {
            id: searchInput
            Layout.fillWidth: true
            placeholderText: rootSettingsModal.filterMode === "prefecture"
              ? (rootSettingsModal.englishMode ? "Filter by theater or chain..." : "劇場名・系列名で絞り込み...")
              : (rootSettingsModal.englishMode ? "Filter theaters..." : "劇場名・地域で絞り込み...")
            font.pixelSize: Style.font ? Style.font.caption : 12
            verticalPadding: Style.space(4)
            horizontalPadding: Style.space(8)
            text: rootSettingsModal.theaterSearchText
            onTextChanged: {
              rootSettingsModal.theaterSearchText = text.trim().toLowerCase()
            }
          }

          Rectangle {
            visible: searchInput.text !== ""
            radius: Style.space(4)
            color: clearHover.containsMouse ? Color.accent : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.1)
            implicitWidth: Style.space(26)
            implicitHeight: Style.space(26)

            Text {
              anchors.centerIn: parent
              text: "✕"
              color: clearHover.containsMouse ? Color.background : (rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground)
              font.pixelSize: Style.font ? Style.font.caption : 11
            }

            MouseArea {
              id: clearHover
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onClicked: {
                searchInput.text = ""
                rootSettingsModal.theaterSearchText = ""
                searchInput.forceActiveFocus()
              }
            }
          }
        }

        // 劇場リスト (系列モード: スクロール)
        Flickable {
          id: theaterFlickable
          visible: rootSettingsModal.filterMode === "chain"
          width: parent.width
          height: Style.space(130)
          contentHeight: theaterFlow.implicitHeight
          clip: true
          boundsBehavior: Flickable.StopAtBounds
          flickableDirection: Flickable.VerticalFlick
          interactive: contentHeight > height

          ScrollBar.vertical: ScrollBar {
            policy: theaterFlickable.contentHeight > theaterFlickable.height ? ScrollBar.AlwaysOn : ScrollBar.AsNeeded
          }

          Flow {
            id: theaterFlow
            width: parent.width
            spacing: Style.space(4)

            Repeater {
              model: rootSettingsModal.filteredTheaters

              delegate: Rectangle {
                id: theaterChip
                radius: Style.space(4)
                property bool isSelected: modelData.id === rootSettingsModal.selectedTheater
                color: isSelected ? Color.accent : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.1)
                implicitWidth: chipLabel.implicitWidth + Style.space(10)
                implicitHeight: Style.space(22)

                Text {
                  id: chipLabel
                  anchors.centerIn: parent
                  text: modelData.name
                  textFormat: Text.PlainText
                  color: theaterChip.isSelected ? Color.background : (rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground)
                  font.pixelSize: Style.font ? Style.font.caption : 11
                }

                MouseArea {
                  anchors.fill: parent
                  cursorShape: Qt.PointingHandCursor
                  onClicked: rootSettingsModal.theaterSelected(modelData.id, modelData.name)
                }
              }
            }
          }
        }

        // 劇場リスト (都道府県モード: 系列小見出し + チップ)
        Flickable {
          id: prefectureTheaterFlickable
          visible: rootSettingsModal.filterMode === "prefecture"
          width: parent.width
          height: Style.space(176)
          contentWidth: width
          contentHeight: Math.max(prefectureGroupsCol.implicitHeight, prefectureEmptyText.visible ? Style.space(80) : 0)
          clip: true
          boundsBehavior: Flickable.StopAtBounds
          flickableDirection: Flickable.VerticalFlick
          interactive: contentHeight > height

          ScrollBar.vertical: ScrollBar {
            policy: prefectureTheaterFlickable.contentHeight > prefectureTheaterFlickable.height ? ScrollBar.AlwaysOn : ScrollBar.AsNeeded
          }

          Text {
            id: prefectureEmptyText
            anchors.centerIn: parent
            width: parent.width - Style.space(16)
            visible: rootSettingsModal.groupedCrossTheaters.length === 0
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: rootSettingsModal.englishMode ? "No matching theaters found." : "該当する劇場がありません"
            textFormat: Text.PlainText
            color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.55)
            font.pixelSize: Style.font ? Style.font.caption : 11
          }

          Column {
            id: prefectureGroupsCol
            width: parent.width - Style.space(6)
            spacing: Style.space(8)
            visible: rootSettingsModal.groupedCrossTheaters.length > 0

            Repeater {
              model: rootSettingsModal.groupedCrossTheaters

              delegate: Column {
                id: crossChainGroupCol
                width: prefectureGroupsCol.width
                spacing: Style.space(4)

                // 系列小見出し
                RowLayout {
                  width: parent.width
                  spacing: Style.space(5)

                  Rectangle {
                    width: Style.space(3)
                    height: Style.space(11)
                    radius: 1
                    color: Color.accent
                  }

                  Text {
                    Layout.fillWidth: true
                    text: modelData.chainName + " (" + modelData.theaters.length + ")"
                    textFormat: Text.PlainText
                    color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.78)
                    font.pixelSize: Style.font ? Style.font.caption : 10
                    font.bold: true
                    elide: Text.ElideRight
                  }
                }

                // 当該系列の劇場チップ
                Flow {
                  width: parent.width
                  spacing: Style.space(4)

                  Repeater {
                    model: modelData.theaters

                    delegate: Rectangle {
                      id: crossTheaterChip
                      radius: Style.space(4)
                      property bool isSelected: modelData.chain_id === rootSettingsModal.selectedChain && modelData.id === rootSettingsModal.selectedTheater
                      color: isSelected
                        ? Color.accent
                        : (crossChipHover.containsMouse
                            ? Util.alpha(Color.accent, 0.18)
                            : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.1))
                      implicitWidth: crossChipLabel.implicitWidth + Style.space(10)
                      implicitHeight: Style.space(22)

                      Text {
                        id: crossChipLabel
                        anchors.centerIn: parent
                        text: modelData.name
                        textFormat: Text.PlainText
                        color: crossTheaterChip.isSelected ? Color.background : (rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground)
                        font.pixelSize: Style.font ? Style.font.caption : 11
                        font.bold: crossTheaterChip.isSelected
                      }

                      MouseArea {
                        id: crossChipHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: rootSettingsModal.crossTheaterSelected(modelData.chain_id, modelData.id, modelData.name)
                      }
                    }
                  }
                }
              }
            }
          }
        }
      }

      // 4. 時間範囲選択 (今日選択時のみ有効)
      RowLayout {
        width: parent.width
        spacing: Style.space(8)
        visible: rootSettingsModal.selectedDate === "today"

        Text {
          text: rootSettingsModal.englishMode ? "Within:" : "抽出範囲:"
          color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.8)
          font.pixelSize: Style.font ? Style.font.caption : 11
          font.bold: true
        }

        Repeater {
          model: [1, 2, 3, 5]
          delegate: Rectangle {
            radius: Style.space(4)
            property bool isCurrent: Math.round(rootSettingsModal.withinHours) === modelData
            color: isCurrent ? Color.accent : Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.1)
            implicitWidth: hourLabel.implicitWidth + Style.space(10)
            implicitHeight: Style.space(24)

            Text {
              id: hourLabel
              anchors.centerIn: parent
              text: rootSettingsModal.englishMode ? (modelData + "h") : (modelData + "時間")
              color: parent.isCurrent ? Color.background : (rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground)
              font.pixelSize: Style.font ? Style.font.caption : 11
              font.bold: true
            }

            MouseArea {
              anchors.fill: parent
              cursorShape: Qt.PointingHandCursor
              onClicked: rootSettingsModal.hoursSelected(modelData)
            }
          }
        }
      }

      Text {
        text: rootSettingsModal.englishMode ? "✓ Settings are automatically saved" : "✓ 設定は自動的に保持・保存されます"
        color: Util.alpha(rootSettingsModal.bar ? rootSettingsModal.bar.foreground : Color.foreground, 0.5)
        font.pixelSize: Style.font ? Style.font.caption : 10
      }
      }
    }
  }
}
