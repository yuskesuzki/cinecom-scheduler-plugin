.pragma library

// 共通シネコン系列定義（表示名・横断検索短縮バッジ）
var AVAILABLE_CHAINS = [
  { id: "aeon", nameJa: "イオンシネマ", nameEn: "AEON CINEMA", badgeJa: "イオンシネマ", badgeEn: "Aeon" },
  { id: "toho", nameJa: "TOHOシネマズ", nameEn: "TOHO CINEMAS", badgeJa: "TOHOシネマズ", badgeEn: "TOHO" },
  { id: "united", nameJa: "ユナイテッド・シネマ", nameEn: "UNITED CINEMAS", badgeJa: "ユナイテッド", badgeEn: "United" },
  { id: "sunshine", nameJa: "シネマサンシャイン", nameEn: "CINEMA SUNSHINE", badgeJa: "サンシャイン", badgeEn: "Sunshine" },
  { id: "tjoy", nameJa: "T・ジョイ", nameEn: "T-JOY", badgeJa: "T・ジョイ", badgeEn: "T-JOY" },
  { id: "109cinemas", nameJa: "109シネマズ", nameEn: "109 CINEMAS", badgeJa: "109シネマズ", badgeEn: "109" },
  { id: "smt", nameJa: "MOVIX・ピカデリー", nameEn: "MOVIX / Piccadilly", badgeJa: "MOVIX", badgeEn: "MOVIX" },
  { id: "korona", nameJa: "コロナワールド", nameEn: "KORONA WORLD", badgeJa: "コロナ", badgeEn: "Korona" },
  { id: "ttcg", nameJa: "テアトルシネマグループ", nameEn: "TTCG", badgeJa: "テアトル", badgeEn: "TTCG" },
  { id: "uscinemas", nameJa: "USシネマ・千葉劇場", nameEn: "US CINEMAS", badgeJa: "USシネマ", badgeEn: "US Cinemas" },
  { id: "forum", nameJa: "フォーラムシネマネットワーク", nameEn: "FORUM CINEMA", badgeJa: "フォーラム", badgeEn: "Forum" },
  { id: "kinocinema", nameJa: "キノシネマ", nameEn: "kino cinéma", badgeJa: "キノシネマ", badgeEn: "kino cinéma" },
  { id: "other", nameJa: "共同経営・その他", nameEn: "Joint / Other", badgeJa: "共同", badgeEn: "Joint" }
];

