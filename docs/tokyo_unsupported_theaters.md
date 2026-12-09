# 東京都 未対応映画館メモ

調査日: 2026-12-07  
現在対応済み: 43館（`data/theaters_index.json` 基準）  
未対応（常設の一般映画館・ミニシアター等）: **42館**

---

## 1. 大手チェーンの未対応館（1館）

- [x] **ユナイテッド・シネマ アクアシティお台場** ※`united` プロバイダで対応済み
  - スケジュールURL: `https://www.unitedcinemas.jp/odaiba/daily.php`
  - 形式: HTML（既存の `united` プロバイダと同形式）

---

## 2. HTMLで直接スケジュール確認可能（22館）

公式サイトまたは連携チケットサイト（Cineticket等）のHTML内に上映時刻が記載されている劇場。

### Cineticket / 独自HTML系（大〜中規模・シネコン系）
- [x] **渋谷HUMAXシネマ** ※`humax` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://humax-cinema.co.jp/shibuya/schedule/`
- [x] **池袋HUMAXシネマズ** ※`humax` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://humax-cinema.co.jp/ikebukuro/schedule/`
- [x] **SPACE PART 3 by PARCO**（旧・シネクイント / 2026年9月リニューアル）※`cineticket` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://cinequinto.cineticket.jp/cq01/theater/shibuya/schedule`
- [x] **ホワイト シネクイント** ※`cineticket` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://cinequinto.cineticket.jp/cq02/theater/white/schedule`
  - 備考: `https://www.cinequinto.com/white/` はメンテナンス表示だが、Cineticket側URLは応答・時刻あり
- [x] **シネマート新宿** ※`cineticket` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://cinemart.cineticket.jp/theater/shinjuku/schedule`
- [x] **吉祥寺オデヲン** ※`cineticket` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://odeon.cineticket.jp/theater/kichijouji/schedule`
- [x] **立川シネマシティ** ※`tachikawa_cinemacity` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://res.cinemacity.co.jp/TicketReserver/schedule`
- [x] **新文芸坐** ※`shin_bungeiza` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://www.shin-bungeiza.com/schedule`
  - 備考: 公式HTMLにスケジュール記載（チケット予約リンクは eigaland）

### ミニシアター・名画座系（公式HTML）
- [x] **シアター・イメージフォーラム** ※`image_forum` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://www.imageforum.co.jp/theatre/schedule/`
- [x] **シネマヴェーラ渋谷** ※`official_link` で暫定対応済み
  - スケジュールURL: `http://www.cinemavera.com/schedule.html`
- [x] **ユーロスペース** ※`eurospace` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://www.eurospace.co.jp/schedule/`
- [x] **K's cinema** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://www.ks-cinema.com/schedule/`
- [x] **LumiArc GINZA** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://lumiarc.jp/schedule/`
  - 備考: 全角数字で時刻記載
- [x] **シネマリス** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://cinemalice.theater/schedules`
- [x] **アップリンク吉祥寺** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://joji.uplink.co.jp/schedule`
- [x] **早稲田松竹** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://wasedashochiku.co.jp/`
- [x] **目黒シネマ** ※`eigaland_web` アダプタでスケジュール取得対応済み
  - スケジュールURL: `http://www.okura-movie.co.jp/meguro_cinema/now_showing.html`
  - 備考: 大蔵映画公式HTML（eigalandページ `https://schedule.eigaland.com/schedule?webKey=531035eb-e1b1-4637-9ef7-74497a60ac72` もあり）
- [x] **ラピュタ阿佐ケ谷** ※`official_link` で暫定対応済み
  - スケジュールURL: `http://www.laputa-jp.com/laputa/main/index.html`
  - 備考: 特集ごとの個別スケジュールHTML（`.../sc.html`）あり
- [x] **下高井戸シネマ** ※`official_link` で暫定対応済み
  - スケジュールURL: `http://shimotakaidocinema.com/schedule/schedule.html`
- [x] **CINEMA Chupki TABATA** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://chupki.jpn.org/`
- [x] **東京都写真美術館ホール** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://topmuseum.jp/current/`
- [x] **アンスティチュ・フランセ東京** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://institutfrancais.jp/tokyo/`

---

## 3. SPA / 外部JSシステム等で直接HTMLパースが難しい劇場（12館）

スケジュールページ自体は存在するが、SPA（Nuxt.js 等）や外部予約SPA（eigaland等）で描画されるため、通常の静的HTMLパースでは時刻が取得できない劇場。

