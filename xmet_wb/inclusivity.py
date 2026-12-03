"""Module 6 – In-silico inclusivity of an assay's oligonucleotides (A1.5.2).

Serves the rapid-response exercise: when a new variant sequence appears, which
of the assays in use would still detect it, and where do the mismatches sit?

This module contains no sequences of its own. The laboratory supplies both its
own primers and probes and the target sequences it wants to test against; the
module does the matching, maps the mismatches and reports the consequence.

Matching is ungapped: each oligonucleotide is slid along both strands of each
target and the position with the fewest mismatches is reported. Insertions and
deletions inside a binding site are therefore not resolved, and such targets
appear as "not found" when they exceed the mismatch limit. IUPAC ambiguity
codes are honoured on both sides; a position where the target is ambiguous and
the oligonucleotide is not is counted as ambiguous rather than as a mismatch.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

MODULE_NAME = "Variant Readiness"

ROLES = ("forward primer", "reverse primer", "probe")
# IUPAC base -> bitmask over A,C,G,T
IUPAC = {
    "A": 1, "C": 2, "G": 4, "T": 8, "U": 8,
    "R": 1 | 4, "Y": 2 | 8, "S": 2 | 4, "W": 1 | 8, "K": 4 | 8, "M": 1 | 2,
    "B": 2 | 4 | 8, "D": 1 | 4 | 8, "H": 1 | 2 | 8, "V": 1 | 2 | 4,
    "N": 15, "-": 0,
}
COMPLEMENT = str.maketrans("ACGTURYSWKMBDHVNacgturyswkmbdhvn", "TGCAAYRSWMKVHDBNtgcaayrswmkvhdbn")
UNAMBIGUOUS = {1, 2, 4, 8}

# categories, ordered from best to worst
CATEGORIES = [
    "Perfect match",
    "Mismatch away from the 3' end",
    "Mismatch in the last 5 nt",
    "3'-terminal mismatch",
    "Not found",
]
PROBE_CATEGORIES = ["Perfect match", "Mismatch present", "Not found"]


class SequenceError(ValueError):
    """Raised when an input file cannot be read as sequences or oligos."""


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def clean_sequence(seq: str) -> str:
    return re.sub(r"[^A-Za-z-]", "", str(seq)).upper().replace("U", "T")


def parse_fasta(text: str) -> dict[str, str]:
    """Parse FASTA text into {header: sequence}. Raises on empty input."""
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    out: dict[str, str] = {}
    name = None
    buf: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if name is not None:
                out[name] = clean_sequence("".join(buf))
            name = line[1:].strip() or f"sequence_{len(out) + 1}"
            while name in out:
                name += "_dup"
            buf = []
        else:
            buf.append(line)
    if name is not None:
        out[name] = clean_sequence("".join(buf))
    out = {k: v for k, v in out.items() if v}
    if not out:
        raise SequenceError("No sequences found. The file must be in FASTA format, with headers starting '>'.")
    bad = {k: set(v) - set(IUPAC) for k, v in out.items()}
    bad = {k: v for k, v in bad.items() if v}
    if bad:
        k, chars = next(iter(bad.items()))
        raise SequenceError(f"Sequence '{k}' contains characters that are not IUPAC nucleotide codes: "
                            f"{', '.join(sorted(chars))}.")
    return out


def parse_oligos(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise an oligo table. Required columns: assay, name, role, sequence."""
    d = df.copy()
    d.columns = [str(c).strip().lower() for c in d.columns]
    missing = [c for c in ("assay", "name", "role", "sequence") if c not in d.columns]
    if missing:
        raise SequenceError(f"The oligo table is missing the column(s): {', '.join(missing)}.")
    d = d[["assay", "name", "role", "sequence"]].copy()
    d["sequence"] = d["sequence"].map(clean_sequence)
    d = d[d["sequence"].str.len() > 0]
    if d.empty:
        raise SequenceError("The oligo table contains no sequences.")
    d["role"] = d["role"].astype(str).str.strip().str.lower()
    alias = {"forward": "forward primer", "fwd": "forward primer", "f": "forward primer",
             "reverse": "reverse primer", "rev": "reverse primer", "r": "reverse primer",
             "probe": "probe", "p": "probe"}
    d["role"] = d["role"].map(lambda r: alias.get(r, r))
    unknown = sorted(set(d["role"]) - set(ROLES))
    if unknown:
        raise SequenceError(f"Unknown role(s): {', '.join(unknown)}. Use forward primer, reverse primer or probe.")
    for col in ("assay", "name"):
        d[col] = d[col].astype(str).str.strip()
    bad = d[d["sequence"].map(lambda s: bool(set(s) - set(IUPAC)))]
    if len(bad):
        raise SequenceError(f"Oligo '{bad.iloc[0]['name']}' contains non-IUPAC characters.")
    short = d[d["sequence"].str.len() < 8]
    if len(short):
        raise SequenceError(f"Oligo '{short.iloc[0]['name']}' is shorter than 8 nt.")
    return d.reset_index(drop=True)


