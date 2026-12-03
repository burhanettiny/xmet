"""Module 2 – Multi-criteria selection of alternative NAAT technologies (A3.5.8).

Transparent, reproducible scoring: several raters score each candidate on
anchored 1–5 scales; scores are aggregated, weighted and tested for
robustness against the choice of weights and for agreement between raters.
"""

from __future__ import annotations

import io

import numpy as np
import pandas as pd
from scipy import stats

MODULE_NAME = "altNAAT Selector"

CRITERIA = pd.DataFrame([
    ("sensitivity", "Analytical sensitivity", 15,
     "1 = LoD >10⁴ copies/mL · 3 = ~10³ · 5 = ≤10² copies/mL (or equivalent)"),
    ("quantitative", "Quantitative / calibratable output", 15,
     "1 = binary only · 3 = semi-quantitative signal (Ct/time-to-positive) · 5 = quantitative on a continuous, calibratable scale"),
    ("availability", "Reagent & instrument access for XMET", 15,
     "1 = not obtainable · 3 = obtainable with conditions/cost · 5 = supplier committed, within budget"),
    ("principle", "Distinct amplification/detection principle", 10,
     "1 = conventional PCR variant · 3 = isothermal amplification · 5 = fundamentally different (e.g. CRISPR, sequencing, amplification-free)"),
    ("targets", "Relevant targets available (influenza incl. H5, mpox, TB)", 10,
     "1 = none · 3 = one model pathogen · 5 = all model pathogens"),
    ("readiness", "Technology readiness / regulatory status", 10,
     "1 = research prototype · 3 = RUO product · 5 = CE-IVD/IVDR or FDA-cleared"),
    ("time", "Time to result", 10, "1 = >2 h · 3 = 30–60 min · 5 = <15 min"),
    ("multiplex", "Multiplexing", 5, "1 = single target · 3 = 2–3 targets · 5 = ≥4 targets incl. internal control"),
    ("sampleprep", "Integrated sample preparation", 10,
     "1 = separate extraction required · 3 = simplified/direct lysis · 5 = sample-to-answer"),
], columns=["key", "Criterion", "Weight", "Scale anchors"])

CANDIDATES = pd.DataFrame({
    "Candidate": ["Optolane LOAA", "DNAe LiDia-SEQ", "ExGen Dx EXPAR", "SHARD Dx", "Turtle Tech"],
    "Principle / notes": ["", "", "", "", ""],
})

SCORE_MIN, SCORE_MAX = 1, 5


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def empty_matrix(candidates: list[str], criteria: list[str]) -> pd.DataFrame:
    return pd.DataFrame(np.nan, index=pd.Index(candidates, name="Candidate"), columns=criteria, dtype=float)


def aggregate(scores: dict[str, pd.DataFrame], method: str = "median") -> pd.DataFrame:
    """Combine rater matrices (candidate × criterion) into one matrix."""
    mats = [m.astype(float) for m in scores.values() if m is not None and m.notna().any().any()]
    if not mats:
        raise ValueError("No scores entered.")
    stack = np.stack([m.reindex_like(mats[0]).to_numpy() for m in mats])
    with np.errstate(all="ignore"):
        agg = np.nanmedian(stack, axis=0) if method == "median" else np.nanmean(stack, axis=0)
    return pd.DataFrame(agg, index=mats[0].index, columns=mats[0].columns)


def weighted_scores(matrix: pd.DataFrame, weights: pd.Series) -> pd.DataFrame:
    """Weighted total on 0–100 (score 1 → 0, score 5 → 100).

    Missing scores are left out and the weights of the remaining criteria are
    re-normalised; completeness (share of weight actually scored) is reported.
    """
    w = weights.reindex(matrix.columns).astype(float).fillna(0)
    norm = (matrix - SCORE_MIN) / (SCORE_MAX - SCORE_MIN)
    avail = norm.notna()
    wsum = (avail * w).sum(axis=1)
    total = (norm.fillna(0) * w).sum(axis=1) / wsum.replace(0, np.nan) * 100
    contrib = norm.fillna(0).mul(w, axis=1).div(w.sum()) * 100
    out = pd.DataFrame({"Score (0–100)": total, "Completeness (%)": 100 * wsum / w.sum()})
    out = pd.concat([out, contrib.add_prefix("Δ ")], axis=1)
    out["Rank"] = out["Score (0–100)"].rank(ascending=False, method="min").astype("Int64")
    return out.sort_values("Score (0–100)", ascending=False)


