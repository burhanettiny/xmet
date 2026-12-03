"""Create a synthetic demonstration workbook with the A1.1.4 template layout.

All manufacturers, products and values are fictitious. The file lets the app be
shown publicly without distributing consortium data.

    python scripts/make_demo_workbook.py  ->  sample_data/demo_workbook.xlsx
"""

from __future__ import annotations

import random
from pathlib import Path

from openpyxl import Workbook

OUT = Path(__file__).resolve().parents[1] / "sample_data" / "demo_workbook.xlsx"
random.seed(7)

INV_H = ["Kit ID", "Pathogen", "Manufacturer", "Country (HQ)", "Product name", "Catalogue no.", "Platform type",
         "Regulatory status", "Registered in Türkiye (ÜTS)", "Target(s) / gene(s)", "Specimen types", "Output type",
         "IFU version / date", "IFU source", "IFU URL / file", "Reviewer", "Review date", "Notes",
         "IFU region / version origin"]
AN_H = ["Kit ID", "Pathogen (auto)", "Target / analyte", "Recommended extraction (platform / kit)",
        "Sample input volume (µL)", "Elution volume (µL)", "Template volume in reaction (µL)",
        "Internal / process control", "Ct cut-off", "LoD value", "LoD unit", "LoD criterion", "LoD test material",
        "Material details (strain, standard code)", "Conversion factor to copies/mL", "LoD (copies/mL, calc.)",
        "Calibrator / control traceability statement", "Inclusivity (strains/clades tested)",
        "Cross-reactivity / interference notes", "Clinical sensitivity (%)", "Clinical specificity (%)",
        "Clinical study n", "Notes", "Output scale (nominal / ordinal / quantitative)", "log10 LoD (original unit)",
        "log10 LoD (copies/mL)"]
PR_H = ["Kit ID", "Pathogen (auto)", "Target / analyte", "Precision component", "Sample / level description",
        "Nominal concentration", "Concentration unit", "n (replicates)", "Mean Ct", "SD Ct",
        "Amplification efficiency (fraction)", "CV of concentration from SD Ct (%) – calc.",
        "Reported CV of concentration (%)", "CV used (%)", "Study design (e.g. CLSI EP05/EP15, days × runs × reps)",
        "Notes"]
EQA_H = ["EQA ID", "Provider", "Scheme / programme", "Round / year", "Sample code", "Pathogen",
         "Target / strain / material", "Assigned / target value", "Unit", "Kit ID (if kit-specific)",
         "Kit / platform group", "n results (group)", "Median Ct", "Robust SD Ct", "Ct range (min–max)",
         "Amplification efficiency (fraction)", "CV of concentration from SD Ct (%) – calc.", "% correct / detected",
         "Source (report, page)", "Notes"]
VER_H = ["Kit ID", "Product", "IFU checked (version)", "Items re-checked against IFU text", "Result",
         "Corrections made", "Remaining open points", "Date"]
EU_H = ["No.", "Category", "In scope (influenza NAAT)", "Manufacturer (as in EUDAMED)", "Manufacturer SRN",
        "Device name", "Risk class", "Legislation", "First on market", "Basic UDI-DI", "No. of UDI-DIs",
        "Reference(s)", "Additional EMDN codes", "Authorised representative", "Inventory Kit ID", "Notes"]

PLATFORMS = ["Lab real-time PCR (open)", "Sample-to-answer (lab)", "POC NAAT", "Syndromic multiplex panel",
             "Isothermal (LAMP/RPA/other)"]