def oligo_template() -> bytes:
    """Empty Excel form for the oligo table – column headers only, no sequences."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = "Oligos"
    ws["A1"] = "Oligonucleotide table – fill in your own assay"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = ("One row per oligonucleotide. Group the oligos of one assay under the same assay name. "
                "Sequences are written 5'->3' as ordered; reverse primers are not reverse-complemented here.")
    ws["A2"].font = Font(italic=True, color="52514E")
    head = ["assay", "name", "role", "sequence"]
    for j, h in enumerate(head, start=1):
        c = ws.cell(4, j, h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1C5CAB")
        c.alignment = Alignment(horizontal="center")
    for col, w in zip("ABCD", (26, 24, 18, 60)):
        ws.column_dimensions[col].width = w
    dv = DataValidation(type="list", formula1='"forward primer,reverse primer,probe"', allow_blank=True,
                        showErrorMessage=True, errorTitle="Role",
                        error="Use forward primer, reverse primer or probe.")
    ws.add_data_validation(dv)
    for r in range(5, 105):
        dv.add(ws.cell(r, 3))
        for j in range(1, 5):
            ws.cell(r, j).fill = PatternFill("solid", fgColor="FFF5CC")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

def revcomp(seq: str) -> str:
    return seq.translate(COMPLEMENT)[::-1]


def encode(seq: str) -> np.ndarray:
    return np.frombuffer(bytes(IUPAC.get(ch, 0) for ch in seq), dtype=np.uint8)


def _windows(arr: np.ndarray, L: int) -> np.ndarray:
    n = arr.size - L + 1
    if n <= 0:
        return np.empty((0, L), dtype=arr.dtype)
    return np.lib.stride_tricks.as_strided(arr, shape=(n, L), strides=(arr.strides[0], arr.strides[0]),
                                           writeable=False)


@dataclass
class Hit:
    strand: str          # "+" or "-" : strand of the target the oligo anneals to
    start: int           # 0-based start on the plus strand
    mismatches: int
    ambiguous: int
    positions: tuple     # 1-based positions along the oligo, 5'->3'
    found: bool

    @property
    def end(self) -> int:
        return self.start


def _scan(oligo_codes: np.ndarray, target_codes: np.ndarray):
    """Return (best_offset, mismatch_count, mismatch_mask) for an ungapped scan."""
    L = oligo_codes.size
    win = _windows(target_codes, L)
    if win.shape[0] == 0:
        return None, L, None
    compat = (win & oligo_codes[None, :]) != 0
    # ambiguity on the target side only (oligo degenerate positions are intended)
    target_amb = ~np.isin(win, list(UNAMBIGUOUS))
    mism = (~compat).sum(axis=1)
    best = int(np.argmin(mism))
    return best, int(mism[best]), (~compat[best], target_amb[best])


def find_oligo(oligo: str, target: str, max_mismatches: int = 6) -> Hit:
    """Best ungapped placement of one oligo on either strand of one target."""
    o = encode(oligo)
    plus = encode(target)
    results = []
    for strand, codes in (("+", plus), ("-", encode(revcomp(target)))):
        off, mm, masks = _scan(o, codes)
        if off is None:
            continue
        results.append((mm, strand, off, masks))
    if not results:
        return Hit("+", -1, len(oligo), 0, (), False)
    mm, strand, off, (mism_mask, amb_mask) = min(results, key=lambda r: r[0])
    # report the start on the plus strand for readability
    start = off if strand == "+" else len(target) - off - len(oligo)
    amb = int((mism_mask & amb_mask).sum())
    positions = tuple((np.flatnonzero(mism_mask) + 1).tolist())
    return Hit(strand, int(start), int(mm), amb, positions, mm <= max_mismatches)


def classify(hit: Hit, oligo_len: int, role: str, three_prime_window: int = 5) -> str:
    if not hit.found:
        return "Not found"
    if hit.mismatches == 0:
        return "Perfect match"
    if role == "probe":
        return "Mismatch present"
    # distance from the 3' end: position oligo_len is the terminal base
    worst = max(hit.positions)
    if worst == oligo_len:
        return "3'-terminal mismatch"
    if worst > oligo_len - three_prime_window:
        return "Mismatch in the last 5 nt"
    return "Mismatch away from the 3' end"


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

def analyse(oligos: pd.DataFrame, sequences: dict[str, str], max_mismatches: int = 6,
            three_prime_window: int = 5) -> pd.DataFrame:
    """One row per oligo x target sequence."""
    rows = []
    for _, o in oligos.iterrows():
        L = len(o["sequence"])
        for name, seq in sequences.items():
            h = find_oligo(o["sequence"], seq, max_mismatches)
            cat = classify(h, L, o["role"], three_prime_window)
            rows.append({
                "Assay": o["assay"], "Oligo": o["name"], "Role": o["role"], "Length": L,
                "Sequence": name, "Strand": h.strand if h.found else "",
                "Start (plus strand)": h.start + 1 if h.found and h.start >= 0 else np.nan,
                "Mismatches": h.mismatches, "Ambiguous positions": h.ambiguous,
                "Mismatch positions (5'->3')": ", ".join(str(p) for p in h.positions),
                "Distance of worst mismatch from 3' end": (L - max(h.positions)) if h.positions else np.nan,
                "Category": cat,
            })
    return pd.DataFrame(rows)


def assay_rollup(results: pd.DataFrame, sequences: dict[str, str]) -> pd.DataFrame:
    """Worst category per assay x sequence, plus the amplicon length when both
    primers are placed in the expected orientation."""
    if results.empty:
        return pd.DataFrame()
    order = {c: i for i, c in enumerate(CATEGORIES)}
    order.update({"Mismatch present": order["Mismatch in the last 5 nt"]})
    rows = []
    for (assay, seqname), d in results.groupby(["Assay", "Sequence"], sort=False):
        worst = max(d["Category"], key=lambda c: order.get(c, 99))
        fwd = d[d["Role"] == "forward primer"]
        rev = d[d["Role"] == "reverse primer"]
        amp = np.nan
        if len(fwd) and len(rev):
            f = fwd.iloc[0]
            r = rev.iloc[0]
            if pd.notna(f["Start (plus strand)"]) and pd.notna(r["Start (plus strand)"]):
                if f["Strand"] == "+" and r["Strand"] == "-":
                    amp = r["Start (plus strand)"] + r["Length"] - f["Start (plus strand)"]
                elif f["Strand"] == "-" and r["Strand"] == "+":
                    amp = f["Start (plus strand)"] + f["Length"] - r["Start (plus strand)"]
                if pd.notna(amp) and not (0 < amp < 2000):
                    amp = np.nan
        rows.append({
            "Assay": assay, "Sequence": seqname, "Worst category": worst,
            "Oligos affected": int((d["Mismatches"] > 0).sum()),
            "Total mismatches": int(d["Mismatches"].sum()),
            "Amplicon length (nt)": amp,
            "Detail": "; ".join(f"{r_['Oligo']}: {r_['Mismatches']}" for _, r_ in d.iterrows()),
        })
    return pd.DataFrame(rows)


def inclusivity(rollup: pd.DataFrame, acceptable: tuple = ("Perfect match", "Mismatch away from the 3' end")
                ) -> pd.DataFrame:
    """Share of target sequences in each category, per assay."""
    if rollup.empty:
        return pd.DataFrame()
    rows = []
    for assay, d in rollup.groupby("Assay", sort=False):
        n = len(d)
        counts = d["Worst category"].value_counts()
        row = {"Assay": assay, "Sequences tested": n}
        for c in CATEGORIES + ["Mismatch present"]:
            if c in counts:
                row[c] = int(counts[c])
        row["Within the chosen rule (%)"] = 100 * d["Worst category"].isin(acceptable).mean()
        rows.append(row)
    return pd.DataFrame(rows).fillna(0)


def category_matrix(rollup: pd.DataFrame) -> pd.DataFrame:
    """Assay x category counts, for plotting."""
    if rollup.empty:
        return pd.DataFrame()
    cats = [c for c in CATEGORIES + ["Mismatch present"] if c in set(rollup["Worst category"])]
    t = (rollup.groupby(["Assay", "Worst category"]).size().unstack(fill_value=0).reindex(columns=cats,
                                                                                          fill_value=0))
    return t


def position_profile(results: pd.DataFrame, oligo: str) -> pd.DataFrame:
    """Mismatch frequency at each position of one oligo, across all sequences."""
    d = results[results["Oligo"] == oligo]
    if d.empty:
        return pd.DataFrame()
    L = int(d["Length"].iloc[0])
    n = len(d)
    counts = np.zeros(L, dtype=int)
    for s in d["Mismatch positions (5'->3')"]:
        for p in [int(x) for x in str(s).split(",") if x.strip().isdigit()]:
            counts[p - 1] += 1
    return pd.DataFrame({"Position (5'->3')": np.arange(1, L + 1), "Sequences with a mismatch": counts,
                         "Share (%)": 100 * counts / n,
                         "Distance from 3' end": L - np.arange(1, L + 1)})


def apparent_loss(delta_ct: float, efficiency: float = 1.0) -> dict:
    """Consequence of a mismatch expressed metrologically.

    A mismatch that delays amplification by delta_ct cycles makes the measured
    quantity low by a factor (1 + E)^delta_ct; the detection limit rises by the
    same factor. delta_ct is supplied by the user from their own experiments –
    it is not predicted here.
    """
    f = float((1 + efficiency) ** float(delta_ct))
    return {"delta_ct": float(delta_ct), "efficiency": float(efficiency), "factor": f,
            "underestimate_percent": 100 * (1 - 1 / f), "lod_factor": f}
