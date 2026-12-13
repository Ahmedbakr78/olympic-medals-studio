"""Unit tests for the text and pattern features (stdlib unittest)."""
import unittest

from src.team_mapping import normalize_name
from src.text_features import normalize_arabic, search_key


class ArabicNormalizationTest(unittest.TestCase):
    def test_strips_diacritics(self):
        self.assertEqual(normalize_arabic("مِصْرُ"), "مصر")

    def test_unifies_alef_and_ta_marbuta(self):
        self.assertEqual(normalize_arabic("الإمارات العربيّة المتحدة"),
                         "الامارات العربيه المتحده")

    def test_arabic_indic_digits(self):
        self.assertEqual(normalize_arabic("٢٠٢٤"), "2024")

    def test_tatweel_removed(self):
        self.assertEqual(normalize_arabic("مـــصر"), "مصر")

    def test_empty_and_non_string(self):
        self.assertEqual(normalize_arabic(""), "")
        self.assertEqual(normalize_arabic(None), "")

    def test_search_key_casefold(self):
        self.assertEqual(search_key("Côte d'Ivoire"), search_key("côte d'ivoire"))


class TeamNameNormalizationTest(unittest.TestCase):
    def test_case_and_punctuation(self):
        self.assertEqual(normalize_name("United States"), normalize_name(" united  states "))

    def test_ampersand_word(self):
        self.assertEqual(normalize_name("Bosnia & Herzegovina"), normalize_name("Bosnia and Herzegovina"))

    def test_accents(self):
        self.assertEqual(normalize_name("Türkiye"), normalize_name("Turkiye"))


if __name__ == "__main__":
    unittest.main()
