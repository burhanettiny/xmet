from views.shared import col_labels
import numpy as np
import pandas as pd
import streamlit as st

from xmet_wb.ifu import charts as ch
from xmet_wb.core import metrology as m
from views.ifu.common import get_data, page_header, show, t

EMPTY = pd.DataFrame({"Group": pd.Series(dtype=str), "Pathogen": pd.Series(dtype=str),
                      "n labs": pd.Series(dtype=float), "Median Ct": pd.Series(dtype=float),
                      "Robust SD Ct": pd.Series(dtype=float)})


def render():
    page_header(t("Real-world performance"), t("EQA versus IFU precision"),
                t("External quality assessment shows the dispersion between laboratories in routine use. Comparing it "
                "with the reproducibility claimed in the IFUs estimates how much of the observed variability is due "
                "to the kit itself and how much to everything else (extraction, operators, instruments, matrix)."))
    p = get_data()
    eqa = p.eqa
    if eqa.empty or eqa["robust_sd_ct"].notna().sum() == 0:
        st.info(t("6_EQA is still empty in this workbook. You can type EQA group statistics below to explore the "
                "comparison; values typed here are not saved to the workbook."), icon=":material/edit_note:")
        src = EMPTY
    else:
        src = pd.DataFrame({"Group": eqa["group"].fillna(eqa["kit_id"]).fillna(eqa["eqa_id"]),
                            "Pathogen": eqa["pathogen"], "n labs": eqa["n"], "Median Ct": eqa["median_ct"],
                            "Robust SD Ct": eqa["robust_sd_ct"]})
    d = st.data_editor(src, num_rows="dynamic", width="stretch", hide_index=True, key="eqa_editor",
                       column_config=col_labels(src, **{"Robust SD Ct": st.column_config.NumberColumn(format="%.2f", min_value=0.0)}))
    d = d[d["Robust SD Ct"].notna()].copy()
    if d.empty:
        return
    d["CV_eqa"] = m.cv_from_sd_ct(d["Robust SD Ct"], p.efficiency)

    prec = p.precision[p.precision["cv_used"].notna()]
    repro = prec[prec["component_short"] == "Reproducibility"]["cv_used"]
    basis = "reproducibility" if len(repro) else "all components"
    ref = repro if len(repro) else prec["cv_used"]
    stat = st.radio(t("Kit precision taken as"), ["Median", "Mean", "Best (minimum)"], horizontal=True, format_func=t)
    cv_kit = {"Median": ref.median(), "Mean": ref.mean(), "Best (minimum)": ref.min()}[stat] if len(ref) else np.nan
    d["CV_kit"] = cv_kit
    d["Kit share of variance (%)"] = [m.kit_variance_share(cv_kit, c) for c in d["CV_eqa"]]

    show(ch.eqa_vs_ifu(d, tr=t), key="eqa")
    st.dataframe(d.rename(columns={"CV_eqa": "EQA CV %", "CV_kit": "Kit CV % (IFU)"}), hide_index=True,
                 width="stretch",
                 column_config=col_labels(d.rename(columns={"CV_eqa": "EQA CV %", "CV_kit": "Kit CV % (IFU)"}), **{c: st.column_config.NumberColumn(format="%.1f") for c in
                                ["EQA CV %", "Kit CV % (IFU)", "Kit share of variance (%)"]}))
    st.caption(t("Kit CV = {stat} of IFU {basis} entries ({n} values). Share = 100 × (CV_kit/CV_EQA)². Values "
                 "above 100 % mean the IFU claims are not reproduced in the field or the EQA material "
                 "behaves differently (commutability).")
               .format(stat=t(stat).lower(), basis=basis, n=len(ref)))
