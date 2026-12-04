"""Metrological calculations used throughout the application.

All functions are pure and vectorised where useful, so they can be unit-tested
independently of the user interface.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats

LN = np.log


# ---------------------------------------------------------------------------
# Ct dispersion -> concentration dispersion
# ---------------------------------------------------------------------------

def cv_from_sd_ct(sd_ct, efficiency=1.0):
    """CV (%) of concentration from the standard deviation of Ct values.

    Assumes log-normally distributed concentrations and a constant
    amplification efficiency E (as a fraction, 1.0 = 100 %):

        sigma_ln = SD_Ct * ln(1 + E)
        CV = sqrt(exp(sigma_ln**2) - 1) * 100

    Returns NaN for missing or negative input.
    """
    sd = np.asarray(sd_ct, dtype=float)
    e = np.asarray(efficiency, dtype=float)
    with np.errstate(invalid="ignore", over="ignore"):
        sigma_ln = sd * np.log1p(e)
        cv = 100.0 * np.sqrt(np.expm1(sigma_ln ** 2))
    cv = np.where((sd < 0) | (e <= 0) | ~np.isfinite(sd) | ~np.isfinite(e), np.nan, cv)
    return cv if cv.ndim else float(cv)


def sd_ct_from_cv(cv_percent, efficiency=1.0):
    """Inverse of :func:`cv_from_sd_ct` – SD of Ct giving a concentration CV (%)."""
    cv = np.asarray(cv_percent, dtype=float) / 100.0
    e = np.asarray(efficiency, dtype=float)
    with np.errstate(invalid="ignore"):
        sd = np.sqrt(np.log1p(cv ** 2)) / np.log1p(e)
    return sd if sd.ndim else float(sd)


def sd_ct_confidence_interval(sd_ct: float, n: float, level: float = 0.95):
    """Chi-square confidence interval for a standard deviation with n-1 d.o.f.

    Returns (lower, upper) or (nan, nan) when it cannot be computed. The
    interval assumes the replicates are independent and normally distributed;
    for nested designs (sites × days × runs) it is an approximation that
    under-states the true uncertainty of the SD.
    """
    try:
        sd_ct = float(sd_ct)
        n = float(n)
    except (TypeError, ValueError):
        return (math.nan, math.nan)
    if not (np.isfinite(sd_ct) and np.isfinite(n)) or n < 2 or sd_ct < 0:
        return (math.nan, math.nan)
    df = n - 1
    alpha = 1 - level
    lo = sd_ct * math.sqrt(df / stats.chi2.ppf(1 - alpha / 2, df))
    hi = sd_ct * math.sqrt(df / stats.chi2.ppf(alpha / 2, df))
    return (lo, hi)


def pooled_sd(sds, ns):
    """Pooled standard deviation sqrt(sum((n_i-1) s_i^2) / sum(n_i-1))."""
    s = np.asarray(sds, dtype=float)
    n = np.asarray(ns, dtype=float)
    ok = np.isfinite(s) & np.isfinite(n) & (n >= 2)
    if not ok.any():
        return math.nan
    df = n[ok] - 1
    return float(np.sqrt(np.sum(df * s[ok] ** 2) / np.sum(df)))


# ---------------------------------------------------------------------------
# LoD harmonisation
# ---------------------------------------------------------------------------

def copies_per_ml_factor(unit: str | None, sample_ul=None, elution_ul=None, template_ul=None):
    """Conversion factor from a copy-based LoD unit to copies/mL of sample.

    Only copy-number units can be converted; biological-activity units
    (TCID50, PFU, CEID50, FFU, CFU) are not interconvertible with copies
    without a common, traceable reference material.

    Returns (factor, explanation). factor is None when no conversion is
    possible.
    """
    u = (unit or "").strip().lower().replace(" ", "")
    if u in {"copies/ml", "cp/ml", "gc/ml"}:
        return 1.0, "Already in copies/mL"
    if u in {"ge/ml"}:
        return 1.0, "Genome equivalents/mL treated as copies/mL"
    if u in {"copies/µl", "copies/ul", "cp/µl"}:
        return 1000.0, "copies/µL of sample × 1000"
    if u in {"copies/reaction", "copies/rxn", "cp/reaction"}:
        try:
            s, e, t = float(sample_ul), float(elution_ul), float(template_ul)
        except (TypeError, ValueError):
            return None, "Volumes (sample, elution, template) needed for conversion"
        if not all(np.isfinite([s, e, t])) or min(s, e, t) <= 0:
            return None, "Volumes (sample, elution, template) needed for conversion"
        factor = (e / t) / (s / 1000.0)
        return factor, (
            f"(elution {e:g} µL / template {t:g} µL) ÷ (sample {s:g} µL / 1000) = {factor:.4g}; "
            "assumes 100 % extraction recovery"
        )
    return None, "Biological-activity unit – not convertible to copies without a common reference material"


# ---------------------------------------------------------------------------
# Analytical performance specifications and traceability-chain budget
# ---------------------------------------------------------------------------

@dataclass
class ChainLevel:
    name: str
    u_percent: float  # relative standard uncertainty contributed at this level


def combine(*u_percent: float) -> float:
    """Root-sum-of-squares combination of relative standard uncertainties."""
    vals = [float(u) for u in u_percent if u is not None and np.isfinite(u)]
    return float(np.sqrt(np.sum(np.square(vals)))) if vals else 0.0


def remaining_budget(aps_percent: float, *u_used: float) -> float:
    """Uncertainty left for the remaining components so that the total ≤ APS.

    Returns NaN when the already allocated components exceed the APS.
    """
    used = combine(*u_used)
    if used > aps_percent:
        return math.nan
    return math.sqrt(aps_percent ** 2 - used ** 2)


def max_reference_uncertainty(aps_percent: float, fraction: float) -> dict:
    """Maximum uncertainty for the higher-order reference (RMP/RM).

    Implements the rule used in the A1.1.4 template: u_ref ≤ fraction × APS.
    """
    u = aps_percent * fraction
    return {"u_ref": u, "U_ref_k2": 2 * u}


def state_of_art_aps(cvs, percentile: float = 50.0) -> float:
    """APS derived from the state of the art (Milan model 3): a percentile of
    the observed between-kit distribution of imprecision."""
    arr = np.asarray(cvs, dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return math.nan
    return float(np.percentile(arr, percentile))


def kit_variance_share(cv_kit: float, cv_eqa: float) -> float:
    """Share (%) of the observed between-laboratory variance explained by the
    kit's own reproducibility: 100 × (CV_kit / CV_EQA)²."""
    if not (cv_kit and cv_eqa) or not np.isfinite(cv_kit) or not np.isfinite(cv_eqa) or cv_eqa <= 0:
        return math.nan
    return 100.0 * (cv_kit / cv_eqa) ** 2


def fold_range(values) -> float:
    """max/min of positive values (e.g. LoD spread across strains)."""
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr) & (arr > 0)]
    if arr.size < 2:
        return math.nan
    return float(arr.max() / arr.min())


def format_result(value: float, U: float, k: float, u_rel: float | None = None) -> str:
    """Write a value with its expanded uncertainty the way a certificate does.

    The uncertainty is rounded to two significant figures and the value to the
    same decimal place, so the pair cannot claim a precision the uncertainty
    does not support (JCGM 100, 7.2.6).
    """
    if not np.isfinite(value) or not np.isfinite(U) or U <= 0:
        return f"{value:,.4g}"
    exp = int(np.floor(np.log10(abs(U)))) - 1          # place of the 2nd significant digit of U
    U_r = round(U, -exp)
    v_r = round(value, -exp)
    dec = max(0, -exp)
    txt = f"{v_r:,.{dec}f} ± {U_r:,.{dec}f} (k = {k:g}"
    if u_rel is not None and np.isfinite(u_rel):
        txt += f"; U_rel = {k * u_rel:.1f} %"
    return txt + ")"
