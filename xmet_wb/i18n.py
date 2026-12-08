"""Internationalisation.

The interface is localised into the working languages of the XMET partner
institutes. Three things are deliberately left in English:

* the long method explanations, which use terms that are standard in English
  in metrology and would lose precision in translation;
* the instructions for use;
* the contents of every exported file, so that a report can be exchanged
  between institutes without changing meaning on the way.

Two kinds of key are used side by side.

* **Structured keys** (``nav.home``, ``page.dpcr.title``) name parts of the
  chrome whose English wording may change independently of the key. English
  values for these live in ``locales/en.json``.
* **Source-text keys**: the English sentence itself is the key, as gettext
  does it. There are several hundred of these inside the pages, and inventing
  a name for each would be work without benefit. They need no English entry,
  because an unknown key falls back to the key, which is already the English
  text. ``locales/_source_strings.json`` lists them, so that a translator and
  the test suite can tell a real string from a typo.

Either way a missing translation degrades into readable English rather than
into a bare key.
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


@lru_cache(maxsize=None)
def source_strings() -> tuple[str, ...]:
    """The English sentences inside the pages that are keyed on themselves."""
    path = LOCALE_DIR / "_source_strings.json"
    if not path.exists():
        return ()
    try:
        return tuple(json.loads(path.read_text(encoding="utf-8")))
    except json.JSONDecodeError:
        return ()


def expected_keys() -> set[str]:
    """Everything a complete locale is expected to carry."""
    return set(catalogue(DEFAULT)) | set(source_strings())


def coverage(code: str) -> float:
    """Share of the expected keys that this locale provides."""
    want = expected_keys()
    if not want:
        return 0.0
    if code == DEFAULT:
        return 1.0                      # English is the source
    other = catalogue(code)
    return sum(1 for k in want if other.get(k)) / len(want)


def missing_keys(code: str) -> list[str]:
    if code == DEFAULT:
        return sorted(k for k in catalogue(DEFAULT) if not catalogue(DEFAULT).get(k))
    return sorted(k for k in expected_keys() if not catalogue(code).get(k))