// 外部ブラウザ遷移を許可する公式シネコンドメイン一覧 (scraper/sanitizer.py の ALLOWED_DOMAINS と同期)
var ALLOWED_CINEMA_DOMAINS = [
  "cinema.aeoncinema.com",
  "reserve.aeoncinema.com",
  "login.watatheatre.aeoncinema.com",
  "theater.aeoncinema.com",
  "www.aeoncinema.com",
  "hlo.tohotheater.jp",
  "www.tohotheater.jp",
  "www.unitedcinemas.jp",
  "transaction.ticket-cinemasunshine.com",
  "ticket-cinemasunshine.com",
  "www.cinemasunshine.co.jp",
  "cinemasunshine.co.jp",
  "tjoy.jp",
  "tjoy.co.jp",
  "109cinemas.net",
  "cinema.109cinemas.net",
  "www.smt-cinema.com",
  "smt-cinema.com",
  "memberlogin.smart.smt-cinema.jp",
  "ticket.smt-cinema.com",
  "www.osakastationcitycinema.com",
  "ticket.osakastationcitycinema.com",
  "www.parkscinema.com",
  "ticket.parkscinema.com",
  "www.cinemafrontier.net",
  "www.midland-sq-cinema.jp",
  "ticket.midlandcinema.jp",
  "www.oscinemas.net",
  "theaterkino.net",
  "www.theaterkino.net",
  "taiyo.cineticket.jp",
  "plpl.cineticket.jp",
  "theaterpass.net",
  "www.cinewind.com",
  "www.j-max.jp",
  "takadasekaikan.com",
  "gashimacinema.info",
  "cinema-taiyo.com",
  "www.cinemairis.com",
  "cinema-taurus.info",
  "cts-theater.hokkaido-airports.com",
  "www.daikokuza.com",
  "image.jimcdn.com",
  "lecinemaquatre.com",
  "docs.google.com",
  "saihoku-cinema.com",
  "www.saihoku-cinema.com",
  "cinema.korona.co.jp",
  "login.member.korona.co.jp",
  "reserve.smart-theater.com",
  "ttcg.jp",
  "ttcg-yurakucho.cineticket.jp",
  "ttcg-shibuya.cineticket.jp",
  "ttcg-shinjuku.cineticket.jp",
  "ttcg-omori.cineticket.jp",
  "ttcg-umeda.cineticket.jp",
  "ttcg-kobe.cineticket.jp",
  "uscinemas.jp",
  "cinema-ticket.jp",
  "forum-movie.net",
  "login.member.forum-movie.net",
  "kinocinema.jp",
  "app.eigaland.com",
  "www.s-cinema.com",
  "s-cinema.com",
  "www.cinemadict.com",
  "cinemadict.com",
  "www.cinemavillage8.com",
  "cinemavillage8.com",
  "chugeki.jp",
  "www.chugeki.jp",
  "nanbukogyo.jp",
  "www.nanbukogyo.jp",
  "www.cinemadeaeru.com",
  "cinemadeaeru.com",
  "x.com",
  "alvetheater.com",
  "www.alvetheater.com",
  "storage.eigaland.com",
  "cinema.outcrop.jp",
  "onariza.oodate.or.jp",
  "movieon.cineticket.jp",
  "movieon.jp",
  "www.movieon.jp",
  "tsuruokamachikine.sboticket.net",
  "www.machikine.net",
  "machikine.net",
  "www.cinema-rione.jp",
  "cinema-rione.jp",
  "www.r-ishinomaki.com",
  "r-ishinomaki.com",
  "cinemasunrise.cineticket.jp",
  "www.cinemasunrise.com",
  "cinemasunrise.com",
  "amaya-za.com",
  "pole2hall.jp",
  "tsuchiura-central.jp",
  "www.ginsee.jp",
  "ginsee.jp",
  "ginsee.cineticket.jp",
  "rosa10.cineticket.jp",
  "www.kinejun-theater.com",
  "kinejun-theater.com",
  "www.humax-cinema.co.jp",
  "humax-cinema.co.jp",
  "login.member.humax-cinema.co.jp",
  "www.ikspiari.com",
  "www.sunmall.jp",
  "morinokoya.jp",
  "takasaki-cc.jp",
  "maecine.com",
  "takasaki-denkikan.jp",
  "calendar.google.com",
  "ct-21.cineticket.jp",
  "www.ct-21.jp",
  "fukayacinema.jp",
  "k-scalaza.com",
  "otto-extended.com",
  "grandcinemas.cineticket.jp",
  "grandcinemas.jp",
  "cinema-lights8.cineticket.jp",
  "www.cinema-lights8.com",
  "userweb.alles.or.jp",
  "asahiza.jpn.org",
  "www.sengeki.co.jp",
  "www.uedaeigeki.com",
  "www.sengokugekijyou.com",
  "tokiwa-movie.com",
  "www.inouedp.co.jp",
  "www.naganoaioiza.com",
  "schedule.eigaland.com",
  "hotori.jp",
  "otayatomos.jp",
  "www.cineyama.com",
  "cineyama.com",
  "atsugikiki.sboticket.net",
  "atsuginoeigakan-kiki.com",
  "cinecitta.co.jp",
  "odawara-cinema.jp",
  "kawasaki-ac.jp",
  "www.konandai-birds.com",
  "www.jackandbetty.net",
  "cinekoya.com",
  "cinemarine.co.jp",
  "cinema-amigo.com",
  "kamakura-kawakita.org",
  "cine-monde.jimdofree.com",
  "www.theatrecinq.jp",
  "fukuimetro.jp",
  "schedule.alex-cinemas.com",
  "alex-cinemas.com",
  "www.vivacitycinema.co.jp",
  "www.tochiko.co.jp",
  "cinex.cineticket.jp",
  "www.cinex.jp",
  "zart.cineticket.jp",
  "www.zart.jp",
  "cineplaza.cineticket.jp",
  "www.cineplaza.net",
  "www.cine-gallery.jp",
  "kinboshicinema.com",
  "cinemae-ra.jp",
  "joyland.jp",
  "www.starcat-ticket.com",
  "eiga.starcat.co.jp",
  "sunsun.cineticket.jp",
  "www.crents-ve.co.jp",
  "nkneu.sboticket.net",
  "nk-neu.com",
  "uplinkkyoto.sboticket.net",
  "kyoto.uplink.co.jp",
  "theatercafe.jp",
  "xystcinema.com",
  "nanageitheater7.sboticket.net",
  "www.nanagei.com",
  "www.theater-seven.com",
  "tokai-souzou.jp",
  "shintomiza.whitesnow.jp",
  "www.kyotocinema.jp",
  "demachiza.com",
  "www.bunpaku.or.jp",
  "maizuru-yachiyo.com",
  "www.motoei.com",
  "h2o-scdev.co.jp",
  "kobe-eiga.net",
  "www.palcinema.net",
  "www.midland-cinema.jp",
  "www.cinemaskhole.co.jp",
  "www.mitsukoshi.mistore.jp",
  "cinema203.com",
  "fukuchiyama-cinema.com",
  "apollocinema.kin-ei.co.jp",
  "omcube.jp",
  "theateraimyou.com",
  "planetplusone.studio.site",
  "www.cinenouveau.com",
  "www.cinepipia.com",
  "toyogeki.jp",
  "cinemakobe.jimdofree.com",
  "www.sumoto-orion.com",
  "www.plat-ako.com",
  "earthcinemas.co.jp",
  "www.merpa.info",
  "merpa.info",
  "www.cinemaclair.co.jp",
  "cinemaclair.co.jp",
  "victorytheater.jp",
  "www.victorytheater.jp",
  "www.marumusubi.com",
  "marumusubi.com",
  "tottoricinema.com",
  "www.tottoricinema.com",
  "www.purpletown.com",
  "purpletown.com",
  "jigtheater.com",
  "www.jigtheater.com",
  "cinemadoortottori.com",
  "www.cinemadoortottori.com",
  "johakyu.cineticket.jp",
  "johakyu.co.jp",
  "www.johakyu.co.jp",
  "furec.cineticket.jp",
  "www.furec.jp",
  "furec.jp",
  "yokogawa-cine.jugem.jp",
  "cinemaonomichi.com",
  "www.cinemaonomichi.com",
  "popolo1.web.fc2.com",
  "hiroshima-eizoubunka.jp",
  "www.hiroshima-eizoubunka.jp",
  "onozawacinema.com",
  "www.onozawacinema.com",
  "cinemapost.jp",
  "www.cinemapost.jp",
  "cinesqu.com",
  "www.cinesqu.com",
  "cinema-nouvelle.com",
  "www.cinema-nouvelle.com",
  "hagi-twincinema.org",
  "www.hagi-twincinema.org",
  "www.ycam.jp",
  "ycam.jp",
  "www.ufotable.com",
  "ufotable.com",
  "kagawa-soleil.co.jp",
  "www.kagawa-soleil.co.jp",
  "www.kinemam.com",
  "kinemam.com",
  "cinema-shikoku.com",
  "www.cinema-shikoku.com",
  "wwwc.pikara.ne.jp",
  "kbc-cinema.com",
  "www.kbc-cinema.com",
  "www.mcc-9.jp",
  "mcc-9.jp",
  "kokura-showakan.co.jp",
  "www.kokura-showakan.co.jp",
  "cinema.okawa-kouryuplaza.jp",
  "toshokan.city.fukuoka.lg.jp",
  "ciema.info",
  "www.ciema.info",
  "theater-enya.com",
  "www.theater-enya.com",
  "cinema-taiyo.cineticket.jp",
  "www.cinema-taiyo.co.jp",
  "cinema-taiyo.co.jp",
  "cinema-central.com",
  "www.cinema-central.com",
  "daiichieigeki.com",
  "www.daiichieigeki.com",
  "kinema-lantern.com",
  "www.kinema-lantern.com",
  "www.denkikan.com",
  "denkikan.com",
  "central.cineticket.jp",
  "www.cinema5.gr.jp",
  "cinema5.gr.jp",
  "www.beppu-bluebird.info",
  "beppu-bluebird.info",
  "liberte.main.jp",
  "www.city.bungotakada.oita.jp",
  "www.bunkahonpo.or.jp",
  "bunkahonpo.or.jp",
  "tenpara.cineticket.jp",
  "tenpara.com",
  "www.tenpara.com",
  "kagocine.net",
  "www.kagocine.net",
  "www.kanoyashimin.jp",
  "kanoyashimin.jp",
  "10bankanplus1.wixsite.com",
  "startheaters.jp",
  "www.startheaters.jp",
  "tabinchu-cinema.com",
  "www.tabinchu-cinema.com",
  "sakura-zaka.com",
  "www.sakura-zaka.com",
  "theater-donut.com",
  "www.theater-donut.com",
  "www.just.st",
  "just.st",
  "athenee.net",
  "chupki.jpn.org",
  "cinema-neko.com",
  "cinema1900.wixsite.com",
  "cinemacity.co.jp",
  "cinemahouseotsuka.com",
  "cinemalice.theater",
  "cinemart.cineticket.jp",
  "cinequinto.cineticket.jp",
  "institutfrancais.jp",
  "joji.uplink.co.jp",
  "k2-cinema.com",
  "lumiarc.jp",
  "musashino.cineticket.jp",
  "odeon.cineticket.jp",
  "pole2.co.jp",
  "res.cinemacity.co.jp",
  "shimotakaidocinema.com",
  "shinjuku.musashino-k.jp",
  "stranger.jp",
  "theaterguild.co",
  "tollywood.jp",
  "topmuseum.jp",
  "wasedashochiku.co.jp",
  "www.art-center.jp",
  "www.bunkamura.co.jp",
  "www.cinemarosa.net",
  "www.cinemart.co.jp",
  "www.cinemavera.com",
  "www.eurospace.co.jp",
  "www.imageforum.co.jp",
  "www.kadokawa-cinema.jp",
  "www.ks-cinema.com",
  "www.laputa-jp.com",
  "www.morc-asagaya.com",
  "www.nfaj.go.jp",
  "www.okura-movie.co.jp",
  "www.shin-bungeiza.com",
  "www.shogakukan.co.jp",
  "www.towerhall.jp"
];

