"""Module 5 – Conformity assessment against maximum permissible uncertainty (A2.5.2–A2.5.4, D5)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from scipy import stats

from xmet_wb import conformity as cf
from xmet_wb.core.theme import AXIS, CRITICAL, GOOD, INK2, MUTED, SERIES, SURFACE, base_layout
from views.shared import col_labels, csv_button, excel_button, kpi, page_header, show, t

INF = float("inf")


def _limits_inputs(prefix: str):
    c = st.columns(4)
    two = c[0].selectbox(t("Specification"), ["Two-sided", "Upper limit only", "Lower limit only"],
                         key=f"{prefix}_sided", format_func=t)
    tl = -INF
    tu = INF
    if two in ("Two-sided", "Lower limit only"):
        tl = c[1].number_input(t("Lower tolerance limit TL"), value=None, step=1.0, format="%g",
                               key=f"{prefix}_tl", placeholder=t("from the specification"))
    if two in ("Two-sided", "Upper limit only"):
        tu = c[2].number_input(t("Upper tolerance limit TU"), value=None, step=1.0, format="%g",
                               key=f"{prefix}_tu", placeholder=t("from the specification"))
    u = c[3].number_input(t("Standard uncertainty u of the result"), min_value=1e-9, value=None, step=0.5,
                          format="%g", key=f"{prefix}_u", placeholder=t("your own u"),
                          help=t("Standard (k = 1) uncertainty, in the same unit as the limits."))
    if u is None or (two in ("Two-sided", "Lower limit only") and tl is None) \
            or (two in ("Two-sided", "Upper limit only") and tu is None):
        st.info(t("Enter the specification limits and the uncertainty of your result. Nothing is pre-filled: "
                "these are properties of your own method and specification."), icon=":material/edit:")
        return None
    tl = -INF if tl is None else tl
    tu = INF if tu is None else tu
    if np.isfinite(tl) and np.isfinite(tu) and tl >= tu:
        st.error(t("The lower tolerance limit must be below the upper limit."))
        return None
    return tl, tu, u


def _rule_inputs(u: float, prefix: str):
    c = st.columns([2, 1, 1])
    mode = c[0].selectbox(t("Decision rule"), cf.MODES, format_func=lambda m: cf.MODE_LABELS[m], index=1,
                          key=f"{prefix}_mode",
                          help=t("Simple acceptance shares the risk between the parties. Guarded acceptance "
                               "protects the user of the result; guarded rejection protects the producer."))
    g = 0.0
    if mode != "simple":
        how = c[1].radio(t("Guard band from"), ["Target risk", "Multiplier g"], key=f"{prefix}_how", format_func=t)
        if how == "Target risk":
            target = c[2].select_slider("Target specific risk at the limit", [0.005, 0.01, 0.025, 0.05, 0.10],
                                        value=0.025, format_func=lambda v: f"{v:.1%}", key=f"{prefix}_target")
            g = cf.g_for_specific_risk(target)
            c[2].caption(t("g = {g}, guard band w = {w}").format(g=f"{g:.2f}", w=f"{g * u:.3g}"))
        else:
            g = c[2].number_input("g", min_value=0.0, max_value=6.0, value=1.64, step=0.01,
                                  key=f"{prefix}_g")
            c[2].caption(t("Guard band w = {w}; risk at the limit {risk}")
            .format(w=f"{g * u:.3g}", risk=f"{stats.norm.sf(g):.1%}"))
    return mode, g


def render():
    page_header(t("Module 5 · A2.5.2–A2.5.4 · Deliverable D5"), t("page.conformity.title"),
                t("A result that sits close to a specification limit cannot be judged without its uncertainty. "
                "This module applies the JCGM 106 framework: conformance probability, guard bands, specific and "
                "global risks, and whether a measurement procedure is fit for its maximum permissible uncertainty."))
    t1, t2, t3, t4 = st.tabs([t("Single result"), t("Risk analysis"), t("Batch of results"), t("Procedure vs MPU")])
    with t1:
        _single()
    with t2:
        _risk()
    with t3:
        _batch()
    with t4:
        _capability()


# ---------------------------------------------------------------------------

def _single():
    st.markdown(t("##### Specification and result"))
    limits = _limits_inputs("s")
    if limits is None:
        return
    tl, tu, u = limits
    y = st.number_input(t("Measured value y"), value=None, step=1.0, format="%g", key="s_y",
                        placeholder=t("the result to be judged"))
    if y is None:
        st.info(t("Enter the measured value."), icon=":material/edit:")
        return
    st.markdown(t("##### Decision rule"))
    mode, g = _rule_inputs(u, "s")
    a = cf.assess(y, u, tl, tu, g, mode)
    if a["empty_acceptance"]:
        st.error(t("The guard band is wider than the tolerance interval, so no result could ever be accepted. "
                 "Reduce the uncertainty, widen the specification or accept a higher risk."),
                 icon=":material/error:")
        return

    k = st.columns(4)
    kpi(k[0], a["decision"], t("Decision"),
        t("acceptance interval {low} … {high}").format(low=_fmt(a["al"]), high=_fmt(a["au"])))
    kpi(k[1], f"{a['pc']:.1%}", t("Conformance probability"), t("that the measurand is within specification"))
    kpi(k[2], f"{a['specific_risk']:.1%}", t("Specific risk of this decision"), a["risk_type"])
    kpi(k[3], _fmt(a["guard_band"]), t("Guard band w"), f"g = {a['g']:.2f}" if mode != "simple" else "no guard band")
    st.write("")
    show(_decision_figure(a), key="cf_single")

    st.markdown(f"Knowledge of the measurand after the measurement: **{y:g} ± {1.96 * u:.3g}** "
                f"(95 % coverage interval {_fmt(a['interval_95'][0])} … {_fmt(a['interval_95'][1])}). "
                + (f"The result is accepted, and the probability that the measurand is nevertheless outside the "
                   f"specification is **{1 - a['pc']:.1%}**."
                   if a["accepted"] else
                   f"The result is rejected, and the probability that the measurand is nevertheless within the "
                   f"specification is **{a['pc']:.1%}**."))
    st.caption(t("ILAC-G8 binary statement: a result is reported as 'pass' or 'fail' against the acceptance "
               "interval, and the decision rule, including the guard band, is stated with the result."))
    with st.expander(t("How small would the uncertainty have to be?")):
        tgt = st.select_slider("Target specific risk for this result", [0.01, 0.025, 0.05, 0.10],
                               value=0.05, format_func=lambda v: f"{v:.0%}", key="s_need")
        need = cf.u_for_target_risk(tl, tu, y, tgt)
        st.markdown(t("For the result {y} to carry a specific risk of at most {target}, the standard uncertainty "
                      "would have to be **{needed}** or smaller (currently {current}; {verdict}).")
                    .format(y=f"{y:g}", target=f"{tgt:.0%}", needed=f"{need:.3g}", current=f"{u:g}",
                            verdict=t("already sufficient") if u <= need
                            else t("a {factor}-fold reduction").format(factor=f"{u / need:.1f}")))


def _decision_figure(a):
    u, y = a["u"], a["y"]
    tl, tu, al, au = a["tl"], a["tu"], a["al"], a["au"]
    span_lo = min([v for v in (tl, al, y - 4 * u) if np.isfinite(v)])
    span_hi = max([v for v in (tu, au, y + 4 * u) if np.isfinite(v)])
    pad = 0.12 * (span_hi - span_lo)
    x = np.linspace(span_lo - pad, span_hi + pad, 500)
    pdf = stats.norm.pdf(x, y, u)
    inside = (x >= tl) & (x <= tu)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x[inside], y=pdf[inside], fill="tozeroy", mode="none",
                             fillcolor="rgba(42,120,214,0.25)", name="Within specification", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=pdf, mode="lines", line=dict(color=SERIES[0], width=2),
                             name="Knowledge of the measurand",
                             hovertemplate="%{x:.4g}<extra></extra>"))
    for v, lab, col in ((tl, "TL", CRITICAL), (tu, "TU", CRITICAL)):
        if np.isfinite(v):
            fig.add_vline(x=v, line=dict(color=col, width=2),
                          annotation_text=lab, annotation_position="top",
                          annotation_font=dict(color=col, size=12))
    for v, lab in ((al, "AL"), (au, "AU")):
        if np.isfinite(v) and abs(v - (tl if lab == "AL" else tu)) > 1e-12:
            fig.add_vline(x=v, line=dict(color=INK2, width=1.5, dash="dash"),
                          annotation_text=lab, annotation_position="bottom",
                          annotation_font=dict(color=INK2, size=12))
    fig.add_trace(go.Scatter(x=[y], y=[0], mode="markers+text",
                             marker=dict(color=SERIES[1], size=13, symbol="diamond",
                                         line=dict(color=SURFACE, width=2)),
                             text=["  y"], textposition="middle right", textfont=dict(color=SERIES[1]),
                             name="Measured value", hovertemplate=f"y = {y:.4g}<extra></extra>"))
    fig.update_yaxes(title="Probability density", rangemode="tozero", showticklabels=False,
                     range=[0, float(pdf.max()) * 1.6])
    fig.update_xaxes(title="Value of the measurand")
    return base_layout(fig, None, height=380)


# ---------------------------------------------------------------------------

def _risk():
    st.markdown(t("Specific risk concerns one result. **Global risk** is the risk over the whole population of "
                "items tested, and needs a prior: what the distribution of true values looks like before "
                "measurement."))
    limits = _limits_inputs("r")
    if limits is None:
        return
    tl, tu, u = limits
    mode, g = _rule_inputs(u, "r")
    al, au = cf.acceptance_limits(tl, tu, u, g, mode)
    if al > au:
        st.error(t("The guard band is wider than the tolerance interval; no result could be accepted."))
        return
    c = st.columns(2)
    m0 = c[0].number_input(t("Prior mean of the production/population"), value=None, step=1.0, format="%g",
                           key="r_m0", placeholder=t("from your own data"))
    s0 = c[1].number_input(t("Prior standard deviation"), min_value=1e-9, value=None, step=1.0,
                           format="%g", key="r_s0", placeholder=t("from your own data"),
                           help=t("Dispersion of true values in the population, not the measurement uncertainty."))
    if m0 is None or s0 is None:
        st.info(t("Global risk depends on how the true values are distributed before measurement. That prior has "
                "to come from your own production or survey data; it is not assumed here."),
                icon=":material/edit:")
        return
    try:
        gr = cf.global_risks(tl, tu, u, al, au, m0, s0)
    except ValueError as exc:
        st.error(str(exc))
        return
    k = st.columns(4)
    kpi(k[0], f"{gr['p_nonconforming']:.1%}", t("Non-conforming in the population"), t("before measurement"))
    kpi(k[1], f"{100 * gr['consumer_risk']:.2f} %", t("Global consumer's risk"),
        t("non-conforming but accepted"))
    kpi(k[2], f"{100 * gr['producer_risk']:.2f} %", t("Global producer's risk"), t("conforming but rejected"))
    kpi(k[3], f"{gr['consumer_risk_given_accepted']:.2%}" if np.isfinite(gr["consumer_risk_given_accepted"])
        else "–", t("Among accepted items"), t("share that are non-conforming"))
    st.write("")
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown(t("**Probability of acceptance by true value**"))
        show(_oc_figure(tl, tu, u, al, au, m0, s0), key="cf_oc")
        st.caption(t("An ideal rule would be a step at the tolerance limits. The slope shows the measurement "
                   "uncertainty; the shift shows the guard band."))
    with b:
        st.markdown(t("**Both risks as the guard band changes**"))
        gs = np.linspace(0, 3, 25)
        tab = cf.risk_vs_guardband(tl, tu, u, m0, s0, gs, mode if mode != "simple" else "guarded_acceptance")
        show(_risk_figure(tab, g if mode != "simple" else 0.0), key="cf_riskg")
        gbal = float(tab.loc[tab["Total risk (%)"].idxmin(), "g"])
        st.caption(t("Minimum total risk at g ≈ {g}. Guarded acceptance always trades producer's risk for "
                     "consumer's risk; which matters more is a policy decision, not a statistical one.")
                   .format(g=f"{gbal:.2f}"))
    with st.expander(t("Risk table")):
        st.dataframe(tab, hide_index=True, width="stretch",
                     column_config=col_labels(tab, **{c_: st.column_config.NumberColumn(format="%.3f") for c_ in tab.columns}))
        csv_button(tab, "conformity_risk_vs_guardband.csv")


def _oc_figure(tl, tu, u, al, au, m0, s0):
    lo = min([v for v in (tl, al, m0 - 4 * s0) if np.isfinite(v)])
    hi = max([v for v in (tu, au, m0 + 4 * s0) if np.isfinite(v)])
    pad = 0.1 * (hi - lo)
    x = np.linspace(lo - pad, hi + pad, 400)
    pa = cf.prob_accept_given_true(x, u, al, au)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=pa, mode="lines", line=dict(color=SERIES[0], width=2),
                             name="P(accept | true value)",
                             hovertemplate="true %{x:.4g} → P(accept) %{y:.1%}<extra></extra>"))
    for v, lab in ((tl, "TL"), (tu, "TU")):
        if np.isfinite(v):
            fig.add_vline(x=v, line=dict(color=CRITICAL, width=2), annotation_text=lab,
                          annotation_position="top", annotation_font=dict(color=CRITICAL))
    fig.update_xaxes(title="True value of the measurand")
    fig.update_yaxes(title="Probability of acceptance", tickformat=".0%", range=[-0.03, 1.22])
    return base_layout(fig, None, height=340)


def _risk_figure(tab, g_now):
    fig = go.Figure()
    for i, col in enumerate(["Consumer's risk (%)", "Producer's risk (%)", "Total risk (%)"]):
        fig.add_trace(go.Scatter(x=tab["g"], y=tab[col], mode="lines", name=col.replace(" (%)", ""),
                                 line=dict(color=[SERIES[0], SERIES[1], INK2][i], width=2,
                                           dash=["solid", "solid", "dot"][i]),
                                 hovertemplate="g %{x:.2f} → %{y:.2f} %<extra></extra>"))
    if g_now:
        fig.add_vline(x=g_now, line=dict(color=MUTED, dash="dash"), annotation_text="current g",
                      annotation_position="top right")
    fig.update_xaxes(title="Guard-band multiplier g")
    fig.update_yaxes(title="Global risk (%)", rangemode="tozero")
    return base_layout(fig, None, height=340)


# ---------------------------------------------------------------------------

def _batch():
    st.markdown(t("Assess many results at once. Upload a table with a **value** column and, optionally, a "
                "per-result **u** column; any other columns (sample ID, laboratory, date) are kept."))
    limits = _limits_inputs("b")
    if limits is None:
        return
    tl, tu, u = limits
    mode, g = _rule_inputs(u, "b")
    up = st.file_uploader(t("Results table (CSV or XLSX)"), type=["csv", "xlsx"], key="b_up")
    if up is None:
        st.info(t("No file loaded. This module ships without example data – upload your own results, or use the "
                "single-result tab for a quick check."), icon=":material/upload_file:")
        return
    df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
    df.columns = [str(c).strip() for c in df.columns]
    cols = list(df.columns)
    c = st.columns(2)
    vcol = c[0].selectbox(t("Column holding the measured value"), cols,
                          index=cols.index("value") if "value" in cols else 0)
    ucol = c[1].selectbox(t("Column holding the uncertainty (optional)"), ["– use the common u –"] + cols,
                          index=(cols.index("u") + 1) if "u" in cols else 0)
    res = cf.assess_batch(df, u, tl, tu, g, mode, vcol, ucol if ucol in cols else "__none__")
    n = int((res["Decision"] != "n/a").sum())
    npass = int((res["Decision"] == "Pass").sum())
    k = st.columns(4)
    kpi(k[0], n, t("Results assessed"), f"{len(res) - n} could not be assessed" if len(res) > n else None)
    kpi(k[1], npass, t("Pass"), f"{100 * npass / n:.0f} %" if n else None)
    kpi(k[2], n - npass, t("Fail"))
    mx = res["Specific risk"].max()
    kpi(k[3], f"{mx:.1%}" if np.isfinite(mx) else "–", t("Highest specific risk"), t("of any single decision"))
    st.dataframe(res, hide_index=True, width="stretch",
                 column_config=col_labels(res, **{"Conformance probability": st.column_config.NumberColumn(format="%.3f"),
                                "Specific risk": st.column_config.NumberColumn(format="%.3f")}))
    excel_button({"Conformity": res,
                  "Settings": pd.DataFrame({"Setting": ["TL", "TU", "u", "decision rule", "g"],
                                            "Value": [tl, tu, u, cf.MODE_LABELS[mode], g]})},
                 "XMET_conformity_assessment.xlsx", t("Download assessment (.xlsx)"))


# ---------------------------------------------------------------------------

def _capability():
    st.markdown(t("Before any result is judged, the procedure itself has to be fit: its uncertainty must stay "
                "within the maximum permissible uncertainty derived from the analytical performance "
                "specification."))
    c = st.columns(3)
    aps = c[0].number_input(t("APS – maximum allowable standard uncertainty (%)"), min_value=0.1, value=None,
                            step=1.0, format="%g", placeholder=t("agreed or state-of-the-art value"))
    frac = c[1].number_input(t("Fraction of the APS allocated to this procedure"), min_value=0.01, max_value=1.0,
                             value=1.0, step=0.05, format="%g",
                             help=t("Use 1.0 for the end-user result; a smaller fraction (e.g. 1/3) when the "
                                  "procedure is one level of a calibration hierarchy."))
    um = c[2].number_input(t("Standard uncertainty of the procedure, u (%)"), min_value=0.0, value=None, step=0.5,
                           format="%g", placeholder=t("from your validation"))
    if aps is None or um is None:
        st.info(t("Enter the APS your result must meet and the uncertainty your procedure achieves."),
                icon=":material/edit:")
        return
    mpu = cf.mpu_from_aps(aps, frac)
    cap = cf.Capability(um, mpu)
    k = st.columns(4)
    kpi(k[0], f"{mpu:.2f} %", t("MPU for this procedure"), f"= {frac:g} × APS")
    kpi(k[1], f"{cap.ratio:.2f}", t("u / MPU"), t("fit for purpose when ≤ 1"))
    kpi(k[2], f"{cap.headroom:.2f} %", t("Remaining budget"), t("√(MPU² − u²)"))
    kpi(k[3], "Fit" if cap.fit else "Not fit", t("Verdict"),
        "within the MPU" if cap.fit else "uncertainty exceeds the MPU")
    st.write("")
    st.dataframe(cap.summary(), hide_index=True, width="content")
    st.markdown(t("**What the uncertainty costs at the specification limit**"))
    st.caption(t("With a two-sided specification expressed as ± the APS around a target value, the guard band "
               "needed for a given risk consumes part of the tolerance. The acceptance interval closes "
               "completely once the guard band reaches the half-width."))
    rows = []
    half = aps  # tolerance half-width in the same % units
    for risk in (0.10, 0.05, 0.025, 0.01):
        g = cf.g_for_specific_risk(risk)
        w = g * um
        rows.append({"Target specific risk": f"{risk:.1%}", "g": g, "Guard band w (%)": w,
                     "Share of the tolerance half-width consumed (%)": 100 * w / half if half else np.nan,
                     "Acceptance interval": "empty" if w >= half else f"± {half - w:.2f} %"})
    tab = pd.DataFrame(rows)
    st.dataframe(tab, hide_index=True, width="stretch",
                 column_config=col_labels(tab, **{"g": st.column_config.NumberColumn(format="%.2f"),
                                "Guard band w (%)": st.column_config.NumberColumn(format="%.2f"),
                                "Share of the tolerance half-width consumed (%)":
                                    st.column_config.NumberColumn(format="%.0f")}))
    if not cap.fit:
        st.warning(t("The procedure's uncertainty is larger than the MPU, so results cannot be judged against "
                   "this specification with an acceptable risk until the uncertainty is reduced."),
                   icon=":material/warning:")


def _fmt(v):
    if v is None or not np.isfinite(v):
        return "−∞" if v == -INF else "+∞"
    return f"{v:.4g}"


__all__ = ["render", "AXIS", "GOOD"]
