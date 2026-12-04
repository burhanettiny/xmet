"""Internationalisation.

The interface is localised into the working languages of the XMET partner
institutes. Three things are deliberately left in English:

* the long method explanations, which use terms that are standard in English
  in metrology and would lose precision in translation;
* the instructions for use;
* the contents of every exported file, so that a report can be exchanged
  between institutes without changing meaning on the way.

A missing key falls back to English rather than showing the key itself, so a
partially translated locale degrades into a readable mixed interface.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LOCALE_DIR = Path(__file__).resolve().parents[1] / "locales"
DEFAULT = "en"

# code -> (name in that language, English name, partner institutes)
LANGUAGES: dict[str, tuple[str, str, str]] = {
    "en": ("English", "English", "LGC, MHRA, NPL, LSTM — and the consortium working language"),
    "de": ("Deutsch", "German", "INSTAND, PEI, PTB"),
    "fr": ("Français", "French", "Institut Pasteur, LNE, CEA"),
    "tr": ("Türkçe", "Turkish", "TÜBİTAK UME"),
    "ko": ("한국어", "Korean", "KRISS"),
    "sl": ("Slovenščina", "Slovenian", "NIB"),
    "sv": ("Svenska", "Swedish", "RISE"),
    "it": ("Italiano", "Italian", "clinical-chemistry uncertainty group, Milan"),
    "es": ("Español", "Spanish", "INM Colombia"),
}


@lru_cache(maxsize=None)
def catalogue(code: str) -> dict:
    path = LOCALE_DIR / f"{code}.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def translate(key: str, code: str = DEFAULT, **fmt) -> str:
    """Look the key up in the chosen language, falling back to English."""
    text = catalogue(code).get(key) or catalogue(DEFAULT).get(key) or key
    if fmt:
        try:
            return text.format(**fmt)
        except (KeyError, IndexError, ValueError):
            return text
    return text


def coverage(code: str) -> float:
    """Share of the English keys that this locale provides."""
    base = catalogue(DEFAULT)
    if not base:
        return 0.0
    other = catalogue(code)
    return sum(1 for k in base if other.get(k)) / len(base)


def missing_keys(code: str) -> list[str]:
    return sorted(k for k in catalogue(DEFAULT) if not catalogue(code).get(k))
