import re
from datetime import date

import pandas as pd
import streamlit as st

from xmet_wb.core import metrology as m
from xmet_wb.ifu.report import key_findings, to_excel, to_html
from views.ifu.common import checks_for, get_data, page_header, t


def render():
    page_header(t("Outputs"), t("Report & export"),
                t("A self-contained HTML report (opens in any browser, prints to PDF) and an Excel workbook with all "
                "derived tables, for the A1.1.4 deliverable and partner discussions."))
    p = get_data()
    b = st.session_state.get("budget")
    if not b:
        aps = float(p.assumptions.get("aps") or 20)
        frac = float(p.assumptions.get("fraction") or 1 / 3)
        levels = [("Primary reference: RMP / primary RM", aps * frac), ("Secondary calibrator", 3.0),
                  ("Manufacturer's working calibrator", 3.0), ("Product calibrator", 3.0)]
        b = {"aps": aps, "levels": levels, "remaining": m.remaining_budget(aps, *[v for _, v in levels])}
        st.info(t("The uncertainty budget uses the workbook defaults. Adjust it on **Target uncertainty** first to "
                "include your own scenario."), icon=":material/tune:")
    else:
        st.success(t("Uncertainty budget from **Target uncertainty** will be included (APS {aps} %).")
                   .format(aps=f"{b['aps']:.1f}"),
                   icon=":material/check:")

    author = st.text_input(t("Prepared by (shown in the report header)"), value="TÜBİTAK UME")
    q = checks_for(p)
    stem = re.sub(r"[^A-Za-z0-9]+", "_", "XMET_A1.1.4_SoA_" + date.today().isoformat())

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown(t("#### HTML report"))
        st.caption(t("Key findings, summary tables, interactive figures, budget, data-quality summary and methods."))
        if st.button(t("Build report"), icon=":material/description:", type="primary"):
            st.session_state["report_html"] = to_html(p, b["aps"], b["levels"], b["remaining"], q, author)
        if "report_html" in st.session_state:
            st.download_button(t("Download report (.html)"), st.session_state["report_html"].encode("utf-8"),
                               file_name=f"{stem}_report.html", mime="text/html", icon=":material/download:")
    with c2:
        st.markdown(t("#### Excel workbook"))
        st.caption(t("Harmonised LoD, CV with confidence intervals, pooled precision, strain spread, review status, "
                   "budget and data-quality list."))
        budget_df = pd.DataFrame([{"Level": n, "u (%)": v} for n, v in b["levels"]]
                                 + [{"Level": "APS", "u (%)": b["aps"]},
                                    {"Level": "Remaining for routine imprecision", "u (%)": b["remaining"]}])
        st.download_button(t("Download workbook (.xlsx)"),
                           to_excel(p, budget_df, q, key_findings(p, b["aps"])), file_name=f"{stem}_tables.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           icon=":material/table:")
    st.divider()
    st.caption(t("Individual figures can be saved as high-resolution PNG from the camera icon that appears when you "
               "hover over a chart."))
