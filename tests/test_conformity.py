import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from xmet_wb import conformity as cf

INF = float("inf")


def test_conformance_probability_centre_and_limit():
    # result in the middle of a wide interval: essentially certain
    assert cf.conformance_probability(100, 1, 80, 120) == pytest.approx(1.0, abs=1e-9)
    # result exactly on the upper limit: half the density is outside
    assert cf.conformance_probability(120, 5, 80, 120) == pytest.approx(0.5, abs=1e-6)
    # one-sided
    assert cf.conformance_probability(100, 10, tu=120) == pytest.approx(stats.norm.cdf(2.0))


def test_zero_uncertainty_is_a_hard_decision():
    assert cf.conformance_probability(119.9, 0, 80, 120) == 1.0
    assert cf.conformance_probability(120.1, 0, 80, 120) == 0.0


def test_guard_band_multiplier_matches_normal_quantile():
    assert cf.g_for_specific_risk(0.025) == pytest.approx(1.959964, abs=1e-5)
    assert cf.g_for_specific_risk(0.05) == pytest.approx(1.644854, abs=1e-5)
    with pytest.raises(ValueError):
        cf.g_for_specific_risk(0.6)


def test_acceptance_limits_narrow_and_widen():
    assert cf.acceptance_limits(80, 120, 5, 2, "simple") == (80, 120)
    assert cf.acceptance_limits(80, 120, 5, 2, "guarded_acceptance") == (90, 110)
    assert cf.acceptance_limits(80, 120, 5, 2, "guarded_rejection") == (70, 130)
    with pytest.raises(ValueError):
        cf.acceptance_limits(80, 120, 5, 2, "nonsense")


def test_risk_at_the_acceptance_limit_equals_the_target():
    u, target = 5.0, 0.025
    g = cf.g_for_specific_risk(target)
    al, au = cf.acceptance_limits(80, 120, u, g)
    a = cf.assess(au, u, 80, 120, g)          # result sitting exactly on the acceptance limit
    assert a["accepted"]
    assert a["specific_risk"] == pytest.approx(target, abs=1e-4)


def test_decision_flips_with_the_guard_band():
    # 117 passes under simple acceptance but fails once a guard band is applied
    assert cf.assess(117, 5, 80, 120, 0, "simple")["decision"] == "Pass"
    assert cf.assess(117, 5, 80, 120, 1.96, "guarded_acceptance")["decision"] == "Fail"
    assert cf.assess(117, 5, 80, 120, 1.96, "guarded_rejection")["decision"] == "Pass"


def test_empty_acceptance_interval_is_flagged():
    a = cf.assess(100, 20, 95, 105, 2.0, "guarded_acceptance")
    assert a["empty_acceptance"]


def test_global_risks_are_probabilities_and_consistent():
    al, au = cf.acceptance_limits(80, 120, 5, 1.64)
    r = cf.global_risks(80, 120, 5, al, au, 100, 10)
    for key in ("consumer_risk", "producer_risk", "p_accept", "p_conforming"):
        assert 0 <= r[key] <= 1
    # P(accept) = P(conforming) - R_P + R_C
    assert r["p_accept"] == pytest.approx(r["p_conforming"] - r["producer_risk"] + r["consumer_risk"],
                                          abs=1e-6)


def test_guard_band_lowers_consumer_risk_and_raises_producer_risk():
    tab = cf.risk_vs_guardband(80, 120, 5, 100, 10, [0.0, 1.0, 2.0])
    assert tab["Consumer's risk (%)"].is_monotonic_decreasing
    assert tab["Producer's risk (%)"].is_monotonic_increasing


def test_simple_acceptance_with_no_uncertainty_has_no_risk():
    al, au = cf.acceptance_limits(80, 120, 1e-9, 0, "simple")
    r = cf.global_risks(80, 120, 1e-9, al, au, 100, 10)
    assert r["consumer_risk"] == pytest.approx(0, abs=1e-6)
    assert r["producer_risk"] == pytest.approx(0, abs=1e-6)


def test_probability_of_acceptance_is_monotonic_outward():
    x = np.array([100.0, 110.0, 120.0, 130.0])
    pa = cf.prob_accept_given_true(x, 5, 85, 115)
    assert pa[0] > pa[1] > pa[2] > pa[3]


def test_capability_and_mpu():
    cap = cf.Capability(u_method=12.0, mpu=20.0)
    assert cap.fit and cap.ratio == pytest.approx(0.6)
    assert cap.headroom == pytest.approx(16.0)
    assert not cf.Capability(25.0, 20.0).fit
    assert cf.Capability(25.0, 20.0).headroom == 0.0
    assert cf.mpu_from_aps(20, 1 / 3) == pytest.approx(6.6667, abs=1e-3)


def test_u_for_target_risk_delivers_that_risk():
    need = cf.u_for_target_risk(80, 120, 117, 0.05)
    assert 1 - cf.conformance_probability(117, need, 80, 120) == pytest.approx(0.05, abs=1e-3)


def test_assess_batch_keeps_columns_and_flags_bad_rows():
    df = pd.DataFrame({"sample": ["A", "B", "C"], "value": [100.0, 119.0, None], "u": [5.0, None, 5.0]})
    out = cf.assess_batch(df, u=5.0, tl=80, tu=120, g=1.96)
    assert list(out["sample"]) == ["A", "B", "C"]
    assert out.loc[0, "Decision"] == "Pass"
    assert out.loc[1, "Decision"] == "Fail"
    assert out.loc[2, "Decision"] == "n/a"
    with pytest.raises(ValueError):
        cf.assess_batch(df, u=5.0, value_col="missing")
