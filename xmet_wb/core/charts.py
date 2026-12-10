"""Generic figures reused by several modules."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .theme import AXIS, CRITICAL, GOOD, INK, INK2, MUTED, SERIES, SURFACE, base_layout, empty_figure

SEQ_BLUE = [[0.0, "#f3f2ee"], [0.25, "#cde2fb"], [0.5, "#86b6ef"], [0.75, "#2a78d6"], [1.0, "#104281"]]


def heatmap(df: pd.DataFrame, zmin=None, zmax=None, fmt: str = ".1f", title: str | None = None,
            colorbar_title: str = "", height: int | None = None, text_suffix: str = "",
            tr=str) -> go.Figure:
    if df is None or df.empty:
        return empty_figure(tr("No data"))
    z = df.to_numpy(dtype=float)
    zmin = np.nanmin(z) if zmin is None else zmin
    zmax = np.nanmax(z) if zmax is None else zmax
    mid = (zmin + zmax) / 2
    text = [[("" if np.isnan(v) else f"{v:{fmt}}{text_suffix}") for v in row] for row in z]
    fig = go.Figure(go.Heatmap(
        z=z, x=[str(c) for c in df.columns], y=[str(i) for i in df.index], zmin=zmin, zmax=zmax,
        colorscale=SEQ_BLUE, xgap=2, ygap=2, text=text, texttemplate="%{text}",
        textfont=dict(size=12), hovertemplate="%{y}<br>%{x}: %{z:" + fmt + "}" + text_suffix + "<extra></extra>",
        colorbar=dict(title=dict(text=colorbar_title, side="right"), thickness=12, outlinewidth=0),
    ))
    fig.update_xaxes(side="top", tickangle=-30, showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return base_layout(fig, title, height=height or (120 + 46 * len(df)), legend=False)


def hbar_interval(labels, values, lo=None, hi=None, xlabel: str = "", color: str = SERIES[0],
                  ref: float | None = None, ref_label: str = "", fmt: str = ".1f", height: int | None = None,
                  hover_extra=None) -> go.Figure:
    labels = list(labels)
    values = np.asarray(values, dtype=float)
    err = None
    if lo is not None and hi is not None:
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        err = dict(type="data", symmetric=False, array=np.clip(hi - values, 0, None),
                   arrayminus=np.clip(values - lo, 0, None), color=INK2, thickness=1.5, width=6)
    fig = go.Figure(go.Bar(
        y=labels, x=values, orientation="h", error_x=err,
        marker=dict(color=color, line=dict(color=SURFACE, width=2), cornerradius=4),
        text=[f"{v:{fmt}}" for v in values], textposition="inside", insidetextanchor="start",
        textfont=dict(color="#ffffff"),
        customdata=hover_extra, hovertemplate="%{y}: %{x:" + fmt + "}<extra></extra>",
    ))
    if ref is not None:
        fig.add_vline(x=ref, line=dict(color=CRITICAL, dash="dash", width=1.5), annotation_text=ref_label,
                      annotation_position="top right", annotation_font=dict(color=CRITICAL))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(title=xlabel, rangemode="tozero")
    return base_layout(fig, None, height=height or (110 + 44 * len(labels)), legend=False)


__all__ = ["heatmap", "hbar_interval", "SEQ_BLUE", "AXIS", "GOOD", "MUTED"]
