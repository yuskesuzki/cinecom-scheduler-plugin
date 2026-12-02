import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import qs.Commons
import qs.Ui
import "CinemaUtils.js" as CinemaUtils

Column {
  id: rootImageView
  width: parent ? parent.width : Style.space(416)
  spacing: Style.space(10)

  // 外部から渡すプロパティ
  property var bar: null
  property bool englishMode: false
  property bool loading: false
  property string errorMessage: ""
  property string payloadMessage: ""
  property var scheduleImages: []
  property var scheduleImageLabels: []
  property string schedulePeriodText: ""
  property string scheduleSourceUrl: ""
  property var theaterObj: null
  property var rawMoviesData: []

  // ヘルパー関数（バインド用）
  property var getMovieDisplayTitle: function(m) {
    if (!m) return ""
    if (rootImageView.englishMode && m.movie_title_en) return m.movie_title_en
    return m.movie_title || m.title || ""
  }
  property var getScreenDisplayName: function(s) { return s }
  property var openExternalUrl: function(url) {}

  signal screenDetailsRequested(string screenName, var facilityData)

  // 表示・ズーム状態
  property int currentImageIndex: 0
  property real zoomFactor: 1.0

  function zoomIn() {
    zoomFactor = Math.min(2.5, Math.round((zoomFactor + 0.5) * 10) / 10)
  }

  function zoomOut() {
    zoomFactor = Math.max(1.0, Math.round((zoomFactor - 0.5) * 10) / 10)
  }

  function resetZoom() {
    zoomFactor = 1.0
    if (imageFlickable) {
      imageFlickable.contentX = 0
      imageFlickable.contentY = 0
    }
  }

  onScheduleImagesChanged: {
    if (!Array.isArray(scheduleImages) || currentImageIndex >= scheduleImages.length || currentImageIndex < 0) {
      currentImageIndex = 0
    }
    resetZoom()
  }

  readonly property string safeCurrentImageUrl: {
    if (!Array.isArray(rootImageView.scheduleImages) || rootImageView.scheduleImages.length === 0) {
      return ""
    }
    var idx = rootImageView.currentImageIndex
    if (idx < 0 || idx >= rootImageView.scheduleImages.length) {
      idx = 0
    }
    var res = CinemaUtils.validateExternalUrl(rootImageView.scheduleImages[idx])
    return res.ok ? res.url : ""
  }

  readonly property string safeScheduleSourceUrl: {
    if (!rootImageView.scheduleSourceUrl) return ""
    var res = CinemaUtils.validateExternalUrl(rootImageView.scheduleSourceUrl)
    return res.ok ? res.url : ""
  }

  readonly property string activeSlidePeriodText: (
    Array.isArray(rootImageView.scheduleImageLabels)
    && rootImageView.currentImageIndex >= 0
    && rootImageView.currentImageIndex < rootImageView.scheduleImageLabels.length
    && rootImageView.scheduleImageLabels[rootImageView.currentImageIndex]
  ) ? String(rootImageView.scheduleImageLabels[rootImageView.currentImageIndex]) : ""

  readonly property var theaterScreens: {
    if (rootImageView.theaterObj && rootImageView.theaterObj.facility && Array.isArray(rootImageView.theaterObj.facility.screens)) {
      return rootImageView.theaterObj.facility.screens
    }
    return []
  }

  // 1. ヘッダー＆ズーム操作バー
  RowLayout {
    width: parent.width
    spacing: Style.space(6)

    Text {
      Layout.fillWidth: true
      textFormat: Text.PlainText
      text: (rootImageView.activeSlidePeriodText !== "" ? rootImageView.activeSlidePeriodText : rootImageView.schedulePeriodText) !== ""
        ? ("🗓 " + (rootImageView.activeSlidePeriodText !== "" ? rootImageView.activeSlidePeriodText : rootImageView.schedulePeriodText))
        : (rootImageView.englishMode ? "🗓 Official Timetable (Image)" : "🗓 公式タイムテーブル（画像）")
      color: Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.85)
      font.pixelSize: Style.font ? Style.font.caption : 12
      font.bold: true
      elide: Text.ElideRight
    }

    Text {
      visible: rootImageView.loading || scheduleImage.status === Image.Loading
      textFormat: Text.PlainText
      text: rootImageView.englishMode ? "Loading..." : "読み込み中..."
      color: Color.accent
      font.pixelSize: Style.font ? Style.font.caption : 11
    }

    // ズーム操作グループ
    RowLayout {
      visible: rootImageView.safeCurrentImageUrl !== ""
      spacing: Style.space(4)

      Rectangle {
        radius: Style.space(4)
        color: zoomOutHover.containsMouse && rootImageView.zoomFactor > 1.0
          ? Util.alpha(Color.accent, 0.2)
          : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.08)
        border.color: Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.15)
        border.width: 1
        implicitWidth: Style.space(24)
        implicitHeight: Style.space(22)
        opacity: rootImageView.zoomFactor > 1.0 ? 1.0 : 0.45

        Text {
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: "−"
          color: rootImageView.bar ? rootImageView.bar.foreground : Color.foreground
          font.pixelSize: Style.font ? Style.font.caption : 11
          font.bold: true
        }

        MouseArea {
          id: zoomOutHover
          anchors.fill: parent
          hoverEnabled: true
          cursorShape: rootImageView.zoomFactor > 1.0 ? Qt.PointingHandCursor : Qt.ArrowCursor
          onClicked: rootImageView.zoomOut()
        }
      }

      Rectangle {
        radius: Style.space(4)
        color: resetHover.containsMouse
          ? Util.alpha(Color.accent, 0.18)
          : (rootImageView.zoomFactor > 1.0 ? Color.accent : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.08))
        border.color: rootImageView.zoomFactor > 1.0
          ? Color.accent
          : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.15)
        border.width: 1
        implicitWidth: zoomPctTxt.implicitWidth + Style.space(10)
        implicitHeight: Style.space(22)

        Text {
          id: zoomPctTxt
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: Math.round(rootImageView.zoomFactor * 100) + "%"
          color: rootImageView.zoomFactor > 1.0 && !resetHover.containsMouse
            ? Color.background
            : (rootImageView.bar ? rootImageView.bar.foreground : Color.foreground)
          font.pixelSize: Style.font ? Style.font.caption : 10
          font.bold: true
        }

        MouseArea {
          id: resetHover
          anchors.fill: parent
          hoverEnabled: true
          cursorShape: Qt.PointingHandCursor
          onClicked: rootImageView.resetZoom()
          onEntered: if (rootImageView.bar) {
            rootImageView.bar.showTooltip(parent, rootImageView.englishMode ? "Reset zoom to 100%" : "倍率を 100% に戻す")
          }
          onExited: if (rootImageView.bar) rootImageView.bar.hideTooltip(parent)
        }
      }

      Rectangle {
        radius: Style.space(4)
        color: zoomInHover.containsMouse && rootImageView.zoomFactor < 2.5
          ? Util.alpha(Color.accent, 0.2)
          : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.08)
        border.color: Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.15)
        border.width: 1
        implicitWidth: Style.space(24)
        implicitHeight: Style.space(22)
        opacity: rootImageView.zoomFactor < 2.5 ? 1.0 : 0.45

        Text {
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: "＋"
          color: rootImageView.bar ? rootImageView.bar.foreground : Color.foreground
          font.pixelSize: Style.font ? Style.font.caption : 11
          font.bold: true
        }

        MouseArea {
          id: zoomInHover
          anchors.fill: parent
          hoverEnabled: true
          cursorShape: rootImageView.zoomFactor < 2.5 ? Qt.PointingHandCursor : Qt.ArrowCursor
          onClicked: rootImageView.zoomIn()
        }
      }
    }
  }

  // 2. 複数画像切替ピル (2枚以上ある場合のみ表示)
  Flow {
    width: parent.width
    spacing: Style.space(6)
    visible: Array.isArray(rootImageView.scheduleImages) && rootImageView.scheduleImages.length > 1

    Repeater {
      model: rootImageView.scheduleImages

      delegate: Rectangle {
        property bool isSelected: index === rootImageView.currentImageIndex
        radius: Style.space(4)
        color: isSelected
          ? Color.accent
          : (tabHover.containsMouse
              ? Util.alpha(Color.accent, 0.18)
              : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.08))
        border.color: isSelected ? Color.accent : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.15)
        border.width: 1
        implicitWidth: tabLabel.implicitWidth + Style.space(12)
        implicitHeight: Style.space(22)

        Text {
          id: tabLabel
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: {
            var slideLabel = (
              Array.isArray(rootImageView.scheduleImageLabels)
              && index >= 0
              && index < rootImageView.scheduleImageLabels.length
              && rootImageView.scheduleImageLabels[index]
            ) ? String(rootImageView.scheduleImageLabels[index]) : ""
            if (slideLabel !== "") {
              return rootImageView.englishMode
                ? ("Image " + (index + 1) + " (" + slideLabel + ")")
                : slideLabel
            }
            return rootImageView.englishMode ? ("Image " + (index + 1)) : ("画像 " + (index + 1))
          }
          color: parent.isSelected ? Color.background : (rootImageView.bar ? rootImageView.bar.foreground : Color.foreground)
          font.pixelSize: Style.font ? Style.font.caption : 10
          font.bold: parent.isSelected
        }

        MouseArea {
          id: tabHover
          anchors.fill: parent
          hoverEnabled: true
          cursorShape: Qt.PointingHandCursor
          onClicked: {
            if (rootImageView.currentImageIndex !== index) {
              rootImageView.currentImageIndex = index
              rootImageView.resetZoom()
            }
          }
        }
      }
    }
  }

  // 3. スケジュール画像ビューポート
  Rectangle {
    id: imageViewport
    width: parent.width
    readonly property real viewportInnerWidth: Math.max(1, rootImageView.width - 2)
    readonly property real naturalAspect: (scheduleImage.implicitWidth > 0 && scheduleImage.implicitHeight > 0)
      ? (scheduleImage.implicitHeight / scheduleImage.implicitWidth)
      : 0.72
    implicitHeight: Math.min(
      Style.space(420),
      Math.max(
        Style.space(220),
        Math.round(viewportInnerWidth * naturalAspect) + (rootImageView.zoomFactor > 1.0 ? Style.space(36) : 0) + 2
      )
    )
    radius: Style.space(6)
    color: Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.04)
    border.color: Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.15)
    border.width: 1
    clip: true

    Flickable {
      id: imageFlickable
      anchors.fill: parent
      anchors.margins: 1
      clip: true
      contentWidth: scheduleImage.width
      contentHeight: scheduleImage.height
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.HorizontalAndVerticalFlick
      interactive: contentWidth > width || contentHeight > height

      ScrollBar.vertical: ScrollBar {
        policy: imageFlickable.contentHeight > imageFlickable.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
      }
      ScrollBar.horizontal: ScrollBar {
        policy: imageFlickable.contentWidth > imageFlickable.width ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
      }

      Image {
        id: scheduleImage
        source: rootImageView.safeCurrentImageUrl
        asynchronous: true
        cache: true
        smooth: true
        mipmap: true
        fillMode: Image.PreserveAspectFit
        width: Math.round(imageViewport.viewportInnerWidth * rootImageView.zoomFactor)
        height: Math.round(width * imageViewport.naturalAspect)
        visible: rootImageView.safeCurrentImageUrl !== "" && status !== Image.Error

        MouseArea {
          anchors.fill: parent
          cursorShape: rootImageView.zoomFactor > 1.0 ? Qt.OpenHandCursor : Qt.PointingHandCursor
          onDoubleClicked: {
            if (rootImageView.zoomFactor > 1.0) {
              rootImageView.resetZoom()
            } else {
              rootImageView.zoomFactor = 2.0
            }
          }
        }
      }
    }

    // ローディング・エラー・画像なしオーバーレイ
    Column {
      anchors.centerIn: parent
      width: parent.width - Style.space(24)
      spacing: Style.space(8)
      visible: !rootImageView.loading && (
        rootImageView.errorMessage !== ""
        || scheduleImage.status === Image.Error
        || rootImageView.safeCurrentImageUrl === ""
      )

      Text {
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        text: {
          if (rootImageView.errorMessage !== "") return rootImageView.errorMessage
          if (rootImageView.payloadMessage !== "") return rootImageView.payloadMessage
          if (scheduleImage.status === Image.Error) {
            return rootImageView.englishMode
              ? "Failed to load timetable image. Open the official schedule page below."
              : "タイムテーブル画像の読み込みに失敗しました。下のボタンから公式ページをご確認ください。"
          }
          return rootImageView.englishMode
            ? "No timetable image available."
            : "スケジュール画像が見つかりませんでした。"
        }
        color: rootImageView.errorMessage !== ""
          ? "#ff5555"
          : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.7)
        font.pixelSize: Style.font ? Style.font.caption : 11
      }
    }
  }

  // 4. 下部アクション＆施設情報バー
  Flow {
    width: parent.width
    spacing: Style.space(6)

    // 画像を別タブ/外部ビューアで開く
    Rectangle {
      visible: rootImageView.safeCurrentImageUrl !== ""
      radius: Style.space(4)
      color: openImgHover.containsMouse ? Color.accent : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.08)
      border.color: openImgHover.containsMouse ? Color.accent : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.18)
      border.width: 1
      implicitWidth: openImgTxt.implicitWidth + Style.space(12)
      implicitHeight: Style.space(24)

      Text {
        id: openImgTxt
        anchors.centerIn: parent
        textFormat: Text.PlainText
        text: rootImageView.englishMode ? "🖼 Open Full Image" : "🖼 画像を拡大して開く"
        color: openImgHover.containsMouse ? Color.background : (rootImageView.bar ? rootImageView.bar.foreground : Color.foreground)
        font.pixelSize: Style.font ? Style.font.caption : 11
        font.bold: true
      }

      MouseArea {
        id: openImgHover
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: rootImageView.openExternalUrl(rootImageView.safeCurrentImageUrl)
      }
    }

    // 公式スケジュールページを開く
    Rectangle {
      visible: rootImageView.safeScheduleSourceUrl !== ""
      radius: Style.space(4)
      color: openSrcHover.containsMouse ? Color.accent : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.08)
      border.color: openSrcHover.containsMouse ? Color.accent : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.18)
      border.width: 1
      implicitWidth: openSrcTxt.implicitWidth + Style.space(12)
      implicitHeight: Style.space(24)

      Text {
        id: openSrcTxt
        anchors.centerIn: parent
        textFormat: Text.PlainText
        text: rootImageView.englishMode ? "🔗 Official Schedule Page" : "🔗 公式スケジュールページ"
        color: openSrcHover.containsMouse ? Color.background : (rootImageView.bar ? rootImageView.bar.foreground : Color.foreground)
        font.pixelSize: Style.font ? Style.font.caption : 11
        font.bold: true
      }

      MouseArea {
        id: openSrcHover
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: rootImageView.openExternalUrl(rootImageView.safeScheduleSourceUrl)
      }
    }

    // スクリーン設備モーダル起動バッジ
    Repeater {
      model: rootImageView.theaterScreens

      delegate: Rectangle {
        radius: Style.space(4)
        color: screenBadgeHover.containsMouse
          ? Util.alpha(Color.accent, 0.2)
          : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.08)
        border.color: screenBadgeHover.containsMouse
          ? Color.accent
          : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.16)
        border.width: 1
        implicitWidth: screenBadgeTxt.implicitWidth + Style.space(12)
        implicitHeight: Style.space(24)

        Text {
          id: screenBadgeTxt
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: {
            var sName = rootImageView.getScreenDisplayName(modelData.name || "")
            var seats = modelData.total_seats
              ? (rootImageView.englishMode ? (" (" + modelData.total_seats + " seats)") : (" (" + modelData.total_seats + "席)"))
              : ""
            return "🎦 " + sName + seats
          }
          color: screenBadgeHover.containsMouse ? Color.accent : (rootImageView.bar ? rootImageView.bar.foreground : Color.foreground)
          font.pixelSize: Style.font ? Style.font.caption : 11
          font.bold: true
        }

        MouseArea {
          id: screenBadgeHover
          anchors.fill: parent
          hoverEnabled: true
          cursorShape: Qt.PointingHandCursor
          onClicked: rootImageView.screenDetailsRequested(modelData.name || "", modelData)
        }
      }
    }
  }

  // 5. 上映中作品リンク一覧（取得できた場合のみ表示）
  Column {
    width: parent.width
    spacing: Style.space(4)
    visible: Array.isArray(rootImageView.rawMoviesData) && rootImageView.rawMoviesData.length > 0

    Text {
      textFormat: Text.PlainText
      text: rootImageView.englishMode ? "Now Showing (Details):" : "上映作品一覧（詳細リンク）:"
      color: Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.7)
      font.pixelSize: Style.font ? Style.font.caption : 11
      font.bold: true
    }

    Flow {
      width: parent.width
      spacing: Style.space(6)

      Repeater {
        model: rootImageView.rawMoviesData

        delegate: Rectangle {
          property string movieUrl: (modelData && modelData.info_url) ? modelData.info_url : ""
          radius: Style.space(4)
          color: movieLinkHover.containsMouse && movieUrl !== ""
            ? Util.alpha(Color.accent, 0.16)
            : Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.06)
          border.color: Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.14)
          border.width: 1
          implicitWidth: Math.min(parent.width, movieLinkTxt.implicitWidth + Style.space(10))
          implicitHeight: Style.space(22)

          Text {
            id: movieLinkTxt
            anchors.centerIn: parent
            width: Math.min(implicitWidth, parent.width - Style.space(8))
            textFormat: Text.PlainText
            text: rootImageView.getMovieDisplayTitle(modelData)
            elide: Text.ElideRight
            color: rootImageView.bar ? rootImageView.bar.foreground : Color.foreground
            font.pixelSize: Style.font ? Style.font.caption : 10
          }

          MouseArea {
            id: movieLinkHover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: parent.movieUrl !== "" ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: {
              if (parent.movieUrl !== "") {
                rootImageView.openExternalUrl(parent.movieUrl)
              }
            }
          }
        }
      }
    }
  }

  // 6. 補足注記
  Text {
    width: parent.width
    wrapMode: Text.WordWrap
    textFormat: Text.PlainText
    text: rootImageView.englishMode
      ? "Tip: Double-click the image or use +/− to zoom and drag to pan. Time filters do not apply to image timetables."
      : "※ ダブルクリックまたは ＋/− ボタンで画像を拡大・スクロールできます（画像タイムテーブルのため時間フィルタ対象外）。"
    color: Util.alpha(rootImageView.bar ? rootImageView.bar.foreground : Color.foreground, 0.55)
    font.pixelSize: Style.font ? Style.font.caption : 10
  }
}
