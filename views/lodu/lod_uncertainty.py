"""Module 4 – LoD of qualitative tests and its uncertainty (A3.5.9)."""

import io

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from xmet_wb import lodu
from xmet_wb.core.theme import CRITICAL, INK2, MUTED, SERIES, SURFACE, base_layout
from views.shared import col_labels, excel_button, kpi, page_header, show, synthetic_banner, t

SCHEMA = pd.DataFrame({"conc": pd.Series(dtype=float), "n": pd.Series(dtype=float), "k": pd.Series(dtype=float)})


@st.cache_data(show_spinner="Fitting model and running Monte Carlo…")
def _analyse(df_json: str, link, q, u_sys, u_rand, n_mc):
    return lodu.analyse(pd.read_json(io.StringIO(df_json)), link, q, u_sys, u_rand, n_mc)


def render():
    page_header(t("Module 4 · A3.5.9 · Qualitative tests and altNAATs"), t("page.lodu.title"),
                t("Detection probability is modelled against log concentration. Besides the usual statistical "
                "interval, the uncertainty of the concentrations themselves – typically assigned by dPCR – is "
                "propagated into the LoD, separating a systematic part common to all levels from random "
                "per-level dilution errors."))
    st.session_state.setdefault("lu_base", SCHEMA.copy())
    with st.sidebar:
        st.markdown(t("**LoD uncertainty**"))
        if st.button(t("common.demo"), icon=":material/science:", width="stretch", key="lu_demo"):
            st.session_state["lu_base"] = lodu.demo_data()
            st.session_state["lu_is_demo"] = True
            st.session_state.pop("lu_ed", None)
            st.rerun()

    if st.session_state.get("lu_is_demo"):
        synthetic_banner("Computer-generated hit-rate data are loaded")
    left, right = st.columns([1, 2], gap="large")
    with left:
        st.markdown(t("##### Hit-rate data"))
        unit = st.text_input(t("Concentration unit"), t("copies/reaction"))
        up = st.file_uploader(t("Upload CSV/XLSX (columns conc, n, k)"), type=["csv", "xlsx"], key="lu_up")
        if up is not None and st.session_state.get("lu_upname") != up.name:
            df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
            df.columns = [str(c).strip().lower() for c in df.columns]
            if {"conc", "n", "k"} <= set(df.columns):
                st.session_state["lu_base"] = df[["conc", "n", "k"]]
                st.session_state["lu_is_demo"] = False
                st.session_state["lu_upname"] = up.name
                st.session_state.pop("lu_ed", None)
            else:
                st.error(t("Columns conc, n and k are required."))
        st.caption(t("conc = assigned concentration, n = replicates tested, k = replicates detected."))
        data = st.data_editor(st.session_state["lu_base"], num_rows="dynamic", hide_index=True, width="stretch",
                              key="lu_ed",
                              column_config=col_labels(st.session_state["lu_base"], **{"conc": st.column_config.NumberColumn("conc", min_value=0.0),
                                             "n": st.column_config.NumberColumn("n", min_value=1, step=1),
                                             "k": st.column_config.NumberColumn("k", min_value=0, step=1)}))
        st.markdown(t("##### Model"))
        link = st.radio(t("Link function"), lodu.LINKS, horizontal=True)
        q = st.select_slider("Detection probability for the LoD", [0.5, 0.9, 0.95, 0.99], value=0.95,
                             format_func=lambda v: f"{v:.0%}")
        st.markdown(t("##### Uncertainty of the input concentrations"))
        u_sys = st.number_input(t("Systematic, common to all levels (u_rel %)"), 0.0, 100.0, value=None, step=0.5,
                                placeholder=t("leave empty if not accounted for"),
                                help=t("E.g. the relative standard uncertainty of the stock value assigned by dPCR."))
        u_rand = st.number_input(t("Random, per level (u_rel %)"), 0.0, 100.0, value=None, step=0.5,
                                 placeholder=t("leave empty if not accounted for"),
                                 help=t("E.g. serial-dilution uncertainty, independent between levels."))
        if u_sys is None and u_rand is None:
            st.caption(t("Both left empty: only the statistical uncertainty of the fit is reported, and the "
                       "concentrations are taken as exact."))
        u_sys = u_sys or 0.0
        u_rand = u_rand or 0.0
        n_mc = st.select_slider("Monte Carlo trials", [500, 1000, 2000, 5000], value=1000)

    with right:
        d = data.dropna()
        if len(d) < 3:
            st.info(t("Enter at least three concentration levels, or load the synthetic example from the sidebar."),
                    icon=":material/edit_note:")
            return
        res = _analyse(d.to_json(), link, q, u_sys, u_rand, n_mc)
        if "error" in res:
            st.error(res["error"])
            return
        summ = res["summary"]
        comb = summ[summ["Evaluation"] == "Combined"]
        row = comb.iloc[0] if len(comb) else summ.iloc[0]
        k = st.columns(3)
        kpi(k[0], f"{res['lod']:.3g}", f"LoD{int(q * 100)} ({unit})", f"{link} model")
        kpi(k[1], f"{row['95 % interval low']:.3g}–{row['95 % interval high']:.3g}", t("95 % interval"),
            row["Evaluation"].lower())
        kpi(k[2], f"{row['u_rel LoD (%)']:.1f} %", t("Relative standard uncertainty"),
            f"goodness of fit p = {res['gof_p']:.2f}" if np.isfinite(res["gof_p"]) else None)
        st.write("")
        show(_curve_fig(res, unit), key="lu_curve")
        st.markdown(t("**Uncertainty of the LoD**"))
        st.dataframe(summ, hide_index=True, width="stretch",
                     column_config=col_labels(summ, **{"u_rel LoD (%)": st.column_config.NumberColumn(format="%.1f"),
                                    "95 % interval low": st.column_config.NumberColumn(format="%.3g"),
                                    "95 % interval high": st.column_config.NumberColumn(format="%.3g")}))
        lo_d, hi_d = res["delta_ci"]
        notes = [f"Delta-method 95 % CI (statistical only): {lo_d:.3g}–{hi_d:.3g} {unit}."]
        if np.isfinite(res["lowest_level_ge_q"]):
            notes.append(f"Lowest tested level with observed hit rate ≥ {q:.0%}: {res['lowest_level_ge_q']:g} {unit} "
                         "(CLSI EP17-style empirical estimate).")
        if unit.strip().lower() in ("copies/reaction", "copies/rxn", "cp/reaction"):
            floor = lodu.poisson_floor(q)
            notes.append(f"Poisson limit: even a perfect assay needs ≥ {floor:.2f} copies/reaction for {q:.0%} "
                         f"detection; this assay's LoD is {res['lod'] / floor:.1f} × that limit.")
        if u_sys:
            notes.append("A systematic error in the assigned concentrations shifts the LoD by the same factor – it "
                         "cannot be reduced by testing more replicates, only by a better value assignment.")
        for n_ in notes:
            st.markdown(f"- {n_}")
        excel_button({"Data_and_fit": res["data"], "LoD_uncertainty": summ,
                      "Model": pd.DataFrame({"Parameter": ["link", "a", "b", "LoD", "q", "u_sys %", "u_rand %",
                                                           "deviance", "df", "GoF p"],
                                             "Value": [link, res["fit"]["a"], res["fit"]["b"], res["lod"], q, u_sys,
                                                       u_rand, res["fit"]["deviance"], res["fit"]["df"],
                                                       res["gof_p"]]})},
                     "XMET_LoD_uncertainty.xlsx", t("Download analysis (.xlsx)"))