// 公式WebサイトがHTTPS非対応の独立系劇場ドメイン例外リスト (scraper/sanitizer.py の LEGACY_HTTP_ALLOWED_DOMAINS と同期)
var LEGACY_HTTP_CINEMA_DOMAINS = [
  "onariza.oodate.or.jp",
  "www.cinema-rione.jp",
  "cinema-rione.jp",
  "fukayacinema.jp",
  "www.sengeki.co.jp",
  "www.sengokugekijyou.com",
  "www.naganoaioiza.com",
  "www.cine-gallery.jp",
  "cinemae-ra.jp",
  "shintomiza.whitesnow.jp",
  "www.cinemaskhole.co.jp",
  "www.cinepipia.com",
  "www.cinemaclair.co.jp",
  "cinemaclair.co.jp",
  "cinemaonomichi.com",
  "www.cinemaonomichi.com",
  "wwwc.pikara.ne.jp",
  "ciema.info",
  "www.ciema.info",
  "liberte.main.jp",
  "shimotakaidocinema.com",
  "www.cinemavera.com",
  "www.kadokawa-cinema.jp",
  "www.laputa-jp.com",
  "www.okura-movie.co.jp"
];

function findChainEntry(chainId) {
  for (var i = 0; i < AVAILABLE_CHAINS.length; i++) {
    if (AVAILABLE_CHAINS[i].id === chainId) {
      return AVAILABLE_CHAINS[i];
    }
  }
  return null;
}

function getChainDisplayName(chainId, englishMode) {
  var entry = findChainEntry(chainId);
  if (entry) {
    return englishMode ? entry.nameEn : entry.nameJa;
  }
  return englishMode ? "Cinema" : "シネコン";
}

