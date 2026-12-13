"""Unit tests for scraper helpers (stdlib unittest)."""
import unittest

from src.clean_wikipedia import _to_int
from src.fetch_wikipedia import _robots_allows


class ScraperHelperTest(unittest.TestCase):
    def test_to_int_plain(self):
        self.assertEqual(_to_int("43"), 43)

    def test_to_int_with_commas_and_footnotes(self):
        self.assertEqual(_to_int("1,044"), 1044)
        self.assertEqual(_to_int("12 [a]"), 12)

    def test_to_int_empty(self):
        self.assertIsNone(_to_int(""))
        self.assertIsNone(_to_int(None))

    def test_robots_allows_wiki_path(self):
        robots = "User-agent: *\nDisallow: /w/\nAllow: /wiki/\n"
        self.assertTrue(_robots_allows(robots, "/wiki/2024_Summer_Olympics_medal_table"))

    def test_robots_blocks_special_path(self):
        robots = "User-agent: *\nDisallow: /w/\n"
        self.assertFalse(_robots_allows(robots, "/w/index.php"))


if __name__ == "__main__":
    unittest.main()
