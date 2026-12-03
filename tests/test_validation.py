"""Verification of the calculations against independent implementations.

Each test recomputes a published-formula result by a second, independent route
(statsmodels, scipy, Monte Carlo simulation or a brute-force implementation)
and requires the two to agree. These tests guard the numerical core; they do
not replace comparison with experimental reference data.
"""

import math

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import stats

from xmet_wb import conformity as cf
from xmet_wb.altnaat import kendall_w
from xmet_wb import dpcr, inclusivity as inc, lodu
from xmet_wb.core import metrology as m

SEED = 20261203


# ---------------------------------------------------------------------------
# Module 1 – CV of concentration from the SD of Ct
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("sd_ct,eff", [(0.2, 1.0), (0.5, 1.0), (0.35, 0.9)])
def test_cv_from_sd_ct_matches_simulation(sd_ct, eff):
    """Simulate Ct ~ N(mu, sd) and convert to concentration explicitly."""
    rng = np.random.default_rng(SEED)
    ct = rng.normal(30.0, sd_ct, 4_000_000)
    conc = (1 + eff) ** (-ct)          # quantity halves (or 1/(1+E)) per cycle
    cv_sim = 100 * conc.std(ddof=1) / conc.mean()
    assert m.cv_from_sd_ct(sd_ct, eff) == pytest.approx(cv_sim, rel=0.01)


def test_sd_confidence_interval_has_nominal_coverage():
    """The chi-square interval for a SD should cover the true SD 95 % of the time."""
    rng = np.random.default_rng(SEED)
    n, true_sd, trials = 12, 0.4, 4000
    covered = 0
    for _ in range(trials):
        s = np.std(rng.normal(0, true_sd, n), ddof=1)
        lo, hi = m.sd_ct_confidence_interval(s, n)
        covered += lo <= true_sd <= hi
    assert covered / trials == pytest.approx(0.95, abs=0.015)


def test_pooled_sd_matches_anova_within_group_term():
    rng = np.random.default_rng(SEED)
    groups = [rng.normal(0, 0.3, 10) for _ in range(5)]
    sds = [np.std(g, ddof=1) for g in groups]
    ns = [len(g) for g in groups]
    df = pd.DataFrame({"g": np.repeat(range(5), 10), "v": np.concatenate(groups)})
    msw = dpcr.anova_oneway(df, "g", "v")["MSW"]
    assert m.pooled_sd(sds, ns) == pytest.approx(math.sqrt(msw))


# ---------------------------------------------------------------------------
# Module 2 – Kendall's W against the Friedman statistic (scipy)
# ---------------------------------------------------------------------------

def test_kendall_w_matches_friedman_chi_square():
    """Friedman chi-square = m (k - 1) W, with m raters and k candidates."""
    rng = np.random.default_rng(SEED)
    k, mr = 6, 5
    ranks = np.array([rng.permutation(k) + 1 for _ in range(mr)], dtype=float)
    rk = pd.DataFrame(ranks, columns=[f"c{i}" for i in range(k)])
    got = kendall_w(rk)
    chi2_scipy = stats.friedmanchisquare(*[ranks[:, j] for j in range(k)]).statistic
    assert got["chi2"] == pytest.approx(chi2_scipy, rel=1e-9)
    assert got["W"] == pytest.approx(chi2_scipy / (mr * (k - 1)), rel=1e-9)


# ---------------------------------------------------------------------------
# Module 3 – dPCR
# ---------------------------------------------------------------------------

def test_lambda_and_its_uncertainty_match_simulation():
    """Simulate partition counting and compare the spread of lambda-hat."""
    rng = np.random.default_rng(SEED)
    n, lam_true = 20000, 0.8
    p = 1 - math.exp(-lam_true)
    k = rng.binomial(n, p, 200_000)
    lam_hat = -np.log1p(-k / n)
    assert lam_hat.mean() == pytest.approx(lam_true, rel=1e-3)
    u_sim = 100 * lam_hat.std(ddof=1) / lam_hat.mean()
    assert dpcr.u_rel_lambda(n * p, n) == pytest.approx(u_sim, rel=0.02)


def test_counting_uncertainty_is_minimal_near_the_known_optimum():
    """The optimum occupancy of a digital assay is near lambda = 1.59."""
    lam = np.linspace(0.05, 5, 2000)
    n = 10000
    p = 1 - np.exp(-lam)
    u = np.sqrt(p / (n * (1 - p))) / lam
    assert lam[np.argmin(u)] == pytest.approx(1.594, abs=0.01)


def test_wilson_interval_matches_statsmodels():
    for k, n in [(50, 1000), (5, 20), (9500, 10000)]:
        lo, hi = dpcr.wilson_ci(k, n)
        lo2, hi2 = sm.stats.proportion_confint(k, n, method="wilson")
        assert (lo, hi) == (pytest.approx(lo2), pytest.approx(hi2))


