from datetime import date
import unittest
from unittest.mock import patch

from scraper.providers.base import ROBOTS_DISALLOWED_MESSAGE
from scraper.providers.other.kbc_cinema import KbcCinemaProvider
from scraper.robots import RobotsChecker, RobotsDisallowedError


class TestRobotsChecker(unittest.TestCase):
    def test_disallow_and_allow_rules(self):
        checker = RobotsChecker(ttl_seconds=60.0)
        robots_txt = "User-agent: *\nDisallow: /pages/schedule\nAllow: /pages/movies\n"
        with patch.object(checker, "_fetch_robots_txt", return_value=robots_txt) as mock_fetch:
            self.assertFalse(
                checker.is_allowed(
                    "https://kbc-cinema.com/pages/schedule",
                    "Mozilla/5.0",
                    skip_when_urlopen_mocked=False,
                )
            )
            self.assertTrue(
                checker.is_allowed(
                    "https://kbc-cinema.com/pages/movies",
                    "Mozilla/5.0",
                    skip_when_urlopen_mocked=False,
                )
            )
            # 同一オリジンはキャッシュされ 1回のみ取得される
            self.assertEqual(mock_fetch.call_count, 1)

    def test_fail_open_when_robots_missing_or_error(self):
        checker = RobotsChecker(ttl_seconds=60.0)
        with patch.object(checker, "_fetch_robots_txt", return_value=None):
            self.assertTrue(
                checker.is_allowed(
                    "https://kbc-cinema.com/pages/schedule",
                    "Mozilla/5.0",
                    skip_when_urlopen_mocked=False,
                )
            )

    def test_provider_respects_robots_disallowed(self):
        checker = RobotsChecker(ttl_seconds=60.0)
        provider = KbcCinemaProvider(robots_checker=checker)
        with patch.object(checker, "is_allowed", return_value=False):
            with self.assertRaises(RobotsDisallowedError):
                provider.fetch_movies("kbc_cinema", date(2026, 12, 9))

            resp = provider.get_schedule_response("kbc_cinema", date(2026, 12, 9))
            self.assertEqual(resp.movies, [])
            self.assertEqual(resp.schedule_source_url, "https://kbc-cinema.com/pages/schedule")
            self.assertEqual(resp.message, ROBOTS_DISALLOWED_MESSAGE)


if __name__ == "__main__":
    unittest.main()
