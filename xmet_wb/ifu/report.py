"""Exports: a formatted Excel workbook of derived tables and a self-contained
HTML report suitable for attaching to A1.1.4 deliverables."""

from __future__ import annotations

import html
import io
from datetime import datetime

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .. import __app_name__, __version__
from . import charts as ch
from ..core import metrology as m
from ..core.report import ACK, CSS, _fig, _table, kpi_row, logo_tag  # noqa: F401
from .processing import Processed, pathogen_summary, precision_by_kit, strain_spread




# ---------------------------------------------------------------------------
# Key findings (plain-language, generated from the data)
# ---------------------------------------------------------------------------

def key_findings(p: Processed, aps: float | None = None) -> list[tuple[str, dict]]:
    """The headline statements, as a template and the numbers that fill it.

    The statements are returned unrendered because they have two destinations
    with different rules. The report is always English, so that a report means
    the same thing in every institute; the interface is translated. Returning
    the sentence already built would force one of the two to be wrong. The
    template is the English sentence, which is also the translation key, and
    every number is pre-formatted so that a translator only moves {names}
    around and cannot change what a figure says.
    """
    out: list[tuple[str, dict]] = []
    inv = p.inventory
    if not inv.empty:
        n = len(inv)
        n_data = int((inv["has_lod"] | inv["has_precision"]).sum())
        n_re = int(inv["status"].isin(["Re-checked, 2nd reviewer pending", "Verified"]).sum())
        n_ver = int((inv["status"] == "Verified").sum())
        out.append((
            "{n} assays are listed in the inventory; IFU performance data have been extracted for {n_data} "
            "of them, {n_re} have had an independent re-reading and {n_ver} are fully verified.",
            {"n": n, "n_data": n_data, "n_re": n_re, "n_ver": n_ver}))
    lod = p.lod
    if not lod.empty:
        out.append((
            "LoD is reported in {units} different units ({unit_list}); only {n_cpml} of {n_lod} LoD entries "
            "can be expressed in copies/mL. Infectivity units are not interconvertible with copy numbers "
            "without a common reference material.",
            {"units": lod["unit_eff"].nunique(),
             "unit_list": ", ".join(sorted(lod["unit_eff"].dropna().unique())),
             "n_cpml": int(lod["lod_cpml"].notna().sum()), "n_lod": len(lod)}))
        tc = lod[lod["unit_eff"] == "TCID50/mL"]["lod_value"]
        if len(tc) >= 2:
            out.append((
                "LoD values in TCID50/mL range from {low} to {high} ({span} orders of magnitude across "
                "{n_kits} kits).",
                {"low": f"{tc.min():.3g}", "high": f"{tc.max():.3g}",
                 "span": f"{np.log10(tc.max() / tc.min()):.1f}",
                 "n_kits": lod.loc[tc.index, "kit_id"].nunique()}))
        sp = strain_spread(lod)
        if not sp.empty:
            top = sp.iloc[0]
            out.append((
                "Within a single kit the LoD differs by up to {fold}-fold between strains ({kit}, {target}, "
                "{unit}); {n10} of {n_combos} kit/target combinations show a \u226510-fold strain dependence.",
                {"fold": f"{top['Fold range']:.0f}", "kit": top["Kit"], "target": top["Target / analyte"],
                 "unit": top["Unit"], "n10": int((sp["Fold range"] >= 10).sum()), "n_combos": len(sp)}))
    prec = p.precision
    if not prec.empty and prec["cv_used"].notna().any():
        d = prec[prec["cv_used"].notna()]
        med = d.groupby("component_short")["cv_used"].median().sort_values()
        out.append((
            "Median imprecision expressed as CV of concentration (E = {efficiency} assumed where not stated): "
            "{components}. These values are dominated by levels close to the LoD.",
            {"efficiency": f"{p.efficiency:.0%}",
             "components": ", ".join(f"{k.lower()} {v:.0f} %" for k, v in med.items())}))
        if aps:
            out.append((
                "{share} % of the precision entries exceed an APS of {aps} % (standard uncertainty).",
                {"share": f"{100 * (d['cv_used'] > aps).mean():.0f}", "aps": f"{aps:g}"}))
    return out


def render_findings(findings, translate=None) -> list[str]:
    """Fill the templates. Pass the interface's translator for the screen, and
    nothing for a report, which stays English."""
    out = []
    for template, params in findings:
        text = translate(template) if translate else template
        try:
            out.append(text.format(**params))
        except (KeyError, IndexError, ValueError):
            out.append(template.format(**params))    # a damaged translation falls back
    return out



# ---------------------------------------------------------------------------
# Excel export
# ---------------------------------------------------------------------------

