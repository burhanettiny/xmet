"""Module 3 – Value assignment by digital PCR and reference-material uncertainty budget.

Serves A1.4.7 (value assignment, homogeneity and stability budgets), A1.5.4
(characterisation of synthetic variant materials) and A2.2.6 (evaluation of
dPCR results on biobank samples).

Notation: k positive partitions out of n accepted partitions, partition
volume V (nL), reaction volume V_r and template volume V_t (µL), dilution
factor D. All uncertainties are relative standard uncertainties in %.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

MODULE_NAME = "dPCR Value Assignment"


# ---------------------------------------------------------------------------
# Single reaction
# ---------------------------------------------------------------------------

def lam(k, n):
    """Mean copies per partition, λ = −ln(1 − k/n)."""
    k = np.asarray(k, float)
    n = np.asarray(n, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k / n
        out = -np.log1p(-p)
    out = np.where((n > 0) & (k >= 0) & (k < n), out, np.nan)
    return out if out.ndim else float(out)


def u_rel_lambda(k, n):
    """Relative standard uncertainty (%) of λ from binomial partition counting.

    var(λ̂) ≈ p / (n (1 − p)) (delta method), so u_rel = √(p / (n(1−p))) / λ.
    """
    k = np.asarray(k, float)
    n = np.asarray(n, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k / n
        lm = -np.log1p(-p)
        u = 100 * np.sqrt(p / (n * (1 - p))) / lm
    u = np.where((k > 0) & (k < n), u, np.nan)
    return u if u.ndim else float(u)


def wilson_ci(k, n, level=0.95):
    z = stats.norm.ppf(0.5 + level / 2)
    p = k / n
    den = 1 + z ** 2 / n
    centre = (p + z ** 2 / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / den
    return max(centre - half, 0.0), min(centre + half, 1.0)


@dataclass
class Reaction:
    k: float
    n: float
    v_nl: float           # partition volume, nL
    u_v: float = 0.0      # relative u of partition volume, %
    v_rxn: float = 20.0   # reaction volume, µL
    v_tmp: float = 5.0    # template volume, µL
    u_tmp: float = 0.0    # relative u of template volume / pipetting, %
    dil: float = 1.0      # dilution factor
    u_dil: float = 0.0    # relative u of dilution factor, %

    @property
    def lam(self):
        return lam(self.k, self.n)

    @property
    def c_reaction(self):
        """copies/µL in the reaction mix."""
        return self.lam / (self.v_nl * 1e-3)

    @property
    def c_sample(self):
        """copies/µL in the (undiluted) sample."""
        return self.c_reaction * self.v_rxn / self.v_tmp * self.dil

    def budget(self) -> pd.DataFrame:
        rows = [
            ("Partition counting (binomial/Poisson)", u_rel_lambda(self.k, self.n), "A", "random"),
            ("Partition volume", self.u_v, "B", "systematic"),
            ("Template volume / pipetting", self.u_tmp, "B", "random"),
            ("Dilution factor", self.u_dil, "B", "random"),
        ]
        df = pd.DataFrame(rows, columns=["Component", "u_rel (%)", "Type", "Behaviour on averaging"])
        tot = math.sqrt(np.nansum(df["u_rel (%)"] ** 2))
        df["Contribution to variance (%)"] = 100 * df["u_rel (%)"] ** 2 / tot ** 2 if tot else np.nan
        return df

    def u_combined(self):
        return math.sqrt(np.nansum(self.budget()["u_rel (%)"] ** 2))

    def monte_carlo(self, n_draws: int = 100_000, seed: int = 1) -> dict:
        """GUM Supplement 1 check of the measurement equation."""
        rng = np.random.default_rng(seed)
        kk = rng.binomial(int(self.n), self.k / self.n, n_draws)
        kk = np.clip(kk, 1, int(self.n) - 1)
        lm = -np.log1p(-kk / self.n)
        v = self.v_nl * (1 + rng.normal(0, self.u_v / 100, n_draws))
        t = self.v_tmp * (1 + rng.normal(0, self.u_tmp / 100, n_draws))
        d = self.dil * (1 + rng.normal(0, self.u_dil / 100, n_draws))
        c = lm / (v * 1e-3) * self.v_rxn / t * d
        lo, hi = np.percentile(c, [2.5, 97.5])
        return {"mean": float(c.mean()), "sd": float(c.std(ddof=1)), "u_rel": float(100 * c.std(ddof=1) / c.mean()),
                "lo95": float(lo), "hi95": float(hi), "draws": c}


# ---------------------------------------------------------------------------
# Replicate reactions
# ---------------------------------------------------------------------------

def replicate_analysis(df: pd.DataFrame, v_nl: float, v_rxn: float, v_tmp: float, dil: float = 1.0) -> dict:
    """df with columns k, n (one row per reaction/well).

    Compares the observed dispersion of concentrations with the dispersion
    expected from partition counting alone (dispersion ratio, χ² test).
    """
    d = df.dropna(subset=["k", "n"]).copy()
    d = d[(d["n"] > 0) & (d["k"] > 0) & (d["k"] < d["n"])]
    d["lambda"] = lam(d["k"], d["n"])
    d["c_sample"] = d["lambda"] / (v_nl * 1e-3) * v_rxn / v_tmp * dil
    d["u_count (%)"] = u_rel_lambda(d["k"], d["n"])
    N = len(d)
    if N < 2:
        return {"table": d, "N": N}
    mean = d["c_sample"].mean()
    sd = d["c_sample"].std(ddof=1)
    cv = 100 * sd / mean
    cv_exp = float(np.sqrt(np.mean(d["u_count (%)"] ** 2)))
    ratio = (cv / cv_exp) ** 2
    chi2 = (N - 1) * ratio
    p = stats.chi2.sf(chi2, N - 1)
    extra = math.sqrt(max(cv ** 2 - cv_exp ** 2, 0.0))
    return {"table": d, "N": N, "mean": mean, "sd": sd, "cv": cv, "cv_expected": cv_exp, "dispersion_ratio": ratio,
            "p_overdispersion": p, "cv_extra": extra, "u_mean_rel": cv / math.sqrt(N)}


# ---------------------------------------------------------------------------
# Characterisation, homogeneity and stability (ISO 33405 / ISO Guide 35)
# ---------------------------------------------------------------------------

def anova_oneway(df: pd.DataFrame, group: str, value: str) -> dict:
    d = df[[group, value]].dropna()
    groups = [g[value].to_numpy(float) for _, g in d.groupby(group, sort=False)]
    groups = [g for g in groups if len(g)]
    a = len(groups)
    N = sum(len(g) for g in groups)
    if a < 2 or N <= a:
        return {}
    grand = np.concatenate(groups).mean()
    ssb = sum(len(g) * (g.mean() - grand) ** 2 for g in groups)
    ssw = sum(((g - g.mean()) ** 2).sum() for g in groups)
    dfb, dfw = a - 1, N - a
    msb, msw = ssb / dfb, ssw / dfw
    n0 = (N - sum(len(g) ** 2 for g in groups) / N) / (a - 1)  # effective replicates (unbalanced)
    F = msb / msw if msw > 0 else np.inf
    return {"a": a, "N": N, "n0": n0, "grand_mean": grand, "MSB": msb, "MSW": msw, "dfb": dfb, "dfw": dfw,
            "F": F, "p": float(stats.f.sf(F, dfb, dfw)), "group_means": [g.mean() for g in groups]}


def homogeneity(df: pd.DataFrame, unit: str = "unit", value: str = "value") -> dict:
    """Between-unit standard deviation (ISO 33405 / ISO Guide 35).

    s_bb = √((MSB − MSW)/n0); when MSB ≤ MSW, or as a floor, the
    maximum heterogeneity hidden by method repeatability
    u*_bb = √(MSW/n0) · (2/ν_w)^(1/4) is used. Returned in % of the mean.
    """
    a = anova_oneway(df, unit, value)
    if not a:
        return {}
    m = a["grand_mean"]
    sbb = math.sqrt(max(a["MSB"] - a["MSW"], 0) / a["n0"])
    ustar = math.sqrt(a["MSW"] / a["n0"]) * (2 / a["dfw"]) ** 0.25
    used = max(sbb, ustar)
    return {**a, "s_bb_rel": 100 * sbb / m, "u_star_rel": 100 * ustar / m, "u_hom_rel": 100 * used / m,
            "basis": "s_bb" if sbb >= ustar else "u*_bb (repeatability-limited)",
            "s_r_rel": 100 * math.sqrt(a["MSW"]) / m}


def stability(df: pd.DataFrame, time: str = "time", value: str = "value", shelf_life: float = 12.0,
              level: float = 0.95) -> dict:
    """Linear stability model: value = b0 + b1·t.

    u_stab = |s(b1)| · t_shelf (relative to the intercept). The slope is
    tested for significance with a two-sided t-test.
    """
    d = df[[time, value]].dropna().astype(float)
    if len(d) < 3 or d[time].nunique() < 2:
        return {}
    res = stats.linregress(d[time], d[value])
    n = len(d)
    tcrit = stats.t.ppf(0.5 + level / 2, n - 2)
    b0 = res.intercept
    u = abs(res.stderr) * shelf_life
    return {"n": n, "b0": b0, "b1": res.slope, "s_b1": res.stderr, "p_slope": res.pvalue,
            "significant": bool(abs(res.slope) > tcrit * res.stderr),
            "slope_rel_per_unit": 100 * res.slope / b0, "u_stab_rel": 100 * u / b0, "shelf_life": shelf_life,
            "r2": res.rvalue ** 2}


def characterisation(df: pd.DataFrame, group: str = "run", value: str = "value") -> dict:
    """Value from p runs/days/labs: mean of group means; u = s(means)/√p."""
    d = df[[group, value]].dropna()
    means = d.groupby(group)[value].mean()
    p = len(means)
    if p < 2:
        return {}
    a = anova_oneway(d, group, value)
    val = means.mean()
    s = means.std(ddof=1)
    return {"value": val, "p": p, "s_means": s, "u_char_rel": 100 * s / math.sqrt(p) / val,
            "cv_between_rel": 100 * math.sqrt(max(a["MSB"] - a["MSW"], 0) / a["n0"]) / val if a else np.nan,
            "cv_within_rel": 100 * math.sqrt(a["MSW"]) / val if a else np.nan, "means": means}


def rm_budget(components: dict[str, float], k: float = 2.0) -> pd.DataFrame:
    """Combine relative standard uncertainties (u_char, u_hom, u_lts, u_sts, …)."""
    df = pd.DataFrame({"Component": list(components), "u_rel (%)": [float(v) for v in components.values()]})
    df = df[np.isfinite(df["u_rel (%)"])]
    u = math.sqrt((df["u_rel (%)"] ** 2).sum())
    df["Contribution to variance (%)"] = 100 * df["u_rel (%)"] ** 2 / u ** 2 if u else np.nan
    total = pd.DataFrame({"Component": ["Combined u_CRM", f"Expanded U (k = {k:g})"],
                          "u_rel (%)": [u, k * u], "Contribution to variance (%)": [100.0, np.nan]})
    return pd.concat([df, total], ignore_index=True)


# ---------------------------------------------------------------------------
# Synthetic example
# ---------------------------------------------------------------------------

def demo_data(seed: int = 11) -> dict[str, pd.DataFrame]:
    """Fictitious data for an RNA reference material (illustration only)."""
    rng = np.random.default_rng(seed)
    n_part = 15000
    v = 0.85e-3  # µL
    true_rxn = 800.0  # copies/µL reaction  -> λ = 0.68
    def well(scale=1.0):
        lm = true_rxn * v * scale
        n = int(rng.normal(n_part, 1500))
        k = rng.binomial(n, 1 - math.exp(-lm))
        return k, n
    reps = pd.DataFrame([dict(zip(["k", "n"], well(rng.normal(1, 0.02)))) for _ in range(8)])
    reps.insert(0, "well", [f"A{i + 1}" for i in range(8)])
    char = []
    for day in range(1, 6):
        dshift = rng.normal(1, 0.015)
        for r in range(3):
            k, n = well(dshift * rng.normal(1, 0.01))
            c = -math.log1p(-k / n) / v * 20 / 5
            char.append({"run": f"Day {day}", "value": round(c, 1)})
    hom = []
    for u in range(1, 11):
        ushift = rng.normal(1, 0.012)
        for r in range(3):
            hom.append({"unit": f"U{u:02d}", "value": round(3200 * ushift * rng.normal(1, 0.02), 1)})
    stab = []
    for t in (0, 1, 3, 6, 9, 12):
        for r in range(3):
            stab.append({"time": t, "value": round(3200 * (1 - 0.0015 * t) * rng.normal(1, 0.02), 1)})
    return {"replicates": reps, "characterisation": pd.DataFrame(char), "homogeneity": pd.DataFrame(hom),
            "stability": pd.DataFrame(stab)}
