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


# --- module 2 decision record ----------------------------------------------

from xmet_wb import altnaat as an, altnaat_report as ar  # noqa: E402


@pytest.fixture(scope="module")
def selection():
    cands, scores = an.demo_scores()
    crit = an.CRITERIA[["Criterion", "Weight", "Scale anchors"]]
    w = crit.set_index("Criterion")["Weight"]
    agg = an.aggregate(scores)
    ws = an.weighted_scores(agg, w)
    stab, prob = an.rank_stability(agg, w)
    rr = an.rater_rankings(scores, w)
    return dict(ranking=ws, stability=stab, probabilities=prob, aggregated=agg, criteria=crit,
                candidates=cands, rater_rankings=rr, kendall=an.kendall_w(rr),
                disagreement=an.disagreement(scores), scores=scores)


def test_the_decision_record_carries_the_grounds_not_only_the_winner(selection):
    h = ar.to_html(**selection, decision="Technology E goes forward",
                   rationale="It leads on sensitivity and is obtainable within budget.",
                   taken_by="WP3 partners", occasion="meeting of 14 January 2027")
    assert "Technology E goes forward" in h
    assert "obtainable within budget" in h
    assert "WP3 partners" in h and "14 January 2027" in h
    for heading in ("Criteria and weights", "Ranking", "Robustness of the ranking",
                    "Agreement between raters", "Method"):
        assert f">{heading}<" in h
    for rater in selection["scores"]:
        assert f"Scores · {rater}" in h


def test_a_record_without_a_decision_says_so_rather_than_implying_one(selection):
    h = ar.to_html(**selection)
    assert "No decision was recorded" in h
    assert "evidence for a decision, not the decision itself" in h


def test_the_narrative_reports_a_fragile_ranking_as_fragile(selection):
    firm = selection["stability"].copy()
    top = selection["ranking"].index[0]
    firm.loc[top, "P(rank 1) %"] = 95.0
    assert "does not depend on the exact weights" in " ".join(
        ar.narrative(selection["ranking"], firm, selection["kendall"], 4, 0))
    shaky = selection["stability"].copy()
    shaky.loc[top, "P(rank 1) %"] = 35.0
    assert "not robust" in " ".join(
        ar.narrative(selection["ranking"], shaky, selection["kendall"], 4, 0))


def test_a_single_rater_is_reported_as_one_persons_judgement(selection):
    txt = " ".join(ar.narrative(selection["ranking"], selection["stability"], None, 1, 0))
    assert "one person's judgement" in txt


def test_the_decision_record_is_self_contained(selection):
    h = ar.to_html(**selection)
    assert h.startswith("<!DOCTYPE html>") and "src=\"http" not in h
    assert "data:image/png;base64," in h
