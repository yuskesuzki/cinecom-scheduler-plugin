import re
from typing import Dict, Optional, Set, List
from urllib.parse import urlparse, urlencode, quote, urlunparse


# 予約URL・作品詳細URLとして許可するシネコン公式ドメインのホワイトリスト
ALLOWED_DOMAINS: Set[str] = {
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
}

# 公式WebサイトがHTTPS非対応の独立系劇場ドメイン例外リスト (components/CinemaUtils.js と同期)
LEGACY_HTTP_ALLOWED_DOMAINS: Set[str] = {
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
}

# 制御文字の検出パターン
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


class UnsafeUrlError(ValueError):
    """安全性チェックに失敗した識別子またはURLに対する例外"""
    pass


def sanitize_identifier(raw_id: str, max_length: int = 64) -> str:
    """
    外部APIから取得した event_id や theater_code を検証する。
    英数字・ハイフン・アンダースコア・ドットのみを許容し、
    パストラバーサル（..）や先頭ハイフン、シェルメタ文字を含む場合は例外を送出する。
    """
    if not raw_id or not isinstance(raw_id, str) or len(raw_id) > max_length:
        raise UnsafeUrlError(f"Invalid identifier length or type: {raw_id!r}")
    if ".." in raw_id or raw_id.startswith("-") or raw_id.startswith("."):
        raise UnsafeUrlError(f"Unsafe sequence in identifier: {raw_id!r}")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", raw_id):
        raise UnsafeUrlError(f"Unsafe characters detected in identifier: {raw_id!r}")
    return raw_id


def build_safe_url(
    base_url: str,
    path_segments: Optional[List[str]] = None,
    query_params: Optional[Dict[str, str]] = None,
) -> str:
    """
    安全な予約URLを構築する。
    - スキームは https のみ許可（ただし LEGACY_HTTP_ALLOWED_DOMAINS に限り http を許可）
    - ホスト名は ALLOWED_DOMAINS に含まれるもののみ許可
    - パスとクエリパラメータはすべてパーセントエンコード
    """
    if not base_url or _CONTROL_CHARS_RE.search(base_url):
        raise UnsafeUrlError("Base URL is empty or contains control characters.")

    parsed = urlparse(base_url)
    is_legacy_http = (
        parsed.scheme == "http" and parsed.hostname in LEGACY_HTTP_ALLOWED_DOMAINS
    )
    if parsed.scheme != "https" and not is_legacy_http:
        raise UnsafeUrlError(f"Only 'https' scheme is allowed, got: {parsed.scheme!r}")

    if parsed.hostname not in ALLOWED_DOMAINS:
        raise UnsafeUrlError(f"Domain not in allowlist: {parsed.hostname!r}")

    if path_segments:
        base_path = parsed.path.rstrip("/")
        encoded_segments = [quote(str(seg), safe="") for seg in path_segments]
        full_path = f"{base_path}/" + "/".join(encoded_segments)
    else:
        full_path = parsed.path or "/"

    encoded_query = urlencode(query_params, doseq=True) if query_params else parsed.query

    safe_url = urlunparse((
        parsed.scheme,
        parsed.netloc,
        full_path,
        "",
        encoded_query,
        "",
    ))
    return safe_url
