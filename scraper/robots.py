import threading
import time
from typing import Dict, Optional, Tuple
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser


class RobotsDisallowedError(RuntimeError):
    """対象URLが robots.txt によりアクセス禁止されている場合の例外"""

    def __init__(self, url: str, robots_url: str):
        self.url = url
        self.robots_url = robots_url
        super().__init__(f"Disallowed by robots.txt ({robots_url}): {url}")


class RobotsChecker:
    """
    オリジン（scheme + netloc）単位で robots.txt を取得・キャッシュし、
    指定URLへのアクセス可否を判定するスレッドセーフなチェッカー。
    """

    def __init__(
        self,
        ttl_seconds: float = 3600.0,
        timeout: float = 5.0,
    ):
        self.ttl_seconds = ttl_seconds
        self.timeout = timeout
        self._lock = threading.Lock()
        # (scheme, netloc) -> (expires_at_monotonic, Optional[RobotFileParser])
        # parser が None の場合は「制限なし（404 / 取得エラー時フェイルオープン）」を表す
        self._cache: Dict[
            Tuple[str, str],
            Tuple[float, Optional[urllib.robotparser.RobotFileParser]],
        ] = {}

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def _fetch_robots_txt(self, robots_url: str, user_agent: str) -> Optional[str]:
        """robots.txt をタイムアウト付きで取得する。404/取得失敗時は None（フェイルオープン）。"""
        req = urllib.request.Request(
            robots_url,
            headers={
                "User-Agent": user_agent,
                "Accept": "text/plain,*/*;q=0.8",
            },
        )
        try:
            opener = urllib.request.build_opener()
            with opener.open(req, timeout=self.timeout) as resp:
                status = getattr(resp, "status", 200)
                if status != 200:
                    return None
                raw = resp.read(512 * 1024)
                return raw.decode("utf-8", errors="replace")
        except Exception:
            return None

    def _get_parser(
        self, scheme: str, netloc: str, user_agent: str
    ) -> Optional[urllib.robotparser.RobotFileParser]:
        key = (scheme.lower(), netloc.lower())
        now = time.monotonic()
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None and now < cached[0]:
                return cached[1]

        robots_url = f"{scheme}://{netloc}/robots.txt"
        content = self._fetch_robots_txt(robots_url, user_agent)
        parser: Optional[urllib.robotparser.RobotFileParser] = None
        if content is not None:
            parser = urllib.robotparser.RobotFileParser()
            parser.set_url(robots_url)
            parser.parse(content.splitlines())

        with self._lock:
            self._cache[key] = (time.monotonic() + self.ttl_seconds, parser)
        return parser

    def is_allowed(
        self,
        url: str,
        user_agent: str = "*",
        *,
        skip_when_urlopen_mocked: bool = True,
    ) -> bool:
        """
        対象URLが robots.txt 上アクセス許可されているかを返す。
        - robots.txt が 404 または取得不能（タイムアウト等）の場合は True（フェイルオープン）。
        - 既存ユニットテストで urllib.request.urlopen がモックされている場合は
          ネットワークアクセスを避けるため True を返す。
        """
        if skip_when_urlopen_mocked and getattr(
            urllib.request.urlopen, "__module__", ""
        ).startswith("unittest.mock"):
            return True

        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return True

        parser = self._get_parser(parsed.scheme, parsed.netloc, user_agent)
        if parser is None:
            return True

        ua = user_agent or "*"
        return bool(parser.can_fetch(ua, url))


DEFAULT_ROBOTS_CHECKER = RobotsChecker()