def _autofit(ws, max_width=60):
    for i, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 200)), start=1):
        width = max((len(str(c.value)) if c.value is not None else 0) for c in col)
        ws.column_dimensions[get_column_letter(i)].width = min(max(10, width + 2), max_width)


def to_excel(p: Processed, budget: pd.DataFrame | None = None, checks: pd.DataFrame | None = None,
             findings: list[str] | None = None) -> bytes:
    lod_cols = {
        "kit_id": "Kit ID", "kit_label": "Kit", "product": "Product", "platform": "Platform",
        "target": "Target / analyte", "target_group": "Target group", "subtype": "Subtype / lineage",
        "lod_value": "LoD value", "unit_eff": "LoD unit (resolved)", "unit_how": "Unit resolution",
        "lod_criterion": "LoD criterion", "material_details": "Material details",
        "conv_factor_used": "Factor to copies/mL", "conv_source": "Factor source", "lod_cpml": "LoD (copies/mL)",
        "log10_lod": "log10 LoD (original unit)", "log10_lod_cpml": "log10 LoD (copies/mL)", "_row": "Source row",
    }
    prec_cols = {
        "kit_id": "Kit ID", "kit_label": "Kit", "target": "Target / analyte", "target_group": "Target group",
        "component": "Precision component", "level": "Level", "level_class": "Level class", "n": "n",
        "mean_ct": "Mean Ct", "sd_ct": "SD Ct", "sd_ct_lo": "SD Ct 95 % CI low", "sd_ct_hi": "SD Ct 95 % CI high",
        "efficiency_used": "Efficiency used", "cv_calc": "CV % (calc.)", "cv_reported": "CV % (reported)",
        "cv_used": "CV % used", "cv_lo": "CV % 95 % CI low", "cv_hi": "CV % 95 % CI high", "cv_source": "CV source",
        "design": "Study design", "_row": "Source row",
    }
    inv_cols = {"kit_id": "Kit ID", "pathogen": "Pathogen", "manufacturer": "Manufacturer", "country": "Country",
                "product": "Product", "platform": "Platform", "regulatory": "Regulatory status",
                "ifu_source": "IFU source", "ifu_region": "IFU region", "status": "Review status",
                "has_lod": "LoD extracted", "has_precision": "Precision extracted"}

    sheets = {
        "Summary_by_target": pathogen_summary(p),
        "LoD_harmonised": p.lod[[c for c in lod_cols if c in p.lod]].rename(columns=lod_cols),
        "LoD_strain_spread": strain_spread(p.lod),
        "Precision_CV": p.precision[[c for c in prec_cols if c in p.precision]].rename(columns=prec_cols),
        "Precision_pooled": precision_by_kit(p.precision),
        "Review_status": p.inventory[[c for c in inv_cols if c in p.inventory]].rename(columns=inv_cols),
    }
    if budget is not None and not budget.empty:
        sheets["Uncertainty_budget"] = budget
    if checks is not None and not checks.empty:
        sheets["Data_quality"] = checks

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        about = pd.DataFrame({
            "Item": ["Generated by", "Source workbook", "Template version", "Generated on",
                     "Default amplification efficiency", "Acknowledgement"],
            "Value": [f"{__app_name__} v{__version__} (TÜBİTAK UME)", p.meta.get("filename", ""),
                      p.meta.get("template_version", ""), datetime.now().strftime("%Y-%m-%d %H:%M"),
                      f"{p.efficiency:.2f}", ACK],
        })
        if findings:
            about = pd.concat([about, pd.DataFrame({"Item": [f"Finding {i + 1}" for i in range(len(findings))],
                                                    "Value": findings})], ignore_index=True)
        about.to_excel(xw, sheet_name="About", index=False)
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name[:31], index=False)
        head_fill = PatternFill("solid", fgColor="1C5CAB")
        for ws in xw.book.worksheets:
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = head_fill
                c.alignment = Alignment(vertical="center", wrap_text=True)
            ws.freeze_panes = "A2"
            _autofit(ws, 90 if ws.title == "About" else 60)
            for row in ws.iter_rows(min_row=2):
                for c in row:
                    if isinstance(c.value, float):
                        c.number_format = "0.000" if abs(c.value) < 10 else "0.0"
        xw.book["About"].column_dimensions["B"].width = 110
        for row in xw.book["About"].iter_rows(min_row=2):
            row[1].alignment = Alignment(wrap_text=True, vertical="top")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# HTML report
# ---------------------------------------------------------------------------

