"""Derived quantities computed from the raw workbook tables."""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..core import metrology as m
from .loader import Dataset

# ---------------------------------------------------------------------------
# Text classification helpers
# ---------------------------------------------------------------------------

BIO_UNITS = {
    "tcid50": "TCID50/mL",
    "ceid50": "CEID50/mL",
    "eid50": "CEID50/mL",
    "ffu": "FFU/mL",
    "pfu": "PFU/mL",
    "cfu": "CFU/mL",
}


def effective_unit(unit, *texts) -> tuple[str, str]:
    """Resolve the LoD unit. When the template unit is 'Other', look for the
    real unit in the material details / notes. Returns (unit, how)."""
    u = (unit or "").strip()
    if u and u.lower() != "other":
        return u, "as entered"
    # search each text in turn (material details before notes) and take the
    # unit that appears first, so that "unit FFU/mL – not comparable with
    # TCID50" resolves to FFU/mL
    for text in texts:
        t = str(text or "").lower()
        hits = []
        for key, label in BIO_UNITS.items():
            mt = re.search(rf"\b{key}\b|{key}/ml", t)
            if mt:
                hits.append((mt.start(), label))
        if hits:
            return min(hits)[1], "parsed from text"
        if re.search(r"genome|copies|cp/", t):
            return "copies (unspecified)", "parsed from text"
    return "Other (unresolved)", "unresolved"


def target_group(text) -> str:
    """Classify an analyte description into a target group."""
    t = str(text or "").lower()
    if "mpox" in t or "mpxv" in t or "monkeypox" in t:
        return "Mpox (MPXV)"
    if "orthopox" in t:
        return "Orthopoxvirus (generic)"
    if "tuberc" in t or "mtb" in t:
        return "M. tuberculosis complex"
    has_a = bool(re.search(r"influenza a\b|flu ?a\b|\binf ?a\b|influenza a[ (/]", t)) or "h5" in t
    has_b = bool(re.search(r"influenza b\b|flu ?b\b|influenza b[ (]|/ ?b\b", t))
    if has_a and has_b:
        return "Influenza A/B"
    if "h5" in t:
        return "Influenza A(H5)"
    if has_a:
        return "Influenza A"
    if has_b:
        return "Influenza B"
    if "influenza" in t:
        return "Influenza (unspecified)"
    return "Other"


SUBTYPES = [
    (r"h5n\d|\(h5|h5 ", "A(H5)"),
    (r"h1n1\s*pdm|pdm09|/2009|swine", "A(H1N1)pdm09"),
    (r"h1n1", "A(H1N1)"),
    (r"h3n2", "A(H3N2)"),
    (r"victoria", "B/Victoria"),
    (r"yamagata", "B/Yamagata"),
]


def subtype(*texts) -> str:
    blob = " ".join(str(t) for t in texts if t).lower()
    for pat, label in SUBTYPES:
        if re.search(pat, blob):
            return label
    return "Not stated"


def short_component(c) -> str:
    c = str(c or "Not specified")
    return {
        "Between-site/reproducibility": "Reproducibility",
        "Within-laboratory": "Within-lab",
    }.get(c, c)


# ---------------------------------------------------------------------------
# Review status
# ---------------------------------------------------------------------------

STATUS_ORDER = [
    "Not started",
    "Inventory checked",
    "IFU extracted (draft)",
    "Re-checked, 2nd reviewer pending",
    "Verified",
]


def review_status(inv: pd.DataFrame, kits_with_data: set, kits_rechecked: set) -> pd.Series:
    def one(row):
        rev = str(row.get("reviewer") or "")
        if "verified" in rev.lower() and "pending" not in rev.lower():
            return "Verified"
        kit = row.get("kit_id")
        if kit in kits_rechecked:
            return "Re-checked, 2nd reviewer pending"
        if kit in kits_with_data or "draft" in rev.lower():
            return "IFU extracted (draft)"
        if rev:
            return "Inventory checked"
        return "Not started"
    return inv.apply(one, axis=1)


