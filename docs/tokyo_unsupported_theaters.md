# 東京都 未対応映画館メモ

調査日: 2026-12-07  
現在対応済み: 43館（`data/theaters_index.json` 基準）  
未対応（常設の一般映画館・ミニシアター等）: **42館**

---

## 1. 大手チェーンの未対応館（1館）

- [ ] **ユナイテッド・シネマ アクアシティお台場**
  - スケジュールURL: `https://www.unitedcinemas.jp/odaiba/daily.php`
  - 形式: HTML（既存の `united` プロバイダと同形式のため追加しやすい候補）

---

## 2. HTMLで直接スケジュール確認可能（22館）

公式サイトまたは連携チケットサイト（Cineticket等）のHTML内に上映時刻が記載されている劇場。

### Cineticket / 独自HTML系（大〜中規模・シネコン系）
- [ ] **渋谷HUMAXシネマ**
  - スケジュールURL: `https://humax-cinema.co.jp/shibuya/schedule/`
- [ ] **池袋HUMAXシネマズ**
  - スケジュールURL: `https://humax-cinema.co.jp/ikebukuro/schedule/`
- [ ] **SPACE PART 3 by PARCO**（旧・シネクイント / 2026年9月リニューアル）
  - スケジュールURL: `https://cinequinto.cineticket.jp/cq01/theater/shibuya/schedule`
- [ ] **ホワイト シネクイント**
  - スケジュールURL: `https://cinequinto.cineticket.jp/cq02/theater/white/schedule`
  - 備考: `https://www.cinequinto.com/white/` はメンテナンス表示だが、Cineticket側URLは応答・時刻あり
- [ ] **シネマート新宿**
  - スケジュールURL: `https://cinemart.cineticket.jp/theater/shinjuku/schedule`
- [ ] **吉祥寺オデヲン**
  - スケジュールURL: `https://odeon.cineticket.jp/theater/kichijouji/schedule`
- [ ] **立川シネマシティ**
  - スケジュールURL: `https://res.cinemacity.co.jp/TicketReserver/schedule`
- [ ] **新文芸坐**
  - スケジュールURL: `https://www.shin-bungeiza.com/schedule`
  - 備考: 公式HTMLにスケジュール記載（チケット予約リンクは eigaland）

### ミニシアター・名画座系（公式HTML）
- [ ] **シアター・イメージフォーラム**
  - スケジュールURL: `https://www.imageforum.co.jp/theatre/schedule/`
- [ ] **シネマヴェーラ渋谷**
  - スケジュールURL: `http://www.cinemavera.com/schedule.html`
- [ ] **ユーロスペース**
  - スケジュールURL: `https://www.eurospace.co.jp/schedule/`
- [ ] **K's cinema**
  - スケジュールURL: `https://www.ks-cinema.com/schedule/`
- [ ] **LumiArc GINZA**
  - スケジュールURL: `https://lumiarc.jp/schedule/`
  - 備考: 全角数字で時刻記載
- [ ] **シネマリス**
  - スケジュールURL: `https://cinemalice.theater/schedules`
- [ ] **アップリンク吉祥寺**
  - スケジュールURL: `https://joji.uplink.co.jp/schedule`
- [ ] **早稲田松竹**
  - スケジュールURL: `https://wasedashochiku.co.jp/`
- [ ] **目黒シネマ**
  - スケジュールURL: `http://www.okura-movie.co.jp/meguro_cinema/now_showing.html`
  - 備考: 大蔵映画公式HTML（eigalandページ `https://schedule.eigaland.com/schedule?webKey=531035eb-e1b1-4637-9ef7-74497a60ac72` もあり）
- [ ] **ラピュタ阿佐ケ谷**
  - スケジュールURL: `http://www.laputa-jp.com/laputa/main/index.html`
  - 備考: 特集ごとの個別スケジュールHTML（`.../sc.html`）あり
- [ ] **下高井戸シネマ**
  - スケジュールURL: `http://shimotakaidocinema.com/schedule/schedule.html`
- [ ] **CINEMA Chupki TABATA**
  - スケジュールURL: `https://chupki.jpn.org/`
- [ ] **東京都写真美術館ホール**
  - スケジュールURL: `https://topmuseum.jp/current/`
- [ ] **アンスティチュ・フランセ東京**
  - スケジュールURL: `https://institutfrancais.jp/tokyo/`

---

## 3. SPA / 外部JSシステム等で直接HTMLパースが難しい劇場（12館）

