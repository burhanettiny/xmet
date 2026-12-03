"""Shared visual system for all Workbench figures.

Colour rules: categorical hues in fixed order; at most three hues in a
scatter (further categories fall back to grey plus a distinct marker symbol);
ordinal stages use one blue ramp; status colours are never used for series.
"""

from __future__ import annotations

import plotly.graph_objects as go

# palette -------------------------------------------------------------------
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
BLUE_RAMP = ["#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281"]  # ordinal (>= step 250)
CRITICAL = "#d03b3b"
GOOD = "#0ca30c"
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

TARGET_STYLE = {
    "Influenza A": (SERIES[0], "circle"),
    "Influenza B": (SERIES[1], "diamond"),
    "Influenza A/B": (SERIES[2], "square"),
}
COMPONENT_STYLE = {
    "Repeatability": (SERIES[0], "circle"),
    "Within-lab": (SERIES[1], "diamond"),
    "Reproducibility": (SERIES[2], "square"),
}
FALLBACK_SYMBOLS = ["triangle-up", "x", "star", "hexagon", "cross"]


def _style(mapping: dict, key, i: int):
    if key in mapping:
        return mapping[key]
    return (MUTED, FALLBACK_SYMBOLS[i % len(FALLBACK_SYMBOLS)])


def base_layout(fig: go.Figure, title: str | None = None, height: int = 420, legend: bool = True) -> go.Figure:
    fig.update_layout(
        template="none",
        title=dict(text=title, x=0, xanchor="left", font=dict(size=15, color=INK)) if title else None,
        font=dict(family=FONT, size=12, color=INK2),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        height=height,
        margin=dict(l=10, r=20, t=50 if title else 20, b=10),
        hoverlabel=dict(bgcolor="white", bordercolor=AXIS, font=dict(family=FONT, size=12, color=INK)),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, title=None, traceorder="normal",
                    font=dict(size=12, color=INK2), bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=AXIS, zeroline=False, ticks="outside", tickcolor=AXIS,
                     title_font=dict(size=12, color=INK2), automargin=True)
    fig.update_yaxes(gridcolor=GRID, linecolor=AXIS, zeroline=False, ticks="outside", tickcolor=AXIS,
                     title_font=dict(size=12, color=INK2), automargin=True)
    return fig


def empty_figure(message: str, height: int = 220) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(size=13, color=MUTED), x=0.5, y=0.5,
                       xref="paper", yref="paper")
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return base_layout(fig, height=height, legend=False)


