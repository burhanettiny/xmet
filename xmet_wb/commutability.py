"""Module 7 – Commutability of reference and EQA materials (WP3).

A reference material is commutable between two measurement procedures when it
behaves, in the comparison of those procedures, like the clinical samples it
is meant to stand in for. This module implements the difference-in-bias
approach recommended by the IFCC Working Group on Commutability: a regression
is fitted to paired clinical-sample results, the difference of each sample
from that line gives the dispersion that clinical samples themselves show, and
the material's own difference is judged against it.

The outcome is deliberately three-valued. A material is reported as
commutable or non-commutable only when the confidence interval of its
difference lies wholly inside or wholly outside the criterion; otherwise the
result is inconclusive, which usually means too few samples or too few
replicates rather than anything about the material.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

MODULE_NAME = "Commutability"
METHODS = ("Deming", "Passing-Bablok", "Ordinary least squares")
OUTCOMES = ("Commutable", "Inconclusive", "Non-commutable")


class CommutabilityError(ValueError):
    """Raised when the inputs cannot support an assessment."""


# ---------------------------------------------------------------------------
# Regression
# ---------------------------------------------------------------------------

@dataclass
class Fit:
    slope: float
    intercept: float
    method: str
    n: int
    slope_ci: tuple = (math.nan, math.nan)
    intercept_ci: tuple = (math.nan, math.nan)
    lam: float = 1.0

    def predict(self, x):
        return self.intercept + self.slope * np.asarray(x, dtype=float)


def _sums(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    xm, ym = x.mean(), y.mean()
    sxx = float(((x - xm) ** 2).sum())
    syy = float(((y - ym) ** 2).sum())
    sxy = float(((x - xm) * (y - ym)).sum())
    return xm, ym, sxx, syy, sxy


def deming_slope(x, y, lam: float = 1.0) -> tuple[float, float]:
    """Deming regression of y on x.

    ``lam`` is the ratio of the error variance of the y procedure to that of
    the x procedure. lam = 1 gives orthogonal regression; a large lam means
    the x procedure is comparatively error-free and the result approaches
    ordinary least squares of y on x.
    """
    xm, ym, sxx, syy, sxy = _sums(x, y)
    if sxy == 0:
        raise CommutabilityError("The two procedures show no covariation; a regression cannot be fitted.")
    d = syy - lam * sxx
    b = (d + math.sqrt(d * d + 4 * lam * sxy * sxy)) / (2 * sxy)
    return b, ym - b * xm


def _jackknife_ci(x, y, lam, level=0.95):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    n = x.size
    full = deming_slope(x, y, lam)
    ps = []
    for i in range(n):
        m = np.ones(n, bool)
        m[i] = False
        try:
            bi, ai = deming_slope(x[m], y[m], lam)
        except CommutabilityError:
            continue
        ps.append((n * full[0] - (n - 1) * bi, n * full[1] - (n - 1) * ai))
    if len(ps) < 3:
        return (math.nan, math.nan), (math.nan, math.nan)
    arr = np.asarray(ps)
    t = stats.t.ppf(0.5 + level / 2, len(arr) - 1)
    se = arr.std(axis=0, ddof=1) / math.sqrt(len(arr))
    mean = arr.mean(axis=0)
    return ((mean[0] - t * se[0], mean[0] + t * se[0]),
            (mean[1] - t * se[1], mean[1] + t * se[1]))


def passing_bablok(x, y, level=0.95) -> tuple[float, float, tuple, tuple]:
    """Non-parametric Passing-Bablok regression (Sen-type confidence interval)."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    n = x.size
    sl = []
    for i in range(n - 1):
        dx = x[i + 1:] - x[i]
        dy = y[i + 1:] - y[i]
        ok = dx != 0
        s = dy[ok] / dx[ok]
        sl.extend(s[s != -1].tolist())
    if len(sl) < 3:
        raise CommutabilityError("Too few distinct pairs for a Passing-Bablok fit.")
    s = np.sort(np.asarray(sl))
    N = s.size
    K = int((s < -1).sum())
    b = float(np.median(s)) if N % 2 else float(s[N // 2 - 1 + K] + s[N // 2 + K]) / 2
    if N % 2:
        b = float(s[(N - 1) // 2 + K])
    a = float(np.median(y - b * x))
    z = stats.norm.ppf(0.5 + level / 2)
    c = z * math.sqrt(n * (n - 1) * (2 * n + 5) / 18.0)
    m1 = int(round((N - c) / 2))
    m2 = N - m1 + 1
    lo = float(s[max(m1 + K - 1, 0)])
    hi = float(s[min(m2 + K - 1, N - 1)])
    a_lo = float(np.median(y - hi * x))
    a_hi = float(np.median(y - lo * x))
    return b, a, (lo, hi), (a_lo, a_hi)


def fit_regression(x, y, method: str = "Deming", lam: float = 1.0, level: float = 0.95) -> Fit:
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if x.size != y.size:
        raise CommutabilityError("The two procedures must have the same number of clinical-sample results.")
    if x.size < 5:
        raise CommutabilityError("At least five paired clinical samples are needed; the IFCC recommendation "
                                 "asks for at least 30 covering the measuring interval.")
    if method == "Deming":
        b, a = deming_slope(x, y, lam)
        bci, aci = _jackknife_ci(x, y, lam, level)
    elif method == "Passing-Bablok":
        b, a, bci, aci = passing_bablok(x, y, level)
    elif method == "Ordinary least squares":
        r = stats.linregress(x, y)
        b, a = r.slope, r.intercept
        t = stats.t.ppf(0.5 + level / 2, x.size - 2)
        bci = (b - t * r.stderr, b + t * r.stderr)
        aci = (a - t * r.intercept_stderr, a + t * r.intercept_stderr)
    else:
        raise CommutabilityError(f"Unknown regression method: {method}")
    return Fit(float(b), float(a), method, int(x.size), tuple(bci), tuple(aci), float(lam))


# ---------------------------------------------------------------------------
# Differences and the commutability criterion
# ---------------------------------------------------------------------------

def differences(x, y, fit: Fit, relative: bool = False) -> np.ndarray:
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    d = y - fit.predict(x)
    return 100 * d / fit.predict(x) if relative else d


def prediction_limits(x_clin, y_clin, fit: Fit, x0, level: float = 0.95, relative: bool = False):
    """Prediction interval of the clinical-sample difference at x0."""
    x = np.asarray(x_clin, float)
    d = differences(x, y_clin, fit, relative=False)
    n = x.size
    s = float(np.std(d, ddof=2)) if n > 2 else float(np.std(d, ddof=1))
    xm = x.mean()
    sxx = float(((x - xm) ** 2).sum())
    x0 = np.asarray(x0, float)
    t = stats.t.ppf(0.5 + level / 2, max(n - 2, 1))
    half = t * s * np.sqrt(1 + 1 / n + (x0 - xm) ** 2 / sxx if sxx > 0 else 1 + 1 / n)
    if relative:
        pred = fit.predict(x0)
        with np.errstate(divide="ignore", invalid="ignore"):
            half = 100 * half / pred
    return half, s


def material_difference(fit: Fit, x_rm, y_rm, u_x=None, u_y=None, relative: bool = False) -> dict:
    """Difference of a material from the clinical-sample regression line.

    x_rm, y_rm are the material's mean results on the two procedures. Their
    standard uncertainties propagate into the difference as
    u(D)^2 = u_y^2 + (slope * u_x)^2.
    """
    x_rm = float(x_rm)
    y_rm = float(y_rm)
    pred = float(fit.predict(x_rm))
    d = y_rm - pred
    ux = 0.0 if u_x is None or not np.isfinite(u_x) else float(u_x)
    uy = 0.0 if u_y is None or not np.isfinite(u_y) else float(u_y)
    u_d = math.sqrt(uy ** 2 + (fit.slope * ux) ** 2)
    if relative and pred != 0:
        return {"difference": 100 * d / pred, "u": 100 * u_d / abs(pred), "predicted": pred,
                "measured": y_rm}
    return {"difference": d, "u": u_d, "predicted": pred, "measured": y_rm}


def verdict(d: float, u_d: float, limit: float, level: float = 0.95) -> tuple[str, tuple]:
    """Three-valued outcome from the interval of the material's difference."""
    z = stats.norm.ppf(0.5 + level / 2)
    lo, hi = d - z * u_d, d + z * u_d
    if lo >= -limit and hi <= limit:
        return "Commutable", (lo, hi)
    if lo > limit or hi < -limit:
        return "Non-commutable", (lo, hi)
    return "Inconclusive", (lo, hi)


def assess(clinical: pd.DataFrame, materials: pd.DataFrame, method: str = "Deming", lam: float = 1.0,
           level: float = 0.95, relative: bool = False, criterion: float | None = None) -> dict:
    """Full assessment.

    clinical: columns x, y (one row per clinical sample).
    materials: columns name, x, y and optionally u_x, u_y.
    criterion: half-width of the acceptance interval for the difference, in the
    same units as the difference. When None, the prediction interval of the
    clinical samples at the material's concentration is used.
    """
    c = clinical.dropna(subset=["x", "y"]).astype({"x": float, "y": float})
    if c.empty:
        raise CommutabilityError("No paired clinical-sample results.")
    fit = fit_regression(c["x"], c["y"], method, lam, level)
    d_clin = differences(c["x"], c["y"], fit, relative)
    rows = []
    for _, r in materials.dropna(subset=["x", "y"]).iterrows():
        md = material_difference(fit, r["x"], r["y"], r.get("u_x"), r.get("u_y"), relative)
        half, s_d = prediction_limits(c["x"], c["y"], fit, float(r["x"]), level, relative)
        lim = float(criterion) if criterion is not None else float(np.atleast_1d(half)[0])
        v, ci = verdict(md["difference"], md["u"], lim, level)
        rows.append({
            "Material": r.get("name", "Material"),
            "x (procedure 1)": float(r["x"]), "y (procedure 2)": float(r["y"]),
            "Predicted y": md["predicted"], "Difference": md["difference"], "u(difference)": md["u"],
            f"{level:.0%} CI low": ci[0], f"{level:.0%} CI high": ci[1],
            "Criterion ±": lim, "Outcome": v,
            "Criterion basis": "Analytical performance specification" if criterion is not None
                               else "Prediction interval of the clinical samples",
        })
    return {"fit": fit, "clinical": c.assign(difference=d_clin), "materials": pd.DataFrame(rows),
            "s_difference": float(np.std(differences(c["x"], c["y"], fit), ddof=2)) if len(c) > 2 else math.nan,
            "relative": relative, "level": level}


def demo_data(seed: int = 17) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Computer-generated example: 40 clinical samples and three materials.

    Values are fictitious and demonstrate the interface only.
    """
    rng = np.random.default_rng(seed)
    true = rng.uniform(500, 20000, 40)
    x = true * rng.normal(1, 0.05, 40)
    y = 1.08 * true * rng.normal(1, 0.06, 40)
    clinical = pd.DataFrame({"sample": [f"S{i + 1:02d}" for i in range(40)], "x": x.round(0), "y": y.round(0)})
    mats = []
    for name, t, bias in [("Material A (processed)", 5000, 1.00),
                          ("Material B (lyophilised)", 5000, 1.28),
                          ("Material C (frozen pool)", 12000, 1.03)]:
        mx = t * rng.normal(1, 0.02)
        my = 1.08 * t * bias * rng.normal(1, 0.02)
        mats.append({"name": name, "x": round(mx), "y": round(my),
                     "u_x": round(0.03 * mx), "u_y": round(0.03 * my)})
    return clinical, pd.DataFrame(mats)