# ---------------------------------------------------------------------------
# Main processing
# ---------------------------------------------------------------------------

@dataclass
class Processed:
    inventory: pd.DataFrame
    lod: pd.DataFrame
    precision: pd.DataFrame
    eqa: pd.DataFrame
    verification: pd.DataFrame
    eudamed: pd.DataFrame
    meta: dict
    assumptions: dict
    efficiency: float


def process(ds: Dataset, efficiency_default: float = 1.0) -> Processed:
    inv = ds.inventory.copy()
    kit_lookup = inv.drop_duplicates("kit_id").set_index("kit_id")

    def kit_attr(kits, col):
        return kits.map(lambda k: kit_lookup[col].get(k) if k in kit_lookup.index else None)

    # ---- LoD --------------------------------------------------------------
    lod = ds.analytical.copy()
    if not lod.empty:
        lod["manufacturer"] = kit_attr(lod["kit_id"], "manufacturer")
        lod["product"] = kit_attr(lod["kit_id"], "product")
        lod["platform"] = kit_attr(lod["kit_id"], "platform")
        lod["kit_pathogen"] = kit_attr(lod["kit_id"], "pathogen")
        lod["kit_label"] = lod.apply(_kit_label, axis=1)
        lod["target_group"] = lod["target"].map(target_group)
        lod["subtype"] = [subtype(a, b) for a, b in zip(lod["target"], lod["material_details"])]
        eff = [effective_unit(u, d, n) for u, d, n in zip(lod["lod_unit"], lod["material_details"], lod["notes"])]
        lod["unit_eff"] = [e[0] for e in eff]
        lod["unit_how"] = [e[1] for e in eff]
        factors, sources = [], []
        for _, r in lod.iterrows():
            if pd.notna(r.get("conv_factor")):
                factors.append(float(r["conv_factor"]))
                sources.append("Entered in workbook")
                continue
            f, why = m.copies_per_ml_factor(r["unit_eff"], r.get("sample_ul"), r.get("elution_ul"),
                                            r.get("template_ul"))
            factors.append(f if f is not None else np.nan)
            sources.append(("Derived: " + why) if f is not None else why)
        lod["conv_factor_used"] = factors
        lod["conv_source"] = sources
        lod["lod_cpml"] = lod["lod_value"] * lod["conv_factor_used"]
        with np.errstate(divide="ignore", invalid="ignore"):
            lod["log10_lod"] = np.where(lod["lod_value"] > 0, np.log10(lod["lod_value"]), np.nan)
            lod["log10_lod_cpml"] = np.where(lod["lod_cpml"] > 0, np.log10(lod["lod_cpml"]), np.nan)
    else:
        for c in ["manufacturer", "product", "platform", "kit_pathogen", "kit_label", "target_group", "subtype",
                  "unit_eff", "unit_how", "conv_factor_used", "conv_source", "lod_cpml", "log10_lod",
                  "log10_lod_cpml"]:
            lod[c] = pd.Series(dtype=object)

    # ---- Precision --------------------------------------------------------
    prec = ds.precision.copy()
    if not prec.empty:
        prec["manufacturer"] = kit_attr(prec["kit_id"], "manufacturer")
        prec["product"] = kit_attr(prec["kit_id"], "product")
        prec["platform"] = kit_attr(prec["kit_id"], "platform")
        prec["kit_label"] = prec.apply(_kit_label, axis=1)
        prec["target_group"] = prec["target"].map(target_group)
        prec["component_short"] = prec["component"].map(short_component)
        prec["efficiency_used"] = prec["efficiency"].where(prec["efficiency"].notna(), efficiency_default)
        prec["cv_calc"] = m.cv_from_sd_ct(prec["sd_ct"], prec["efficiency_used"])
        prec["cv_used"] = prec["cv_reported"].where(prec["cv_reported"].notna(), prec["cv_calc"])
        prec["cv_source"] = np.where(prec["cv_reported"].notna(), "Reported in IFU",
                                     np.where(prec["cv_calc"].notna(), "Calculated from SD Ct", "Not available"))
        ci = [m.sd_ct_confidence_interval(s, n) for s, n in zip(prec["sd_ct"], prec["n"])]
        prec["sd_ct_lo"] = [c[0] for c in ci]
        prec["sd_ct_hi"] = [c[1] for c in ci]
        prec["cv_lo"] = m.cv_from_sd_ct(prec["sd_ct_lo"], prec["efficiency_used"])
        prec["cv_hi"] = m.cv_from_sd_ct(prec["sd_ct_hi"], prec["efficiency_used"])
        prec["level_class"] = prec["level"].map(_level_class)
    else:
        for c in ["manufacturer", "product", "platform", "kit_label", "target_group", "component_short",
                  "efficiency_used", "cv_calc", "cv_used", "cv_source", "sd_ct_lo", "sd_ct_hi", "cv_lo",
                  "cv_hi", "level_class"]:
            prec[c] = pd.Series(dtype=object)

    # ---- EQA --------------------------------------------------------------
    eqa = ds.eqa.copy()
    if not eqa.empty:
        eqa["efficiency_used"] = eqa["efficiency"].where(eqa["efficiency"].notna(), efficiency_default)
        eqa["cv_calc"] = m.cv_from_sd_ct(eqa["robust_sd_ct"], eqa["efficiency_used"])
    else:
        eqa["efficiency_used"] = pd.Series(dtype=float)
        eqa["cv_calc"] = pd.Series(dtype=float)

    # ---- Inventory status -------------------------------------------------
    kits_with_data = set(lod["kit_id"].dropna()) | set(prec["kit_id"].dropna())
    ver = ds.verification.copy()
    rechecked = set(ver.loc[ver["result"].astype(str).str.lower().str.startswith("confirm"), "kit_id"].dropna())
    if not inv.empty:
        inv["status"] = review_status(inv, kits_with_data, rechecked)
        inv["has_lod"] = inv["kit_id"].isin(set(lod["kit_id"].dropna()))
        inv["has_precision"] = inv["kit_id"].isin(set(prec["kit_id"].dropna()))
        inv["family"] = inv["kit_id"].astype(str).str.extract(r"^([A-Za-z]+)")[0].str.upper()
    else:
        inv["status"] = pd.Series(dtype=object)

    # ---- EUDAMED ----------------------------------------------------------
    eud = ds.eudamed.copy()
    if not eud.empty:
        eud["in_scope"] = eud["in_scope"].fillna("Not classified")
        eud["linked"] = eud["kit_id"].notna()
        eud["tr_manufacturer"] = eud["srn"].astype(str).str.upper().str.startswith("TR-")

    return Processed(inv, lod, prec, eqa, ver, eud, ds.meta, ds.assumptions, efficiency_default)


