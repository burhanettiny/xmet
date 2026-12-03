"""Reading the XMET A1.1.4 IFU review workbook.

The workbook is the data-collection template agreed in A1.1.4. Formula cells
(look-ups and derived columns) are *not* trusted: their cached values are often
missing when a file was written by a script, so every derived quantity is
recomputed in :mod:`xmet_wb.ifu.processing`. Simple arithmetic typed into input
cells (e.g. ``=69/0.295``) is evaluated safely.
"""

from __future__ import annotations

import ast
import io
import os
import operator
import re
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import openpyxl
import pandas as pd

# canonical name -> header prefix (case-insensitive) in the template
COLUMNS = {
    "inventory": {
        "kit_id": "kit id",
        "pathogen": "pathogen",
        "manufacturer": "manufacturer",
        "country": "country",
        "product": "product name",
        "catalogue": "catalogue",
        "platform": "platform type",
        "regulatory": "regulatory status",
        "uts": "registered in türkiye",
        "targets": "target(s)",
        "specimens": "specimen types",
        "output_type": "output type",
        "ifu_version": "ifu version",
        "ifu_source": "ifu source",
        "ifu_url": "ifu url",
        "reviewer": "reviewer",
        "review_date": "review date",
        "notes": "notes",
        "ifu_region": "ifu region",
    },
    "analytical": {
        "kit_id": "kit id",
        "target": "target / analyte",
        "extraction": "recommended extraction",
        "sample_ul": "sample input volume",
        "elution_ul": "elution volume",
        "template_ul": "template volume",
        "internal_control": "internal / process control",
        "ct_cutoff": "ct cut-off",
        "lod_value": "lod value",
        "lod_unit": "lod unit",
        "lod_criterion": "lod criterion",
        "lod_material": "lod test material",
        "material_details": "material details",
        "conv_factor": "conversion factor",
        "traceability": "calibrator / control traceability",
        "inclusivity": "inclusivity",
        "cross_reactivity": "cross-reactivity",
        "clin_sens": "clinical sensitivity",
        "clin_spec": "clinical specificity",
        "clin_n": "clinical study n",
        "notes": "notes",
        "output_scale": "output scale",
    },
    "precision": {
        "kit_id": "kit id",
        "target": "target / analyte",
        "component": "precision component",
        "level": "sample / level",
        "nominal_conc": "nominal concentration",
        "conc_unit": "concentration unit",
        "n": "n (replicates)",
        "mean_ct": "mean ct",
        "sd_ct": "sd ct",
        "efficiency": "amplification efficiency",
        "cv_reported": "reported cv",
        "design": "study design",
        "notes": "notes",
    },
    "eqa": {
        "eqa_id": "eqa id",
        "provider": "provider",
        "scheme": "scheme",
        "round": "round",
        "sample_code": "sample code",
        "pathogen": "pathogen",
        "material": "target / strain",
        "assigned": "assigned",
        "unit": "unit",
        "kit_id": "kit id",
        "group": "kit / platform group",
        "n": "n results",
        "median_ct": "median ct",
        "robust_sd_ct": "robust sd ct",
        "ct_range": "ct range",
        "efficiency": "amplification efficiency",
        "pct_correct": "% correct",
        "source": "source",
        "notes": "notes",
    },
    "verification": {
        "kit_id": "kit id",
        "product": "product",
        "ifu_checked": "ifu checked",
        "items": "items re-checked",
        "result": "result",
        "corrections": "corrections made",
        "open_points": "remaining open points",
        "date": "date",
    },
    "eudamed": {
        "no": "no.",
        "category": "category",
        "in_scope": "in scope",
        "manufacturer": "manufacturer (as in eudamed)",
        "srn": "manufacturer srn",
        "device": "device name",
        "risk_class": "risk class",
        "legislation": "legislation",
        "first_market": "first on market",
        "basic_udi": "basic udi-di",
        "n_udi": "no. of udi-dis",
        "references": "reference",
        "emdn_extra": "additional emdn",
        "auth_rep": "authorised representative",
        "kit_id": "inventory kit id",
        "notes": "notes",
    },
}

SHEET_NAMES = {
    "readme": "README",
    "inventory": "1_Kit_inventory",
    "analytical": "2_Analytical",
    "precision": "3_Precision",
    "summary": "4_Summary",
    "eudamed": "5_EUDAMED",
    "eqa": "6_EQA",
    "verification": "7_Verification_log",
    "lists": "Lists",
}

REQUIRED = ("inventory", "analytical", "precision")


class WorkbookError(ValueError):
    """Raised when the uploaded file is not a usable A1.1.4 workbook."""


