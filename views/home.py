"""Workbench landing page."""

import streamlit as st

from xmet_wb import __app_name__, __version__
from views.shared import page_header

MODULES = [
    ("IVD SoA Explorer", "A1.1.4 · M8", "ready", "ifu-overview",
     "State of the art of commercial NAATs from their IFUs: harmonised LoD, imprecision as CV of concentration, "
     "target uncertainty for the RMP along the ISO 17511 hierarchy, EQA comparison, EUDAMED landscape."),
    ("altNAAT Selector", "A3.5.8 · M12", "ready", "altnaat",
     "Multi-rater, multi-criteria selection of alternative NAAT technologies with weight-robustness analysis "
     "and rater agreement – a documented basis for the selection decision."),
    ("dPCR Value Assignment", "A1.4.7 · M20 · A1.5.4 · A2.2.6", "ready", "dpcr",
     "Copy-number concentration from dPCR with Poisson and partition-volume uncertainty, homogeneity "
     "(ISO 33405), stability and characterisation – the full RM uncertainty budget, with Monte Carlo check."),
    ("LoD Uncertainty", "A3.5.9 · M26", "ready", "lod-uncertainty",
     "Probit/logit LoD of qualitative tests with confidence intervals, and propagation of the uncertainty of "
     "the assigned input concentration (e.g. by dPCR) into the LoD."),
    ("MPU Conformity", "A2.5.2–A2.5.4 · D5", "ready", "conformity",
     "Judging results against a specification when they carry uncertainty: conformance probability, guard "
     "bands, specific and global risk (JCGM 106, ILAC-G8), and whether a procedure meets its MPU."),
    ("Variant readiness", "A1.5.2 · M12", "ready", "variant",
     "In-silico inclusivity: places your own primers and probes on the sequences you upload, maps the "
     "mismatches relative to the 3' end and converts the delay into a quantity and LoD factor."),
    ("Commutability", "WP3", "ready", "commutability",
     "IFCC difference-in-bias assessment: Deming or Passing-Bablok regression on clinical samples, then a "
     "three-valued verdict on each reference or EQA material."),
    ("Quantity Converter", "A2.2.4–A2.2.5", "ready", "units",
     "Conversion between copies, mass, amount of substance, genome equivalents, CFU and IU, with every "
     "step and what it rests on made explicit — and a refusal where no conversion exists."),
]


def render():
    page_header("XMET (25HLT01) · TÜBİTAK UME", __app_name__,
                "Metrological tools for the XMET reference measurement system for infectious-disease diagnostics. "
                "Each module serves a project activity and produces outputs that can go straight into reports.")
    cols = st.columns(2, gap="medium")
    for i, (name, act, status, url, desc) in enumerate(MODULES):
        with cols[i % 2].container(border=True):
            badge = ":blue-badge[Available]" if status == "ready" else ":gray-badge[Planned]"
            st.markdown(f"**{name}** &nbsp; {badge} &nbsp; :gray[{act}]")
            st.caption(desc)
            if url and url in PAGES:
                st.page_link(PAGES[url], label="Open", icon=":material/arrow_forward:")
    st.caption(f"v{__version__} · Uploaded data are processed in memory for the session only. "
               "Read the instructions for use before relying on any output.")


PAGES: dict = {}
