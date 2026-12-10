"""Module 3 – dPCR value assignment and RM uncertainty budget."""

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from xmet_wb import dpcr, dpcr_report
from xmet_wb.core import charts as cc
from xmet_wb.core import metrology as m
from xmet_wb.core.theme import CRITICAL, INK2, MUTED, SERIES, SURFACE, base_layout
from views.shared import col_labels, excel_button, kpi, page_header, show, synthetic_banner, t

SCHEMAS = {
    "replicates": pd.DataFrame({"well": pd.Series(dtype=str), "k": pd.Series(dtype=float),
                                "n": pd.Series(dtype=float)}),
    "characterisation": pd.DataFrame({"run": pd.Series(dtype=str), "value": pd.Series(dtype=float)}),
    "homogeneity": pd.DataFrame({"unit": pd.Series(dtype=str), "value": pd.Series(dtype=float)}),
    "stability": pd.DataFrame({"time": pd.Series(dtype=float), "value": pd.Series(dtype=float)}),
    "stability_short": pd.DataFrame({"time": pd.Series(dtype=float), "value": pd.Series(dtype=float)}),
}


def _table(name: str, label: str, help_text: str):
    key = f"dp_{name}"
    st.session_state.setdefault(key, SCHEMAS[name].copy())
    up = st.file_uploader(f"Upload {label} (CSV/XLSX)", type=["csv", "xlsx"], key=f"{key}_up",
                          help=f"Columns: {', '.join(SCHEMAS[name].columns)}")
    if up is not None and st.session_state.get(f"{key}_upname") != up.name:
        df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
        df.columns = [str(c).strip().lower() for c in df.columns]
        missing = [c for c in SCHEMAS[name].columns if c not in df.columns]
        if missing:
            st.error(f"Missing column(s): {', '.join(missing)}")
        else:
            st.session_state[key] = df[list(SCHEMAS[name].columns)]
            st.session_state[f"{key}_upname"] = up.name
            st.session_state.pop(f"{key}_ed", None)
    st.caption(help_text)
    # the stored table is the editor's base; edits live in the widget state until the base is replaced
    df = st.data_editor(st.session_state[key], num_rows="dynamic", width="stretch", hide_index=True,
                        key=f"{key}_ed", height=250)
    st.session_state[f"{key}_cur"] = df
    return df


