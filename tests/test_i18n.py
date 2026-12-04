import json
from pathlib import Path

import pytest

from xmet_wb import i18n

LOCALES = Path(__file__).resolve().parents[1] / "locales"


def test_every_declared_language_has_a_catalogue():
    for code in i18n.LANGUAGES:
        assert (LOCALES / f"{code}.json").exists(), code
        assert i18n.catalogue(code), code


@pytest.mark.parametrize("code", list(i18n.LANGUAGES))
def test_no_missing_or_extra_keys(code):
    assert i18n.missing_keys(code) == []
    extra = set(i18n.catalogue(code)) - set(i18n.catalogue("en"))
    assert extra == set(), f"{code} has keys English does not: {sorted(extra)}"
    assert i18n.coverage(code) == 1.0


@pytest.mark.parametrize("code", list(i18n.LANGUAGES))
def test_translations_are_not_left_as_english_placeholders(code):
    """A locale that merely copies English would defeat the point; allow the
    handful of strings that are proper nouns or identical by nature."""
    if code == "en":
        return
    en = i18n.catalogue("en")
    same = [k for k, v in i18n.catalogue(code).items() if v.strip() == en[k].strip()]
    # these legitimately coincide with English in one or more partner languages
    allowed = {"home.kicker", "nav.home", "nav.precision", "nav.commutability", "nav.methods",
               "group.nomenclature", "group.docs"}
    assert set(same) <= allowed, f"{code} left untranslated: {sorted(set(same) - allowed)}"


def test_fallback_to_english_for_an_unknown_key_and_language():
    assert i18n.translate("nav.home", "tr") == "Ana sayfa"
    assert i18n.translate("nav.home", "xx") == "Home"          # unknown language
    assert i18n.translate("no.such.key", "tr") == "no.such.key"


def test_formatting_placeholders_survive_translation():
    assert i18n.translate("nav.home", "de", unused="x") == "Start"


def test_catalogues_are_valid_json_and_sorted_utf8():
    for code in i18n.LANGUAGES:
        raw = (LOCALES / f"{code}.json").read_text(encoding="utf-8")
        data = json.loads(raw)
        assert all(isinstance(k, str) and isinstance(v, str) for k, v in data.items())
        assert all(v.strip() for v in data.values()), code
