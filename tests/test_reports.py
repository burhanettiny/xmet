"""The HTML reports have to be producible from whatever state the user is in,
including an incomplete study, and must not invent anything."""

import pandas as pd
import pytest

from xmet_wb import dpcr, dpcr_report
from xmet_wb.core.metrology import format_result

SETTINGS = {"Partition volume V (nL)": 0.85, "u(V) relative (%)": 2.5, "Reaction volume (µL)": 20.0}


@pytest.fixture(scope="module")
def study():
    d = dpcr.demo_data()
    rc = dpcr.characterisation(d["characterisation"])
    rh = dpcr.homogeneity(d["homogeneity"])
    rs = dpcr.stability(d["stability"], shelf_life=12.0)
    comps = {"Characterisation – statistical": rc["u_char_rel"],
             "Characterisation – partition volume (systematic)": 2.5,
             "Homogeneity (between-unit)": rh["u_hom_rel"],
             "Long-term stability": rs["u_stab_rel"]}
    bud = dpcr.rm_budget(comps, 2.0)
    u = float(bud.iloc[-2]["u_rel (%)"])
    stmt = format_result(rc["value"], rc["value"] * 2 * u / 100, 2.0, u)
    return dict(data=d, rc=rc, rh=rh, rs=rs, budget=bud, statement=stmt, u=u)


def test_the_report_is_a_single_self_contained_html_file(study):
    h = dpcr_report.to_html(settings=SETTINGS, budget=study["budget"], statement=study["statement"],
                            k=2.0, characterisation=study["rc"], homogeneity=study["rh"],
                            stability=study["rs"])
    assert h.startswith("<!DOCTYPE html>") and h.rstrip().endswith("</html>")
    assert "src=\"http" not in h and "href=\"http" not in h      # nothing fetched from the network
    assert "data:image/png;base64," in h                          # the logo travels with the file


def test_the_report_states_the_assigned_value_and_the_studies_behind_it(study):
    h = dpcr_report.to_html(settings=SETTINGS, budget=study["budget"], statement=study["statement"],
                            k=2.0, characterisation=study["rc"], homogeneity=study["rh"],
                            stability=study["rs"])
    assert study["statement"] in h
    for heading in ("Assigned value", "Measurement settings", "Studies", "Uncertainty budget", "Methods"):
        assert f">{heading}<" in h
    assert f"{study['rh']['F']:.2f}" in h and f"{study['rs']['p_slope']:.3f}" in h


def test_a_report_from_the_synthetic_example_says_so(study):
    h = dpcr_report.to_html(settings=SETTINGS, budget=study["budget"], statement=study["statement"],
                            k=2.0, synthetic=True)
    assert "Computer-generated data" in h and "must not be cited as a result" in h
    assert "Computer-generated" not in dpcr_report.to_html(
        settings=SETTINGS, budget=study["budget"], statement=study["statement"], k=2.0)


def test_a_report_without_any_study_still_builds_and_claims_nothing():
    h = dpcr_report.to_html(settings=SETTINGS, budget=None, statement=None, k=2.0)
    assert h.startswith("<!DOCTYPE html>")
    assert ">Assigned value<" not in h and ">Uncertainty budget<" not in h
    assert ">Measurement settings<" in h and ">Methods<" in h


def test_the_report_says_whether_the_budget_meets_the_target(study):
    tight = dpcr_report.to_html(settings=SETTINGS, budget=study["budget"], statement=study["statement"],
                                k=2.0, target_u=1.0)
    loose = dpcr_report.to_html(settings=SETTINGS, budget=study["budget"], statement=study["statement"],
                                k=2.0, target_u=20.0)
    assert "does not meet it" in tight and "This budget meets it" in loose


def test_empty_data_frames_are_left_out_of_the_report(study):
    h = dpcr_report.to_html(settings=SETTINGS, budget=study["budget"], statement=study["statement"],
                            k=2.0, data={"Empty": pd.DataFrame({"a": [None, None]}),
                                         "Real": study["data"]["homogeneity"]})
    assert "Data · Empty" not in h and "Data · Real" in h


@pytest.mark.parametrize("value,U,expected", [
    (3177.0, 190.4, "3,180 ± 190"),
    (0.001234, 0.000087, "0.001234 ± 0.000087"),
    (1.5e6, 2.3e5, "1,500,000 ± 230,000"),
])
def test_a_result_is_rounded_to_the_uncertainty_not_past_it(value, U, expected):
    assert format_result(value, U, 2.0).startswith(expected)


def test_a_result_with_no_usable_uncertainty_is_printed_on_its_own():
    assert format_result(42.0, 0.0, 2.0) == "42"
    assert format_result(42.0, float("nan"), 2.0) == "42"