COUNTRIES = ["Germany", "Türkiye", "Korea", "China", "United States", "France", "Spain"]
STRAINS_A = ["A/Demo/01/2019 (H1N1)pdm09", "A/Demo/02/2020 (H3N2)", "A/Demo/03/2018 (H1N1)"]
STRAINS_B = ["B/Demo/04/2017 (Victoria)", "B/Demo/05/2016 (Yamagata)"]


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    for line in [
        "DEMO – synthetic data in the layout of the XMET A1.1.4 IFU review template",
        "All manufacturers, products and values in this file are fictitious.",
        "Scope: nucleic acid amplification IVDs for influenza (demonstration).",
        "Template version 1.0, November 2026.",
    ]:
        ws.append([line])

    inv = wb.create_sheet("1_Kit_inventory")
    inv.append(INV_H)
    kits = []
    for i in range(1, 25):
        kid = f"DEMO-{i:02d}"
        has = i <= 8
        reviewer = "BY (verified)" if i <= 3 else ("BY (draft, to verify)" if has else ("BY" if i <= 14 else None))
        inv.append([kid, "Influenza A/B (multiplex)", f"Demo Diagnostics {chr(64 + i)}", random.choice(COUNTRIES),
                    f"DemoFlu {i} RT-PCR Kit", f"DF-{100 + i}", random.choice(PLATFORMS),
                    random.choice(["CE-IVD (IVDD, legacy)", "CE-IVDR Class B"]), None,
                    "Influenza A (M), Influenza B (NS)" if has else None, "NP swab" if has else None,
                    "Qualitative" if has else None, f"v{i}.0, 2025" if has else None, "Manufacturer website",
                    None, reviewer, "2026-11-10" if reviewer else None, "Synthetic demonstration record.",
                    random.choice(["EU (CE-IVD/IVDR)", "US (FDA/EUA)"]) if has else None])
        kits.append((kid, has))

    an = wb.create_sheet("2_Analytical")
    an.append(AN_H)
    pr = wb.create_sheet("3_Precision")
    pr.append(PR_H)
    for kid, has in kits:
        if not has:
            continue
        copies = kid in ("DEMO-07", "DEMO-08")
        for tgt, strains in (("Influenza A (M gene)", STRAINS_A), ("Influenza B (NS gene)", STRAINS_B)):
            for s in strains:
                if copies:
                    an.append([kid, None, tgt, "Magnetic beads", 200, 60, 10, "Yes", 40,
                               round(random.uniform(5, 50), 0), "copies/reaction", "≥95% hit rate (20/20)",
                               "Synthetic RNA/DNA", "In vitro transcript", None, None, "Not stated", None, None,
                               None, None, None, None, "Qualitative (nominal)"])
                    break
                an.append([kid, None, tgt, "Integrated", 300, None, None, "Yes", None,
                           round(10 ** random.uniform(-2.5, 0.8), 4), "TCID50/mL", "≥95% hit rate (20/20)",
                           "Cultured virus/bacteria", s, None, None,
                           "Not stated" if random.random() < .7 else "Traceable to internal reference", None, None,
                           round(random.uniform(90, 99), 1), round(random.uniform(96, 100), 1), 400, None,
                           "Qualitative (nominal)"])
            for comp in ("Repeatability", "Within-laboratory", "Between-site/reproducibility"):
                for lvl, ct in (("Low positive (1–2× LoD)", 35), ("Moderate positive (3–5× LoD)", 33)):
                    pr.append([kid, None, tgt.split(" (")[0], comp, lvl, None, None, random.choice([60, 90, 120]),
                               round(ct + random.uniform(-1, 1), 1),
                               round(random.uniform(0.2, 0.45) * (1.35 if "Low" in lvl else 1)
                                     * (1.25 if "site" in comp else 1), 2),
                               None, None, None, None, "3 sites × 5 days × 2 runs × 3 replicates", None])

    wb.create_sheet("4_Summary").append(["A1.1.4 – State-of-the-art summary per pathogen (auto-calculated)"])
    s = wb["4_Summary"]
    for r, (a, b) in enumerate([("Pathogen for derivation", "Influenza A/B (multiplex)"),
                                ("Proposed analytical performance specification, APS (% , standard uncertainty)", 20),
                                ("Fraction of APS allocated to higher-order reference (RMP/RM)", 1 / 3),
                                ("XMET protocol target: dPCR RMP expanded uncertainty (%)", 20)], start=16):
        s.cell(r, 1, a)
        s.cell(r, 2, b)

    eu = wb.create_sheet("5_EUDAMED")
    eu.append(EU_H)
    cats = [("Influenza NAAT", "Yes"), ("Respiratory NAAT, influenza target to verify", "Check"),
            ("NAAT, no influenza target", "No"), ("Antigen test (coded as NA reagent)", "No")]
    for i in range(1, 61):
        c, sc = random.choice(cats)
        linked = f"DEMO-{random.randint(1, 24):02d}" if sc == "Yes" and random.random() < .8 else None
        eu.append([i, c, sc, f"Demo Manufacturer {random.randint(1, 20)}",
                   f"{random.choice(['DE', 'TR', 'KR', 'CN'])}-MF-0000{random.randint(10000, 99999)}",
                   f"Demo device {i}", random.choice(["IVD-GENERAL", "CLASS-B", "CLASS-C"]),
                   random.choice(["IVDD", "IVDD", "IVDR"]), random.choice(COUNTRIES[:3] + ["Italy"]),
                   f"B-DEMO{i:05d}", random.randint(1, 4), f"REF-{i}", None, None, linked, None])
    eu.append([])
    eu.append(["Summary (EUDAMED search, EMDN W0105040504, 10/11/2026: synthetic demo)"])

    eq = wb.create_sheet("6_EQA")
    eq.append(EQA_H)
    for i, (grp, sd) in enumerate([("Lab real-time PCR (open)", 0.9), ("Sample-to-answer (lab)", 0.7),
                                   ("All methods", 1.1)], start=1):
        eq.append([f"EQA-{i}", "Demo EQA provider", "Influenza virus RNA", "2025", f"S{i}",
                   "Influenza A/B (multiplex)", "A/Demo (H3N2) inactivated", None, None, None, grp,
                   random.randint(30, 120), 31.5, sd, "28–36", None, None, 98, "Demo report p. 4", None])

    ver = wb.create_sheet("7_Verification_log")
    ver.append(VER_H)
    for kid in ("DEMO-01", "DEMO-02", "DEMO-03", "DEMO-04"):
        ver.append([kid, "DemoFlu", "v1.0", "LoD, precision", "Confirmed", "None",
                    "None" if kid != "DEMO-04" else "CE IFU not reviewed", "2026-11-16"])

    wb.create_sheet("Lists").append(["Pathogen"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"Written {OUT}")


if __name__ == "__main__":
    main()
