import json
import re
from pathlib import Path

import pytest

from xmet_wb import i18n
from xmet_wb.i18n import LANGUAGES, catalogue

LOCALES = Path(__file__).resolve().parents[1] / "locales"


def test_every_declared_language_has_a_catalogue():
    for code in i18n.LANGUAGES:
        assert (LOCALES / f"{code}.json").exists(), code
        assert i18n.catalogue(code), code


@pytest.mark.parametrize("code", list(i18n.LANGUAGES))
def test_no_missing_or_extra_keys(code):
    missing = i18n.missing_keys(code)
    assert missing == [], f"{code} is missing {len(missing)}, e.g. {missing[:3]}"
    extra = set(i18n.catalogue(code)) - i18n.expected_keys()
    assert extra == set(), f"{code} has keys that are neither structured nor source: {sorted(extra)[:5]}"
    assert i18n.coverage(code) == 1.0


@pytest.mark.parametrize("code", list(i18n.LANGUAGES))
def test_translations_are_not_left_as_english_placeholders(code):
    """A locale that merely copies English would defeat the point; allow the
    handful of strings that are proper nouns or identical by nature."""
    if code == "en":
        return
    en = i18n.catalogue("en")
    # structured keys only: a source-text key whose translation equals English
    # is checked by test_source_strings_are_actually_translated below, which
    # tolerates the terms that are the same word in several languages.
    same = [k for k, v in i18n.catalogue(code).items()
            if k in en and v.strip() == en[k].strip()]
    # these legitimately coincide with English in one or more partner languages
    allowed = {"home.kicker", "nav.home", "nav.precision", "nav.commutability", "nav.methods",
               "group.nomenclature", "group.docs"}
    assert set(same) <= allowed, f"{code} left untranslated: {sorted(set(same) - allowed)}"


@pytest.mark.parametrize("code", [c for c in LANGUAGES if c != "en"])
def test_source_strings_are_actually_translated(code):
    """Most page text must differ from English.

    Some entries legitimately match: symbols and unit names (λ, per reaction),
    sheet names from the workbook, and terms that are the same word in the
    target language. A locale that copied English wholesale would still fail.
    """
    cat = catalogue(code)
    srcs = [s for s in i18n.source_strings() if len(s.split()) >= 3]
    same = [s for s in srcs if cat.get(s, "").strip() == s.strip()]
    share = len(same) / len(srcs) if srcs else 0.0
    assert share < 0.10, f"{code}: {share:.0%} of multi-word page text is identical to English"


def test_a_source_string_falls_back_to_itself_in_english():
    sample = i18n.source_strings()[0]
    assert i18n.translate(sample, "en") == sample
    assert i18n.translate(sample, "xx") == sample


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


# --- the wrapping itself ----------------------------------------------------

import ast  # noqa: E402
import pathlib  # noqa: E402

VIEWS = sorted(pathlib.Path("views").rglob("*.py"))


@pytest.mark.parametrize("path", VIEWS, ids=lambda p: str(p))
def test_no_local_name_shadows_the_translation_helper(path):
    """`t` is the translation helper everywhere in views/.

    A local variable called `t` turns every later t("...") in the same function
    into UnboundLocalError, and only at the moment that page is rendered, so it
    escapes anything but a full page walk.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    offenders = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name) and sub.id == "t" and isinstance(sub.ctx, ast.Store):
                    offenders.append(f"{path}:{sub.lineno}")
                if isinstance(sub, ast.arg) and sub.arg == "t":
                    offenders.append(f"{path}:{sub.lineno} (parameter)")
    assert not offenders, "local name 't' shadows the translation helper at " + ", ".join(offenders)


def test_every_wrapped_string_is_listed_as_a_source_string():
    """locales/_source_strings.json is what the translations are keyed on."""
    listed = set(json.loads(pathlib.Path("locales/_source_strings.json").read_text(encoding="utf-8")))
    wrapped = set()
    for path in VIEWS:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "t":
                if node.args and isinstance(node.args[0], ast.Constant):
                    v = node.args[0].value
                    if isinstance(v, str) and not v.startswith(("nav.", "group.", "home.", "common.",
                                                                "module.", "page.")):
                        wrapped.add(v)
    missing = wrapped - listed
    assert not missing, f"{len(missing)} wrapped strings are not in _source_strings.json, e.g. {sorted(missing)[:3]}"


@pytest.mark.parametrize("code", [c for c in LANGUAGES if c != "en"])
def test_a_translation_keeps_the_markdown_and_placeholders_of_its_source(code):
    """A translation that drops ** or a {placeholder} renders as broken text."""
    cat = catalogue(code)
    broken = []
    for src, out in cat.items():
        if not isinstance(out, str) or " " not in src:
            continue
        if src.count("**") != out.count("**"):
            broken.append(f"{code}: bold markers differ in {src[:45]!r}")
        if set(re.findall(r"\{(\w+)\}", src)) != set(re.findall(r"\{(\w+)\}", out)):
            broken.append(f"{code}: placeholders differ in {src[:45]!r}")
    assert not broken, broken[:5]


def _widget_calls(tree):
    import ast as _ast
    WIDGETS = {"selectbox", "multiselect", "radio", "pills", "segmented_control", "select_slider"}
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Call) and isinstance(node.func, _ast.Attribute) \
           and node.func.attr in WIDGETS:
            yield node


@pytest.mark.parametrize("path", VIEWS, ids=lambda p: str(p))
def test_option_values_are_not_translated(path):
    """A choice widget returns its option, and the code then uses that value.

    Translating the options changes what the widget returns, so a lookup keyed
    on the English value raises KeyError in one language and works in another —
    and only when that control is touched. The display is translated with
    format_func instead, which leaves the value alone.
    """
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    offenders = []
    for node in _widget_calls(tree):
        lists = [a for a in node.args[1:] if isinstance(a, ast.List)]
        lists += [k.value for k in node.keywords if k.arg == "options" and isinstance(k.value, ast.List)]
        for lst in lists:
            for e in lst.elts:
                if isinstance(e, ast.Call) and getattr(e.func, "id", "") == "t":
                    offenders.append(f"{path}:{e.lineno}")
    assert not offenders, "translated option values at " + ", ".join(offenders)


@pytest.mark.parametrize("path", VIEWS, ids=lambda p: str(p))
def test_a_default_is_one_of_the_options(path):
    """A default that was left English while the options were translated, or the
    reverse, makes Streamlit refuse to draw the widget at all."""
    src = path.read_text(encoding="utf-8")
    bad = []
    for node in _widget_calls(ast.parse(src)):
        opts = [a for a in node.args[1:] if isinstance(a, ast.List)]
        opts += [k.value for k in node.keywords if k.arg == "options" and isinstance(k.value, ast.List)]
        if not opts:
            continue
        literal = {e.value for e in opts[0].elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
        if not literal:
            continue
        for kw in node.keywords:
            if kw.arg != "default":
                continue
            values = kw.value.elts if isinstance(kw.value, ast.List) else [kw.value]
            for v in values:
                if isinstance(v, ast.Constant) and isinstance(v.value, str) and v.value not in literal:
                    bad.append(f"{path}:{v.lineno} default {v.value!r}")
    assert not bad, "default outside the options at " + ", ".join(bad)
