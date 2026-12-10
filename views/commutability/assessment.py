"""Module 7 – Commutability of reference and EQA materials (WP3)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from xmet_wb import commutability as cm
from xmet_wb.core.theme import CRITICAL, GOOD, INK2, MUTED, SERIES, SURFACE, base_layout, empty_figure
from views.shared import col_labels, csv_button, excel_button, kpi, page_header, show, synthetic_banner, t

CLIN = pd.DataFrame({"sample": pd.Series(dtype=str), "x": pd.Series(dtype=float), "y": pd.Series(dtype=float)})
MATS = pd.DataFrame({"name": pd.Series(dtype=str), "x": pd.Series(dtype=float), "y": pd.Series(dtype=float),
                     "u_x": pd.Series(dtype=float), "u_y": pd.Series(dtype=float)})
OUTCOME_COLOUR = {"Commutable": GOOD, "Inconclusive": SERIES[3], "Non-commutable": CRITICAL}


def _table(key: str, schema: pd.DataFrame, label: str, help_text: str):
    st.session_state.setdefault(key, schema.copy())
    up = st.file_uploader(t("{what} (CSV / XLSX)").format(what=t(label)), type=["csv", "xlsx"],
                          key=f"{key}_up")
    if up is not None and st.session_state.get(f"{key}_name") != up.name:
        df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
        df.columns = [str(c).strip().lower() for c in df.columns]
        need = [c for c in ("x", "y") if c not in df.columns]
        if need:
            st.error(f"Missing column(s): {', '.join(need)}")
        else:
            for c in schema.columns:
                if c not in df.columns:
                    df[c] = np.nan
            st.session_state[key] = df[list(schema.columns)]
            st.session_state[f"{key}_name"] = up.name
            st.session_state.pop(f"{key}_ed", None)
            st.session_state["cm_is_demo"] = False
    st.caption(t(help_text))
    out = st.data_editor(st.session_state[key], num_rows="dynamic", hide_index=True, width="stretch",
                         key=f"{key}_ed", height=260)
    return out


def render():
    page_header(t("Module 7 · WP3"), t("page.commutability.title"),
                t("A material is commutable between two measurement procedures when it behaves, in the "
                "comparison of those procedures, like the clinical samples it stands in for. The IFCC "
                "difference-in-bias approach: fit the clinical samples, then ask whether the material's "
                "difference from that line is within what clinical samples themselves show."))
    with st.sidebar:
        st.markdown(t("**Commutability**"))
        if st.button(t("common.demo"), icon=":material/science:", width="stretch", key="cm_demo"):
            c, m = cm.demo_data()
            st.session_state["cm_clin"] = c
            st.session_state["cm_mats"] = m
            for k in ("cm_clin_ed", "cm_mats_ed"):
                st.session_state.pop(k, None)
            st.session_state["cm_is_demo"] = True
            st.rerun()
        if st.button(t("common.clear"), icon=":material/restart_alt:", width="stretch", key="cm_clear"):
            for k in [k for k in st.session_state if str(k).startswith("cm_")]:
                st.session_state.pop(k, None)
            st.rerun()
        st.markdown(t("**Procedure names**"))
        name_x = st.text_input(t("Procedure 1 (x)"), t("Procedure 1"), key="cm_nx")
        name_y = st.text_input(t("Procedure 2 (y)"), t("Procedure 2"), key="cm_ny")

    if st.session_state.get("cm_is_demo"):
        synthetic_banner("Computer-generated clinical samples and materials are loaded")

    a, b = st.columns(2, gap="large")
    with a:
        st.markdown(t("##### Clinical samples"))
        clin = _table("cm_clin", CLIN, "Clinical-sample results",
                      "One row per clinical sample: x and y are the results of the two procedures. The IFCC "
                      "recommendation asks for at least 30 samples spanning the measuring interval.")
    with b:
        st.markdown(t("##### Materials under test"))
        mats = _table("cm_mats", MATS, "Material results",
                      "One row per material: mean result on each procedure, and optionally the standard "
                      "uncertainty of each mean (u_x, u_y) from the replicates.")

    st.markdown(t("##### Model and criterion"))
    c = st.columns(4)
    method = c[0].selectbox(t("Regression"), cm.METHODS, key="cm_method",
                            help=t("Deming allows for error in both procedures. Passing-Bablok is "
                                 "non-parametric and resists outliers. Ordinary least squares assumes the "
                                 "x procedure is error-free."))
    lam = 1.0
    if method == "Deming":
        lam = c[1].number_input(t("λ = var(error y) / var(error x)"), 0.01, 100.0, value=1.0, step=0.1,
                                key="cm_lam",
                                help=t("1 means the two procedures are equally imprecise. Set it from your own "
                                     "repeatability data; a large value means the x procedure is comparatively "
                                     "error-free."))
    scale = c[2].radio(t("Differences expressed as"), ["Relative (%)", "Absolute"], key="cm_scale",
                       help=t("Relative differences are usually the more meaningful over a wide measuring "
                            "interval."), format_func=t)
    basis = c[3].radio(t("Criterion"), ["Clinical-sample prediction interval", "Performance specification"],
                       key="cm_basis",
                       help=t("The prediction interval asks only whether the material behaves like a clinical "
                            "sample. A specification asks whether any non-commutability is small enough to "
                            "matter for the intended use."), format_func=t)
    relative = scale.startswith("Relative")
    criterion = None
    if basis == "Performance specification":
        criterion = st.number_input(
            "Maximum acceptable difference, ±" + (" %" if relative else " (measurement unit)"),
            min_value=0.0, value=None, step=0.5, key="cm_crit",
            placeholder=t("from your own performance specification"))
        if criterion is None:
            st.info(t("Enter the largest difference you are willing to accept. It is a decision about the "
                    "intended use of the material, so it is not pre-filled."), icon=":material/edit:")
            return

    cl = clin.dropna(subset=["x", "y"])
    mt = mats.dropna(subset=["x", "y"])
    if len(cl) < 5 or mt.empty:
        st.info(t("Enter at least five paired clinical samples and one material, or load the synthetic example "
                "from the sidebar."), icon=":material/edit_note:")
        return
    try:
        res = cm.assess(cl, mt, method, lam, 0.95, relative, criterion)
    except cm.CommutabilityError as exc:
        st.error(str(exc), icon=":material/error:")
        return

    fit = res["fit"]
    tab = res["materials"]
    k = st.columns(4)
    kpi(k[0], len(cl), t("Clinical samples"),
        "fewer than the 30 the IFCC asks for" if len(cl) < 30 else "meets the IFCC minimum")
    kpi(k[1], f"{fit.slope:.3f}", t("Slope ({method})").format(method=fit.method),
        f"95 % CI {fit.slope_ci[0]:.3f}–{fit.slope_ci[1]:.3f}" if np.isfinite(fit.slope_ci[0]) else None)
    unit = " %" if relative else ""
    kpi(k[2], f"{res['s_difference']:.3g}", t("SD of clinical-sample differences"),
        t("in the unit of procedure 2"))
    counts = tab["Outcome"].value_counts()
    kpi(k[3], f"{int(counts.get('Commutable', 0))} / {len(tab)}", t("Materials found commutable"),
        " · ".join(f"{int(v)} {k_.lower()}" for k_, v in counts.items() if k_ != "Commutable") or None)
    st.write("")

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(t("**{y} against {x}**").format(y=name_y, x=name_x))
        show(_scatter(res, name_x, name_y), key="cm_scatter")
    with right:
        st.markdown(t("**Difference from the clinical-sample regression**"))
        show(_difference_plot(res, name_x, relative, criterion), key="cm_diff")
        st.caption(t("Shaded band: where a further clinical sample would be expected to fall (95 % prediction "
                   "interval). Each material is shown with the 95 % interval of its own difference; the "
                   "outcome depends on whether that interval lies inside or outside the criterion."))

    st.markdown(t("**Outcome**"))
    st.dataframe(tab, hide_index=True, width="stretch",
                 column_config=col_labels(tab, **{c_: st.column_config.NumberColumn(format="%.4g") for c_ in tab.columns
                                if tab[c_].dtype.kind == "f"}))
    inc = int((tab["Outcome"] == "Inconclusive").sum())
    if inc:
        st.warning(t("{n} material(s) inconclusive. That is a statement about the study, not about the material: "
                     "more clinical samples, or more replicates on the material, narrow the interval.")
                   .format(n=inc),
                   icon=":material/help:")
    st.caption(t("A material judged commutable for this pair of procedures is not commutable in general; the "
               "assessment holds only for the two procedures, the measurand and the concentrations studied."))
    excel_button({"Outcome": tab,
                  "Clinical_samples": res["clinical"],
                  "Materials": mt,
                  "Model": pd.DataFrame({"Item": ["Regression", "Slope", "Intercept", "lambda",
                                                  "SD of differences", "Differences", "Criterion basis",
                                                  "Procedure 1", "Procedure 2"],
                                         "Value": [fit.method, fit.slope, fit.intercept, fit.lam,
                                                   res["s_difference"], scale, basis, name_x, name_y]})},
                 "XMET_commutability.xlsx", t("Download the assessment (.xlsx)"))


def _scatter(res, name_x, name_y):
    c = res["clinical"]
    fit = res["fit"]
    xs = np.linspace(float(c["x"].min()), float(c["x"].max()), 50)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=xs, mode="lines", name="Identity",
                             line=dict(color=MUTED, width=1, dash="dot"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=xs, y=fit.predict(xs), mode="lines", name=f"{fit.method} fit",
                             line=dict(color=SERIES[0], width=2),
                             hovertemplate="%{x:.4g} → %{y:.4g}<extra></extra>"))
    fig.add_trace(go.Scatter(x=c["x"], y=c["y"], mode="markers", name="Clinical samples",
                             marker=dict(color=SERIES[0], size=8, opacity=0.65,
                                         line=dict(color=SURFACE, width=1)),
                             hovertemplate="%{x:.4g}, %{y:.4g}<extra></extra>"))
    for _, r in res["materials"].iterrows():
        fig.add_trace(go.Scatter(x=[r["x (procedure 1)"]], y=[r["y (procedure 2)"]], mode="markers",
                                 name=str(r["Material"]),
                                 marker=dict(color=OUTCOME_COLOUR.get(r["Outcome"], MUTED), size=13,
                                             symbol="diamond", line=dict(color=SURFACE, width=2)),
                                 hovertemplate=f"{r['Material']}<br>%{{x:.4g}}, %{{y:.4g}}"
                                               f"<br>{r['Outcome']}<extra></extra>"))
    fig.update_xaxes(title=name_x)
    fig.update_yaxes(title=name_y)
    return base_layout(fig, None, height=400)


def _difference_plot(res, name_x, relative, criterion):
    c = res["clinical"]
    fit = res["fit"]
    xs = np.linspace(float(c["x"].min()) * 0.9, float(c["x"].max()) * 1.05, 120)
    half, _ = cm.prediction_limits(c["x"], c["y"], fit, xs, 0.95, relative)
    half = np.atleast_1d(half)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=np.concatenate([xs, xs[::-1]]),
                             y=np.concatenate([half, -half[::-1]]), fill="toself", mode="none",
                             fillcolor="rgba(42,120,214,0.10)", name="95 % prediction interval",
                             hoverinfo="skip"))
    if criterion is not None:
        for sign in (1, -1):
            fig.add_trace(go.Scatter(x=[xs[0], xs[-1]], y=[sign * criterion] * 2, mode="lines",
                                     line=dict(color=CRITICAL, width=1.5, dash="dash"),
                                     name="Performance specification" if sign == 1 else None,
                                     showlegend=sign == 1, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[xs[0], xs[-1]], y=[0, 0], mode="lines",
                             line=dict(color=INK2, width=1), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=c["x"], y=c["difference"], mode="markers", name="Clinical samples",
                             marker=dict(color=SERIES[0], size=8, opacity=0.65,
                                         line=dict(color=SURFACE, width=1)),
                             hovertemplate="%{x:.4g}: %{y:.3g}<extra></extra>"))
    for _, r in res["materials"].iterrows():
        col = OUTCOME_COLOUR.get(r["Outcome"], MUTED)
        fig.add_trace(go.Scatter(
            x=[r["x (procedure 1)"]], y=[r["Difference"]], mode="markers", name=str(r["Material"]),
            marker=dict(color=col, size=13, symbol="diamond", line=dict(color=SURFACE, width=2)),
            error_y=dict(type="data", array=[1.96 * r["u(difference)"]], color=col, thickness=2, width=8),
            hovertemplate=f"{r['Material']}<br>difference %{{y:.3g}}<br>{r['Outcome']}<extra></extra>"))
    fig.update_xaxes(title=name_x)
    # a relative prediction band diverges as the predicted value approaches zero;
    # scale the axis to the observed differences so the plot stays readable
    span = [float(np.max(np.abs(c["difference"]))) if len(c) else 1.0]
    for _, r in res["materials"].iterrows():
        span.append(abs(r["Difference"]) + 2 * r["u(difference)"])
    if criterion is not None:
        span.append(float(criterion))
    lim = 1.25 * max(span)
    clipped = bool(np.nanmax(half) > lim)
    fig.update_yaxes(title="Difference from the fitted line" + (" (%)" if relative else ""),
                     range=[-lim, lim])
    if clipped:
        fig.add_annotation(text="prediction band continues beyond the axis at low concentrations",
                           xref="paper", yref="paper", x=0.01, y=0.02, showarrow=False,
                           font=dict(size=11, color=MUTED), align="left")
    return base_layout(fig, None, height=400)


__all__ = ["render", "empty_figure", "csv_button"]
