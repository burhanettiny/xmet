from views.shared import col_labels
import streamlit as st

from xmet_wb.ifu import charts as ch
from views.ifu.common import csv_button, get_data, kpi, page_header, show, t


def render():
    page_header(t("Market landscape"), t("EUDAMED registrations"),
                t("Devices found in EUDAMED searches, their scope classification and their link to the kit inventory."))
    p = get_data()
    e = p.eudamed
    if e.empty:
        st.info(t("No 5_EUDAMED records in this workbook."))
        return
    blocks = list(e["search_label"].unique())
    sel = st.multiselect(t("Searches"), blocks, default=blocks)
    e = e[e["search_label"].isin(sel)]

    c = st.columns(5)
    kpi(c[0], len(e), t("Basic UDI-DI records"), f"{int(e['n_udi'].sum())} UDI-DIs")
    kpi(c[1], int((e["in_scope"] == "Yes").sum()), t("In scope (influenza NAAT)"))
    kpi(c[2], int((e["in_scope"] == "Check").sum()), t("Influenza target to verify"))
    kpi(c[3], e["srn"].nunique(), t("Distinct manufacturers (SRN)"), f"{e.loc[e['tr_manufacturer'], 'srn'].nunique()} from Türkiye")
    ins = e[e["in_scope"] == "Yes"]
    kpi(c[4], f"{100 * ins['linked'].mean():.0f} %" if len(ins) else "–", t("In-scope records linked to inventory"))
    st.write("")

    show(ch.eudamed_scope(e, tr=t), key="scope")
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown(t("**Risk class of in-scope / to-verify records, by legislation**"))
        show(ch.stacked_by(e[e["in_scope"].isin(["Yes", "Check"])], "risk_class", "legislation",
                           order=["IVDD", "IVDR"], tr=t), key="leg")
    with b:
        st.markdown(t("**Country of first placing on the market**"))
        show(ch.stacked_by(e, "first_market", "legislation", order=["IVDD", "IVDR"], tr=t), key="fm")

    st.markdown(t("**Records**"))
    cols = ["search_label", "category", "in_scope", "manufacturer", "srn", "device", "risk_class", "legislation",
            "first_market", "basic_udi", "n_udi", "kit_id", "notes"]
    st.dataframe(e[cols], hide_index=True, width="stretch", height=380,
                 column_config=col_labels(e[cols], **{"search_label": t("Search"), "category": t("Category"), "in_scope": t("In scope"),
                                "manufacturer": t("Manufacturer"), "srn": "SRN", "device": t("Device"),
                                "risk_class": t("Risk class"), "legislation": t("Legislation"),
                                "first_market": t("First on market"), "basic_udi": t("Basic UDI-DI"),
                                "kit_id": t("Inventory Kit ID"), "n_udi": t("UDI-DIs"), "notes": t("Notes")}))
    csv_button(e[cols], "eudamed_records.csv")
    st.caption(t("Classification of scope is a reviewer judgement from the device name; IVDD records are legacy "
               "devices placed on the market under the Directive."))