def test_homogeneity_anova_matches_scipy_f_oneway():
    rng = np.random.default_rng(SEED)
    rows = [{"unit": f"U{u}", "value": 100 + 3 * (u % 4) + rng.normal(0, 1.5)}
            for u in range(12) for _ in range(3)]
    df = pd.DataFrame(rows)
    a = dpcr.anova_oneway(df, "unit", "value")
    groups = [g["value"].to_numpy() for _, g in df.groupby("unit")]
    f, p = stats.f_oneway(*groups)
    assert a["F"] == pytest.approx(f) and a["p"] == pytest.approx(p)


def test_homogeneity_recovers_a_known_between_unit_sd():
    """s_bb estimated by ANOVA should recover the simulated between-unit SD."""
    rng = np.random.default_rng(SEED)
    true_bb, true_r, mean = 2.0, 1.0, 100.0
    rows = []
    for u in range(60):
        shift = rng.normal(0, true_bb)
        for _ in range(4):
            rows.append({"unit": u, "value": mean + shift + rng.normal(0, true_r)})
    h = dpcr.homogeneity(pd.DataFrame(rows))
    assert h["s_bb_rel"] * mean / 100 == pytest.approx(true_bb, rel=0.2)
    assert h["s_r_rel"] * mean / 100 == pytest.approx(true_r, rel=0.1)


def test_stability_regression_matches_statsmodels_ols():
    rng = np.random.default_rng(SEED)
    t = np.repeat([0, 1, 3, 6, 9, 12], 3).astype(float)
    v = 100 - 0.4 * t + rng.normal(0, 1.0, t.size)
    s = dpcr.stability(pd.DataFrame({"time": t, "value": v}), shelf_life=12)
    fit = sm.OLS(v, sm.add_constant(t)).fit()
    assert s["b1"] == pytest.approx(fit.params[1])
    assert s["s_b1"] == pytest.approx(fit.bse[1])
    assert s["p_slope"] == pytest.approx(fit.pvalues[1])
    assert s["u_stab_rel"] == pytest.approx(100 * fit.bse[1] * 12 / fit.params[0])


def test_monte_carlo_budget_matches_the_gum_combination():
    r = dpcr.Reaction(k=9000, n=20000, v_nl=0.85, u_v=2.0, v_rxn=20, v_tmp=5, u_tmp=1.0,
                      dil=10, u_dil=0.8)
    mc = r.monte_carlo(400_000, seed=SEED)
    assert mc["u_rel"] == pytest.approx(r.u_combined(), rel=0.03)
    assert mc["mean"] == pytest.approx(r.c_sample, rel=0.01)


def test_rm_budget_is_a_root_sum_of_squares():
    comps = {"a": 1.3, "b": 2.1, "c": 0.7}
    b = dpcr.rm_budget(comps, 2)
    assert b.iloc[-2]["u_rel (%)"] == pytest.approx(math.sqrt(sum(v ** 2 for v in comps.values())))
    assert b.iloc[:-2]["Contribution to variance (%)"].sum() == pytest.approx(100.0)


# ---------------------------------------------------------------------------
# Module 4 – LoD model against statsmodels
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("link,sm_link", [("probit", sm.families.links.Probit()),
                                          ("logit", sm.families.links.Logit())])
def test_glm_coefficients_match_statsmodels(link, sm_link):
    rng = np.random.default_rng(SEED)
    conc = np.array([0.5, 1, 2, 4, 8, 16, 32], dtype=float)
    x = np.log10(conc)
    n = np.full(x.size, 48)
    truth = stats.norm.cdf(-1.4 + 2.2 * x) if link == "probit" else 1 / (1 + np.exp(1.4 - 2.2 * x))
    k = rng.binomial(n, truth)
    ours = lodu.fit_glm(x, k, n, link)
    theirs = sm.GLM(np.column_stack([k, n - k]), sm.add_constant(x),
                    family=sm.families.Binomial(link=sm_link)).fit()
    assert ours["a"] == pytest.approx(theirs.params[0], rel=1e-6)
    assert ours["b"] == pytest.approx(theirs.params[1], rel=1e-6)
    assert ours["deviance"] == pytest.approx(theirs.deviance, rel=1e-6)
    # standard errors from the inverse information matrix
    assert math.sqrt(ours["cov"][0, 0]) == pytest.approx(theirs.bse[0], rel=1e-5)
    assert math.sqrt(ours["cov"][1, 1]) == pytest.approx(theirs.bse[1], rel=1e-5)


def test_lod_is_the_concentration_at_the_chosen_detection_probability():
    x = np.linspace(-0.5, 1.5, 9)
    n = np.full(9, 200000)
    k = np.round(n * stats.norm.cdf(-1.5 + 2.5 * x))
    fit = lodu.fit_glm(x, k, n, "probit")
    for q in (0.5, 0.9, 0.95):
        lod = lodu.lod_from_fit(fit, q)
        assert float(lodu.curve(fit, [math.log10(lod)])[0]) == pytest.approx(q, abs=1e-9)