def rank_stability(matrix: pd.DataFrame, weights: pd.Series, n: int = 5000, concentration: float = 20.0,
                   seed: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monte Carlo robustness of the ranking to the choice of weights.

    Weights are drawn from a Dirichlet distribution centred on the chosen
    weights; ``concentration`` controls how far they may move (lower = more
    uncertainty about the weights). Returns (summary, rank-probability matrix).
    """
    rng = np.random.default_rng(seed)
    w = weights.reindex(matrix.columns).astype(float).fillna(0).to_numpy()
    w = w / w.sum()
    alpha = np.maximum(w * concentration, 1e-3)
    draws = rng.dirichlet(alpha, size=n)
    norm = ((matrix - SCORE_MIN) / (SCORE_MAX - SCORE_MIN)).to_numpy()
    avail = ~np.isnan(norm)
    filled = np.nan_to_num(norm)
    totals = (draws @ filled.T) / np.maximum(draws @ avail.T, 1e-12)  # n × candidates
    ranks = (-totals).argsort(axis=1).argsort(axis=1) + 1
    k = matrix.shape[0]
    prob = pd.DataFrame([[np.mean(ranks[:, i] == r) for r in range(1, k + 1)] for i in range(k)],
                        index=matrix.index, columns=[f"Rank {r}" for r in range(1, k + 1)])
    summary = pd.DataFrame({
        "P(rank 1) %": 100 * prob["Rank 1"],
        "P(top 2) %": 100 * prob.iloc[:, :2].sum(axis=1),
        "Mean rank": (prob * np.arange(1, k + 1)).sum(axis=1),
        "Score 5th pct": np.percentile(totals, 5, axis=0) * 100,
        "Score 95th pct": np.percentile(totals, 95, axis=0) * 100,
    }, index=matrix.index).sort_values("Mean rank")
    return summary, prob.loc[summary.index]


def kendall_w(rankings: pd.DataFrame) -> dict:
    """Kendall's coefficient of concordance with tie correction.

    rankings: raters (rows) × candidates (columns), ranks 1..k.
    """
    r = rankings.dropna(axis=1, how="any").to_numpy(dtype=float)
    m, k = r.shape
    if m < 2 or k < 2:
        return {"W": np.nan, "chi2": np.nan, "df": k - 1, "p": np.nan, "raters": m, "candidates": k}
    R = r.sum(axis=0)
    S = ((R - R.mean()) ** 2).sum()
    T = 0.0
    for row in r:
        _, counts = np.unique(row, return_counts=True)
        T += (counts ** 3 - counts).sum()
    W = 12 * S / (m ** 2 * (k ** 3 - k) - m * T)
    chi2 = m * (k - 1) * W
    p = stats.chi2.sf(chi2, k - 1)
    return {"W": float(W), "chi2": float(chi2), "df": k - 1, "p": float(p), "raters": m, "candidates": k}


def rater_rankings(scores: dict[str, pd.DataFrame], weights: pd.Series) -> pd.DataFrame:
    rows = {}
    for rater, mat in scores.items():
        if mat is None or mat.isna().all().all():
            continue
        ws = weighted_scores(mat.astype(float), weights)["Score (0–100)"]
        rows[rater] = ws.rank(ascending=False, method="average")
    return pd.DataFrame(rows).T


def disagreement(scores: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Per candidate × criterion: range of rater scores (flag ≥ 2 points)."""
    mats = [m.astype(float) for m in scores.values() if m is not None and m.notna().any().any()]
    if len(mats) < 2:
        return pd.DataFrame()
    stack = np.stack([m.reindex_like(mats[0]).to_numpy() for m in mats])
    with np.errstate(all="ignore"):
        rng = np.nanmax(stack, axis=0) - np.nanmin(stack, axis=0)
    df = pd.DataFrame(rng, index=mats[0].index, columns=mats[0].columns)
    long = df.stack().rename("Range").reset_index()
    long.columns = ["Candidate", "Criterion", "Range"]
    return long[long["Range"] >= 2].sort_values("Range", ascending=False, ignore_index=True)


# ---------------------------------------------------------------------------
# Rater forms (Excel)
# ---------------------------------------------------------------------------

def rater_template(criteria: pd.DataFrame, candidates: pd.DataFrame, rater: str = "") -> bytes:
    """Excel form a partner can fill offline and send back."""
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = "Scores"
    ws["A1"] = "XMET A3.5.8 – altNAAT candidate scoring form"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = "Rater (name, institute):"
    ws["B2"] = rater
    ws["B2"].fill = PatternFill("solid", fgColor="FFF5CC")
    ws["A3"] = "Score each cell 1–5 (see anchors in the Criteria sheet or the cell comments). Leave blank if unknown."
    ws["A3"].font = Font(italic=True, color="52514E")
    hdr = 5
    ws.cell(hdr, 1, "Candidate").font = Font(bold=True, color="FFFFFF")
    ws.cell(hdr, 1).fill = PatternFill("solid", fgColor="1C5CAB")
    for j, (_, c) in enumerate(criteria.iterrows(), start=2):
        cell = ws.cell(hdr, j, c["Criterion"])
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1C5CAB")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.comment = Comment(c["Scale anchors"], "XMET")
        ws.column_dimensions[cell.column_letter].width = 18
    ws.row_dimensions[hdr].height = 60
    ws.column_dimensions["A"].width = 28
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True,
                        showErrorMessage=True, errorTitle="Score 1–5", error="Enter a whole number from 1 to 5.")
    ws.add_data_validation(dv)
    for i, name in enumerate(candidates["Candidate"], start=hdr + 1):
        ws.cell(i, 1, name)
        for j in range(2, len(criteria) + 2):
            cell = ws.cell(i, j)
            cell.fill = PatternFill("solid", fgColor="FFF5CC")
            dv.add(cell)
    ws2 = wb.create_sheet("Criteria")
    ws2.append(["Key", "Criterion", "Proposed weight", "Scale anchors"])
    for _, c in criteria.iterrows():
        ws2.append([c["key"], c["Criterion"], c["Weight"], c["Scale anchors"]])
    for col, w in zip("ABCD", (14, 40, 16, 100)):
        ws2.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def read_rater_form(data: bytes, criteria: pd.DataFrame) -> tuple[str, pd.DataFrame]:
    """Parse a returned rater form. Columns are matched by criterion name."""
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    ws = wb["Scores"] if "Scores" in wb.sheetnames else wb.active
    rater = str(ws["B2"].value or "").strip()
    hdr = None
    for r in range(1, 15):
        if str(ws.cell(r, 1).value or "").strip().lower() == "candidate":
            hdr = r
            break
    if hdr is None:
        raise ValueError("Header row with 'Candidate' not found.")
    name_to_key = {str(n).strip().lower(): n for n in criteria["Criterion"]}
    cols = {}
    for j in range(2, ws.max_column + 1):
        h = str(ws.cell(hdr, j).value or "").strip().lower()
        if h in name_to_key:
            cols[j] = name_to_key[h]
    rows = {}
    for i in range(hdr + 1, ws.max_row + 1):
        cand = ws.cell(i, 1).value
        if not cand:
            continue
        vals = {}
        for j, crit in cols.items():
            v = ws.cell(i, j).value
            try:
                v = float(v)
                vals[crit] = v if SCORE_MIN <= v <= SCORE_MAX else np.nan
            except (TypeError, ValueError):
                vals[crit] = np.nan
        rows[str(cand).strip()] = vals
    mat = pd.DataFrame.from_dict(rows, orient="index").reindex(columns=list(criteria["Criterion"]))
    mat.index.name = "Candidate"
    return rater or "Unnamed rater", mat


def demo_scores(seed: int = 3) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Synthetic example (fictitious technologies A–E, four raters)."""
    rng = np.random.default_rng(seed)
    cands = pd.DataFrame({"Candidate": [f"Technology {c}" for c in "ABCDE"],
                          "Principle / notes": ["Chip-based real-time PCR", "Amplification-free sequencing",
                                                "Isothermal (EXPAR-like)", "CRISPR-Cas detection",
                                                "Isothermal (LAMP-like)"]})
    true = rng.integers(2, 6, size=(5, len(CRITERIA))).astype(float)
    true[0, 3] = 1
    true[1, 3] = 5
    raters = {}
    for r in ["Rater 1 (NMI-A)", "Rater 2 (NMI-B)", "Rater 3 (NMI-C)", "Rater 4 (NMI-D)"]:
        noise = rng.choice([-1, 0, 0, 0, 1], size=true.shape)
        mat = np.clip(true + noise, 1, 5)
        mat[rng.random(mat.shape) < 0.05] = np.nan
        raters[r] = pd.DataFrame(mat, index=pd.Index(cands["Candidate"], name="Candidate"),
                                 columns=list(CRITERIA["Criterion"]))
    return cands, raters
