import streamlit as st

from views.shared import synthetic_banner, t

from xmet_wb.ifu import charts as ch
from xmet_wb.ifu.processing import pathogen_summary
from xmet_wb.ifu.template import blank_workbook
from xmet_wb.ifu.report import key_findings, render_findings
from views.ifu.common import checks_for, get_data, ifu_sidebar, kpi, page_header, show, t
from views.shared import col_labels


def render():
    page_header(t("XMET · A1.1.4 · IVD instructions-for-use review"), t("page.ifu.title"),
                t("What the reviewed IFUs tell us about the performance of commercial nucleic-acid tests – and "
                "what this implies for the target uncertainty of the reference measurement procedures."))
    # get_data draws the sidebar, which is where the Demo button lives, so it has
    # to run before the page decides whether there is anything to show.
    p = get_data(require=False)
    if p is None:
        _landing()
        return
    if "synthetic" in str(st.session_state.get("file_name", "")).lower():
        synthetic_banner()
    inv = p.inventory
    meta = p.meta

    c = st.columns(5)
    n_data = int((inv["has_lod"] | inv["has_precision"]).sum())
    kpi(c[0], len(inv), t("Assays in inventory"),
        t("{n} manufacturers").format(n=inv["manufacturer"].nunique()))
    kpi(c[1], n_data, t("Kits with IFU data extracted"),
        t("{pct} % of inventory").format(pct=f"{100 * n_data / max(len(inv), 1):.0f}"))
    kpi(c[2], len(p.lod), t("LoD entries"),
        t("{n} different units").format(n=p.lod["unit_eff"].nunique()))
    kpi(c[3], int(p.precision["cv_used"].notna().sum()), t("Precision entries"),
        t("median CV {cv} %").format(cv=f"{p.precision['cv_used'].median():.0f}")
        if p.precision["cv_used"].notna().any() else None)
    in_scope = int((p.eudamed["in_scope"] == "Yes").sum()) if len(p.eudamed) else 0
    kpi(c[4], len(p.eudamed), t("EUDAMED records"), t("{n} in scope").format(n=in_scope))

    st.write("")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader(t("Key findings"), anchor=False)
        aps = float(p.assumptions.get("aps") or 20)
        for f in render_findings(key_findings(p, aps), translate=t):
            st.markdown(f"<div class='finding'>{f}</div>", unsafe_allow_html=True)
        q = checks_for(p)
        n_err = int((q["Severity"] == "Error").sum())
        n_warn = int((q["Severity"] == "Warning").sum())
        if n_err or n_warn:
            st.warning(t("Data quality: {n_err} error(s) and {n_warn} warning(s) – see **Data quality**.")
                       .format(n_err=n_err, n_warn=n_warn), icon=":material/rule:")
        else:
            st.success(t("Data quality: no errors or warnings."), icon=":material/check_circle:")
    with right:
        show(ch.status_bars(inv, tr=t), key="status")
        st.caption(t("Source: {file} · template v{version} · due {due}")
                   .format(file=meta.get("filename"), version=meta.get("template_version", "–"),
                           due=meta.get("due", "–")))

    st.subheader(t("Summary by target group"), anchor=False)
    summ = pathogen_summary(p)
    st.dataframe(summ, hide_index=True, width="stretch",
                 column_config=col_labels(summ, **{
                     c: st.column_config.NumberColumn(label=t(str(c)), format="%.3g")
                     for c in summ.columns if summ[c].dtype.kind == "f"}))

    st.subheader(t("Composition of the inventory"), anchor=False)
    a, b, c3 = st.columns(3, gap="medium")
    with a:
        show(ch.count_bars(inv["platform"], t("Platform type"), t("Assays"), top=8, tr=t), key="plat")
    with b:
        show(ch.count_bars(inv["country"], t("Manufacturer headquarters"), t("Assays"), top=8, tr=t), key="ctry")
    with c3:
        show(ch.count_bars(inv["ifu_source"], t("Source of the record"), t("Assays"), top=8, tr=t), key="src")


def _landing():
    st.markdown(
        t("""
**Module 1 – IVD SoA Explorer** turns the A1.1.4 IFU review workbook into the analyses needed for the
state-of-the-art assessment:

| Module | What it does |
|---|---|
| **Limit of detection** | Resolves LoD units, harmonises copy-based LoDs to copies/mL, shows strain dependence within kits |
| **Precision** | Converts SD of Ct to CV of concentration with 95 % confidence intervals; pools components per kit |
| **Target uncertainty** | Derives the maximum RMP/RM uncertainty from an APS and builds the ISO 17511 calibration-hierarchy budget |
| **EQA comparison** | Compares between-laboratory dispersion with IFU reproducibility – share of variance due to the kit |
| **EUDAMED landscape** | Market overview of registered devices and their link to the inventory |
| **Data quality** | Automated consistency checks with sheet/row references for the reviewers |
| **Report & export** | Self-contained HTML report and Excel workbook of all derived tables |

Upload the workbook in the sidebar or start with the synthetic **Demo** data.
        """)
    )
    st.caption(t("The uploaded file is processed in memory for this session only and is not stored on the server."))
    st.markdown("---")
    a, b = st.columns([2, 1], gap="large")
    with a:
        st.markdown(t("**Which file does it expect?** The data-collection template agreed in A1.1.4: an Excel "
                      "workbook whose sheets are named `1_Kit_inventory`, `2_Analytical` and `3_Precision`, "
                      "optionally with `5_EUDAMED`, `6_EQA` and `7_Verification_log`. The first three are "
                      "required; the rest enable the pages that need them. If you do not have the template, "
                      "download the blank workbook — it carries the same sheets and column headings and "
                      "nothing else."))
    with b:
        st.download_button(t("Blank A1.1.4 workbook (.xlsx)"), blank_workbook(),
                           file_name="XMET_A1.1.4_IFU_review_blank.xlsx", width="stretch",
                           icon=":material/download:", key="ifu_blank_landing",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.caption(t("Or press **Demo** in the sidebar to load a synthetic workbook and see every page filled in."))
