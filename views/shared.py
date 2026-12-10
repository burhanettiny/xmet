"""Layout helpers shared by all Workbench modules."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from xmet_wb import __app_name__, __version__
from xmet_wb.i18n import LANGUAGES, translate


def lang() -> str:
    """The language chosen in the sidebar, English until one is chosen."""
    return st.session_state.get("lang", "en")


def t(key: str, **fmt) -> str:
    return translate(key, lang(), **fmt)

CSS = """
<style>
:root { --ink:#0b0b0b; --ink2:#52514e; --muted:#898781; --line:#e1e0d9; --accent:#1c5cab; }
.block-container { padding-top: 3.2rem; max-width: 1280px; }
h1, h2, h3 { letter-spacing: -0.01em; }
.kicker { color: var(--accent); font-weight: 600; letter-spacing: .05em; text-transform: uppercase;
          font-size: .75rem; margin-bottom: -.4rem; }
.subtitle { color: var(--ink2); font-size: 1rem; margin-top: -.3rem; margin-bottom: 1.2rem; max-width: 70ch; }
.kpi { border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; background: #fff; min-height: 118px; }
.kpi .v { font-size: 1.9rem; font-weight: 650; color: var(--ink); line-height: 1.1; }
.kpi .l { color: var(--ink2); font-size: .85rem; margin-top: 4px; }
.kpi .s { color: var(--muted); font-size: .75rem; margin-top: 2px; }
.finding { border-left: 3px solid var(--accent); padding: 4px 0 4px 12px; margin: 8px 0; color: var(--ink); }
.pill { display:inline-block; padding: 1px 8px; border-radius: 999px; font-size: .75rem; border:1px solid var(--line);
        color: var(--ink2); margin-right: 4px; }
section[data-testid="stSidebar"] .stMarkdown p { font-size: .9rem; }
.sidebar-brand { font-weight: 700; font-size: 1.05rem; color: var(--ink); }
.sidebar-sub { color: var(--muted); font-size: .78rem; margin-top: -6px; }
</style>
"""


def page_header(kicker: str, title: str, subtitle: str | None = None):
    st.markdown(f"<div class='kicker'>{kicker}</div>", unsafe_allow_html=True)
    st.title(title, anchor=False)
    if subtitle:
        st.markdown(f"<div class='subtitle'>{subtitle}</div>", unsafe_allow_html=True)


def kpi(col, value, label, sub: str | None = None):
    col.markdown(
        f"<div class='kpi'><div class='v'>{value}</div><div class='l'>{label}</div>"
        + (f"<div class='s'>{sub}</div>" if sub else "") + "</div>",
        unsafe_allow_html=True,
    )


PLOT_CONFIG = {"displaylogo": False, "toImageButtonOptions": {"format": "png", "scale": 3},
               "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


def show(fig, key: str | None = None):
    st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG, key=key)


def csv_button(df: pd.DataFrame, name: str, label: str = "Download table (CSV)"):
    st.download_button(label, df.to_csv(index=False).encode("utf-8-sig"), file_name=name, mime="text/csv",
                       icon=":material/download:")




def brand_sidebar():
    with st.sidebar:
        st.markdown(f"<div class='sidebar-brand'>{__app_name__}</div>"
                    "<div class='sidebar-sub'>XMET 25HLT01 · TÜBİTAK UME</div>", unsafe_allow_html=True)
        codes = list(LANGUAGES)
        st.selectbox(t("common.language"), codes, key="lang",
                     index=codes.index(lang()) if lang() in codes else 0,
                     format_func=lambda c: LANGUAGES[c][0],
                     help=" · ".join(f"{LANGUAGES[c][0]}: {LANGUAGES[c][2]}" for c in codes))
        st.caption(t("common.language_note"))
        st.divider()


def sidebar_footer():
    with st.sidebar:
        st.divider()
        st.caption(f"v{__version__} · {t('common.session_note')}")


def synthetic_banner(what: str = ""):
    """Standing, visible notice whenever the figures on screen are not real data."""
    st.warning(t("common.synthetic"), icon=":material/science:")


def excel_button(sheets: dict, name: str, label: str = "Download workbook (.xlsx)"):
    """Write several DataFrames to one formatted workbook and offer it for download."""
    import io

    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for sheet, df in sheets.items():
            df.to_excel(xw, sheet_name=sheet[:31], index=False)
        for ws in xw.book.worksheets:
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="1C5CAB")
                c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.freeze_panes = "A2"
            for i, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 200)), start=1):
                w = max((len(str(c.value)) if c.value is not None else 0) for c in col)
                ws.column_dimensions[get_column_letter(i)].width = min(max(10, w + 2), 60)
    st.download_button(label, buf.getvalue(), file_name=name, icon=":material/table:",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def col_labels(df, **overrides):
    """Column configuration that translates the headings a table shows.

    The data frame keeps its English column names, because the same frame goes
    into the Excel export, which stays English so that partners can compare
    files. Only the heading on screen is translated.

    An override is respected: a plain string is taken as the caller's own
    label, and a column configuration that carries no label of its own gets the
    translated one, so number formats and widths survive.
    """
    import streamlit as st
    out: dict = {}
    for col in getattr(df, "columns", []):
        name = str(col)
        label = t(name)
        extra = overrides.get(name)
        if extra is None:
            if label != name:
                out[name] = st.column_config.Column(label=label)
        elif isinstance(extra, dict):
            out[name] = {**extra, "label": extra.get("label") or label}
        else:
            out[name] = extra
    for name, extra in overrides.items():
        out.setdefault(name, extra)
    return out