スケジュールページ自体は存在するが、SPA（Nuxt.js 等）や外部予約SPA（eigaland等）で描画されるため、通常の静的HTMLパースでは時刻が取得できない劇場。

- [ ] **シネマ・ロサ**
  - スケジュールURL: `https://schedule.eigaland.com/schedule?webKey=c34cee0e-5a5e-4b99-8978-f04879a82299`
  - 形式: 公式HP（`https://www.cinemarosa.net/`）から eigaland SPA へリンク
- [ ] **船堀シネパル**
  - スケジュールURL: `https://schedule.eigaland.com/schedule?webKey=b4d74d79-b66c-4bf1-b41a-d1a2b72b6d63`
  - 形式: タワーホール船堀（`https://www.towerhall.jp/movie/`）から eigaland SPA へリンク
- [ ] **新宿武蔵野館**
  - スケジュールURL: `https://musashino.cineticket.jp/mk/theater/shinjuku/schedule`
  - 形式: Cineticket（初期HTMLに時刻なし・JS描画）
- [ ] **角川シネマ有楽町**
  - スケジュールURL: `http://www.kadokawa-cinema.jp/theaters/yurakucho/`
  - 形式: 初期HTMLに時刻なし・SPA
- [ ] **シモキタ-エキマエ-シネマ K2**
  - スケジュールURL: `https://k2-cinema.com/`
  - 形式: SPA構成
- [ ] **下北沢トリウッド**
  - スケジュールURL: `https://tollywood.jp/`
  - 形式: Nuxt.js SPA構成
- [ ] **ポレポレ東中野**
  - スケジュールURL: `https://pole2.co.jp/`
  - 形式: Nuxt.js SPA構成
- [ ] **Stranger**
  - スケジュールURL: `https://stranger.jp/`
  - 形式: SPA構成
- [ ] **Bunkamuraル・シネマ 渋谷宮下**
  - スケジュールURL: `https://www.bunkamura.co.jp/cinema_miyashita/`
  - 形式: 日別一覧ページはなく、各作品ページ・外部チケットサイトへ遷移
- [ ] **シアターギルド代官山**
  - スケジュールURL: `https://theaterguild.co/space/daikanyama/tickets`
- [ ] **シアターギルド下北沢**
  - スケジュールURL: `https://theaterguild.co/store`
  - 備考: `/space/shimokitazawa/tickets` は404。共通作品一覧ページ側に統合（変則上映）
- [ ] **シネマノヴェチェント**（東京都町田市 ※2026年8月末に横浜から移転）
  - スケジュールURL: `https://cinema1900.wixsite.com/home/filmtheater1900`
  - 形式: Wix による JS 動的描画（SPA構成）のため静的HTMLには上映時刻なし（`official_link` 候補）

---

## 4. PDF・画像・特集ページ等での提供（7館）

- [ ] **神保町シアター**
  - 公式URL: `https://www.shogakukan.co.jp/jinbocho-theater/`
  - 備考: スケジュールはPDFファイルのみで提供
- [ ] **Morc阿佐ヶ谷**
  - スケジュールURL: `https://www.morc-asagaya.com/schedule/`
  - 備考: スケジュールはPNG画像で掲載
- [ ] **CINEMA NEKO**
  - 公式URL: `https://cinema-neko.com/`
  - 備考: スケジュールはJPG画像＋月別お知らせ記事で掲載
- [ ] **国立映画アーカイブ**
  - スケジュールURL: `https://www.nfaj.go.jp/film-program/`
  - 備考: 一覧に時刻はなく、各企画・作品ページ単位で掲載
- [ ] **アテネ・フランセ文化センター**
  - スケジュールURL: `https://athenee.net/culturalcenter/schedule/schedule.html`
  - 備考: 四半期ページからさらに各特集の個別ページへ遷移
- [ ] **シネマ ブルースタジオ**
  - スケジュールURL: `https://www.art-center.jp/tokyo/bluestudio/schedule.html`
  - 備考: ページ上に直接の時刻一覧なし
- [ ] **シネマハウス大塚**
  - イベントURL: `https://cinemahouseotsuka.com/event/`
  - 備考: 常設の日別スケジュール表ではなくイベント情報ページ形式

---

## 補足（対象外・閉館等の参考）

- **不定期上映企画**: `CINEMA9`（渋谷・LOFT9 Shibuya内の不定期上映プロジェクト、常設館ではない）
- **成人映画館**: 上野オークラ劇場、上野特選劇場、シネロマン池袋 など
- **2026年閉館館**: 新宿シネマカリテ（2026年1月閉館）、シネスイッチ銀座（2026年10月閉館）
