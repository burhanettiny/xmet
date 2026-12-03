"""Module 5 – Conformity assessment against maximum permissible uncertainty.

Serves A2.5.2–A2.5.4 (deliverable D5): deciding whether a measurement result
conforms to a specification when the result carries uncertainty, and whether a
measurement procedure is fit for the maximum permissible uncertainty (MPU)
derived from an analytical performance specification.

Follows JCGM 106:2012 (role of measurement uncertainty in conformity
assessment) and the binary-statement rules of ILAC-G8:2019. The measurand is
treated as a state-of-knowledge variable: after measuring y with standard
uncertainty u, knowledge of the true value is N(y, u).

Terminology
-----------
tolerance interval   [TL, TU] – the specification the item must meet
acceptance interval  [AL, AU] – where a result is accepted; narrowed
                     (guarded acceptance) or widened (guarded rejection)
                     relative to the tolerance interval by a guard band w = g·u
specific risk        risk attached to one particular result
global risk          risk over a population of items, given a prior
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import integrate, stats

MODULE_NAME = "MPU Conformity"

MODES = ("simple", "guarded_acceptance", "guarded_rejection")
MODE_LABELS = {
    "simple": "Simple acceptance (shared risk, g = 0)",
    "guarded_acceptance": "Guarded acceptance (narrowed acceptance interval)",
    "guarded_rejection": "Guarded rejection (widened acceptance interval)",
}
INF = float("inf")


# ---------------------------------------------------------------------------
# Conformance probability and guard bands
# ---------------------------------------------------------------------------

def conformance_probability(y, u, tl=-INF, tu=INF):
    """Probability that the measurand lies inside [tl, tu], given y and u.

    JCGM 106 eq. (14): p_c = Phi((tu - y)/u) - Phi((tl - y)/u).
    """
    y = np.asarray(y, dtype=float)
    u = float(u)
    if u <= 0:
        return np.where((y >= tl) & (y <= tu), 1.0, 0.0)
    hi = stats.norm.cdf((tu - y) / u) if np.isfinite(tu) else 1.0
    lo = stats.norm.cdf((tl - y) / u) if np.isfinite(tl) else 0.0
    out = np.clip(hi - lo, 0.0, 1.0)
    return out if out.ndim else float(out)


def g_for_specific_risk(target_risk: float) -> float:
    """Guard-band multiplier g giving the target specific risk at the
    acceptance limit: risk = Phi(-g), so g = z_(1-target)."""
    t = float(target_risk)
    if not 0 < t < 0.5:
        raise ValueError("Target specific risk must be between 0 and 0.5.")
    return float(stats.norm.ppf(1 - t))


def acceptance_limits(tl, tu, u, g=0.0, mode="guarded_acceptance"):
    """Acceptance limits for a decision rule. w = g*u."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    w = 0.0 if mode == "simple" else abs(g) * float(u)
    sign = -1.0 if mode == "guarded_rejection" else 1.0
    al = tl + sign * w if np.isfinite(tl) else -INF
    au = tu - sign * w if np.isfinite(tu) else INF
    return al, au


def assess(y, u, tl=-INF, tu=INF, g=0.0, mode="guarded_acceptance") -> dict:
    """Full conformity assessment of a single result."""
    al, au = acceptance_limits(tl, tu, u, g, mode)
    pc = float(conformance_probability(y, u, tl, tu))
    accepted = bool(al <= y <= au)
    # specific risks: the risk carried by the decision actually taken
    risk = (1 - pc) if accepted else pc
    return {
        "y": float(y), "u": float(u), "tl": tl, "tu": tu, "g": float(g), "mode": mode,
        "empty_acceptance": bool(al > au),
        "al": al, "au": au, "guard_band": abs(g) * float(u) if mode != "simple" else 0.0,
        "pc": pc, "accepted": accepted,
        "decision": "Pass" if accepted else "Fail",
        "specific_risk": float(risk),
        "risk_type": "consumer (accepted but may be non-conforming)" if accepted
                     else "producer (rejected but may be conforming)",
        "interval_95": (float(y - 1.96 * u), float(y + 1.96 * u)),
    }


