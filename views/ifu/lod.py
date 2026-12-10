from views.shared import col_labels
import streamlit as st

from xmet_wb.ifu import charts as ch
from xmet_wb.ifu.processing import strain_spread
from views.ifu.common import csv_button, get_data, page_header, show, t, target_filter


def render():
    page_header(t("Analytical sensitivity"), t("Limit of detection"),
                t("LoD values as stated in the IFUs. Units are kept apart: infectivity units (TCID50, PFU, CEID50, "
                "FFU) cannot be converted to copies without a common, traceable reference material."))
    p = get_data()
    lod = p.lod
    if lod.empty:
        st.info(t("No LoD entries in 2_Analytical yet."))
        return
    lod = target_filter(lod, "lod_targets")

    tabs = st.tabs([t("LoD per kit"), t("Strain dependence"), t("Unit harmonisation"), t("Table")])

    with tabs[0]:
        units = list(lod["unit_eff"].value_counts().index)
        u = st.segmented_control(t("Unit"), units, default=units[0], key="lod_unit")
        if u:
            show(ch.lod_strip(lod, u), key="lodstrip")
            d = lod[lod["unit_eff"] == u]["lod_value"]
            if len(d) > 1:
                st.caption(t("{n} values in {unit}: median {median}, range {low}–{high} ({fold}-fold). "
                             "Hover a point for strain and LoD criterion.")
                           .format(n=len(d), unit=u, median=f"{d.median():.3g}", low=f"{d.min():.3g}",
                                   high=f"{d.max():.3g}", fold=f"{(d.max() / d.min()):.0f}"))
        cp = lod[lod["lod_cpml"].notna()]
        if len(cp):
            st.markdown(t("**Copy-based LoDs harmonised to copies/mL**"))
            show(ch.lod_strip(lod, "copies/mL", use_cpml=True), key="lodcp")

    with tabs[1]:
        sp = strain_spread(lod)
        st.markdown(t("Ratio between the highest and the lowest LoD reported **by the same kit for the same target "
                    "and unit**. A large spread means that a single LoD figure does not describe the assay; for "
                    "the RMP it shows why a commutable, sequence-characterised reference material matters."))
        show(ch.lod_spread(sp, tr=t), key="spread")
        if len(sp):
            st.dataframe(sp, hide_index=True, width="stretch",
                         column_config=col_labels(sp, **{"Lowest LoD": st.column_config.NumberColumn(format="%.3g"),
                                        "Highest LoD": st.column_config.NumberColumn(format="%.3g"),
                                        "Fold range": st.column_config.NumberColumn(format="%.1f ×")}))
            csv_button(sp, "lod_strain_spread.csv")

    with tabs[2]:
        st.markdown(t("How each LoD unit was resolved and whether a copies/mL value could be derived."))
        unit_tbl = lod.groupby(["unit_eff", "unit_how"]).agg(entries=("kit_id", "size"), kits=("kit_id", "nunique"),
                                                      to_copies=("lod_cpml", "count")).reset_index()
        st.dataframe(unit_tbl, hide_index=True, width="stretch",
                     column_config=col_labels(unit_tbl, **{"unit_eff": t("Unit"), "unit_how": t("Resolution"), "entries": t("Entries"),
                                    "kits": t("Kits"), "to_copies": t("Converted to copies/mL")}))
        conv = lod[lod["unit_eff"].astype(str).str.startswith("copies")]
        if len(conv):
            st.markdown(t("**Copy-based entries**"))
            st.dataframe(conv[["kit_label", "target", "lod_value", "unit_eff", "sample_ul", "elution_ul",
                               "template_ul", "conv_factor_used", "lod_cpml", "conv_source"]],
                         hide_index=True, width="stretch",
                         column_config=col_labels(conv[["kit_label", "target", "lod_value", "unit_eff", "sample_ul", "elution_ul", "template_ul", "conv_factor_used", "lod_cpml", "conv_source"]], **{"kit_label": t("Kit"), "target": t("Target"), "lod_value": "LoD",
                                        "unit_eff": t("Unit"), "sample_ul": t("Sample µL"), "elution_ul": t("Elution µL"),
                                        "template_ul": t("Template µL"),
                                        "conv_factor_used": st.column_config.NumberColumn(t("Factor"), format="%.4g"),
                                        "lod_cpml": st.column_config.NumberColumn(t("copies/mL"), format="%.3g"),
                                        "conv_source": t("How")}))
        st.caption(t("Conversion: copies/mL = copies/reaction × (elution volume / template volume) ÷ "
                   "(sample volume in mL), assuming complete extraction recovery. A factor typed into the "
                   "workbook takes precedence."))

    with tabs[3]:
        cols = ["kit_id", "kit_label", "target", "target_group", "subtype", "lod_value", "unit_eff", "lod_criterion",
                "lod_material", "material_details", "lod_cpml", "traceability", "_row"]
        st.dataframe(lod[cols], hide_index=True, width="stretch",
                     column_config=col_labels(lod[cols], **{"_row": t("Sheet row"), "lod_value": st.column_config.NumberColumn("LoD", format="%.3g"),
                                    "lod_cpml": st.column_config.NumberColumn(t("copies/mL"), format="%.3g")}))
        csv_button(lod[cols], "lod_entries.csv")