def _kit_label(r) -> str:
    man = r.get("manufacturer")
    if man is None or (isinstance(man, float) and np.isnan(man)):
        return str(r.get("kit_id"))
    man = re.sub(r"\b(co\.,? ?ltd\.?|ltd\.?|gmbh|inc\.?|s\.?a\.?|a\.ş\.|pty\.?|limited|corporation)\b", "",
                 str(man), flags=re.I)
    man = re.sub(r"[ ,.]+$", "", man).strip()
    if len(man) > 28:
        man = man[:26] + "…"
    return f"{r.get('kit_id')} · {man}"


def _level_class(level) -> str:
    t = str(level or "").lower()
    if "low" in t or "1–2" in t or "1-2" in t or re.search(r"\b1\s*[×x]\s*lod", t):
        return "Low (≈1–2× LoD)"
    if "moderate" in t or "3–5" in t or "3×" in t or "5×" in t or "3x" in t or "5x" in t:
        return "Moderate (≈3–5× LoD)"
    if "high" in t:
        return "High"
    return "Other / not stated"


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------

def pathogen_summary(p: Processed) -> pd.DataFrame:
    """Per target group: kits, LoD entries by unit family, CV statistics."""
    groups = sorted(set(p.lod.get("target_group", pd.Series(dtype=str)).dropna())
                    | set(p.precision.get("target_group", pd.Series(dtype=str)).dropna()))
    rows = []
    for g in groups:
        L = p.lod[p.lod["target_group"] == g]
        P = p.precision[(p.precision["target_group"] == g) & p.precision["cv_used"].notna()]
        tc = L[L["unit_eff"] == "TCID50/mL"]["lod_value"]
        cp = L["lod_cpml"].dropna()
        rows.append({
            "Target group": g,
            "Kits": int(pd.concat([L["kit_id"], P["kit_id"]]).nunique()),
            "LoD entries": len(L),
            "LoD TCID50/mL – min": tc.min() if len(tc) else np.nan,
            "LoD TCID50/mL – median": tc.median() if len(tc) else np.nan,
            "LoD TCID50/mL – max": tc.max() if len(tc) else np.nan,
            "LoD copies/mL – n": len(cp),
            "LoD copies/mL – median": cp.median() if len(cp) else np.nan,
            "Precision entries": len(P),
            "CV % – min": P["cv_used"].min() if len(P) else np.nan,
            "CV % – median": P["cv_used"].median() if len(P) else np.nan,
            "CV % – max": P["cv_used"].max() if len(P) else np.nan,
        })
    return pd.DataFrame(rows)