def _curve_fig(res, unit):
    d = res["data"]
    fit = res["fit"]
    xs = np.linspace(np.log10(d["conc"].min()) - 0.3, np.log10(d["conc"].max()) + 0.3, 200)
    fig = go.Figure()
    # band from combined (or statistical) MC parameter draws is approximated by refitting curves
    mc = res["mc"].get("Combined", res["mc"]["Statistical (binomial sampling)"])
    fig.add_trace(go.Scatter(x=10 ** xs, y=lodu.curve(fit, xs), mode="lines", name=f"{fit['link']} fit",
                             line=dict(color=SERIES[0], width=2)))
    fig.add_trace(go.Scatter(
        x=d["conc"], y=d["hit_rate"], mode="markers", name="Observed hit rate (95 % Wilson CI)",
        marker=dict(color=SERIES[1], size=10, symbol="diamond", line=dict(color=SURFACE, width=2)),
        error_y=dict(type="data", symmetric=False, array=d["wilson_hi"] - d["hit_rate"],
                     arrayminus=d["hit_rate"] - d["wilson_lo"], color=SERIES[1], thickness=1.5),
        customdata=np.stack([d["k"], d["n"]], axis=-1),
        hovertemplate="%{x:.3g}: %{customdata[0]:.0f}/%{customdata[1]:.0f} detected<extra></extra>"))
    lo, hi = 10 ** np.percentile(mc, 2.5), 10 ** np.percentile(mc, 97.5)
    # interval band and LoD line drawn as data traces (unambiguous on a log axis)
    fig.add_trace(go.Scatter(x=[lo, hi, hi, lo, lo], y=[0, 0, 1.05, 1.05, 0], fill="toself", mode="lines",
                             fillcolor="rgba(208,59,59,0.10)", line=dict(width=0), hoverinfo="skip",
                             name="95 % interval of LoD"))
    fig.add_trace(go.Scatter(x=[res["lod"], res["lod"]], y=[0, 1.05], mode="lines",
                             line=dict(color=CRITICAL, width=2, dash="dash"),
                             name=f"LoD{int(res['q'] * 100)} = {res['lod']:.3g}",
                             hovertemplate=f"LoD = {res['lod']:.3g}<extra></extra>"))
    fig.add_hline(y=res["q"], line=dict(color=MUTED, dash="dot", width=1))
    fig.update_xaxes(type="log", title=f"Concentration ({unit}, log scale)", range=[xs.min(), xs.max()])
    fig.update_yaxes(title="Detection probability", range=[-0.03, 1.05], tickformat=".0%")
    return base_layout(fig, None, height=420)


__all__ = ["render", "INK2"]
