from views.shared import col_labels
import pandas as pd
import streamlit as st

from xmet_wb.ifu.processing import STATUS_ORDER
from views.ifu.common import csv_button, get_data, page_header, t


def render():
    page_header(t("Inventory"), t("Kit inventory and review status"),
                t("Search the inventory and open any kit to see everything extracted from its IFU."))
    p = get_data()
    inv = p.inventory

    c1, c2, c3, c4 = st.columns([2, 1.3, 1.3, 1.3])
    q = c1.text_input(t("Search"), placeholder=t("Kit ID, manufacturer or product"), label_visibility="collapsed")
    status = c2.multiselect(t("Status"), STATUS_ORDER, placeholder=t("Any status"), label_visibility="collapsed")
    plat = c3.multiselect(t("Platform"), sorted(inv["platform"].dropna().unique()), placeholder=t("Any platform"),
                          label_visibility="collapsed")
    with_data = c4.toggle(t("Only kits with IFU data"))

    d = inv.copy()
    if q:
        ql = q.lower()
        mask = pd.Series(False, index=d.index)
        for col in ("kit_id", "manufacturer", "product", "notes"):
            mask |= d[col].astype(str).str.lower().str.contains(ql, regex=False)
        d = d[mask]
    if status:
        d = d[d["status"].isin(status)]
    if plat:
        d = d[d["platform"].isin(plat)]
    if with_data:
        d = d[d["has_lod"] | d["has_precision"]]

    view = d[["kit_id", "manufacturer", "country", "product", "platform", "regulatory", "ifu_source", "ifu_region",
              "status", "has_lod", "has_precision"]]
    st.caption(t("{shown} of {total} assays").format(shown=len(view), total=len(inv)))
    ev = st.dataframe(
        view, hide_index=True, width="stretch", height=420, on_select="rerun", selection_mode="single-row",
        column_config=col_labels(view, **{
            "kit_id": t("Kit ID"), "manufacturer": t("Manufacturer"), "country": t("Country"), "product": t("Product"),
            "platform": t("Platform"), "regulatory": t("Regulatory"), "ifu_source": t("Source"), "ifu_region": t("IFU region"),
            "status": t("Review status"),
            "has_lod": st.column_config.CheckboxColumn("LoD"),
            "has_precision": st.column_config.CheckboxColumn(t("Precision")),
        }),
    )
    csv_button(view, "kit_inventory.csv")

    rows = ev.selection.rows if ev and ev.selection else []
    if not rows:
        st.info(t("Select a row to open the kit card."), icon=":material/touch_app:")
        return
    kit = view.iloc[rows[0]]["kit_id"]
    r = inv[inv["kit_id"] == kit].iloc[0]
    st.divider()
    st.subheader(f"{kit} · {r['product']}", anchor=False)
    st.markdown(f"<span class='pill'>{r['manufacturer']}</span><span class='pill'>{r['country']}</span>"
                f"<span class='pill'>{r['platform']}</span><span class='pill'>{r['status']}</span>",
                unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        info = {k: r.get(v) for k, v in [("Regulatory status", "regulatory"), ("Targets", "targets"),
                                          ("Specimens", "specimens"), ("Output", "output_type"),
                                          ("IFU version", "ifu_version"), ("IFU region", "ifu_region"),
                                          ("Reviewer", "reviewer"), ("Review date", "review_date")]}
        st.table(pd.DataFrame({"Field": info.keys(), "Value": [("" if v is None or v != v else str(v))
                                                               for v in info.values()]}).set_index("Field"))
    with b:
        if r.get("notes"):
            st.markdown(t("**Notes**"))
            st.write(r["notes"])
        if r.get("ifu_url") and str(r["ifu_url"]).startswith("http"):
            st.link_button("Open IFU", r["ifu_url"], icon=":material/open_in_new:")
        v = p.verification[p.verification["kit_id"] == kit]
        if len(v):
            vv = v.iloc[0]
            st.markdown(t("**Verification:** {result} ({date})").format(result=vv["result"], date=vv["date"]))
            if vv.get("open_points"):
                st.caption(f"Open points: {vv['open_points']}")

    lod = p.lod[p.lod["kit_id"] == kit]
    if len(lod):
        st.markdown(t("**Limit of detection**"))
        st.dataframe(lod[["target", "lod_value", "unit_eff", "lod_criterion", "material_details", "lod_cpml",
                          "conv_source"]], hide_index=True, width="stretch",
                     column_config=col_labels(lod[["target", "lod_value", "unit_eff", "lod_criterion", "material_details", "lod_cpml", "conv_source"]], **{"target": t("Target"), "lod_value": st.column_config.NumberColumn("LoD", format="%.3g"),
                                    "unit_eff": t("Unit"), "lod_criterion": t("Criterion"),
                                    "material_details": t("Material"), "conv_source": t("copies/mL conversion"),
                                    "lod_cpml": st.column_config.NumberColumn(t("LoD copies/mL"), format="%.3g")}))
    pr = p.precision[p.precision["kit_id"] == kit]
    if len(pr):
        st.markdown(t("**Precision**"))
        st.dataframe(pr[["target", "component", "level", "n", "mean_ct", "sd_ct", "cv_used", "cv_lo", "cv_hi",
                         "design"]], hide_index=True, width="stretch",
                     column_config=col_labels(pr[["target", "component", "level", "n", "mean_ct", "sd_ct", "cv_used", "cv_lo", "cv_hi", "design"]], **{"target": t("Target"), "component": t("Component"), "level": t("Level"),
                                    "mean_ct": t("Mean Ct"), "sd_ct": t("SD Ct"),
                                    "cv_used": st.column_config.NumberColumn(t("CV %"), format="%.1f"),
                                    "cv_lo": st.column_config.NumberColumn(t("CI low"), format="%.1f"),
                                    "cv_hi": st.column_config.NumberColumn(t("CI high"), format="%.1f"),
                                    "design": t("Design")}))
    if not len(lod) and not len(pr):
        st.caption(t("No analytical or precision data extracted for this kit yet."))