def strain_spread(lod: pd.DataFrame) -> pd.DataFrame:
    """Within-kit LoD spread across strains (same target/analyte, same unit).

    Grouping by the analyte text (not the broader target group) keeps
    subtype-specific targets of one kit – e.g. separate H1N1 and H3N2
    channels – apart."""
    if lod.empty:
        return pd.DataFrame()
    rows = []
    for (kit, _tgt, grp, unit), d in lod.groupby(["kit_label", "target", "target_group", "unit_eff"]):
        if len(d) < 2:
            continue
        lo = d.loc[d["lod_value"].idxmin()]
        hi = d.loc[d["lod_value"].idxmax()]
        rows.append({
            "Kit": kit, "Target group": grp, "Target / analyte": _tgt, "Unit": unit, "Strains": len(d),
            "Lowest LoD": lo["lod_value"], "Strain (lowest)": _strain_name(lo["material_details"]),
            "Highest LoD": hi["lod_value"], "Strain (highest)": _strain_name(hi["material_details"]),
            "Fold range": m.fold_range(d["lod_value"]),
        })
    return pd.DataFrame(rows).sort_values("Fold range", ascending=False, ignore_index=True)


def _strain_name(text) -> str:
    t = str(text or "")
    return re.split(r"[;,]", t)[0].strip()[:45]


def precision_by_kit(prec: pd.DataFrame) -> pd.DataFrame:
    """Pooled SD Ct (and CV) per kit × target group × component."""
    if prec.empty:
        return pd.DataFrame()
    rows = []
    for (kit, grp, comp), d in prec.groupby(["kit_label", "target_group", "component_short"]):
        d2 = d[d["sd_ct"].notna()]
        sd = m.pooled_sd(d2["sd_ct"], d2["n"]) if len(d2) else np.nan
        e = d["efficiency_used"].dropna()
        eff = float(e.iloc[0]) if len(e) else 1.0
        rows.append({
            "Kit": kit, "Target group": grp, "Component": comp, "Levels": len(d),
            "Total n": d["n"].sum(min_count=1),
            "Pooled SD Ct": sd,
            "CV % (pooled)": m.cv_from_sd_ct(sd, eff) if np.isfinite(sd) else d["cv_used"].median(),
            "CV % range": _rng(d["cv_used"]),
        })
    return pd.DataFrame(rows)


def _rng(s) -> str:
    s = pd.Series(s).dropna()
    if s.empty:
        return "–"
    return f"{s.min():.0f}–{s.max():.0f}" if len(s) > 1 else f"{s.iloc[0]:.0f}"