function getChainBadgeLabel(chainId, englishMode) {
  var entry = findChainEntry(chainId);
  if (entry) {
    return englishMode ? entry.badgeEn : entry.badgeJa;
  }
  return englishMode ? "Aeon" : "イオンシネマ";
}

function buildTheaterHomepageUrl(chainId, theaterId, theaterObj) {
  if (theaterObj && theaterObj.official_url) {
    return theaterObj.official_url;
  }
  var encoded = encodeURIComponent(theaterId || "");
  if (chainId === "toho") {
    return "https://hlo.tohotheater.jp/net/schedule/" + encoded + "/TNPI2000J01.do";
  }
  if (chainId === "united") {
    return "https://www.unitedcinemas.jp/" + encoded + "/index.html";
  }
  if (chainId === "sunshine") {
    return "https://www.cinemasunshine.co.jp/theater/" + encoded + "/";
  }
  if (chainId === "tjoy") {
    return "https://tjoy.jp/" + encoded;
  }
  if (chainId === "109cinemas") {
    return "https://109cinemas.net/" + encoded + "/";
  }
  if (chainId === "smt") {
    return "https://www.smt-cinema.com/site/" + encoded + "/";
  }
  if (chainId === "korona") {
    return "https://cinema.korona.co.jp/theaters/" + encoded + "/";
  }
  if (chainId === "ttcg") {
    return "https://ttcg.jp/" + encoded + "/";
  }
  if (chainId === "uscinemas") {
    return "https://uscinemas.jp/category/" + encoded + "/";
  }
  if (chainId === "forum") {
    var forumSlug = (theaterId === "solaris") ? "yamagata" : encoded;
    return "https://forum-movie.net/" + forumSlug;
  }
  if (chainId === "kinocinema") {
    return "https://kinocinema.jp/" + encoded + "/";
  }
  return "https://theater.aeoncinema.com/theaters/" + encoded + "/";
}

function validateExternalUrl(url) {
  if (!url || typeof url !== "string") {
    return { ok: false, reason: "empty", value: "" };
  }
  var trimmed = url.trim();
  if (!trimmed) {
    return { ok: false, reason: "empty", value: "" };
  }
  var isHttps = trimmed.startsWith("https://");
  var isHttp = trimmed.startsWith("http://");
  if (!isHttps && !isHttp) {
    return { ok: false, reason: "non_https", value: trimmed };
  }
  var hostMatch = trimmed.match(/^https?:\/\/([^\/:]+)/i);
  if (!hostMatch || !hostMatch[1]) {
    return { ok: false, reason: "malformed", value: trimmed };
  }
  var hostname = hostMatch[1].toLowerCase();
  if (isHttp && LEGACY_HTTP_CINEMA_DOMAINS.indexOf(hostname) === -1) {
    return { ok: false, reason: "non_https", value: trimmed };
  }
  for (var i = 0; i < ALLOWED_CINEMA_DOMAINS.length; i++) {
    if (ALLOWED_CINEMA_DOMAINS[i] === hostname) {
      return { ok: true, url: trimmed, hostname: hostname };
    }
  }
  return { ok: false, reason: "unauthorized_domain", value: hostname };
}

function normalizeScreenText(str) {
  if (!str) return "";
  return str.replace(/[！-～]/g, function(c) {
    return String.fromCharCode(c.charCodeAt(0) - 0xFEE0);
  }).replace(/　/g, " ").replace(/\s+/g, " ").trim();
}

function extractScreenNumber(str) {
  var norm = normalizeScreenText(str);
  var m = norm.match(/(?:シアター|screen|スクリーン|cinema|シネマ|キネマ)\s*(\d+)/i) || norm.match(/\b(\d+)\b/) || norm.match(/(\d+)/);
  return m ? parseInt(m[1], 10) : null;
}

function findTheaterById(theaters, theaterId) {
  if (!Array.isArray(theaters)) return null;
  for (var i = 0; i < theaters.length; i++) {
    if (theaters[i] && theaters[i].id === theaterId) {
      return theaters[i];
    }
  }
  return null;
}

function findScreenFacility(theaterObj, screenName) {
  if (!theaterObj || !theaterObj.facility || !Array.isArray(theaterObj.facility.screens)) {
    return null;
  }

  var screens = theaterObj.facility.screens;
  var normTarget = normalizeScreenText(screenName).toLowerCase();
  var targetNum = extractScreenNumber(screenName);

  // 1. 完全一致・正規化一致
  for (var j = 0; j < screens.length; j++) {
    var s = screens[j];
    var normS = normalizeScreenText(s.name).toLowerCase();
    if (normS === normTarget) return s;
  }

  // 2. スクリーン番号の一致
  if (targetNum !== null) {
    for (var j2 = 0; j2 < screens.length; j2++) {
      var s2 = screens[j2];
      var sNum = extractScreenNumber(s2.name);
      if (sNum !== null && sNum === targetNum) return s2;
    }
  }

  // 3. 特殊設備キーワード一致 (IMAX, 4DX, BESTIA, Dolby Cinema, プラチナ等)
  for (var j3 = 0; j3 < screens.length; j3++) {
    var s3 = screens[j3];
    var normS3 = normalizeScreenText(s3.name).toLowerCase();
    if (normTarget.indexOf("imax") !== -1 && normS3.indexOf("imax") !== -1) return s3;
    if (normTarget.indexOf("4dx") !== -1 && normS3.indexOf("4dx") !== -1) return s3;
    if ((normTarget.indexOf("dolby cinema") !== -1 || normTarget.indexOf("dolbycinema") !== -1) && normS3.indexOf("dolby cinema") !== -1) return s3;
    if (normTarget.indexOf("プラチナ") !== -1 && normS3.indexOf("プラチナ") !== -1) return s3;
    if (normTarget.indexOf("bestia") !== -1 && normS3.indexOf("bestia") !== -1) {
      if (targetNum === null) return s3;
    }
  }

  return null;
}