# ---------------------------------------------------------------------------
# Safe evaluation of arithmetic typed into cells
# ---------------------------------------------------------------------------

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_arith(expr: str):
    """Evaluate a numeric expression such as ``69/0.295`` without eval()."""
    expr = expr.replace("^", "**")
    if len(expr) > 80 or not re.fullmatch(r"[0-9eE+\-*/(). ]+", expr):
        return None

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError("unsupported")

    try:
        return float(ev(ast.parse(expr, mode="eval")))
    except Exception:  # noqa: BLE001 – any failure means "not evaluable"
        return None


def _cell_value(formula_value, cached_value):
    if isinstance(formula_value, str) and formula_value.startswith("="):
        arith = _safe_arith(formula_value[1:])
        if arith is not None:
            return arith
        return cached_value  # may be None when no cached value exists
    return formula_value


# ---------------------------------------------------------------------------
# Sheet readers
# ---------------------------------------------------------------------------

def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def _map_headers(headers: list, mapping: dict) -> dict:
    """Return {column index: canonical name} by matching header prefixes."""
    out, used = {}, set()
    norm = [_norm(h) for h in headers]
    for canon, prefix in mapping.items():
        for i, h in enumerate(norm):
            if i in used:
                continue
            if h.startswith(prefix):
                out[i] = canon
                used.add(i)
                break
    return out


def _read_table(ws_f, ws_v, kind: str, header_row: int = 1, first: int | None = None,
                last: int | None = None) -> pd.DataFrame:
    headers = [c.value for c in ws_f[header_row]]
    colmap = _map_headers(headers, COLUMNS[kind])
    rows = []
    start = first or header_row + 1
    end = last or ws_f.max_row
    for r in range(start, end + 1):
        rec = {"_row": r}
        any_val = False
        for i, canon in colmap.items():
            fv = ws_f.cell(row=r, column=i + 1).value
            cv = ws_v.cell(row=r, column=i + 1).value if ws_v is not None else None
            v = _cell_value(fv, cv)
            if isinstance(v, str):
                v = v.strip()
                if v == "":
                    v = None
            if v is not None:
                any_val = True
            rec[canon] = v
        if any_val:
            rows.append(rec)
    df = pd.DataFrame(rows, columns=["_row", *COLUMNS[kind].keys()])
    return df


def _read_eudamed(ws_f, ws_v) -> pd.DataFrame:
    """The EUDAMED sheet holds several search blocks, each with its own header
    row, followed by summary text. Data rows are those with a numeric 'No.'."""
    frames = []
    block = 0
    description = None
    header_rows = [r for r in range(1, ws_f.max_row + 1) if _norm(ws_f.cell(r, 1).value) == "no."]
    for k, hr in enumerate(header_rows):
        block = k + 1
        nxt = header_rows[k + 1] if k + 1 < len(header_rows) else ws_f.max_row + 1
        # description: text line(s) just above the header, or the first summary line after
        description = None
        for r in range(hr - 1, max(hr - 4, 0), -1):
            v = ws_f.cell(r, 1).value
            if isinstance(v, str) and len(v) > 20:
                description = v
                break
        df = _read_table(ws_f, ws_v, "eudamed", header_row=hr, first=hr + 1, last=nxt - 1)
        df = df[pd.to_numeric(df["no"], errors="coerce").notna()].copy()
        if description is None:
            for r in range(hr + 1, nxt):
                v = ws_f.cell(r, 1).value
                if isinstance(v, str) and v.lower().startswith("summary"):
                    description = v
                    break
        df["search_block"] = block
        df["search_label"] = _search_label(description, block)
        df["search_description"] = description
        frames.append(df)
    if not frames:
        return pd.DataFrame(columns=["_row", *COLUMNS["eudamed"].keys(), "search_block", "search_label"])
    return pd.concat(frames, ignore_index=True)


def _search_label(text: str | None, block: int) -> str:
    if not text:
        return f"Search {block}"
    emdn = re.search(r"W\d{8,12}", text)
    date = re.search(r"\d{1,2}/\d{1,2}/\d{4}", text)
    if "searched by name" in text.lower() or "name search" in text.lower():
        m = re.search(r":\s*([^;(]+?),?\s+searched", text)
        lab = f"Name search: {m.group(1).strip().rstrip(',')}" if m else "Name search"
    elif emdn:
        lab = f"EMDN {emdn.group(0)}"
    else:
        lab = f"Search {block}"
    return f"{block}. {lab}" + (f" ({date.group(0)})" if date else "")


def _read_readme(ws) -> dict:
    lines = [str(c.value) for c in ws["A"] if c.value]
    meta = {"title": lines[0] if lines else "", "lines": lines}
    for ln in lines:
        m = re.search(r"[Tt]emplate version\s*([\w.]+)", ln)
        if m:
            meta["template_version"] = m.group(1).rstrip(".,")
        m = re.search(r"Due:\s*([^.)]+\))", ln) or re.search(r"Due:\s*([^.]+)", ln)
        if m and "due" not in meta:
            meta["due"] = m.group(1).strip()
        if ln.lower().startswith("scope:"):
            meta["scope"] = ln.split(":", 1)[1].strip()
    return meta


