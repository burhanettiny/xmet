import math

import numpy as np
import pandas as pd
import pytest

from xmet_wb import altnaat as an
from xmet_wb import dpcr, lodu


# --- altNAAT ---------------------------------------------------------------

def test_weighted_score_bounds():
    crit = list(an.CRITERIA["Criterion"])
    w = an.CRITERIA.set_index("Criterion")["Weight"]
    m = an.empty_matrix(["best", "worst"], crit)
    m.loc["best"] = 5
    m.loc["worst"] = 1
    ws = an.weighted_scores(m, w)
    assert ws.loc["best", "Score (0–100)"] == pytest.approx(100)
    assert ws.loc["worst", "Score (0–100)"] == pytest.approx(0)


def test_missing_scores_renormalised():
    m = pd.DataFrame({"A": [5.0], "B": [np.nan]}, index=["x"])
    ws = an.weighted_scores(m, pd.Series({"A": 1.0, "B": 1.0}))
    assert ws.loc["x", "Score (0–100)"] == pytest.approx(100)
    assert ws.loc["x", "Completeness (%)"] == pytest.approx(50)


def test_kendall_w_perfect_agreement():
    r = pd.DataFrame([[1, 2, 3], [1, 2, 3], [1, 2, 3]], columns=list("abc"))
    assert an.kendall_w(r)["W"] == pytest.approx(1.0)


def test_rank_stability_probabilities_sum_to_one():
    c, r = an.demo_scores()
    w = an.CRITERIA.set_index("Criterion")["Weight"]
    s, p = an.rank_stability(an.aggregate(r), w, n=500)
    assert np.allclose(p.sum(axis=1), 1)
    assert np.allclose(p.sum(axis=0), 1)


def test_rater_form_roundtrip():
    form = an.rater_template(an.CRITERIA, an.CANDIDATES, "Tester")
    rater, mat = an.read_rater_form(form, an.CRITERIA)
    assert rater == "Tester" and mat.shape == (5, len(an.CRITERIA))


# --- dPCR -------------------------------------------------------------------

def test_lambda_and_concentration():
    r = dpcr.Reaction(k=7500, n=15000, v_nl=0.85, v_rxn=20, v_tmp=5)
    assert r.lam == pytest.approx(math.log(2))
    assert r.c_reaction == pytest.approx(math.log(2) / 0.85e-3)
    assert r.c_sample == pytest.approx(r.c_reaction * 4)


def test_counting_uncertainty_formula():
    # p = 0.5, n = 15000 -> sqrt(0.5/(15000*0.5))/ln2
    assert dpcr.u_rel_lambda(7500, 15000) == pytest.approx(100 * math.sqrt(1 / 15000) / math.log(2))


def test_monte_carlo_agrees_with_gum():
    r = dpcr.Reaction(7500, 15000, 0.85, 2.5, 20, 5, 1, 1, 0.5)
    assert r.monte_carlo(50_000)["u_rel"] == pytest.approx(r.u_combined(), rel=0.05)


def test_homogeneity_detects_between_unit_variation():
    rng = np.random.default_rng(0)
    rows = [{"unit": u, "value": 100 * (1 + 0.05 * (u % 2)) + rng.normal(0, 0.5)} for u in range(10) for _ in range(3)]
    h = dpcr.homogeneity(pd.DataFrame(rows))
    assert h["p"] < 0.001 and h["s_bb_rel"] > 2


def test_stability_slope():
    df = pd.DataFrame({"time": [0, 0, 6, 6, 12, 12], "value": [100, 100, 97, 97, 94, 94]})
    s = dpcr.stability(df, shelf_life=12)
    assert s["b1"] == pytest.approx(-0.5)
    assert s["significant"]


def test_replicates_poisson_only_not_overdispersed():
    rng = np.random.default_rng(3)
    n = 20000
    reps = pd.DataFrame({"k": rng.binomial(n, 0.4, 30), "n": [n] * 30})
    res = dpcr.replicate_analysis(reps, 0.85, 20, 5)
    assert 0.4 < res["dispersion_ratio"] < 2.0


def test_rm_budget_rss():
    b = dpcr.rm_budget({"a": 3, "b": 4}, 2)
    assert b.iloc[-2]["u_rel (%)"] == pytest.approx(5)
    assert b.iloc[-1]["u_rel (%)"] == pytest.approx(10)


# --- LoD --------------------------------------------------------------------

def test_glm_recovers_parameters():
    x = np.linspace(-0.5, 1.5, 9)
    n = np.full(9, 100000)
    k = np.round(n * lodu._cdf(-1.6 + 2.6 * x, "probit"))
    f = lodu.fit_glm(x, k, n, "probit")
    assert f["a"] == pytest.approx(-1.6, abs=0.01) and f["b"] == pytest.approx(2.6, abs=0.01)


def test_systematic_concentration_error_scales_lod():
    d = lodu.demo_data()
    r = lodu.analyse(d, u_sys=10, u_rand=0, n_mc=600)
    u = r["summary"].set_index("Evaluation").loc["Input concentration", "u_rel LoD (%)"]
    assert u == pytest.approx(10, rel=0.15)


def test_poisson_floor():
    assert lodu.poisson_floor(0.95) == pytest.approx(2.9957, abs=1e-3)
