"""Text and pattern features: Arabic normalisation for names and search."""
from __future__ import annotations

import re
import unicodedata

_TASHKEEL = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
_TATWEEL = "\u0640"
_ARABIC_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_ALEF = re.compile("[أإآٱ]")
_LETTER_MAP = {"ى": "ي", "ؤ": "و", "ئ": "ي", "ة": "ه"}


def normalize_arabic(text: str) -> str:
    """Normalise Arabic text for matching: no diacritics, unified letters, ASCII digits.

    >>> normalize_arabic('مِصْرُ')
    'مصر'
    >>> normalize_arabic('الإمارات العربيّة المتحدة')
    'الامارات العربيه المتحده'
    """
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = _TASHKEEL.sub("", text).replace(_TATWEEL, "")
    text = _ALEF.sub("ا", text)
    for old, new in _LETTER_MAP.items():
        text = text.replace(old, new)
    text = text.translate(_ARABIC_INDIC)
    return re.sub(r"\s+", " ", text).strip()


def search_key(text: str) -> str:
    """Normalised key used by the app search (Arabic normalisation + casefold)."""
    return normalize_arabic(text).casefold()


if __name__ == "__main__":
    assert normalize_arabic("مِصْرُ") == "مصر"
    assert normalize_arabic("الإمارات العربيّة المتحدة") == "الامارات العربيه المتحده"
    assert normalize_arabic("") == ""
    assert search_key("Côte d'Ivoire") == search_key("côte d'ivoire")
    print("text feature self-tests passed")