- [x] **シネマ・ロサ** ※`eigaland_web` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://schedule.eigaland.com/schedule?webKey=c34cee0e-5a5e-4b99-8978-f04879a82299`
  - 形式: 公式HP（`https://www.cinemarosa.net/`）から eigaland SPA へリンク
- [x] **船堀シネパル** ※`eigaland_web` アダプタでスケジュール取得対応済み
  - スケジュールURL: `https://schedule.eigaland.com/schedule?webKey=b4d74d79-b66c-4bf1-b41a-d1a2b72b6d63`
  - 形式: タワーホール船堀（`https://www.towerhall.jp/movie/`）から eigaland SPA へリンク
- [x] **新宿武蔵野館** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://musashino.cineticket.jp/mk/theater/shinjuku/schedule`
  - 形式: Cineticket（初期HTMLに時刻なし・JS描画）
- [x] **角川シネマ有楽町** ※`official_link` で暫定対応済み
  - スケジュールURL: `http://www.kadokawa-cinema.jp/theaters/yurakucho/`
  - 形式: 初期HTMLに時刻なし・SPA
- [x] **シモキタ-エキマエ-シネマ K2** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://k2-cinema.com/`
  - 形式: SPA構成
- [x] **下北沢トリウッド** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://tollywood.jp/`
  - 形式: Nuxt.js SPA構成
- [x] **ポレポレ東中野** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://pole2.co.jp/`
  - 形式: Nuxt.js SPA構成
- [x] **Stranger** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://stranger.jp/`
  - 形式: SPA構成
- [x] **Bunkamuraル・シネマ 渋谷宮下** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://www.bunkamura.co.jp/cinema_miyashita/`
  - 形式: 日別一覧ページはなく、各作品ページ・外部チケットサイトへ遷移
- [x] **シアターギルド代官山** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://theaterguild.co/space/daikanyama/tickets`
- [x] **シアターギルド下北沢** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://theaterguild.co/store`
  - 備考: `/space/shimokitazawa/tickets` は404。共通作品一覧ページ側に統合（変則上映）
- [x] **シネマノヴェチェント**（東京都町田市 ※2026年8月末に横浜から移転）※`official_link` で暫定対応済み
  - スケジュールURL: `https://cinema1900.wixsite.com/home/filmtheater1900`
  - 形式: Wix による JS 動的描画（SPA構成）のため静的HTMLには上映時刻なし（`official_link` 候補）

---

## 4. PDF・画像・特集ページ等での提供（7館）

- [x] **神保町シアター** ※`official_link` で暫定対応済み
  - 公式URL: `https://www.shogakukan.co.jp/jinbocho-theater/`
  - 備考: スケジュールはPDFファイルのみで提供
- [x] **Morc阿佐ヶ谷** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://www.morc-asagaya.com/schedule/`
  - 備考: スケジュールはPNG画像で掲載
- [x] **CINEMA NEKO** ※`official_link` で暫定対応済み
  - 公式URL: `https://cinema-neko.com/`
  - 備考: スケジュールはJPG画像＋月別お知らせ記事で掲載
- [x] **国立映画アーカイブ** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://www.nfaj.go.jp/film-program/`
  - 備考: 一覧に時刻はなく、各企画・作品ページ単位で掲載
- [x] **アテネ・フランセ文化センター** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://athenee.net/culturalcenter/schedule/schedule.html`
  - 備考: 四半期ページからさらに各特集の個別ページへ遷移
- [x] **シネマ ブルースタジオ** ※`official_link` で暫定対応済み
  - スケジュールURL: `https://www.art-center.jp/tokyo/bluestudio/schedule.html`
  - 備考: ページ上に直接の時刻一覧なし
- [x] **シネマハウス大塚** ※`official_link` で暫定対応済み
  - イベントURL: `https://cinemahouseotsuka.com/event/`
  - 備考: 常設の日別スケジュール表ではなくイベント情報ページ形式

---

## 補足（対象外・閉館等の参考）

- **不定期上映企画**: `CINEMA9`（渋谷・LOFT9 Shibuya内の不定期上映プロジェクト、常設館ではない）
- **成人映画館**: 上野オークラ劇場、上野特選劇場、シネロマン池袋 など
- **2026年閉館館**: 新宿シネマカリテ（2026年1月閉館）、シネスイッチ銀座（2026年10月閉館）