def render():
    page_header(t("Module 3 · A1.4.7 · A1.5.4 · A2.2.6"), t("page.dpcr.title"),
                t("From partition counts to an assigned copy-number concentration with a complete uncertainty budget: "
                "counting statistics, partition volume, pipetting and dilution, then characterisation, homogeneity "
                "and stability of the reference material."))
    with st.sidebar:
        st.markdown(t("**dPCR value assignment**"))
        if st.button(t("common.demo"), icon=":material/science:", width="stretch", key="dp_demo"):
            for k, v in dpcr.demo_data().items():
                st.session_state[f"dp_{k}"] = v
                st.session_state.pop(f"dp_{k}_ed", None)
            st.session_state.update(dp_v_nl=0.85, dp_u_v=2.5, dp_v_rxn=20.0, dp_v_tmp=5.0, dp_u_tmp=1.0,
                                    dp_dil=1.0, dp_n=15000, dp_k=7500, dp_u_dil=0.5, dp_shelf=12.0,
                                    dp_transport=1.0)
            st.session_state["dp_is_demo"] = True
            st.rerun()
        if st.button(t("common.clear"), icon=":material/restart_alt:", width="stretch", key="dp_clear"):
            st.session_state["dp_is_demo"] = False
            for k in SCHEMAS:
                st.session_state[f"dp_{k}"] = SCHEMAS[k].copy()
                st.session_state.pop(f"dp_{k}_ed", None)
            st.rerun()

    if st.session_state.get("dp_is_demo"):
        synthetic_banner("Computer-generated partition counts and study data are loaded")
    st.markdown(t("##### Instrument and assay settings"))
    st.caption(t("Nothing here is pre-filled: every value is a property of your own system and has to be measured "
               "or estimated by you. The partition volume in particular should be your own measured value, not "
               "the manufacturer's nominal figure."))
    c = st.columns(6)
    v_nl = c[0].number_input(t("Partition volume V (nL)"), 0.0001, 100.0, value=None, step=0.01, format="%.4f",
                             key="dp_v_nl", placeholder=t("measured"))
    u_v = c[1].number_input(t("u(V) relative (%)"), 0.0, 50.0, value=None, step=0.1, key="dp_u_v",
                            placeholder=t("required"),
                            help=t("Systematic: it does not average out over replicates or days."))
    v_rxn = c[2].number_input(t("Reaction volume (µL)"), 0.1, 200.0, value=None, step=0.5, key="dp_v_rxn",
                              placeholder=t("required"))
    v_tmp = c[3].number_input(t("Template volume (µL)"), 0.01, 200.0, value=None, step=0.5, key="dp_v_tmp",
                              placeholder=t("required"))
    u_tmp = c[4].number_input(t("u(template pipetting) (%)"), 0.0, 20.0, value=None, step=0.1, key="dp_u_tmp",
                              placeholder=t("required"))
    dil = c[5].number_input(t("Dilution factor"), 1.0, 1e9, value=1.0, step=1.0, format="%g", key="dp_dil",
                            help=t("1 means the sample was measured undiluted."))
    missing = [t(n) for n, v in [("partition volume", v_nl), ("u(V)", u_v), ("reaction volume", v_rxn),
                                 ("template volume", v_tmp), ("u(template pipetting)", u_tmp)] if v is None]
    if missing:
        st.info(t("Enter {fields} to compute. Values are left empty rather than given a plausible-looking "
                  "default, so that no number here is one this tool invented.")
                .format(fields=", ".join(missing)), icon=":material/edit:")
        return
    st.session_state["dp_settings"] = dict(v_nl=v_nl, u_v=u_v, v_rxn=v_rxn, v_tmp=v_tmp, u_tmp=u_tmp, dil=dil)

    t1, t2, t3, t4 = st.tabs([t("Single reaction"), t("Replicate reactions"), t("RM uncertainty budget"), t("Export")])
    with t1:
        _single(v_nl, u_v, v_rxn, v_tmp, u_tmp, dil)
    with t2:
        rep_res = _replicates(v_nl, v_rxn, v_tmp, dil)
    with t3:
        budget, statement, ctx = _rm_budget(u_v)
    with t4:
        sheets = {"Settings": pd.DataFrame(st.session_state["dp_settings"].items(), columns=["Setting", "Value"])}
        if rep_res and rep_res.get("N", 0) >= 2:
            sheets["Replicates"] = rep_res["table"]
        for k in ("characterisation", "homogeneity", "stability", "stability_short"):
            d = st.session_state.get(f"dp_{k}_cur")
            if d is not None and len(d.dropna(how="all")):
                sheets[k.capitalize()] = d
        if budget is not None:
            sheets["RM_budget"] = budget
            if statement:
                sheets["Statement"] = pd.DataFrame({"Assigned value": [statement]})
        excel_button(sheets, "XMET_dPCR_value_assignment.xlsx", t("Download value-assignment record (.xlsx)"))

        st.markdown(t("##### Report"))
        st.caption(t("A single self-contained HTML file: the settings, the studies behind each uncertainty "
                   "component, the budget, the figures and the data they were computed from. It opens "
                   "without a network connection and prints to PDF, so it can be attached to a certificate "
                   "or a deliverable. The contents are in English whatever language the interface is in."))
        rc1, rc2 = st.columns(2)
        material = rc1.text_input(t("Material or batch identifier"), key="dp_material",
                                  placeholder=t("e.g. UME CRM 1312, batch 03"))
        operator = rc2.text_input(t("Prepared by"), key="dp_operator", placeholder=t("name and institute"))
        if budget is None:
            st.info(t("Fill in at least one study block on the previous tab to produce a report."),
                    icon=":material/description:")
        else:
            data = {n: d for n, d in sheets.items() if n not in ("Settings", "RM_budget", "Statement")}
            report = dpcr_report.to_html(
                settings=st.session_state["dp_settings"], budget=budget, statement=statement,
                k=ctx.get("k", 2.0), characterisation=ctx.get("characterisation"),
                homogeneity=ctx.get("homogeneity"), stability=ctx.get("stability"),
                short_stability=ctx.get("short_stability"), replicates=rep_res,
                figures=ctx.get("figures"), data=data, material=material, operator=operator,
                synthetic=bool(st.session_state.get("dp_is_demo")))
            st.download_button(t("Download value-assignment report (.html)"), report.encode("utf-8"),
                               file_name="XMET_dPCR_value_assignment_report.html", mime="text/html",
                               icon=":material/download:", width="stretch")


