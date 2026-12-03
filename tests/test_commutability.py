import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from xmet_wb import commutability as cm


def linear_data(n=60, slope=1.1, intercept=20.0, noise=2.0, seed=5):
    rng = np.random.default_rng(seed)
    x = rng.uniform(50, 500, n)
    y = intercept + slope * x + rng.normal(0, noise, n)
    return x, y


# --- regression -------------------------------------------------------------

def test_deming_with_large_lambda_matches_least_squares():
    x, y = linear_data()
    b, a = cm.deming_slope(x, y, lam=1e8)
    r = stats.linregress(x, y)
    assert b == pytest.approx(r.slope, rel=1e-5)
    assert a == pytest.approx(r.intercept, rel=1e-4)


def test_deming_recovers_the_true_slope_with_error_in_both_axes():
    rng = np.random.default_rng(11)
    true = rng.uniform(100, 1000, 400)
    x = true + rng.normal(0, 20, 400)
    y = 2.0 * true + rng.normal(0, 40, 400)
    # var(error y)/var(error x) = 40^2/20^2 = 4
    b, _ = cm.deming_slope(x, y, lam=4.0)
    assert b == pytest.approx(2.0, rel=0.05)
    # ignoring the error in x biases the slope towards zero
    assert stats.linregress(x, y).slope < b


def test_deming_is_symmetric_under_axis_swap():
    x, y = linear_data()
    b, _ = cm.deming_slope(x, y, 1.0)
    b2, _ = cm.deming_slope(y, x, 1.0)
    assert b2 == pytest.approx(1 / b, rel=1e-6)


def test_passing_bablok_resists_an_outlier():
    x, y = linear_data(noise=1.0)
    b_clean, _, _, _ = cm.passing_bablok(x, y)
    y2 = y.copy()
    y2[0] += 500
    b_out, _, _, _ = cm.passing_bablok(x, y2)
    assert b_out == pytest.approx(b_clean, rel=0.02)
    assert abs(stats.linregress(x, y2).slope - 1.1) > abs(b_out - 1.1)


def test_fit_rejects_too_few_samples_and_unknown_methods():
    with pytest.raises(cm.CommutabilityError):
        cm.fit_regression([1, 2, 3], [1, 2, 3])
    with pytest.raises(cm.CommutabilityError):
        cm.fit_regression(*linear_data(), method="nonsense")


def test_fit_reports_a_confidence_interval_containing_the_slope():
    x, y = linear_data()
    for method in ("Deming", "Passing-Bablok", "Ordinary least squares"):
        f = cm.fit_regression(x, y, method)
        assert f.slope_ci[0] < f.slope < f.slope_ci[1]


# --- differences and verdicts ----------------------------------------------

def test_differences_sum_to_about_zero_for_the_fitted_samples():
    x, y = linear_data()
    f = cm.fit_regression(x, y, "Ordinary least squares")
    assert cm.differences(x, y, f).mean() == pytest.approx(0, abs=1e-8)


def test_prediction_interval_covers_about_95_percent_of_clinical_samples():
    x, y = linear_data(n=400, noise=5.0)
    f = cm.fit_regression(x, y, "Ordinary least squares")
    d = cm.differences(x, y, f)
    half, _ = cm.prediction_limits(x, y, f, x)
    assert np.mean(np.abs(d) <= np.atleast_1d(half)) == pytest.approx(0.95, abs=0.04)


def test_material_difference_propagates_both_uncertainties():
    f = cm.Fit(slope=2.0, intercept=0.0, method="Deming", n=30)
    md = cm.material_difference(f, 100.0, 210.0, u_x=3.0, u_y=4.0)
    assert md["difference"] == pytest.approx(10.0)
    assert md["u"] == pytest.approx(math.sqrt(16 + 36))      # u_y^2 + (slope*u_x)^2


def test_material_difference_relative_scale():
    f = cm.Fit(slope=1.0, intercept=0.0, method="Deming", n=30)
    md = cm.material_difference(f, 100.0, 110.0, u_x=0, u_y=1.0, relative=True)
    assert md["difference"] == pytest.approx(10.0)
    assert md["u"] == pytest.approx(1.0)


@pytest.mark.parametrize("d,u,expected", [
    (1.0, 0.2, "Commutable"),        # interval well inside +-5
    (20.0, 0.5, "Non-commutable"),   # interval well outside
    (5.0, 3.0, "Inconclusive"),      # interval straddles the limit
])
def test_three_valued_verdict(d, u, expected):
    assert cm.verdict(d, u, limit=5.0)[0] == expected


def test_more_replicates_turn_inconclusive_into_a_decision():
    assert cm.verdict(1.0, 3.0, 5.0)[0] == "Inconclusive"
    assert cm.verdict(1.0, 0.5, 5.0)[0] == "Commutable"


# --- end to end -------------------------------------------------------------

def test_assess_flags_a_material_with_a_known_bias():
    rng = np.random.default_rng(3)
    true = rng.uniform(1000, 10000, 60)
    clinical = pd.DataFrame({"x": true * rng.normal(1, 0.02, 60),
                             "y": 1.05 * true * rng.normal(1, 0.02, 60)})
    mats = pd.DataFrame({"name": ["faithful", "biased"], "x": [5000.0, 5000.0],
                         "y": [1.05 * 5000, 1.05 * 5000 * 1.40], "u_x": [20.0, 20.0], "u_y": [20.0, 20.0]})
    out = cm.assess(clinical, mats, "Deming", 1.0, 0.95, relative=True, criterion=10.0)
    res = out["materials"].set_index("Material")["Outcome"]
    assert res["faithful"] == "Commutable"
    assert res["biased"] == "Non-commutable"


def test_assess_needs_clinical_data():
    with pytest.raises(cm.CommutabilityError):
        cm.assess(pd.DataFrame({"x": [], "y": []}), pd.DataFrame({"name": ["m"], "x": [1.0], "y": [1.0]}))


def test_demo_data_shape():
    c, m = cm.demo_data()
    assert len(c) == 40 and len(m) == 3
    assert {"name", "x", "y", "u_x", "u_y"} <= set(m.columns)
