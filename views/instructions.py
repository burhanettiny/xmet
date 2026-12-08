"""Instructions for use – rendered from the single source in docs/."""

from pathlib import Path

import streamlit as st

from xmet_wb import __version__
from views.shared import page_header, t

DOC = Path(__file__).resolve().parents[1] / "docs" / "INSTRUCTIONS_FOR_USE.md"


def render():
    page_header(t("Documentation"), t("page.instructions.title"),
                t("What the Workbench is for, what you must supply, how to read the results, and — the part "
                "worth reading first — what it does not do."))
    if not DOC.exists():
        st.error(t("The instructions file was not found in the installation."), icon=":material/error:")
        return
    text = DOC.read_text(encoding="utf-8")
    st.download_button(t("Download (.md)"), text.encode("utf-8"),
                       file_name=f"XMET_Metrology_Workbench_IFU_v{__version__}.md",
                       mime="text/markdown", icon=":material/download:")
    # drop only the H1 (the page header already shows it) and the rule under the
    # title block; never split on "---", which is also a markdown table separator
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    for i, ln in enumerate(lines[:8]):
        if ln.strip() == "---":
            del lines[i]
            break
    st.markdown("\n".join(lines).strip())
