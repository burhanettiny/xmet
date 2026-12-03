"""Module 4 – Limit of detection of qualitative tests and its uncertainty (A3.5.9).

Binomial GLM (probit or logit link on log10 concentration), LoD at a chosen
detection probability with bootstrap confidence intervals, and Monte Carlo
propagation of the uncertainty of the assigned input concentrations (e.g.
values assigned by dPCR), split into a systematic part common to all levels
and a random part per level (dilution).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

MODULE_NAME = "LoD Uncertainty"
LINKS = ("probit", "logit")


def wilson(k, n, level=0.95):
    k = np.asarray(k, float)
    n = np.asarray(n, float)
    z = stats.norm.ppf(0.5 + level / 2)
    p = np.where(n > 0, k / n, np.nan)
    den = 1 + z ** 2 / n
    centre = (p + z ** 2 / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / den
    return np.clip(centre - half, 0, 1), np.clip(centre + half, 0, 1)


def _cdf(eta, link):
    return stats.norm.cdf(eta) if link == "probit" else 1 / (1 + np.exp(-eta))


def _pdf(eta, link):
    if link == "probit":
        return stats.norm.pdf(eta)
    e = np.exp(-np.abs(eta))
    return e / (1 + e) ** 2


def _ppf(q, link):
    return stats.norm.ppf(q) if link == "probit" else math.log(q / (1 - q))


def fit_glm(x, k, n, link="probit", max_iter=100, tol=1e-10):
    """Fit P(detect) = F(a + b·x) by Fisher scoring. Returns dict or None."""
    x = np.asarray(x, float)
    k = np.asarray(k, float)
    n = np.asarray(n, float)
    X = np.column_stack([np.ones_like(x), x])
    p0 = np.clip((k + 0.5) / (n + 1), 1e-3, 1 - 1e-3)
    eta0 = stats.norm.ppf(p0) if link == "probit" else np.log(p0 / (1 - p0))
    beta, *_ = np.linalg.lstsq(X, eta0, rcond=None)
    for _ in range(max_iter):
        eta = X @ beta
        mu = np.clip(_cdf(eta, link), 1e-10, 1 - 1e-10)
        d = _pdf(eta, link)
        w = n * d ** 2 / (mu * (1 - mu))
        z = eta + (k / n - mu) / np.maximum(d, 1e-12)
        XtW = X.T * w
        try:
            new = np.linalg.solve(XtW @ X, XtW @ z)
        except np.linalg.LinAlgError:
            return None
        if np.max(np.abs(new - beta)) < tol:
            beta = new
            break
        beta = new
    eta = X @ beta
    mu = np.clip(_cdf(eta, link), 1e-10, 1 - 1e-10)
    d = _pdf(eta, link)
    w = n * d ** 2 / (mu * (1 - mu))
    try:
        cov = np.linalg.inv((X.T * w) @ X)
    except np.linalg.LinAlgError:
        return None
    if not np.all(np.isfinite(beta)) or beta[1] <= 0:
        return None
    ll = float(np.sum(stats.binom.logpmf(k, n, mu)))
    dev_sat = np.sum(stats.binom.logpmf(k, n, np.clip(k / n, 1e-10, 1 - 1e-10)))
    deviance = 2 * (dev_sat - ll)
    return {"a": beta[0], "b": beta[1], "cov": cov, "loglik": ll, "deviance": float(deviance),
            "df": len(x) - 2, "link": link}


def lod_from_fit(fit, q=0.95):
    return 10 ** ((_ppf(q, fit["link"]) - fit["a"]) / fit["b"])


def lod_delta_ci(fit, q=0.95, level=0.95):
    """Delta-method CI on log10 LoD."""
    a, b, cov = fit["a"], fit["b"], fit["cov"]
    zq = _ppf(q, fit["link"])
    xq = (zq - a) / b
    g = np.array([-1 / b, -(zq - a) / b ** 2])
    se = math.sqrt(g @ cov @ g)
    z = stats.norm.ppf(0.5 + level / 2)
    return 10 ** (xq - z * se), 10 ** (xq + z * se), se


def analyse(df: pd.DataFrame, link="probit", q=0.95, u_sys=0.0, u_rand=0.0, n_mc=2000, seed=7) -> dict:
    """df columns: conc (> 0), n (tested), k (detected).

    u_sys: relative standard uncertainty (%) common to all levels (e.g. of the
    stock value assigned by dPCR); u_rand: independent per-level relative
    uncertainty (%) (e.g. dilution). Returns fit, LoD and three uncertainty
    evaluations: statistical (parametric bootstrap), input concentration
    (Monte Carlo) and combined.
    """
    d = df.dropna(subset=["conc", "n", "k"]).astype({"conc": float, "n": float, "k": float})
    d = d[(d["conc"] > 0) & (d["n"] > 0) & (d["k"] >= 0) & (d["k"] <= d["n"])].sort_values("conc")
    if len(d) < 3:
        return {"error": "At least three concentration levels are needed."}
    x = np.log10(d["conc"].to_numpy())
    k = d["k"].to_numpy()
    n = d["n"].to_numpy()
    fit = fit_glm(x, k, n, link)
    if fit is None:
        return {"error": "The model could not be fitted (no transition between non-detection and detection?)."}
    lod = lod_from_fit(fit, q)
    lo_d, hi_d, se_d = lod_delta_ci(fit, q)
    gof_p = float(stats.chi2.sf(fit["deviance"], fit["df"])) if fit["df"] > 0 else np.nan

    rng = np.random.default_rng(seed)
    p_hat = _cdf(fit["a"] + fit["b"] * x, link)

    def mc(stat: bool, conc: bool):
        out = []
        for _ in range(n_mc):
            kk = rng.binomial(n.astype(int), p_hat) if stat else k
            xx = x.copy()
            if conc:
                if u_sys:
                    xx = xx + np.log10(1 + rng.normal(0, u_sys / 100))
                if u_rand:
                    xx = xx + np.log10(np.clip(1 + rng.normal(0, u_rand / 100, len(xx)), 1e-6, None))
            f = fit_glm(xx, kk, n, link)
            if f is not None:
                out.append(math.log10(lod_from_fit(f, q)))
        return np.array(out)

    res = {"data": d.assign(hit_rate=k / n, wilson_lo=wilson(k, n)[0], wilson_hi=wilson(k, n)[1],
                            fitted=p_hat),
           "fit": fit, "lod": lod, "delta_ci": (lo_d, hi_d), "gof_p": gof_p, "q": q, "link": link}
    evals = {"Statistical (binomial sampling)": mc(True, False)}
    if u_sys or u_rand:
        evals["Input concentration"] = mc(False, True)
        evals["Combined"] = mc(True, True)
    summary = []
    for name, arr in evals.items():
        if len(arr) < 50:
            continue
        summary.append({
            "Evaluation": name, "Successful fits": len(arr),
            "u_rel LoD (%)": 100 * math.log(10) * np.std(arr, ddof=1),
            "95 % interval low": 10 ** np.percentile(arr, 2.5),
            "95 % interval high": 10 ** np.percentile(arr, 97.5),
        })
    res["mc"] = evals
    res["summary"] = pd.DataFrame(summary)
    # EP17-style observed check
    ok = d[(k / n >= q)]
    res["lowest_level_ge_q"] = float(ok["conc"].min()) if len(ok) else np.nan
    return res


def poisson_floor(q=0.95):
    """Copies per reaction below which a perfect assay cannot reach detection probability q."""
    return -math.log(1 - q)


def curve(fit, xs):
    return _cdf(fit["a"] + fit["b"] * np.asarray(xs), fit["link"])


def demo_data(seed=5) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    conc = np.array([1, 2, 4, 8, 16, 32], float)
    n = np.array([24, 24, 24, 24, 24, 24])
    p = stats.norm.cdf(-1.6 + 2.6 * np.log10(conc))
    return pd.DataFrame({"conc": conc, "n": n, "k": rng.binomial(n, p)})