def assess_batch(df: pd.DataFrame, u=None, tl=-INF, tu=INF, g=0.0, mode="guarded_acceptance",
                 value_col="value", u_col="u") -> pd.DataFrame:
    """Assess a table of results. A per-row 'u' column overrides the common u."""
    d = df.copy()
    if value_col not in d.columns:
        raise ValueError(f"Column '{value_col}' not found.")
    d[value_col] = pd.to_numeric(d[value_col], errors="coerce")
    if u_col in d.columns:
        d[u_col] = pd.to_numeric(d[u_col], errors="coerce")
    rows = []
    for _, r in d.iterrows():
        y = r[value_col]
        uu = r[u_col] if (u_col in d.columns and np.isfinite(r.get(u_col, np.nan))) else u
        if not (np.isfinite(y) and uu is not None and np.isfinite(uu) and uu > 0):
            rows.append({"Decision": "n/a", "u used": np.nan, "Conformance probability": np.nan,
                         "Specific risk": np.nan, "Lower acceptance limit": np.nan,
                         "Upper acceptance limit": np.nan})
            continue
        a = assess(y, uu, tl, tu, g, mode)
        rows.append({"Decision": a["decision"], "u used": a["u"],
                     "Conformance probability": a["pc"], "Specific risk": a["specific_risk"],
                     "Lower acceptance limit": a["al"], "Upper acceptance limit": a["au"]})
    return pd.concat([d.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


# ---------------------------------------------------------------------------
# Global risks (JCGM 106 section 9)
# ---------------------------------------------------------------------------

def prob_accept_given_true(eta, u, al, au):
    """Probability of acceptance for an item whose true value is eta."""
    eta = np.asarray(eta, dtype=float)
    hi = stats.norm.cdf((au - eta) / u) if np.isfinite(au) else 1.0
    lo = stats.norm.cdf((al - eta) / u) if np.isfinite(al) else 0.0
    return np.clip(hi - lo, 0.0, 1.0)


def global_risks(tl, tu, u, al, au, prior_mean, prior_sd) -> dict:
    """Global consumer's and producer's risk for a normal prior N(mu0, sd0).

    R_C = P(item non-conforming and accepted); R_P = P(conforming and rejected).
    """
    u, m0, s0 = float(u), float(prior_mean), float(prior_sd)
    if s0 <= 0 or u <= 0:
        raise ValueError("Prior standard deviation and u must be positive.")
    prior = stats.norm(m0, s0)

    def integrand_accept(e):
        return prior.pdf(e) * prob_accept_given_true(e, u, al, au)

    def integrand_reject(e):
        return prior.pdf(e) * (1 - prob_accept_given_true(e, u, al, au))

    lo_lim, hi_lim = m0 - 10 * s0, m0 + 10 * s0
    rc = 0.0
    if np.isfinite(tl):
        rc += integrate.quad(integrand_accept, lo_lim, tl, limit=200)[0]
    if np.isfinite(tu):
        rc += integrate.quad(integrand_accept, tu, hi_lim, limit=200)[0]
    a = tl if np.isfinite(tl) else lo_lim
    b = tu if np.isfinite(tu) else hi_lim
    rp = integrate.quad(integrand_reject, a, b, limit=200)[0]
    p_conf = float(prior.cdf(b) - prior.cdf(a))
    p_acc = integrate.quad(integrand_accept, lo_lim, hi_lim, limit=200)[0]
    return {
        "consumer_risk": float(rc), "producer_risk": float(rp),
        "p_conforming": p_conf, "p_nonconforming": 1 - p_conf,
        "p_accept": float(p_acc),
        "consumer_risk_given_accepted": float(rc / p_acc) if p_acc > 0 else np.nan,
        "producer_risk_given_conforming": float(rp / p_conf) if p_conf > 0 else np.nan,
    }


def risk_vs_guardband(tl, tu, u, prior_mean, prior_sd, g_values, mode="guarded_acceptance") -> pd.DataFrame:
    rows = []
    for g in g_values:
        al, au = acceptance_limits(tl, tu, u, g, mode)
        r = global_risks(tl, tu, u, al, au, prior_mean, prior_sd)
        rows.append({"g": float(g), "Guard band (w = g·u)": abs(g) * u,
                     "Consumer's risk (%)": 100 * r["consumer_risk"],
                     "Producer's risk (%)": 100 * r["producer_risk"],
                     "Total risk (%)": 100 * (r["consumer_risk"] + r["producer_risk"])})
    return pd.DataFrame(rows)


def balanced_guardband(tl, tu, u, prior_mean, prior_sd, mode="guarded_acceptance",
                       g_max=4.0) -> float:
    """Guard-band multiplier minimising the sum of consumer's and producer's risk."""
    gs = np.linspace(0, g_max, 41)
    df = risk_vs_guardband(tl, tu, u, prior_mean, prior_sd, gs, mode)
    return float(df.loc[df["Total risk (%)"].idxmin(), "g"])


# ---------------------------------------------------------------------------
# Fitness of a procedure for a maximum permissible uncertainty
# ---------------------------------------------------------------------------

@dataclass
class Capability:
    u_method: float
    mpu: float

    @property
    def ratio(self) -> float:
        """u_method / MPU – the procedure is fit for purpose when <= 1."""
        return self.u_method / self.mpu if self.mpu else math.inf

    @property
    def fit(self) -> bool:
        return self.ratio <= 1.0

    @property
    def headroom(self) -> float:
        """Uncertainty still available (quadratically) before the MPU is reached."""
        return math.sqrt(max(self.mpu ** 2 - self.u_method ** 2, 0.0))

    def max_guardband(self, tolerance_half_width: float) -> float:
        """Largest g whose guard band still leaves a non-empty acceptance interval."""
        return tolerance_half_width / self.u_method if self.u_method > 0 else math.inf

    def summary(self) -> pd.DataFrame:
        return pd.DataFrame({
            "Quantity": ["Standard uncertainty of the procedure, u",
                         "Maximum permissible uncertainty, MPU",
                         "Ratio u / MPU", "Remaining budget sqrt(MPU² − u²)", "Verdict"],
            "Value": [f"{self.u_method:.3g}", f"{self.mpu:.3g}", f"{self.ratio:.2f}",
                      f"{self.headroom:.3g}",
                      "Fit for purpose" if self.fit else "Uncertainty exceeds the MPU"],
        })


def mpu_from_aps(aps: float, fraction: float = 1.0) -> float:
    """MPU allocated to the measurement procedure as a fraction of the APS."""
    return float(aps) * float(fraction)


def u_for_target_risk(tl, tu, y, target_risk: float) -> float:
    """Largest standard uncertainty for which the result at y still has a
    specific risk at or below the target (two-sided tolerance interval)."""
    if not 0 < target_risk < 0.5:
        raise ValueError("Target risk must be between 0 and 0.5.")
    lo, hi = 1e-12, max(abs(tu - tl) if np.isfinite(tl) and np.isfinite(tu) else 1.0, 1.0) * 10
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if 1 - conformance_probability(y, mid, tl, tu) <= target_risk:
            lo = mid
        else:
            hi = mid
    return float(lo)