def test_delta_method_interval_matches_a_parametric_bootstrap():
    rng = np.random.default_rng(SEED)
    conc = np.array([1, 2, 4, 8, 16, 32], float)
    x, n = np.log10(conc), np.full(6, 60)
    p = stats.norm.cdf(-1.6 + 2.6 * x)
    k = rng.binomial(n, p)
    fit = lodu.fit_glm(x, k, n, "probit")
    lo, hi, se = lodu.lod_delta_ci(fit, 0.95)
    boot = []
    for _ in range(3000):
        f = lodu.fit_glm(x, rng.binomial(n, lodu.curve(fit, x)), n, "probit")
        if f is not None:
            boot.append(math.log10(lodu.lod_from_fit(f, 0.95)))
    assert np.std(boot, ddof=1) == pytest.approx(se, rel=0.2)


def test_poisson_floor_is_the_single_hit_limit():
    """A perfect assay detecting one molecule needs -ln(1-q) copies for P = q."""
    for q in (0.5, 0.95, 0.99):
        lam = lodu.poisson_floor(q)
        assert 1 - math.exp(-lam) == pytest.approx(q)


# ---------------------------------------------------------------------------
# Module 5 – conformity risks against simulation
# ---------------------------------------------------------------------------

def test_conformance_probability_matches_simulation():
    rng = np.random.default_rng(SEED)
    y, u, tl, tu = 117.0, 5.0, 80.0, 120.0
    draws = rng.normal(y, u, 2_000_000)
    sim = np.mean((draws >= tl) & (draws <= tu))
    assert cf.conformance_probability(y, u, tl, tu) == pytest.approx(sim, abs=0.002)


def test_global_risks_match_a_two_stage_simulation():
    rng = np.random.default_rng(SEED)
    tl, tu, u, m0, s0, g = 80.0, 120.0, 5.0, 100.0, 15.0, 1.64
    al, au = cf.acceptance_limits(tl, tu, u, g)
    eta = rng.normal(m0, s0, 3_000_000)
    meas = eta + rng.normal(0, u, eta.size)
    accepted = (meas >= al) & (meas <= au)
    conforming = (eta >= tl) & (eta <= tu)
    r = cf.global_risks(tl, tu, u, al, au, m0, s0)
    assert r["consumer_risk"] == pytest.approx(np.mean(~conforming & accepted), abs=0.002)
    assert r["producer_risk"] == pytest.approx(np.mean(conforming & ~accepted), abs=0.002)
    assert r["p_accept"] == pytest.approx(np.mean(accepted), abs=0.002)


def test_operating_characteristic_matches_simulation():
    rng = np.random.default_rng(SEED)
    u, al, au = 5.0, 90.0, 110.0
    for eta in (85.0, 100.0, 112.0):
        sim = np.mean(np.abs(rng.normal(eta, u, 500_000) - 100) <= 10)
        assert float(cf.prob_accept_given_true(eta, u, al, au)) == pytest.approx(sim, abs=0.003)


# ---------------------------------------------------------------------------
# Module 6 – oligo matching against a brute-force implementation
# ---------------------------------------------------------------------------

def _brute_force(oligo: str, target: str):
    """Naive O(N*L) scan written independently of the vectorised version."""
    best = None
    for strand, seq in (("+", target), ("-", inc.revcomp(target))):
        for off in range(len(seq) - len(oligo) + 1):
            mism = []
            for i, (a, b) in enumerate(zip(oligo, seq[off:off + len(oligo)]), start=1):
                if not (inc.IUPAC[a] & inc.IUPAC[b]):
                    mism.append(i)
            cand = (len(mism), strand, off, tuple(mism))
            if best is None or cand[0] < best[0]:
                best = cand
    return best


def test_matching_agrees_with_a_brute_force_scan():
    rng = np.random.default_rng(SEED)
    bases = np.array(list("ACGT"))
    for _ in range(40):
        target = "".join(rng.choice(bases, 300))
        start = int(rng.integers(0, 260))
        oligo = list(target[start:start + 22])
        for _ in range(int(rng.integers(0, 4))):          # plant mismatches
            oligo[int(rng.integers(0, len(oligo)))] = str(rng.choice(bases))
        oligo = "".join(oligo)
        if rng.random() < 0.5:
            oligo = inc.revcomp(oligo)
        hit = inc.find_oligo(oligo, target, max_mismatches=12)
        mm, strand, off, positions = _brute_force(oligo, target)
        assert hit.mismatches == mm
        assert hit.strand == strand
        assert hit.positions == positions


def test_degenerate_oligo_never_scores_worse_than_its_concrete_form():
    rng = np.random.default_rng(SEED)
    bases = np.array(list("ACGT"))
    target = "".join(rng.choice(bases, 400))
    oligo = target[100:122]
    degen = "N" + oligo[1:]
    assert inc.find_oligo(degen, target).mismatches <= inc.find_oligo(oligo, target).mismatches


def test_mismatch_factor_is_the_amplification_identity():
    """A delay of d cycles at efficiency E means a factor (1+E)^d."""
    for d, e in [(1, 1.0), (3.5, 0.95), (0, 1.0)]:
        assert inc.apparent_loss(d, e)["factor"] == pytest.approx((1 + e) ** d)