def _read_summary_assumptions(ws_f) -> dict:
    """Pick up the editable assumptions of the 4_Summary block, if present."""
    out = {}
    keys = {
        "proposed analytical performance specification": "aps",
        "fraction of aps allocated": "fraction",
        "xmet protocol target": "protocol_U",
        "pathogen for derivation": "pathogen",
    }
    for r in range(1, ws_f.max_row + 1):
        label = _norm(ws_f.cell(r, 1).value)
        for k, name in keys.items():
            if label.startswith(k) and name not in out:
                v = ws_f.cell(r, 2).value
                if isinstance(v, str) and v.startswith("="):
                    v = _safe_arith(v[1:])
                out[name] = v
    return out


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

@dataclass
class Dataset:
    inventory: pd.DataFrame
    analytical: pd.DataFrame
    precision: pd.DataFrame
    eqa: pd.DataFrame
    verification: pd.DataFrame
    eudamed: pd.DataFrame
    meta: dict = field(default_factory=dict)
    assumptions: dict = field(default_factory=dict)


def load_workbook(source, filename: str | None = None) -> Dataset:
    """Load an A1.1.4 workbook from a path, bytes or a file-like object."""
    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
    elif hasattr(source, "read"):
        data = source.read()
    else:
        with open(source, "rb") as fh:
            data = fh.read()
        filename = filename or os.path.basename(str(source))
    try:
        wb_f = openpyxl.load_workbook(io.BytesIO(data), data_only=False)
        wb_v = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise WorkbookError(f"The file could not be opened as an Excel workbook ({exc}).") from exc

    missing = [SHEET_NAMES[k] for k in REQUIRED if SHEET_NAMES[k] not in wb_f.sheetnames]
    if missing:
        raise WorkbookError(
            "This does not look like an A1.1.4 IFU review workbook – missing sheet(s): "
            + ", ".join(missing)
        )

    def table(kind):
        name = SHEET_NAMES[kind]
        if name not in wb_f.sheetnames:
            return pd.DataFrame(columns=["_row", *COLUMNS[kind].keys()])
        return _read_table(wb_f[name], wb_v[name], kind)

    inventory = table("inventory")
    analytical = table("analytical")
    precision = table("precision")
    eqa = table("eqa")
    verification = table("verification")
    # verification log ends with free-text method notes – keep only Kit-like rows
    if not verification.empty:
        verification = verification[
            verification["kit_id"].astype(str).str.len().lt(40) & verification["result"].notna()
        ].copy()
    eud_name = SHEET_NAMES["eudamed"]
    eudamed = (
        _read_eudamed(wb_f[eud_name], wb_v[eud_name])
        if eud_name in wb_f.sheetnames
        else pd.DataFrame(columns=["_row", *COLUMNS["eudamed"].keys()])
    )

    meta = _read_readme(wb_f[SHEET_NAMES["readme"]]) if SHEET_NAMES["readme"] in wb_f.sheetnames else {}
    meta["filename"] = filename or "uploaded workbook"
    meta["loaded_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    meta["sheets"] = wb_f.sheetnames
    assumptions = (
        _read_summary_assumptions(wb_f[SHEET_NAMES["summary"]])
        if SHEET_NAMES["summary"] in wb_f.sheetnames
        else {}
    )

    for df in (inventory, analytical, precision, eqa, verification, eudamed):
        if "kit_id" in df:
            df["kit_id"] = df["kit_id"].map(lambda v: str(v).strip() if v is not None and v == v else None)

    for df, cols in (
        (analytical, ["sample_ul", "elution_ul", "template_ul", "ct_cutoff", "lod_value", "conv_factor",
                      "clin_sens", "clin_spec", "clin_n"]),
        (precision, ["nominal_conc", "n", "mean_ct", "sd_ct", "efficiency", "cv_reported"]),
        (eqa, ["assigned", "n", "median_ct", "robust_sd_ct", "efficiency", "pct_correct"]),
        (eudamed, ["no", "n_udi"]),
    ):
        for c in cols:
            if c in df:
                df[c] = pd.to_numeric(df[c], errors="coerce")

    return Dataset(inventory, analytical, precision, eqa, verification, eudamed, meta, assumptions)


def empty_like() -> Dataset:
    def e(kind):
        return pd.DataFrame(columns=["_row", *COLUMNS[kind].keys()])
    return Dataset(e("inventory"), e("analytical"), e("precision"), e("eqa"), e("verification"),
                   e("eudamed"), {}, {})


__all__ = ["Dataset", "WorkbookError", "load_workbook", "SHEET_NAMES", "COLUMNS", "np"]
