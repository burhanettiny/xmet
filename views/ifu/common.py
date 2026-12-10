"""Shared state, sidebar and layout helpers for all pages."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path

import pandas as pd
import streamlit as st

from xmet_wb.ifu.loader import WorkbookError, load_workbook
from xmet_wb.ifu.processing import Processed, process
from xmet_wb.ifu.quality import run_checks
from xmet_wb.ifu.template import blank_workbook

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "sample_data" / "demo_workbook.xlsx"

from views.shared import CSS, PLOT_CONFIG, csv_button, kpi, page_header, show, t  # noqa: F401

# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Reading workbook…")
def _load(data: bytes, name: str, efficiency: float):
    ds = load_workbook(data, filename=name)
    return process(ds, efficiency_default=efficiency)


@st.cache_data(show_spinner=False)
def _checks(data_hash: str, _p: Processed):
    return run_checks(_p)


def ifu_sidebar():
    """Sidebar controls of the IFU module (file upload and analysis settings)."""
    with st.sidebar:
        st.markdown(t("**IFU review workbook**"))
        up = st.file_uploader(t("A1.1.4 IFU review workbook (.xlsx)"), type=["xlsx"], key="ifu_upload",
                              label_visibility="collapsed",
                              help=t("The data-collection template agreed in A1.1.4. The file is processed in memory "
                                   "for this session only and is not stored."))
        if up is not None:
            data = up.getvalue()
            if st.session_state.get("file_bytes") != data:
                # Rerun so the page that called this sidebar sees the new file on
                # this interaction rather than on the next one. The guard keeps it
                # from looping, because the uploader hands back the same bytes on
                # every run while a file is attached.
                st.session_state["file_bytes"] = data
                st.session_state["file_name"] = up.name
                st.rerun()
        c1, c2 = st.columns(2)
        if c1.button(t("common.demo_short"), width="stretch", icon=":material/science:", key="ifu_demo",
                     help=t("Load a synthetic workbook (fictitious kits) to explore the module.")):
            st.session_state["file_bytes"] = DEMO.read_bytes()
            st.session_state["file_name"] = "demo_workbook.xlsx (synthetic)"
            st.rerun()
        if c2.button(t("common.clear"), width="stretch", icon=":material/close:", key="ifu_clear",
                     disabled="file_bytes" not in st.session_state):
            for k in ("file_bytes", "file_name"):
                st.session_state.pop(k, None)
            st.rerun()
        if "file_bytes" in st.session_state:
            st.caption(t("Loaded: {name}").format(name=f"**{st.session_state['file_name']}**"))
        else:
            st.download_button(t("Blank A1.1.4 workbook (.xlsx)"), blank_workbook(),
                               file_name="XMET_A1.1.4_IFU_review_blank.xlsx", width="stretch",
                               icon=":material/download:", key="ifu_blank",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               help=t("Every sheet and column the module reads, with nothing filled in. Use it "
                                      "if you have not been sent the template agreed in A1.1.4, or to check "
                                      "that a file you already have carries the headings the module expects."))
        st.markdown(f"**{t('common.settings')}**")
        st.session_state.setdefault("efficiency", 1.00)
        st.slider(t("Default amplification efficiency E"), 0.80, 1.05, key="efficiency", step=0.01,
                  help=t("Used to convert SD of Ct into CV of concentration when the IFU does not state the "
                       "efficiency (1.00 = 100 %, i.e. doubling per cycle)."))
        st.toggle(t("Only independently re-checked kits"), key="only_checked",
                  help=t("Restrict LoD and precision analyses to kits recorded in 7_Verification_log or marked "
                       "verified – recommended for figures used in deliverables."))


sidebar = ifu_sidebar  # backwards compatibility


def get_data(require: bool = True) -> Processed | None:
    """Return the processed dataset with sidebar filters applied."""
    ifu_sidebar()
    if "file_bytes" not in st.session_state:
        if require:
            no_data()
        return None
    data = st.session_state["file_bytes"]
    try:
        p = _load(data, st.session_state.get("file_name", "workbook.xlsx"), float(st.session_state["efficiency"]))
    except WorkbookError as exc:
        st.error(str(exc), icon=":material/error:")
        st.stop()
    if st.session_state.get("only_checked"):
        ok = set(p.inventory.loc[p.inventory["status"].isin(
            ["Re-checked, 2nd reviewer pending", "Verified"]), "kit_id"])
        p = replace(p, lod=p.lod[p.lod["kit_id"].isin(ok)], precision=p.precision[p.precision["kit_id"].isin(ok)])
    return p


def checks_for(p: Processed) -> pd.DataFrame:
    h = hashlib.sha1(st.session_state["file_bytes"]).hexdigest() + str(st.session_state.get("efficiency")) \
        + str(st.session_state.get("only_checked"))
    return _checks(h, p)


def no_data():
    st.info(t("Upload the A1.1.4 IFU review workbook in the sidebar, or load the synthetic **Demo data** to explore "
            "the application."), icon=":material/upload_file:")
    st.stop()


def target_filter(df: pd.DataFrame, key: str, label: str | None = None) -> pd.DataFrame:
    groups = sorted(df["target_group"].dropna().unique()) if "target_group" in df else []
    if len(groups) <= 1:
        return df
    # the group names come from the workbook, so only the label is translated
    sel = st.multiselect(label or t("Target groups"), groups, default=groups, key=key)
    return df[df["target_group"].isin(sel)]
