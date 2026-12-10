"""Plotly figures with one consistent visual system.

Colour rules: categorical hues in fixed order; at most three hues in a
scatter (further categories fall back to grey plus a distinct marker symbol);
ordinal stages use one blue ramp; status colours are never used for series.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from ..core import metrology as m
from ..core.theme import *  # noqa: F401,F403 – palette, base_layout, styles
from ..core.theme import _style
from .processing import STATUS_ORDER

# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------

def status_bars(inv: pd.DataFrame, tr=str) -> go.Figure:
    counts = inv["status"].value_counts().reindex(STATUS_ORDER, fill_value=0)
    # STATUS_ORDER is the template's own fixed vocabulary, not free text a
    # reviewer typed, so the labels can be translated for the axis.
    counts.index = [tr(str(x)) for x in counts.index]
    fig = go.Figure(go.Bar(
        x=counts.values, y=counts.index, orientation="h",
        marker=dict(color=BLUE_RAMP[: len(counts)], line=dict(color=SURFACE, width=2), cornerradius=4),
        text=counts.values, textposition="outside", textfont=dict(color=INK2),
        hovertemplate="%{y}: %{x}<extra></extra>", cliponaxis=False,
    ))
    fig.update_xaxes(range=[0, max(counts.max(), 1) * 1.15])
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(title=tr("Kits"), showgrid=True)
    return base_layout(fig, tr("Review progress per kit"), height=280, legend=False)


def count_bars(series: pd.Series, title: str, xlabel: str = "Count", top: int = 12, height=None,
               tr=str) -> go.Figure:
    s = series.dropna().astype(str).value_counts()
    if s.empty:
        return empty_figure(tr(("No data")))
    if len(s) > top:
        s = pd.concat([s.iloc[:top], pd.Series({tr("Other"): s.iloc[top:].sum()})])
    fig = go.Figure(go.Bar(
        x=s.values, y=s.index, orientation="h",
        marker=dict(color=SERIES[0], line=dict(color=SURFACE, width=2), cornerradius=4),
        text=s.values, textposition="outside", textfont=dict(color=INK2),
        hovertemplate="%{y}: %{x}<extra></extra>", cliponaxis=False,
    ))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(title=xlabel, range=[0, s.max() * 1.15])
    return base_layout(fig, title, height=height or max(220, 34 * len(s) + 80), legend=False)


# ---------------------------------------------------------------------------
# LoD
# ---------------------------------------------------------------------------

def lod_strip(lod: pd.DataFrame, unit: str, use_cpml: bool = False) -> go.Figure:
    col = "lod_cpml" if use_cpml else "lod_value"
    d = lod[lod[col].notna() & (lod[col] > 0)]
    if not use_cpml:
        d = d[d["unit_eff"] == unit]
    if d.empty:
        return empty_figure(f"No LoD values in {unit}")
    fig = go.Figure()
    for i, (grp, g) in enumerate(d.groupby("target_group", sort=True)):
        color, sym = _style(TARGET_STYLE, grp, i)
        fig.add_trace(go.Scatter(
            x=g[col], y=g["kit_label"], mode="markers", name=grp,
            marker=dict(color=color, symbol=sym, size=11, line=dict(color=SURFACE, width=2), opacity=0.95),
            customdata=np.stack([g["target"].astype(str), g["material_details"].astype(str).str[:70],
                                 g["lod_criterion"].astype(str).str[:50], g["subtype"]], axis=-1),
            hovertemplate=("<b>%{y}</b><br>%{customdata[0]}<br>LoD: %{x:.3g} " + unit +
                           "<br>Strain/material: %{customdata[1]}<br>Subtype/lineage: %{customdata[3]}"
                           "<br>Criterion: %{customdata[2]}<extra></extra>"),
        ))
    fig.update_xaxes(type="log", title=f"LoD ({unit}, log scale)", dtick=1, exponentformat="power")
    fig.update_yaxes(showgrid=False, categoryorder="category descending")
    n = d["kit_label"].nunique()
    return base_layout(fig, None, height=max(260, 42 * n + 110))


def lod_spread(spread: pd.DataFrame, tr=str) -> go.Figure:
    if spread.empty:
        return empty_figure(tr("No kit reports more than one strain per target and unit"))
    d = spread.copy()
    d["label"] = (d["Kit"] + " – " + d["Target / analyte"].str.replace("Influenza ", "Flu ").str.slice(0, 28)
                  + " (" + d["Unit"] + ")")
    d = d.sort_values("Fold range")
    fig = go.Figure()
    for _, r in d.iterrows():
        fig.add_trace(go.Scatter(x=[r["Lowest LoD"], r["Highest LoD"]], y=[r["label"]] * 2, mode="lines",
                                 line=dict(color=AXIS, width=2), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(
        x=d["Lowest LoD"], y=d["label"], mode="markers", name=tr("Lowest LoD (most sensitive strain)"),
        marker=dict(color=SERIES[0], size=10, line=dict(color=SURFACE, width=2)),
        customdata=d[["Strain (lowest)"]], hovertemplate="%{customdata[0]}<br>%{x:.3g}<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=d["Highest LoD"], y=d["label"], mode="markers+text", name=tr("Highest LoD (least sensitive strain)"),
        marker=dict(color=SERIES[1], symbol="diamond", size=10, line=dict(color=SURFACE, width=2)),
        text=[f"  {v:.0f}×" if v >= 10 else f"  {v:.1f}×" for v in d["Fold range"]], textposition="middle right",
        textfont=dict(color=INK2, size=11),
        customdata=d[["Strain (highest)"]], hovertemplate="%{customdata[0]}<br>%{x:.3g}<extra></extra>"))
    fig.update_xaxes(type="log", title=tr("LoD (original unit, log scale)"), dtick=1, exponentformat="power")
    fig.update_yaxes(showgrid=False)
    return base_layout(fig, None, height=max(260, 34 * len(d) + 110))


# ---------------------------------------------------------------------------
# Precision
# ---------------------------------------------------------------------------

def cv_dots(prec: pd.DataFrame, show_ci: bool = True, tr=str) -> go.Figure:
    d = prec[prec["cv_used"].notna()].copy()
    if d.empty:
        return empty_figure(tr("No precision data with SD Ct or CV"))
    d["y"] = d["kit_label"] + " · " + d["target_group"].str.replace("Influenza ", "Flu ")
    fig = go.Figure()
    for i, (comp, g) in enumerate(d.groupby("component_short", sort=False)):
        color, sym = _style(COMPONENT_STYLE, comp, i)
        err = None
        if show_ci and g["cv_hi"].notna().any():
            err = dict(type="data", symmetric=False, array=(g["cv_hi"] - g["cv_used"]).clip(lower=0),
                       arrayminus=(g["cv_used"] - g["cv_lo"]).clip(lower=0), color=color, thickness=1.5, width=0)
        fig.add_trace(go.Scatter(
            x=g["cv_used"], y=g["y"], mode="markers", name=comp, error_x=err,
            marker=dict(color=color, symbol=sym, size=10, line=dict(color=SURFACE, width=2)),
            customdata=np.stack([g["level"].astype(str).str[:40], g["sd_ct"].round(3).astype(str),
                                 g["n"].astype("Int64").astype(str), g["mean_ct"].astype(str),
                                 g["cv_source"], g["component"].astype(str)], axis=-1),
            hovertemplate=("<b>%{y}</b><br>%{customdata[5]} – %{customdata[0]}<br>CV: %{x:.1f} %"
                           "<br>SD Ct: %{customdata[1]} (n = %{customdata[2]}), mean Ct %{customdata[3]}"
                           "<br>%{customdata[4]}<extra></extra>"),
        ))
    fig.update_xaxes(title=tr("CV of concentration (%)"), rangemode="tozero")
    fig.update_yaxes(showgrid=False, categoryorder="category descending")
    return base_layout(fig, None, height=max(280, 40 * d["y"].nunique() + 120))


def cv_curve(prec: pd.DataFrame, efficiencies=(0.9, 1.0), aps: float | None = None, tr=str) -> go.Figure:
    sd = np.linspace(0, 1.0, 101)
    fig = go.Figure()
    dashes = ["dot", "solid", "dash"]
    for i, e in enumerate(efficiencies):
        fig.add_trace(go.Scatter(x=sd, y=m.cv_from_sd_ct(sd, e), mode="lines", name=f"E = {e:.0%}",
                                 line=dict(color=INK2 if e == 1.0 else MUTED, width=2, dash=dashes[i % 3]),
                                 hovertemplate="SD Ct %{x:.2f} → CV %{y:.1f} %<extra></extra>"))
    d = prec[prec["sd_ct"].notna()]
    if not d.empty:
        fig.add_trace(go.Scatter(
            x=d["sd_ct"], y=d["cv_calc"], mode="markers", name=tr("IFU precision entries"),
            marker=dict(color=SERIES[0], size=9, line=dict(color=SURFACE, width=2)),
            customdata=np.stack([d["kit_label"], d["component_short"], d["level"].astype(str).str[:30]], axis=-1),
            hovertemplate="%{customdata[0]}<br>%{customdata[1]} – %{customdata[2]}<br>SD Ct %{x:.2f} → CV %{y:.1f} %<extra></extra>"))
    if aps:
        fig.add_hline(y=aps, line=dict(color=CRITICAL, width=1.5, dash="dash"),
                      annotation_text=f"APS {aps:g} %", annotation_position="top left",
                      annotation_font=dict(color=CRITICAL))
    fig.update_xaxes(title=tr("SD of Ct (cycles)"), range=[0, 1.0])
    fig.update_yaxes(title=tr("CV of concentration (%)"), rangemode="tozero")
    return base_layout(fig, None, height=380)


# ---------------------------------------------------------------------------
# Uncertainty budget
# ---------------------------------------------------------------------------

def budget_bars(levels: list[tuple[str, float]], aps: float, remaining: float, observed: pd.Series | None, tr=str) -> go.Figure:
    names = [n for n, _ in levels]
    vals = [v for _, v in levels]
    cum = [m.combine(*vals[: i + 1]) for i in range(len(vals))]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=names, x=vals, orientation="h", name=tr("Standard uncertainty at this level"),
        marker=dict(color=SERIES[0], line=dict(color=SURFACE, width=2), cornerradius=4),
        hovertemplate="%{y}: u = %{x:.2f} %<extra></extra>"))
    fig.add_trace(go.Scatter(
        y=names, x=cum, mode="markers+lines", name=tr("Combined up to this level (RSS)"),
        marker=dict(color=SERIES[1], symbol="diamond", size=10, line=dict(color=SURFACE, width=2)),
        line=dict(color=SERIES[1], width=2, dash="dot"),
        hovertemplate="Combined to %{y}: %{x:.2f} %<extra></extra>"))
    if np.isfinite(remaining):
        fig.add_trace(go.Bar(
            y=[tr("Available for routine kit imprecision")], x=[remaining], orientation="h",
            name=tr("Remaining budget"), marker=dict(color=GOOD, line=dict(color=SURFACE, width=2), cornerradius=4),
            text=[f"{remaining:.1f} %"], textposition="outside", textfont=dict(color=INK2),
            hovertemplate="Remaining for routine imprecision: %{x:.2f} %<extra></extra>"))
    if observed is not None and len(observed.dropna()):
        o = observed.dropna()
        fig.add_trace(go.Box(
            x=o, y=["Observed kit CV (IFUs)"] * len(o), orientation="h", name="Observed kit CV (IFUs)",
            marker=dict(color=SERIES[2], size=6), line=dict(color=SERIES[2], width=1.5),
            fillcolor="rgba(27,175,122,0.15)", boxpoints="all", jitter=0.4, pointpos=0,
            hovertemplate="CV %{x:.1f} %<extra></extra>"))
    fig.add_vline(x=aps, line=dict(color=CRITICAL, width=2, dash="dash"),
                  annotation_text=f"APS = {aps:.3g} %", annotation_position="bottom right",
                  annotation_font=dict(color=CRITICAL, size=12))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(title=tr("Relative standard uncertainty (%)"), rangemode="tozero")
    n = len(names) + 2
    fig = base_layout(fig, None, height=60 * n + 160)
    fig.update_layout(legend=dict(y=1.04), margin=dict(t=70))
    return fig


# ---------------------------------------------------------------------------
# EUDAMED
# ---------------------------------------------------------------------------

SCOPE_STYLE = {"Yes": SERIES[0], "Check": SERIES[3], "No": "#c3c2b7", "Not classified": "#e1e0d9"}


def eudamed_scope(eud: pd.DataFrame, tr=str) -> go.Figure:
    if eud.empty:
        return empty_figure(tr("No EUDAMED records"))
    t = eud.groupby(["search_label", "in_scope"]).size().unstack(fill_value=0)
    fig = go.Figure()
    for col in ["Yes", "Check", "No", "Not classified"]:
        if col in t:
            fig.add_trace(go.Bar(
                y=t.index, x=t[col], orientation="h", name={"Yes": "In scope", "Check": "Influenza target to verify",
                                                            "No": "Out of scope"}.get(col, col),
                marker=dict(color=SCOPE_STYLE[col], line=dict(color=SURFACE, width=2)),
                hovertemplate="%{y}<br>%{x} Basic UDI-DI records<extra></extra>"))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(title=tr("Basic UDI-DI records"))
    return base_layout(fig, None, height=110 + 55 * len(t))


def stacked_by(eud: pd.DataFrame, row: str, col: str, order: list | None = None, top: int = 10, tr=str) -> go.Figure:
    d = eud[eud[row].notna()]
    if d.empty:
        return empty_figure(tr(("No data")))
    keep = d[row].value_counts().index[:top]
    d = d[d[row].isin(keep)]
    t = d.groupby([row, col]).size().unstack(fill_value=0)
    t = t.loc[t.sum(axis=1).sort_values(ascending=False).index]
    cols = order or list(t.columns)
    fig = go.Figure()
    for i, c in enumerate([c for c in cols if c in t]):
        fig.add_trace(go.Bar(y=t.index, x=t[c], orientation="h", name=str(c),
                             marker=dict(color=SERIES[i] if i < 3 else MUTED, line=dict(color=SURFACE, width=2)),
                             hovertemplate="%{y}: %{x}<extra>" + str(c) + "</extra>"))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(title=tr("Basic UDI-DI records"))
    return base_layout(fig, None, height=110 + 34 * len(t))


# ---------------------------------------------------------------------------
# EQA
# ---------------------------------------------------------------------------

def eqa_vs_ifu(rows: pd.DataFrame, tr=str) -> go.Figure:
    """rows: columns Group, CV_kit, CV_eqa."""
    if rows.empty:
        return empty_figure(tr("Enter EQA data to compare"))
    fig = go.Figure()
    fig.add_trace(go.Bar(y=rows["Group"], x=rows["CV_kit"], orientation="h", name=tr("Kit reproducibility (IFU)"),
                         marker=dict(color=SERIES[0], line=dict(color=SURFACE, width=2), cornerradius=4)))
    fig.add_trace(go.Bar(y=rows["Group"], x=rows["CV_eqa"], orientation="h", name=tr("Between-laboratory (EQA)"),
                         marker=dict(color=SERIES[1], line=dict(color=SURFACE, width=2), cornerradius=4)))
    fig.update_layout(barmode="group")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(title=tr("CV of concentration (%)"))
    return base_layout(fig, None, height=140 + 60 * len(rows))
