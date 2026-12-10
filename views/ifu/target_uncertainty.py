from views.shared import col_labels
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from xmet_wb.ifu import charts as ch
from xmet_wb.core import metrology as m
from views.ifu.common import get_data, kpi, page_header, show, t

# Only the structure of the hierarchy is offered. No uncertainty is filled in:
# every level must carry a value the laboratory can justify.
DEFAULT_CHAIN = [
    ("Primary reference: RMP (e.g. dPCR) / primary RM", None),
    ("Secondary calibrator / commutable RM (value transfer)", None),
    ("Manufacturer's working calibrator", None),
    ("Product calibrator (end-user kit)", None),
]


def render():
    page_header(t("Metrological traceability"), t("Target uncertainty for the reference measurement procedure"),
                t("From an analytical performance specification (APS) to the maximum uncertainty allowed at the top "
                "of the calibration hierarchy (ISO 17511:2020), checked against the imprecision that kits actually "
                "achieve."))
    p = get_data()
    prec = p.precision[p.precision["cv_used"].notna()]
    a = p.assumptions

    # ---- 1. APS ---------------------------------------------------------
    st.subheader(t("1 · Analytical performance specification"), anchor=False)
    c1, c2, c3 = st.columns([1.2, 1.2, 1], gap="large")
    groups = sorted(prec["target_group"].dropna().unique())
    with c1:
        grp = st.selectbox(t("Target group"), ["All"] + groups, help=t("Observed CVs used for the state-of-the-art "
                                                                  "APS and for the comparison below."))
        comps = sorted(prec["component_short"].dropna().unique())
        default_c = [c for c in comps if c in ("Reproducibility", "Within-lab")] or comps
        csel = st.multiselect(t("Components representing routine imprecision"), comps, default=default_c)
    obs = prec if grp == "All" else prec[prec["target_group"] == grp]
    obs = obs[obs["component_short"].isin(csel)]["cv_used"]
    with c2:
        mode = st.radio(t("APS derived from"), ["Agreed value", "State of the art (Milan model 3)"],
                        help=t("Milan 2014 consensus: model 1 clinical outcome, model 2 biological variation, "
                             "model 3 state of the art. For infectious-disease NAATs model 3 is often the only "
                             "practicable choice."), format_func=t)
        if mode == "Agreed value":
            aps = st.number_input(t("APS – maximum allowable standard uncertainty (%)"), 1.0, 200.0,
                                  float(a.get("aps") or 20), 1.0)
        else:
            pct = st.select_slider("Percentile of observed kit CVs", [10, 25, 50, 75, 90], value=50,
                                   help="Lower percentile = more demanding specification (only the best kits meet it).")
            aps = m.state_of_art_aps(obs, pct)
            if not np.isfinite(aps):
                st.error(t("No observed CVs for this selection."))
                st.stop()
            st.metric(t("State-of-the-art APS"), f"{aps:.1f} %", help=t("P{pct} of {n} CV entries").format(pct=pct, n=len(obs)))
    with c3:
        frac_opt = st.radio(t("Fraction of APS for the reference"), ["1/3", "1/2", "Custom"],
                            index=0 if abs(float(a.get("fraction") or 1 / 3) - 1 / 3) < 1e-6 else 2, format_func=t)
        frac = {"1/3": 1 / 3, "1/2": 0.5}.get(frac_opt) or st.number_input(t("Fraction"), 0.05, 1.0,
                                                                            float(a.get("fraction") or 0.33), 0.01)
        protocol_U = st.number_input(t("Protocol target: RMP expanded uncertainty U (k = 2, %)"), 0.0, 100.0,
                                     float(a.get("protocol_U") or 20), 1.0)

    ref = m.max_reference_uncertainty(aps, frac)
    k = st.columns(4)
    kpi(k[0], f"{aps:.1f} %", t("APS (standard uncertainty)"))
    kpi(k[1], f"{ref['u_ref']:.1f} %", t("Max. u for RMP/RM"), f"= {frac:.2f} × APS")
    kpi(k[2], f"{ref['U_ref_k2']:.1f} %", t("Max. U for RMP/RM (k = 2)"))
    ok = protocol_U <= ref["U_ref_k2"] + 1e-9
    kpi(k[3], "Within limit" if ok else "Exceeds limit", t("Protocol target U = {u} %").format(u=f"{protocol_U:g}"),
        "Protocol target sufficient" if ok else "Tighten the RMP target or revisit the APS")
    st.write("")

    # ---- 2. Budget ------------------------------------------------------
    st.subheader(t("2 · Uncertainty budget along the calibration hierarchy"), anchor=False)
    st.markdown(t("Each level adds its own value-assignment uncertainty; the result of a routine measurement carries "
                "the combined uncertainty of the chain **plus** the kit's imprecision."))
    st.caption(t("The levels below are the structure of an ISO 17511 hierarchy, not a proposal: no uncertainty is "
               "pre-filled. Enter a value for each level you can support, and leave the others empty — empty "
               "levels are left out of the budget rather than assumed to be zero."))
    use_derived = st.toggle(t("Set the RMP level to its maximum allowed value (u = f × APS)"), value=True)
    rmp_default = ref["u_ref"] if use_derived else protocol_U / 2
    base = pd.DataFrame({"Level": [n for n, _ in DEFAULT_CHAIN],
                         "u (%)": [rmp_default] + [v for _, v in DEFAULT_CHAIN[1:]],
                         "Include": [True] * len(DEFAULT_CHAIN)})
    key = f"chain_{use_derived}_{round(rmp_default, 3)}"
    edited = st.data_editor(base, key=key, hide_index=True, width="stretch", num_rows="dynamic",
                            column_config=col_labels(base, **{"u (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0,
                                                                                   step=0.01, format="%.2f"),
                                           "Include": st.column_config.CheckboxColumn()}))
    lv = edited[edited["Include"].fillna(False) & edited["u (%)"].notna()]
    levels = [(str(r["Level"]), float(r["u (%)"])) for _, r in lv.iterrows()]
    combined = m.combine(*[v for _, v in levels])
    remaining = m.remaining_budget(aps, *[v for _, v in levels])

    show(ch.budget_bars(levels, aps, remaining, obs, tr=t), key="budget")
    o = obs.dropna()
    if np.isfinite(remaining):
        share_ok = 100 * (o <= remaining).mean() if len(o) else np.nan
        st.markdown(
            f"Combined calibration-chain uncertainty **{combined:.1f} %** leaves **{remaining:.1f} %** for routine "
            f"kit imprecision (√(APS² − Σu²)). "
            + (f"**{share_ok:.0f} %** of the {len(o)} selected IFU precision entries are within this limit "
               f"(median observed CV {o.median():.1f} %)." if len(o) else ""))
    else:
        st.error(t("The calibration chain alone ({combined} %) already exceeds the APS ({aps} %). No budget "
                   "remains for the measurement procedure.")
                 .format(combined=f"{combined:.1f}", aps=f"{aps:.1f}"), icon=":material/error:")

    # ---- 3. Sensitivity -------------------------------------------------
    st.subheader(t("3 · How much does a better RMP help?"), anchor=False)
    others = [v for _, v in levels[1:]]
    x = np.linspace(0, aps, 81)
    y = [m.remaining_budget(aps, xi, *others) for xi in x]
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", line=dict(color=ch.SERIES[0], width=2),
                               name="Remaining for routine imprecision",
                               hovertemplate="u(RMP) %{x:.1f} % → remaining %{y:.1f} %<extra></extra>"))
    if levels:
        fig.add_vline(x=levels[0][1], line=dict(color=ch.INK2, dash="dot"), annotation_text="current RMP u",
                      annotation_position="top right")
    if len(o):
        fig.add_hline(y=float(o.median()), line=dict(color=ch.SERIES[2], dash="dash"),
                      annotation_text=f"median observed kit CV {o.median():.1f} %", annotation_position="bottom right")
    fig.update_xaxes(title=t("Standard uncertainty of the RMP / primary RM (%)"))
    fig.update_yaxes(title="Remaining budget (%)", rangemode="tozero")
    show(ch.base_layout(fig, None, height=340, legend=False), key="sens")
    st.caption(t("The curve is flat at small RMP uncertainties: once u(RMP) is well below the other contributions, "
               "further improvement of the reference gains little for the end user."))

    st.session_state["budget"] = {"aps": aps, "levels": levels, "remaining": remaining, "fraction": frac,
                                  "protocol_U": protocol_U, "group": grp, "components": csel}
