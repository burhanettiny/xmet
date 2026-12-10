from views.shared import col_labels
import streamlit as st

from xmet_wb.ifu import charts as ch
from xmet_wb.core import metrology as m
from xmet_wb.ifu.processing import precision_by_kit
from views.ifu.common import csv_button, get_data, page_header, show, t, target_filter


def render():
    page_header(t("Imprecision"), t("Precision"),
                t("IFU precision studies report the SD of Ct. Here it is expressed as the CV of concentration – the "
                "quantity an uncertainty budget needs – with a 95 % confidence interval from the number of replicates."))
    p = get_data()
    prec = p.precision
    if prec.empty:
        st.info(t("No entries in 3_Precision yet."))
        return
    prec = target_filter(prec, "prec_targets")
    c1, c2 = st.columns([2, 1])
    comps = sorted(prec["component_short"].dropna().unique())
    sel = c1.multiselect(t("Precision components"), comps, default=comps)
    levels = sorted(prec["level_class"].dropna().unique())
    lsel = c2.multiselect(t("Concentration level"), levels, default=levels)
    d = prec[prec["component_short"].isin(sel) & prec["level_class"].isin(lsel)]

    tabs = st.tabs([t("CV per kit"), t("SD Ct → CV"), t("Pooled per kit"), t("Table")])
    with tabs[0]:
        show_ci = st.toggle(t("Show 95 % confidence intervals"), value=True)
        show(ch.cv_dots(d, show_ci, tr=t), key="cvdots")
        st.caption(t("E = {efficiency} assumed where the IFU gives no efficiency. Confidence intervals use χ² "
                     "with n − 1 degrees of freedom; for nested designs (site × day × run) the true "
                     "interval is wider.").format(efficiency=f"{p.efficiency:.2f}"))

    with tabs[1]:
        aps = st.number_input(t("Reference line: APS (%)"), 0.0, 200.0, float(p.assumptions.get("aps") or 20), 1.0)
        show(ch.cv_curve(d, (0.9, 1.0), aps, tr=t), key="curve")
        sd_lim = m.sd_ct_from_cv(aps, p.efficiency)
        st.markdown(t("With E = {efficiency}, a CV of **{aps} %** corresponds to an SD of only **{sd} Ct**. A small "
                      "Ct dispersion already implies a large concentration dispersion – the reason why "
                      "Ct-based precision claims must be converted before being compared with an APS.")
                    .format(efficiency=f"{p.efficiency:.0%}", aps=f"{aps:g}", sd=f"{sd_lim:.3f}"))
        cc = st.columns(3)
        sd_in = cc[0].number_input(t("SD Ct"), 0.0, 3.0, 0.30, 0.01)
        e_in = cc[1].number_input(t("Efficiency"), 0.5, 1.2, float(p.efficiency), 0.01)
        cc[2].metric(t("CV of concentration"), f"{m.cv_from_sd_ct(sd_in, e_in):.1f} %")

    with tabs[2]:
        pk = precision_by_kit(d)
        st.dataframe(pk, hide_index=True, width="stretch",
                     column_config=col_labels(pk, **{"Pooled SD Ct": st.column_config.NumberColumn(format="%.3f"),
                                    "CV % (pooled)": st.column_config.NumberColumn(format="%.1f"),
                                    "Total n": st.column_config.NumberColumn(format="%d")}))
        st.caption(t("Pooled SD = √(Σ(nᵢ−1)sᵢ² / Σ(nᵢ−1)) over the levels of one component; levels at different "
                   "concentrations are pooled, so read it as a typical value."))
        csv_button(pk, "precision_pooled.csv")

    with tabs[3]:
        cols = ["kit_id", "kit_label", "target", "component", "level", "level_class", "n", "mean_ct", "sd_ct",
                "sd_ct_lo", "sd_ct_hi", "efficiency_used", "cv_calc", "cv_reported", "cv_used", "cv_lo", "cv_hi",
                "cv_source", "design", "_row"]
        st.dataframe(d[cols], hide_index=True, width="stretch",
                     column_config=col_labels(d[cols], **{c: st.column_config.NumberColumn(format="%.2f") for c in
                                    ["sd_ct_lo", "sd_ct_hi", "cv_calc", "cv_used", "cv_lo", "cv_hi"]} | {"_row": "Sheet row"}))
        csv_button(d[cols], "precision_entries.csv")