function getSeatRows(seatsObj) {
  if (!seatsObj) return [];
  var rows = [];
  for (var k in seatsObj) {
    if (k !== "合 計" && k !== "合計" && k !== "total" && k !== "Total") {
      rows.push({ type: k, count: seatsObj[k] });
    }
  }
  return rows;
}

function getMovieDisplayTitle(movie, englishMode) {
  if (!movie) return "";
  if (englishMode && movie.movie_title_en) {
    return movie.movie_title_en;
  }
  return movie.title || "";
}

function toEnglishScreen(screenName) {
  if (!screenName) return "";
  var norm = normalizeScreenText(screenName);
  var m = norm.match(/スクリーン\s*(\d+)/);
  if (m) {
    return "Screen " + m[1];
  }
  if (/シアター\s*\d+/.test(norm)) {
    return norm.replace(/シアター\s*(\d+)/, "Theater $1");
  }
  if (norm.indexOf("未定") !== -1) {
    return "TBD";
  }
  return screenName;
}

function getScreenDisplayName(screenName, englishMode) {
  if (!screenName) return "";
  if (englishMode) {
    return toEnglishScreen(screenName);
  }
  return screenName;
}

function resolveTargetDate(dateKey, baseDate) {
  var target = baseDate ? new Date(baseDate.getTime()) : new Date();
  if (dateKey === "tomorrow") {
    target.setDate(target.getDate() + 1);
  } else if (dateKey === "yesterday") {
    target.setDate(target.getDate() - 1);
  }
  return target;
}

function formatDateIso(dateKey, baseDate) {
  var target = resolveTargetDate(dateKey, baseDate);
  var y = target.getFullYear();
  var m = String(target.getMonth() + 1).padStart(2, "0");
  var d = String(target.getDate()).padStart(2, "0");
  return y + "-" + m + "-" + d;
}

function formatDateDisplay(dateKey, englishMode, baseDate) {
  var target = resolveTargetDate(dateKey, baseDate);
  var y = target.getFullYear();
  var m = String(target.getMonth() + 1).padStart(2, "0");
  var d = String(target.getDate()).padStart(2, "0");

  if (englishMode) {
    var daysEn = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    return y + "-" + m + "-" + d + " (" + daysEn[target.getDay()] + ")";
  }
  var daysJa = ["日", "月", "火", "水", "木", "金", "土"];
  return y + "年" + m + "月" + d + "日(" + daysJa[target.getDay()] + ")";
}

function extractUniqueMovieTitles(moviesData, englishMode) {
  var titles = [];
  if (!moviesData) return titles;
  for (var i = 0; i < moviesData.length; i++) {
    var t = getMovieDisplayTitle(moviesData[i], englishMode);
    if (t && titles.indexOf(t) === -1) {
      titles.push(t);
    }
  }
  titles.sort(function(a, b) {
    return a.localeCompare(b, englishMode ? "en" : "ja");
  });
  return titles;
}

function filterMoviesByTitle(moviesData, selectedMovieFilter, englishMode) {
  if (!moviesData) return [];
  if (!selectedMovieFilter || selectedMovieFilter === "") {
    return moviesData;
  }
  var list = [];
  for (var i = 0; i < moviesData.length; i++) {
    var m = moviesData[i];
    var t = getMovieDisplayTitle(m, englishMode);
    if (t === selectedMovieFilter || m.title === selectedMovieFilter) {
      list.push(m);
    }
  }
  return list;
}

function normalizeAndFilterMovies(rawMovies, options) {
  var movies = rawMovies || [];
  var opts = options || {};
  var selectedDate = opts.selectedDate || "today";
  var showAllDayToday = Boolean(opts.showAllDayToday);
  var withinHours = opts.withinHours !== undefined ? opts.withinHours : 3.0;
  var theaterObj = opts.theaterObj || null;
  var now = opts.now || new Date();

  var currentMinutes = now.getHours() * 60 + now.getMinutes();
  var maxMinutes = currentMinutes + Math.round(withinHours * 60);
  var normalizedMovies = [];

  for (var i = 0; i < movies.length; i++) {
    var m = movies[i];
    var title = m.movie_title || m.title || "";
    var screenings = m.screenings || m.showtimes || [];
    var filteredShowtimes = [];

    for (var j = 0; j < screenings.length; j++) {
      var s = screenings[j];
      var startTime = s.start_time || "";
      var endTime = s.end_time || "";
      var screenName = s.screen_name || s.screen || "";
      var tags = s.tags || s.special_badges || [];
      var seatStatus = s.seat_status || "unknown";
      var bookingUrl = s.booking_url || "";

      // "today" かつ showAllDayToday でないときは withinHours 時間以内の上映枠にフィルタリング
      if (selectedDate === "today" && !showAllDayToday && startTime) {
        var parts = startTime.split(":");
        if (parts.length === 2) {
          var startMinutes = parseInt(parts[0], 10) * 60 + parseInt(parts[1], 10);
          if (startMinutes < currentMinutes || startMinutes > maxMinutes) {
            continue;
          }
        }
      }

      filteredShowtimes.push({
        start_time: startTime,
        end_time: endTime,
        screen: screenName,
        special_badges: tags,
        seat_status: seatStatus,
        booking_url: bookingUrl,
        remaining_seats: s.remaining_seats !== undefined ? s.remaining_seats : null,
        total_seats: s.total_seats !== undefined ? s.total_seats : null,
        screen_facility: s.screen_facility || findScreenFacility(theaterObj, screenName)
      });
    }

    if (filteredShowtimes.length > 0) {
      normalizedMovies.push({
        movie_id: m.movie_id || m.id || "",
        title: title,
        movie_title_en: m.movie_title_en || null,
        info_url: m.info_url || "",
        booking_url: (m.booking_url || (filteredShowtimes[0] ? filteredShowtimes[0].booking_url : "")),
        showtimes: filteredShowtimes
      });
    }
  }

  normalizedMovies.sort(function(a, b) {
    var timeA = (a.showtimes && a.showtimes.length > 0) ? a.showtimes[0].start_time : "99:99";
    var timeB = (b.showtimes && b.showtimes.length > 0) ? b.showtimes[0].start_time : "99:99";
    if (timeA !== timeB) return timeA.localeCompare(timeB);
    return (a.title || "").localeCompare(b.title || "");
  });

  return normalizedMovies;
}

