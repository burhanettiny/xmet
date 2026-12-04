"""Self-contained HTML record of a dPCR value assignment (A1.4.7, A1.5.4).

The record is written so that a reader who was not at the bench can follow how
the assigned value and its uncertainty were arrived at: the settings the
operator supplied, the data behind each component, the components themselves,
and the statement that comes out of them. Nothing is recomputed differently
here — the report prints the same numbers the module displays.
"""

from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go

from .core.report import _fig, _table, kpi_row, shell


def _block(title: str, body: str) -> str:
    return f"<h2>{html.escape(title)}</h2>{body}"


def _p(text: str) -> str:
    return f"<p>{text}</p>"


def to_html(*, settings: dict, budget: pd.DataFrame | None, statement: str | None, k: float,
            characterisation: dict | None = None, homogeneity: dict | None = None,
            stability: dict | None = None, short_stability: dict | None = None,
            replicates: dict | None = None, figures: list[tuple[str, go.Figure]] | None = None,
            data: dict[str, pd.DataFrame] | None = None, material: str = "", operator: str = "",
            synthetic: bool = False, target_u: float = 20.0) -> str:
    """Build the record. Every argument is optional except the settings, so a
    partially completed study still produces an honest, incomplete record."""
    parts: list[str] = []

    if synthetic:
        parts.append("<p class='warn'><b>Computer-generated data.</b> This record was produced from the "
                     "module's synthetic example, not from measurements. It illustrates the format and must "
                     "not be cited as a result.</p>")

    u_c = float(budget.iloc[-2]["u_rel (%)"]) if budget is not None and len(budget) >= 2 else None
    kpis = {}
    if statement:
        kpis["Assigned value"] = statement.split(" ±")[0]
    if u_c is not None:
        kpis[f"Expanded uncertainty (k = {k:g})"] = f"{k * u_c:.1f} %"
    if characterisation:
        kpis["Runs characterised"] = characterisation["p"]
    if homogeneity:
        kpis["Units tested"] = homogeneity["a"]
    if kpis:
        parts.append(kpi_row(kpis))

    if statement:
        parts.append(_block("Assigned value", _p(
            f"<b style='font-size:17px'>{html.escape(statement)}</b>") + _p(
            "The expanded uncertainty covers characterisation, between-unit homogeneity and stability over "
            "the stated shelf life, combined by root-sum-of-squares as independent contributions "
            "(ISO Guide 35 / ISO 33405). It does not cover anything the user does to the material after "
            "receipt.")))

    parts.append(_block("Measurement settings", _table(
        pd.DataFrame(settings.items(), columns=["Setting", "Value"]), max_rows=40)) + _p(
        "<span class='note'>The partition volume and its uncertainty are properties of the instrument and "
        "the chemistry in use; a nominal figure from a manufacturer is not a measured one.</span>"))

    if replicates and replicates.get("N", 0) >= 2:
        parts.append(_block("Replicate reactions", _table(replicates["table"])))

    rows = []
    if characterisation:
        c = characterisation
        rows.append(["Characterisation", f"{c['p']} runs",
                     f"value {c['value']:,.4g}; within-run CV {c['cv_within_rel']:.2f} %, "
                     f"between-run CV {c['cv_between_rel']:.2f} %; u_char = s(run means)/√p"])
    if homogeneity:
        h = homogeneity
        rows.append(["Between-unit homogeneity", f"F = {h['F']:.2f} (p = {h['p']:.3f})",
                     f"s_bb = {h['s_bb_rel']:.2f} %, u*_bb = {h['u_star_rel']:.2f} % → "
                     f"u_hom = {h['u_hom_rel']:.2f} % ({h['basis']})"])
    if stability:
        s = stability
        rows.append(["Long-term stability",
                     f"slope {s['slope_rel_per_unit']:+.3f} %/unit (p = {s['p_slope']:.3f})",
                     ("A significant trend was found; the shelf life should be shortened or the value "
                      "corrected for degradation. " if s["significant"] else "")
                     + f"u_lts = {s['u_stab_rel']:.2f} % over {s['shelf_life']:g} time units"])
    if short_stability:
        s = short_stability
        rows.append(["Short-term (transport) stability", f"slope p = {s['p_slope']:.3f}",
                     f"u_sts = {s['u_stab_rel']:.2f} % over {s['shelf_life']:g} time units"])
    if rows:
        parts.append(_block("Studies", _table(
            pd.DataFrame(rows, columns=["Study", "Test", "Result"]))))

    if budget is not None:
        verdict = ""
        if u_c is not None:
            meets = k * u_c < target_u
            verdict = _p(f"<span class='note'>XMET target for dPCR reference measurement procedures: "
                         f"expanded uncertainty below {target_u:g} %. This budget "
                         f"{'meets' if meets else 'does not meet'} it.</span>")
        parts.append(_block("Uncertainty budget", _table(budget, max_rows=30) + verdict))

    for i, (title, fig) in enumerate(figures or []):
        parts.append(f"<h3>{html.escape(title)}</h3>" + _fig(fig, first=(i == 0)))

    for name, df in (data or {}).items():
        if df is not None and len(df.dropna(how="all")):
            parts.append(_block(f"Data · {name}", _table(df, max_rows=80)))

    parts.append(_block("Methods", "".join([
        _p("<b>Concentration from partition counts.</b> λ = −ln(1 − k/n) copies per partition, "
           "with u_rel(λ) = √(p/(n(1−p)))/λ from the binomial counting statistics, where "
           "p = k/n. The concentration in the reaction is λ/V, and in the sample it is scaled by the "
           "reaction and template volumes and by the dilution."),
        _p("<b>Homogeneity.</b> One-way ANOVA between units: s_bb = √((MSB − MSW)/n₀), and "
           "u*_bb = √(MSW/n₀)·(2/ν_w)^¼ as the detection limit of the study. The larger "
           "of the two is carried into the budget, so a study that cannot see inhomogeneity does not get "
           "credit for finding none."),
        _p("<b>Stability.</b> Ordinary least squares of value against time; u = |slope| × time × a "
           "factor from the standard error of the slope, so a flat but noisy study still contributes."),
        _p("<b>Combination.</b> Relative standard uncertainties combined by root-sum-of-squares and "
           "multiplied by k to give the expanded uncertainty (JCGM 100, GUM)."),
    ])))

    meta = " · ".join(x for x in [html.escape(material) if material else "", "Module 3"] if x)
    return shell(title="XMET – dPCR value assignment record",
                 kicker="XMET (25HLT01) · Activities A1.4.7, A1.5.4, A2.2.6",
                 heading="Value assignment of a reference material by digital PCR",
                 meta=meta, body="\n".join(parts), author=operator)