def to_html(p: Processed, aps: float, budget_levels: list[tuple[str, float]], remaining: float,
            checks: pd.DataFrame | None = None, author: str = "") -> str:
    findings = render_findings(key_findings(p, aps))
    inv = p.inventory
    k = {
        "Assays in inventory": len(inv),
        "Kits with IFU data": int((inv["has_lod"] | inv["has_precision"]).sum()) if len(inv) else 0,
        "LoD entries": len(p.lod),
        "Precision entries": int(p.precision["cv_used"].notna().sum()) if len(p.precision) else 0,
    }
    kpis = "".join(f"<div class='kpi'><b>{v}</b><span>{html.escape(n)}</span></div>" for n, v in k.items())
    figs = []
    first = True
    tc_units = [u for u in p.lod["unit_eff"].value_counts().index] if len(p.lod) else []
    sections = []
    for u in tc_units[:2]:
        figs.append((f"LoD per kit – {u}", ch.lod_strip(p.lod, u)))
    figs.append(("Strain dependence of LoD within kits", ch.lod_spread(strain_spread(p.lod))))
    figs.append(("Imprecision per kit and component (95 % CI of the SD)", ch.cv_dots(p.precision)))
    figs.append(("Traceability-chain uncertainty budget", ch.budget_bars(
        budget_levels, aps, remaining, p.precision["cv_used"] if len(p.precision) else None)))
    for title, fig in figs:
        sections.append(f"<h3>{html.escape(title)}</h3>" + _fig(fig, first))
        first = False

    q = ""
    if checks is not None and not checks.empty:
        q = _table(checks.groupby(["Severity", "Check"]).size().reset_index(name="Count"))

    budget_df = pd.DataFrame(
        [{"Level": n, "u (%)": v} for n, v in budget_levels]
        + [{"Level": "Combined (RSS)", "u (%)": m.combine(*[v for _, v in budget_levels])},
           {"Level": "APS (maximum allowable standard uncertainty)", "u (%)": aps},
           {"Level": "Remaining for routine kit imprecision", "u (%)": remaining}])

    now = datetime.now().strftime("%d %B %Y, %H:%M")
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>XMET A1.1.4 – IVD state-of-the-art report</title><style>{CSS}</style></head><body><main>
<header>{logo_tag()}<div class="kicker">XMET (25HLT01) · Activity A1.1.4</div>
<h1>State of the art of nucleic-acid IVDs from instructions for use</h1>
<div class="meta">Source workbook: {html.escape(str(p.meta.get('filename', '')))} · template v{html.escape(str(p.meta.get('template_version', '–')))}
 · generated {now}{(' · ' + html.escape(author)) if author else ''}</div></header>
<div class="kpis">{kpis}</div>
<h2>Key findings</h2><ul class="findings">{''.join(f'<li>{html.escape(f)}</li>' for f in findings)}</ul>
<p class="note">All values are taken from manufacturers’ IFUs as recorded in the workbook. Entries that have not been
verified by a second reviewer are preliminary and must not be cited as final.</p>
<h2>Summary by target group</h2>{_table(pathogen_summary(p))}
<h2>Figures</h2>{''.join(sections)}
<h2 class="pagebreak">Within-kit LoD spread across strains</h2>{_table(strain_spread(p.lod))}
<h2>Pooled imprecision per kit</h2>{_table(precision_by_kit(p.precision))}
<h2>Uncertainty budget along the calibration hierarchy</h2>{_table(budget_df)}
<p class="note">Relative standard uncertainties combined by root-sum-of-squares (ISO 17511:2020 calibration hierarchy).
The remaining budget is √(APS² − Σu²).</p>
<h2>Data quality</h2>{q or "<p class='note'>No checks run.</p>"}
<h2>Methods</h2>
<p><b>CV from SD of Ct.</b> CV = √(exp((SD<sub>Ct</sub>·ln(1+E))²) − 1), assuming log-normally distributed
concentrations; E = {p.efficiency:.2f} where the IFU does not state the efficiency. The 95 % confidence interval of the
SD uses the χ² distribution with n − 1 degrees of freedom (approximate for nested designs).</p>
<p><b>LoD harmonisation.</b> Copy-based units are converted to copies/mL with
(elution volume / template volume) ÷ (sample volume / 1000) assuming complete recovery, or with a factor entered in the
workbook. Infectivity units (TCID50, PFU, CEID50, FFU) are kept separate.</p>
<p><b>Target uncertainty.</b> u<sub>ref</sub> ≤ f × APS for the higher-order reference; APS options follow the
Milan 2014 consensus (model 3: state of the art).</p>
<footer>Prepared by TÜBİTAK UME with {__app_name__} v{__version__}. {html.escape(ACK)}</footer>
</main></body></html>"""