// 地方ブロック定義 (設定モーダルの地方ピル用)
var REGION_BLOCKS = [
  {
    id: "hokkaido_tohoku",
    labelJa: "北海道・東北",
    labelEn: "Hokkaido / Tohoku",
    prefectures: ["北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県"]
  },
  {
    id: "kanto",
    labelJa: "関東",
    labelEn: "Kanto",
    prefectures: ["東京都", "神奈川県", "埼玉県", "千葉県", "茨城県", "栃木県", "群馬県"]
  },
  {
    id: "chubu",
    labelJa: "中部",
    labelEn: "Chubu",
    prefectures: ["愛知県", "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県", "岐阜県", "静岡県"]
  },
  {
    id: "kinki",
    labelJa: "近畿",
    labelEn: "Kinki",
    prefectures: ["大阪府", "京都府", "兵庫県", "滋賀県", "奈良県", "和歌山県", "三重県"]
  },
  {
    id: "chugoku_shikoku",
    labelJa: "中国・四国",
    labelEn: "Chugoku / Shikoku",
    prefectures: ["広島県", "岡山県", "山口県", "鳥取県", "島根県", "香川県", "愛媛県", "徳島県", "高知県"]
  },
  {
    id: "kyushu_okinawa",
    labelJa: "九州・沖縄",
    labelEn: "Kyushu / Okinawa",
    prefectures: ["福岡県", "佐賀県", "長崎県", "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県"]
  }
];

