"""Unit tests for explicit date parsing and UTC conversion."""
import unittest

from src.dates import games_date_utc, indicator_date_utc, parse_iso_date_utc, wikipedia_last_edited


class DatesTest(unittest.TestCase):
    def test_games_opening_date_is_utc(self):
        self.assertEqual(games_date_utc(2024), "2024-07-26T00:00:00Z")
        self.assertEqual(games_date_utc(1956), "1956-11-22T00:00:00Z")

    def test_tokyo_keeps_nominal_year_but_opened_in_2021(self):
        self.assertEqual(games_date_utc(2020), "2021-07-23T00:00:00Z")

    def test_year_without_games(self):
        self.assertIsNone(games_date_utc(1940))

    def test_games_invalid_year(self):
        self.assertIsNone(games_date_utc("not-a-year"))

    def test_indicator_year_end(self):
        self.assertEqual(indicator_date_utc(1992), "1992-12-31T00:00:00Z")

    def test_iso_date(self):
        self.assertEqual(parse_iso_date_utc("2026-11-11"), "2026-11-11T00:00:00Z")

    def test_iso_date_invalid(self):
        self.assertIsNone(parse_iso_date_utc("11/11/2026"))

    def test_wikipedia_revision_date(self):
        html = '<li>This page was last edited on 13 December 2026, at 14:05 (UTC).</li>'
        self.assertEqual(wikipedia_last_edited(html), "2026-12-13T14:05:00Z")

    def test_wikipedia_revision_date_invalid(self):
        html = "<li>last edited on 99 December 2026, at 14:05</li>"
        self.assertIsNone(wikipedia_last_edited(html))

    def test_wikipedia_revision_missing(self):
        self.assertIsNone(wikipedia_last_edited("<p>no footer</p>"))


if __name__ == "__main__":
    unittest.main()
