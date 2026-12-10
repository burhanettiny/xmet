from views.shared import col_labels
import streamlit as st

from views.ifu.common import checks_for, csv_button, get_data, kpi, page_header, t


def render():
    page_header(t("Review support"), t("Data quality"),
                t("Automated consistency checks with sheet and row references, to guide the second reviewer."))
    p = get_data()
    q = checks_for(p)
    c = st.columns(3)
    kpi(c[0], int((q["Severity"] == "Error").sum()), t("Errors"), t("must be fixed before use"))
    kpi(c[1], int((q["Severity"] == "Warning").sum()), t("Warnings"), t("check against the IFU"))
    kpi(c[2], int((q["Severity"] == "Info").sum()), t("Notes"), t("for information"))
    st.write("")
    if q.empty:
        st.success(t("No issues found."), icon=":material/check_circle:")
        return
    a, b = st.columns([1, 2])
    sev = a.multiselect(t("Severity"), ["Error", "Warning", "Info"], default=["Error", "Warning"], format_func=t)
    checks = sorted(q["Check"].unique())
    chk = b.multiselect(t("Check"), checks, placeholder=t("All checks"))
    d = q[q["Severity"].isin(sev)]
    if chk:
        d = d[d["Check"].isin(chk)]
    st.dataframe(q.groupby(["Severity", "Check"]).size().reset_index(name="Count"), hide_index=True,
                 width="content")
    st.dataframe(d, hide_index=True, width="stretch", height=460,
                 column_config=col_labels(d, **{"Detail": st.column_config.TextColumn(width="large")}))
    csv_button(d, "data_quality_checks.csv")