// 47都道府県メタデータ
var PREFECTURES_META = {
  "北海道": { id: "北海道", shortJa: "北海道", nameEn: "Hokkaido", regionId: "hokkaido_tohoku" },
  "青森県": { id: "青森県", shortJa: "青森", nameEn: "Aomori", regionId: "hokkaido_tohoku" },
  "岩手県": { id: "岩手県", shortJa: "岩手", nameEn: "Iwate", regionId: "hokkaido_tohoku" },
  "宮城県": { id: "宮城県", shortJa: "宮城", nameEn: "Miyagi", regionId: "hokkaido_tohoku" },
  "秋田県": { id: "秋田県", shortJa: "秋田", nameEn: "Akita", regionId: "hokkaido_tohoku" },
  "山形県": { id: "山形県", shortJa: "山形", nameEn: "Yamagata", regionId: "hokkaido_tohoku" },
  "福島県": { id: "福島県", shortJa: "福島", nameEn: "Fukushima", regionId: "hokkaido_tohoku" },
  "茨城県": { id: "茨城県", shortJa: "茨城", nameEn: "Ibaraki", regionId: "kanto" },
  "栃木県": { id: "栃木県", shortJa: "栃木", nameEn: "Tochigi", regionId: "kanto" },
  "群馬県": { id: "群馬県", shortJa: "群馬", nameEn: "Gunma", regionId: "kanto" },
  "埼玉県": { id: "埼玉県", shortJa: "埼玉", nameEn: "Saitama", regionId: "kanto" },
  "千葉県": { id: "千葉県", shortJa: "千葉", nameEn: "Chiba", regionId: "kanto" },
  "東京都": { id: "東京都", shortJa: "東京", nameEn: "Tokyo", regionId: "kanto" },
  "神奈川県": { id: "神奈川県", shortJa: "神奈川", nameEn: "Kanagawa", regionId: "kanto" },
  "新潟県": { id: "新潟県", shortJa: "新潟", nameEn: "Niigata", regionId: "chubu" },
  "富山県": { id: "富山県", shortJa: "富山", nameEn: "Toyama", regionId: "chubu" },
  "石川県": { id: "石川県", shortJa: "石川", nameEn: "Ishikawa", regionId: "chubu" },
  "福井県": { id: "福井県", shortJa: "福井", nameEn: "Fukui", regionId: "chubu" },
  "山梨県": { id: "山梨県", shortJa: "山梨", nameEn: "Yamanashi", regionId: "chubu" },
  "長野県": { id: "長野県", shortJa: "長野", nameEn: "Nagano", regionId: "chubu" },
  "岐阜県": { id: "岐阜県", shortJa: "岐阜", nameEn: "Gifu", regionId: "chubu" },
  "静岡県": { id: "静岡県", shortJa: "静岡", nameEn: "Shizuoka", regionId: "chubu" },
  "愛知県": { id: "愛知県", shortJa: "愛知", nameEn: "Aichi", regionId: "chubu" },
  "三重県": { id: "三重県", shortJa: "三重", nameEn: "Mie", regionId: "kinki" },
  "滋賀県": { id: "滋賀県", shortJa: "滋賀", nameEn: "Shiga", regionId: "kinki" },
  "京都府": { id: "京都府", shortJa: "京都", nameEn: "Kyoto", regionId: "kinki" },
  "大阪府": { id: "大阪府", shortJa: "大阪", nameEn: "Osaka", regionId: "kinki" },
  "兵庫県": { id: "兵庫県", shortJa: "兵庫", nameEn: "Hyogo", regionId: "kinki" },
  "奈良県": { id: "奈良県", shortJa: "奈良", nameEn: "Nara", regionId: "kinki" },
  "和歌山県": { id: "和歌山県", shortJa: "和歌山", nameEn: "Wakayama", regionId: "kinki" },
  "鳥取県": { id: "鳥取県", shortJa: "鳥取", nameEn: "Tottori", regionId: "chugoku_shikoku" },
  "島根県": { id: "島根県", shortJa: "島根", nameEn: "Shimane", regionId: "chugoku_shikoku" },
  "岡山県": { id: "岡山県", shortJa: "岡山", nameEn: "Okayama", regionId: "chugoku_shikoku" },
  "広島県": { id: "広島県", shortJa: "広島", nameEn: "Hiroshima", regionId: "chugoku_shikoku" },
  "山口県": { id: "山口県", shortJa: "山口", nameEn: "Yamaguchi", regionId: "chugoku_shikoku" },
  "徳島県": { id: "徳島県", shortJa: "徳島", nameEn: "Tokushima", regionId: "chugoku_shikoku" },
  "香川県": { id: "香川県", shortJa: "香川", nameEn: "Kagawa", regionId: "chugoku_shikoku" },
  "愛媛県": { id: "愛媛県", shortJa: "愛媛", nameEn: "Ehime", regionId: "chugoku_shikoku" },
  "高知県": { id: "高知県", shortJa: "高知", nameEn: "Kochi", regionId: "chugoku_shikoku" },
  "福岡県": { id: "福岡県", shortJa: "福岡", nameEn: "Fukuoka", regionId: "kyushu_okinawa" },
  "佐賀県": { id: "佐賀県", shortJa: "佐賀", nameEn: "Saga", regionId: "kyushu_okinawa" },
  "長崎県": { id: "長崎県", shortJa: "長崎", nameEn: "Nagasaki", regionId: "kyushu_okinawa" },
  "熊本県": { id: "熊本県", shortJa: "熊本", nameEn: "Kumamoto", regionId: "kyushu_okinawa" },
  "大分県": { id: "大分県", shortJa: "大分", nameEn: "Oita", regionId: "kyushu_okinawa" },
  "宮崎県": { id: "宮崎県", shortJa: "宮崎", nameEn: "Miyazaki", regionId: "kyushu_okinawa" },
  "鹿児島県": { id: "鹿児島県", shortJa: "鹿児島", nameEn: "Kagoshima", regionId: "kyushu_okinawa" },
  "沖縄県": { id: "沖縄県", shortJa: "沖縄", nameEn: "Okinawa", regionId: "kyushu_okinawa" }
};

var PREFECTURE_NAMES = Object.keys(PREFECTURES_META);

// prefecture フィールド未付与のフォールバック用マッピング (scraper/area.py と同期)
var UNITED_THEATER_PREFECTURES = {
  "sapporo": "北海道", "asahikawa": "北海道", "ogawara": "宮城県",
  "mito": "茨城県", "tsukuba": "茨城県", "ashikaga": "栃木県", "maebashi": "群馬県",
  "urawa": "埼玉県", "minamifuruya": "埼玉県", "chichibu": "埼玉県", "kasukabe": "埼玉県",
  "iruma": "埼玉県", "niza": "埼玉県", "satte": "埼玉県", "wakaba": "埼玉県", "kamisato": "埼玉県",
  "makuhari": "千葉県", "matsudo": "千葉県",
  "toyosu": "東京都", "ygc": "東京都", "toshimaen": "東京都",
  "minatomirai": "神奈川県", "hiratsuka": "神奈川県",
  "niigata": "新潟県", "kanazawa": "石川県",
  "toyohashi": "愛知県", "okazaki": "愛知県", "inazawa": "愛知県", "agui": "愛知県",
  "otsu": "滋賀県", "kishiwada": "大阪府", "kashihara": "奈良県", "imabari": "愛媛県",
  "kokura": "福岡県", "canalcity": "福岡県", "fukuokamomochi": "福岡県", "nakama": "福岡県", "hisayama": "福岡県",
  "nagasaki": "長崎県", "urasoe": "沖縄県"
};

var SUNSHINE_THEATER_PREFECTURES = {
  "gdcs": "東京都", "heiwajima": "東京都", "yukarigaoka": "千葉県", "misato": "埼玉県",
  "tsuchiura": "茨城県", "lalaportnumazu": "静岡県", "kahoku": "石川県", "yamatokoriyama": "奈良県",
  "shimonoseki": "山口県", "kinuyama": "愛媛県", "shigenobu": "愛媛県", "masaki": "愛媛県",
  "kitajima": "徳島県", "iizuka": "福岡県", "aira": "鹿児島県", "tomakomai": "北海道"
};