# ---------------------------------------------------------------------------

def _single(v_nl, u_v, v_rxn, v_tmp, u_tmp, dil):
    c = st.columns([1, 1, 1, 2])
    n = c[0].number_input(t("Accepted partitions n"), 1, 10_000_000, value=None, step=100, key="dp_n",
                          placeholder=t("from the run"))
    k = c[1].number_input(t("Positive partitions k"), 0, 10_000_000, value=None, step=10, key="dp_k",
                          placeholder=t("from the run"))
    u_dil = c[2].number_input(t("u(dilution) (%)"), 0.0, 20.0, value=None, step=0.1, key="dp_u_dil",
                              placeholder=t("required"))
    if n is None or k is None or u_dil is None:
        st.info(t("Enter the partition counts of one reaction and the uncertainty of its dilution."),
                icon=":material/edit:")
        return
    if k <= 0 or k >= n:
        st.error(t("k must be between 1 and n − 1 (no positive or all positive partitions cannot be quantified)."))
        return
    r = dpcr.Reaction(k, n, v_nl, u_v, v_rxn, v_tmp, u_tmp, dil, u_dil)
    lo, hi = dpcr.wilson_ci(k, n)
    m = st.columns(4)
    kpi(m[0], f"{r.lam:.4f}", t("λ (copies per partition)"), f"p = {k / n:.4f}")
    kpi(m[1], f"{r.c_reaction:,.1f}", t("copies/µL in reaction"))
    kpi(m[2], f"{r.c_sample:,.1f}", t("copies/µL in sample"), f"× {v_rxn / v_tmp:g} (V_r/V_t) × {dil:g}")
    kpi(m[3], f"{r.u_combined():.2f} %", t("Combined u_rel"), f"U (k = 2) = {2 * r.u_combined():.2f} %")
    st.write("")
    a, b = st.columns(2, gap="large")
    bud = r.budget()
    with a:
        st.markdown(t("**Uncertainty budget of one reaction**"))
        show(cc.hbar_interval(bud["Component"], bud["u_rel (%)"], xlabel=t("Relative standard uncertainty (%)"),
                              fmt=".2f"), key="dp_bud")
        st.dataframe(bud, hide_index=True, width="stretch",
                     column_config=col_labels(bud, **{"u_rel (%)": st.column_config.NumberColumn(format="%.3f"),
                                    "Contribution to variance (%)": st.column_config.NumberColumn(format="%.1f")}))
    with b:
        st.markdown(t("**Counting precision vs. occupancy**"))
        lam_axis = np.linspace(0.02, 5, 300)
        fig = go.Figure()
        for i, nn in enumerate([max(n // 2, 100), n, n * 2]):
            p = 1 - np.exp(-lam_axis)
            u = 100 * np.sqrt(p / (nn * (1 - p))) / lam_axis
            fig.add_trace(go.Scatter(x=lam_axis, y=u, mode="lines", name=f"n = {nn:,}",
                                     line=dict(color=[MUTED, SERIES[0], INK2][i], width=2,
                                               dash=["dot", "solid", "dash"][i]),
                                     hovertemplate="λ %{x:.2f} → u %{y:.2f} %<extra></extra>"))
        fig.add_trace(go.Scatter(x=[r.lam], y=[dpcr.u_rel_lambda(k, n)], mode="markers", name="This reaction",
                                 marker=dict(color=SERIES[1], size=12, symbol="diamond",
                                             line=dict(color=SURFACE, width=2))))
        fig.add_vline(x=1.594, line=dict(color=MUTED, dash="dot"), annotation_text="optimum λ ≈ 1.59",
                      annotation_position="top right")
        fig.update_xaxes(title="λ (copies per partition)")
        fig.update_yaxes(title="u_rel from counting (%)", type="log", tickvals=[0.2, 0.5, 1, 2, 5, 10, 20],
                         minor=dict(showgrid=False))
        show(base_layout(fig, None, height=360), key="dp_lam")
        st.caption(t("95 % Wilson interval of the positive fraction: {low}–{high}. Counting precision is best "
                     "near λ ≈ 1.6; at very low or very high occupancy it deteriorates quickly.")
                   .format(low=f"{lo:.4f}", high=f"{hi:.4f}"))

    with st.expander(t("Monte Carlo check (GUM Supplement 1)")):
        mc = r.monte_carlo()
        st.markdown(f"MC: mean {mc['mean']:,.1f} copies/µL, u_rel **{mc['u_rel']:.2f} %**, 95 % coverage interval "
                    f"{mc['lo95']:,.1f}–{mc['hi95']:,.1f}. GUM (first-order): u_rel **{r.u_combined():.2f} %**. "
                    + ("Agreement within 5 % – the linear GUM approach is adequate."
                       if abs(mc["u_rel"] - r.u_combined()) / r.u_combined() < 0.05
                       else "The two differ by more than 5 % – report the Monte Carlo interval."))
        h = np.histogram(mc["draws"], bins=60)
        fig = go.Figure(go.Bar(x=(h[1][:-1] + h[1][1:]) / 2, y=h[0], marker=dict(color=SERIES[0]),
                               hovertemplate="%{x:,.0f}: %{y}<extra></extra>"))
        for x in (mc["lo95"], mc["hi95"]):
            fig.add_vline(x=x, line=dict(color=CRITICAL, dash="dash"))
        fig.update_xaxes(title="copies/µL in sample")
        fig.update_yaxes(title="draws")
        fig.update_layout(bargap=0.02)
        show(base_layout(fig, None, height=280, legend=False), key="dp_mc")


def _replicates(v_nl, v_rxn, v_tmp, dil):
    st.markdown(t("One row per reaction (well). The observed dispersion is compared with what partition counting "
                "alone would produce; excess dispersion points to pipetting, partition-volume variation or "
                "sample inhomogeneity."))
    df = _table("replicates", "replicate counts", "k = positive, n = accepted partitions")
    res = dpcr.replicate_analysis(df, v_nl, v_rxn, v_tmp, dil)
    if res.get("N", 0) < 2:
        st.info(t("Enter at least two reactions."))
        return res
    m = st.columns(4)
    kpi(m[0], f"{res['mean']:,.1f}", t("Mean copies/µL (sample)"), t("N = {n} reactions").format(n=res["N"]))
    kpi(m[1], f"{res['cv']:.2f} %", t("Observed CV"), t("u(mean) = {u} %").format(u=f"{res['u_mean_rel']:.2f}"))
    kpi(m[2], f"{res['cv_expected']:.2f} %", t("Expected CV from counting"))
    flag = res["p_overdispersion"] < 0.05
    kpi(m[3], f"{res['dispersion_ratio']:.2f}", t("Dispersion ratio (obs²/exp²)"),
        (f"over-dispersed, p = {res['p_overdispersion']:.3f}; extra CV {res['cv_extra']:.2f} %" if flag
         else f"consistent with counting, p = {res['p_overdispersion']:.2f}"))
    tbl = res["table"]
    fig = go.Figure()
    mean = res["mean"]
    band = mean * 2 * res["cv_expected"] / 100
    fig.add_hrect(y0=mean - band, y1=mean + band, fillcolor="rgba(42,120,214,0.10)", line_width=0)
    fig.add_hline(y=mean, line=dict(color=INK2, width=1.5))
    fig.add_trace(go.Scatter(
        x=tbl.get("well", pd.Series(range(len(tbl)))).astype(str), y=tbl["c_sample"], mode="markers",
        marker=dict(color=SERIES[0], size=11, line=dict(color=SURFACE, width=2)),
        error_y=dict(type="data", array=tbl["c_sample"] * 2 * tbl["u_count (%)"] / 100, color=MUTED, thickness=1.5),
        hovertemplate="%{x}: %{y:,.1f} copies/µL<extra></extra>"))
    fig.update_yaxes(title="copies/µL in sample")
    fig.update_xaxes(title="Reaction")
    show(base_layout(fig, None, height=340, legend=False), key="dp_rep")
    st.caption(t("Shaded band: mean ± 2 × CV expected from partition counting. Error bars: ±2u from counting per "
               "reaction."))
    return res


def _rm_budget(u_v):
    ctx: dict = {}
    figs: list = []
    st.markdown(t("Each block is optional – fill in what applies to your material. Values may be in any "
                "concentration unit as long as each table is internally consistent; results are relative."))
    comps = {}
    statement = None
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown(t("##### Characterisation (value assignment)"))
        ch = _table("characterisation", "characterisation data", "run = day/run/laboratory, value = concentration")
        rc = dpcr.characterisation(ch, "run", "value")
        if rc:
            st.markdown(t("Value **{value}** from {runs} runs; u_char (statistical) = **{u_char} %** = "
                          "s(run means)/√p. Within-run CV {within} %, between-run CV {between} %.")
                        .format(value=f"{rc['value']:,.4g}", runs=rc["p"],
                                u_char=f"{rc['u_char_rel']:.2f}", within=f"{rc['cv_within_rel']:.2f}",
                                between=f"{rc['cv_between_rel']:.2f}"))
            comps["Characterisation – statistical"] = rc["u_char_rel"]
            ctx["characterisation"] = rc
            if u_v:
                comps["Characterisation – partition volume (systematic)"] = u_v
            extra = st.number_input(t("Other systematic terms in value assignment (%)"), 0.0, 50.0, 0.0, 0.1,
                                    help=t("E.g. extraction recovery, RT efficiency, assay bias between targets."))
            if extra:
                comps["Characterisation – other systematic"] = extra
    with b:
        st.markdown(t("##### Between-unit homogeneity"))
        hm = _table("homogeneity", "homogeneity data", "unit = unit/vial ID, value = result (replicates per unit)")
        rh = dpcr.homogeneity(hm, "unit", "value")
        if rh:
            st.markdown(t("ANOVA: F = {f} (p = {p}); s_bb = {s_bb} %, u*_bb = {u_star} % → "
                          "**u_hom = {u_hom} %** ({basis}).")
                        .format(f=f"{rh['F']:.2f}", p=f"{rh['p']:.3f}", s_bb=f"{rh['s_bb_rel']:.2f}",
                                u_star=f"{rh['u_star_rel']:.2f}", u_hom=f"{rh['u_hom_rel']:.2f}",
                                basis=rh["basis"]))
            comps["Homogeneity (between-unit)"] = rh["u_hom_rel"]
            ctx["homogeneity"] = rh
            figs.append(("Between-unit homogeneity", _hom_plot(hm, rh)))
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown(t("##### Long-term stability"))
        sl = st.number_input(t("Shelf life (same unit as time)"), 0.0, 1000.0, value=None, step=1.0,
                             key="dp_shelf", placeholder=t("e.g. months of claimed shelf life"))
        stb = _table("stability", "long-term stability data", "time (e.g. months), value")
        rs = dpcr.stability(stb, "time", "value", sl) if sl is not None else None
        if rs:
            st.markdown(t("Slope {slope} %/time unit (p = {p}, {verdict}); **u_lts = {u} %** for {life} time units.")
                        .format(slope=f"{rs['slope_rel_per_unit']:+.3f}", p=f"{rs['p_slope']:.3f}",
                                verdict=t("significant") if rs["significant"] else t("not significant"),
                                u=f"{rs['u_stab_rel']:.2f}", life=f"{sl:g}"))
            if rs["significant"]:
                st.warning(t("Significant trend – shorten the shelf life or correct the value for degradation."),
                           icon=":material/trending_down:")
            comps["Long-term stability"] = rs["u_stab_rel"]
            ctx["stability"] = rs
            figs.append(("Long-term stability", _stab_plot(stb, rs)))
    with b:
        st.markdown(t("##### Short-term (transport) stability"))
        tt = st.number_input(t("Transport duration (same unit as time)"), 0.0, 1000.0, value=None, step=0.5,
                             key="dp_transport", placeholder=t("e.g. weeks in transit"))
        sts = _table("stability_short", "short-term stability data", "time (e.g. weeks at 37 °C), value")
        rss = dpcr.stability(sts, "time", "value", tt) if tt is not None else None
        if rss:
            st.markdown(t("**u_sts = {u} %** for {duration} time units (slope p = {p}).")
                        .format(u=f"{rss['u_stab_rel']:.2f}", duration=f"{tt:g}",
                                p=f"{rss['p_slope']:.3f}"))
            comps["Short-term stability"] = rss["u_stab_rel"]
            ctx["short_stability"] = rss

    st.divider()
    st.markdown(t("##### Combined budget"))
    if not comps:
        st.info(t("Enter data in at least one block, or load the synthetic example from the sidebar."))
        return None, None, ctx
    kf = st.radio(t("Coverage factor"), [2.0, 3.0], horizontal=True, format_func=lambda v: f"k = {v:g}")
    ctx["k"] = kf
    bud = dpcr.rm_budget(comps, kf)
    x, y = st.columns([3, 2], gap="large")
    with x:
        parts = bud.iloc[:-2]
        bfig = cc.hbar_interval(parts["Component"], parts["u_rel (%)"],
                                xlabel=t("Relative standard uncertainty (%)"), fmt=".2f")
        figs.insert(0, ("Uncertainty components", bfig))
        show(bfig, key="dp_rmbud")
    with y:
        st.dataframe(bud, hide_index=True, width="stretch",
                     column_config=col_labels(bud, **{"u_rel (%)": st.column_config.NumberColumn(format="%.2f"),
                                    "Contribution to variance (%)": st.column_config.NumberColumn(format="%.1f")}))
        u = float(bud.iloc[-2]["u_rel (%)"])
        if rc:
            U_abs = rc["value"] * kf * u / 100
            statement = m.format_result(rc["value"], U_abs, kf, u)
            st.success(t("Assigned value: **{statement}**").format(statement=statement), icon=":material/verified:")
        target = 20.0
        st.caption(f"XMET target for dPCR RMPs: expanded uncertainty < {target:g} %. "
                   + ("This budget meets it." if kf * u < target else "This budget does not meet it."))
    ctx['figures'] = figs
    return bud, statement, ctx


def _hom_plot(df, rh):
    d = df.dropna()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["unit"].astype(str), y=d["value"], mode="markers", name="Replicates",
                             marker=dict(color=SERIES[0], size=8, opacity=0.7, line=dict(color=SURFACE, width=1))))
    means = d.groupby("unit", sort=False)["value"].mean()
    fig.add_trace(go.Scatter(x=means.index.astype(str), y=means.values, mode="markers", name="Unit mean",
                             marker=dict(color=SERIES[1], symbol="line-ew-open", size=18, line=dict(width=3))))
    fig.add_hline(y=rh["grand_mean"], line=dict(color=INK2, width=1))
    fig.update_yaxes(title="value")
    fig = base_layout(fig, None, height=300)
    show(fig, key="dp_homplot")
    return fig


def _stab_plot(df, rs):
    d = df.dropna().astype(float)
    grid = np.linspace(d["time"].min(), max(d["time"].max(), rs["shelf_life"]), 50)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["time"], y=d["value"], mode="markers", name="Results",
                             marker=dict(color=SERIES[0], size=9, line=dict(color=SURFACE, width=2))))
    fig.add_trace(go.Scatter(x=grid, y=rs["b0"] + rs["b1"] * grid, mode="lines", name="Linear fit",
                             line=dict(color=SERIES[1], width=2)))
    fig.add_vline(x=rs["shelf_life"], line=dict(color=MUTED, dash="dot"), annotation_text="shelf life",
                  annotation_position="top left")
    fig.update_xaxes(title="time")
    fig.update_yaxes(title="value")
    fig = base_layout(fig, None, height=300)
    show(fig, key="dp_stabplot")
    return fig


__all__ = ["render", "math"]
