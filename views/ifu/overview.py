import streamlit as st

from views.shared import synthetic_banner

from xmet_wb.ifu import charts as ch
from xmet_wb.ifu.processing import pathogen_summary
from xmet_wb.ifu.report import key_findings
from views.ifu.common import ifu_sidebar, checks_for, get_data, kpi, page_header, show


def render():
    page_header("XMET · A1.1.4 · IVD instructions-for-use review", "State-of-the-art overview",
                "What the reviewed IFUs tell us about the performance of commercial nucleic-acid tests – and "
                "what this implies for the target uncertainty of the reference measurement procedures.")
    if "file_bytes" not in st.session_state:
        ifu_sidebar()
        _landing()
        return
    p = get_data()
    if "synthetic" in str(st.session_state.get("file_name", "")).lower():
        synthetic_banner("A synthetic demonstration workbook is loaded")
    inv = p.inventory
    meta = p.meta

    c = st.columns(5)
    n_data = int((inv["has_lod"] | inv["has_precision"]).sum())
    kpi(c[0], len(inv), "Assays in inventory", f"{inv['manufacturer'].nunique()} manufacturers")
    kpi(c[1], n_data, "Kits with IFU data extracted", f"{100 * n_data / max(len(inv), 1):.0f} % of inventory")
    kpi(c[2], len(p.lod), "LoD entries", f"{p.lod['unit_eff'].nunique()} different units")
    kpi(c[3], int(p.precision["cv_used"].notna().sum()), "Precision entries",
        f"median CV {p.precision['cv_used'].median():.0f} %" if p.precision["cv_used"].notna().any() else None)
    in_scope = int((p.eudamed["in_scope"] == "Yes").sum()) if len(p.eudamed) else 0
    kpi(c[4], len(p.eudamed), "EUDAMED records", f"{in_scope} in scope")

    st.write("")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Key findings", anchor=False)
        aps = float(p.assumptions.get("aps") or 20)
        for f in key_findings(p, aps):
            st.markdown(f"<div class='finding'>{f}</div>", unsafe_allow_html=True)
        q = checks_for(p)
        n_err = int((q["Severity"] == "Error").sum())
        n_warn = int((q["Severity"] == "Warning").sum())
        if n_err or n_warn:
            st.warning(f"Data quality: {n_err} error(s) and {n_warn} warning(s) – see **Data quality**.",
                       icon=":material/rule:")
        else:
            st.success("Data quality: no errors or warnings.", icon=":material/check_circle:")
    with right:
        show(ch.status_bars(inv), key="status")
        st.caption(f"Source: {meta.get('filename')} · template v{meta.get('template_version', '–')} · "
                   f"due {meta.get('due', '–')}")

    st.subheader("Summary by target group", anchor=False)
    summ = pathogen_summary(p)
    st.dataframe(summ, hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.3g") for c in summ.columns
                                if summ[c].dtype.kind == "f"})

    st.subheader("Composition of the inventory", anchor=False)
    a, b, c3 = st.columns(3, gap="medium")
    with a:
        show(ch.count_bars(inv["platform"], "Platform type", "Assays", top=8), key="plat")
    with b:
        show(ch.count_bars(inv["country"], "Manufacturer headquarters", "Assays", top=8), key="ctry")
    with c3:
        show(ch.count_bars(inv["ifu_source"], "Source of the record", "Assays", top=8), key="src")


def _landing():
    st.markdown(
        """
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
        """
    )
    st.caption("The uploaded file is processed in memory for this session only and is not stored on the server.")
