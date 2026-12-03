"""Automated data-quality checks for the A1.1.4 workbook."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .processing import Processed

SEVERITY_ORDER = {"Error": 0, "Warning": 1, "Info": 2}


def run_checks(p: Processed) -> pd.DataFrame:
    out: list[dict] = []

    def add(sev, sheet, row, kit, check, detail):
        out.append({"Severity": sev, "Sheet": sheet, "Row": row, "Kit ID": kit, "Check": check,
                    "Detail": detail})

    inv, lod, prec, ver, eud, eqa = p.inventory, p.lod, p.precision, p.verification, p.eudamed, p.eqa
    inv_ids = set(inv["kit_id"].dropna())

    # --- inventory -------------------------------------------------------
    dup = inv[inv["kit_id"].duplicated(keep=False) & inv["kit_id"].notna()]
    for _, r in dup.iterrows():
        add("Error", "1_Kit_inventory", r["_row"], r["kit_id"], "Duplicate Kit ID",
            "The same Kit ID is used on more than one row.")
    for _, r in inv[inv["kit_id"].isna()].iterrows():
        add("Error", "1_Kit_inventory", r["_row"], None, "Missing Kit ID", "Row has data but no Kit ID.")
    for _, r in inv[inv["has_lod"] & inv["ifu_version"].isna()].iterrows():
        add("Warning", "1_Kit_inventory", r["_row"], r["kit_id"], "IFU version not recorded",
            "Analytical data were extracted but the IFU version/date is empty – results cannot be traced to a document.")
    for _, r in inv[inv["has_lod"] & inv["ifu_region"].isna()].iterrows():
        add("Info", "1_Kit_inventory", r["_row"], r["kit_id"], "IFU region not recorded",
            "Column S (US, EU/CE, …) is empty for a kit with extracted data.")

    # --- analytical ------------------------------------------------------
    for _, r in lod.iterrows():
        kit, row = r["kit_id"], r["_row"]
        if kit and kit not in inv_ids:
            add("Error", "2_Analytical", row, kit, "Unknown Kit ID", "Kit ID not found in 1_Kit_inventory.")
        if pd.isna(r["lod_value"]) or r["lod_value"] <= 0:
            add("Error", "2_Analytical", row, kit, "LoD value missing or not positive", f"Value: {r['lod_value']}")
        if r["unit_how"] == "parsed from text":
            add("Info", "2_Analytical", row, kit, "LoD unit resolved from text",
                f"Unit 'Other' interpreted as {r['unit_eff']} from the material details/notes. "
                "Consider adding this unit to the Lists sheet.")
        elif r["unit_how"] == "unresolved":
            add("Warning", "2_Analytical", row, kit, "LoD unit unresolved",
                "Unit is 'Other' and no recognisable unit was found in the material details.")
        try:
            e, t = float(r.get("elution_ul")), float(r.get("template_ul"))
            if np.isfinite(e) and np.isfinite(t) and t > e:
                add("Error", "2_Analytical", row, kit, "Template volume exceeds elution volume",
                    f"template {t:g} µL > elution {e:g} µL")
        except (TypeError, ValueError):
            pass
        if str(r["unit_eff"]).startswith("copies") and pd.isna(r["conv_factor_used"]):
            add("Info", "2_Analytical", row, kit, "Copy-based LoD not harmonised",
                "Sample, elution and template volumes are needed to express the LoD in copies/mL.")
        if pd.notna(r.get("conv_factor")) and r["conv_source"] == "Entered in workbook" and \
                str(r["unit_eff"]).lower().startswith(("tcid", "pfu", "ceid", "ffu")):
            documented = any(k in str(r.get("notes") or "").lower() for k in ("footnote", "dpcr", "copies"))
            add("Info" if documented else "Warning", "2_Analytical", row, kit,
                "Conversion of a biological-activity unit",
                "A copies/mL conversion factor is given for an infectivity unit. Check that the IFU states "
                "the copy number of this material (e.g. by dPCR) – otherwise leave it blank.")
        if pd.isna(r.get("traceability")):
            add("Info", "2_Analytical", row, kit, "No traceability statement",
                "Calibrator/control traceability statement is empty.")

    # --- precision -------------------------------------------------------
    for _, r in prec.iterrows():
        kit, row = r["kit_id"], r["_row"]
        if kit and kit not in inv_ids:
            add("Error", "3_Precision", row, kit, "Unknown Kit ID", "Kit ID not found in 1_Kit_inventory.")
        if pd.isna(r["sd_ct"]) and pd.isna(r["cv_reported"]):
            add("Warning", "3_Precision", row, kit, "No dispersion value",
                "Neither SD Ct nor a CV is available – row cannot contribute to the summary.")
        if pd.notna(r["sd_ct"]) and r["sd_ct"] > 2:
            add("Warning", "3_Precision", row, kit, "Implausible SD Ct",
                f"SD Ct = {r['sd_ct']:g} cycles (> 2). Check whether a CV % or a range was entered.")
        if pd.notna(r["mean_ct"]) and not (10 <= r["mean_ct"] <= 45):
            add("Warning", "3_Precision", row, kit, "Mean Ct outside 10–45", f"Mean Ct = {r['mean_ct']:g}")
        if pd.notna(r.get("efficiency")) and not (0.8 <= r["efficiency"] <= 1.1):
            add("Warning", "3_Precision", row, kit, "Efficiency outside 0.80–1.10",
                f"E = {r['efficiency']:g}. Enter efficiency as a fraction (1.0 = 100 %).")
        if pd.notna(r["sd_ct"]) and pd.isna(r["n"]):
            add("Info", "3_Precision", row, kit, "Number of replicates missing",
                "n is needed for the confidence interval of the SD.")

    # --- verification ----------------------------------------------------
    rechecked = set(ver["kit_id"].dropna())
    for kit in sorted(set(lod["kit_id"].dropna()) | set(prec["kit_id"].dropna())):
        if kit not in rechecked:
            add("Warning", "7_Verification_log", None, kit, "Not in verification log",
                "Extracted IFU data have no second, independent reading recorded.")
    for _, r in ver.iterrows():
        op = str(r.get("open_points") or "").strip()
        if op and op.lower() not in {"none", "-", "–", "nan"}:
            add("Info", "7_Verification_log", r["_row"], r["kit_id"], "Open point", op)

    # --- EUDAMED ---------------------------------------------------------
    if not eud.empty:
        miss = eud[(eud["in_scope"] == "Yes") & eud["kit_id"].isna()]
        for _, r in miss.iterrows():
            add("Info", "5_EUDAMED", r["_row"], None, "In-scope device not linked to inventory",
                f"{r['manufacturer']} – {str(r['device'])[:70]}")
        bad = eud[eud["kit_id"].notna() & ~eud["kit_id"].isin(inv_ids)]
        for _, r in bad.iterrows():
            add("Warning", "5_EUDAMED", r["_row"], r["kit_id"], "Linked Kit ID not in inventory",
                "The Inventory Kit ID column refers to a kit that does not exist.")

    # --- EQA ------------------------------------------------------------
    for _, r in eqa.iterrows():
        if pd.notna(r.get("robust_sd_ct")) and pd.isna(r.get("pathogen")):
            add("Warning", "6_EQA", r["_row"], r.get("kit_id"), "EQA row without pathogen",
                "Pathogen is needed to compare EQA dispersion with IFU precision.")

    df = pd.DataFrame(out, columns=["Severity", "Sheet", "Row", "Kit ID", "Check", "Detail"])
    if not df.empty:
        df["_o"] = df["Severity"].map(SEVERITY_ORDER)
        df = df.sort_values(["_o", "Sheet", "Row"], na_position="last").drop(columns="_o").reset_index(drop=True)
        df["Row"] = df["Row"].astype("Int64")
    return df