function normalizePrefecture(name) {
  if (!name || typeof name !== "string") return "";
  var cleaned = name.trim();
  if (!cleaned) return "";
  if (PREFECTURES_META[cleaned]) return cleaned;
  for (var i = 0; i < PREFECTURE_NAMES.length; i++) {
    var pref = PREFECTURE_NAMES[i];
    if (pref.indexOf(cleaned) === 0) {
      return pref;
    }
  }
  return "";
}

function resolveTheaterPrefecture(chainId, theater) {
  if (!theater) return "";
  var explicitPref = normalizePrefecture(theater.prefecture || "");
  if (explicitPref) return explicitPref;
  var tid = theater.id || "";
  if (chainId === "united" && UNITED_THEATER_PREFECTURES[tid]) {
    return UNITED_THEATER_PREFECTURES[tid];
  }
  if (chainId === "sunshine" && SUNSHINE_THEATER_PREFECTURES[tid]) {
    return SUNSHINE_THEATER_PREFECTURES[tid];
  }
  return normalizePrefecture(theater.region || theater.area || "");
}

function findRegionIdByPrefecture(prefecture) {
  var norm = normalizePrefecture(prefecture);
  if (norm && PREFECTURES_META[norm]) {
    return PREFECTURES_META[norm].regionId;
  }
  return "kanto";
}

function getPrefectureChipLabel(prefecture, count, englishMode) {
  var meta = PREFECTURES_META[prefecture];
  var baseName = meta ? (englishMode ? meta.nameEn : meta.shortJa) : (prefecture || "");
  return baseName + " (" + (count || 0) + ")";
}

function getPrefectureFullLabel(prefecture, englishMode) {
  var meta = PREFECTURES_META[prefecture];
  if (!meta) return prefecture || "";
  return englishMode ? meta.nameEn : meta.id;
}

function countTheatersByPrefecture(allCrossTheaters) {
  var counts = {};
  for (var i = 0; i < PREFECTURE_NAMES.length; i++) {
    counts[PREFECTURE_NAMES[i]] = 0;
  }
  if (!Array.isArray(allCrossTheaters)) return counts;
  for (var j = 0; j < allCrossTheaters.length; j++) {
    var item = allCrossTheaters[j];
    if (!item) continue;
    var pref = resolveTheaterPrefecture(item.chain_id || "", item);
    if (pref && counts[pref] !== undefined) {
      counts[pref] += 1;
    }
  }
  return counts;
}

function findPrefectureForSelection(allCrossTheaters, chainId, theaterId, currentTheaterObj) {
  if (Array.isArray(allCrossTheaters)) {
    for (var i = 0; i < allCrossTheaters.length; i++) {
      var item = allCrossTheaters[i];
      if (item && item.chain_id === chainId && item.id === theaterId) {
        var p = resolveTheaterPrefecture(chainId, item);
        if (p) return p;
      }
    }
  }
  if (currentTheaterObj) {
    var fallback = resolveTheaterPrefecture(chainId, currentTheaterObj);
    if (fallback) return fallback;
  }
  return "";
}

function groupCrossTheatersByChain(allCrossTheaters, selectedPrefecture, searchText, englishMode) {
  if (!Array.isArray(allCrossTheaters)) return [];
  var targetPref = selectedPrefecture ? normalizePrefecture(selectedPrefecture) : "";
  var filter = (searchText || "").trim().toLowerCase();
  var byChain = {};

  for (var i = 0; i < allCrossTheaters.length; i++) {
    var item = allCrossTheaters[i];
    if (!item) continue;
    var cid = item.chain_id || "";
    var pref = resolveTheaterPrefecture(cid, item);
    if (targetPref && pref !== targetPref) continue;

    if (filter !== "") {
      var nameStr = (item.name || "").toLowerCase();
      var idStr = (item.id || "").toLowerCase();
      var prefStr = (pref || "").toLowerCase();
      var chainEntry = findChainEntry(cid);
      var chainMatch = chainEntry && (
        (chainEntry.nameJa || "").toLowerCase().indexOf(filter) !== -1 ||
        (chainEntry.nameEn || "").toLowerCase().indexOf(filter) !== -1 ||
        (chainEntry.badgeJa || "").toLowerCase().indexOf(filter) !== -1 ||
        (chainEntry.badgeEn || "").toLowerCase().indexOf(filter) !== -1
      );
      if (
        nameStr.indexOf(filter) === -1 &&
        idStr.indexOf(filter) === -1 &&
        prefStr.indexOf(filter) === -1 &&
        !chainMatch
      ) {
        continue;
      }
    }

    if (!byChain[cid]) {
      byChain[cid] = [];
    }
    byChain[cid].push(item);
  }

  var groups = [];
  var seenChains = {};
  for (var c = 0; c < AVAILABLE_CHAINS.length; c++) {
    var chainId = AVAILABLE_CHAINS[c].id;
    seenChains[chainId] = true;
    if (byChain[chainId] && byChain[chainId].length > 0) {
      groups.push({
        chainId: chainId,
        chainName: getChainDisplayName(chainId, englishMode),
        theaters: byChain[chainId]
      });
    }
  }
  for (var extraId in byChain) {
    if (!seenChains[extraId] && byChain[extraId] && byChain[extraId].length > 0) {
      groups.push({
        chainId: extraId,
        chainName: getChainDisplayName(extraId, englishMode),
        theaters: byChain[extraId]
      });
    }
  }
  return groups;
}
