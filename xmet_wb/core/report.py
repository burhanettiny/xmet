"""Shared parts of the HTML reports: the page shell, the stylesheet, the table
and figure helpers, and the funding acknowledgement.

Every module that exports a report uses this shell, so a set of reports from
different activities reads as one document family. Reports are self-contained
single files: the logo is inlined and the plotting library is embedded in the
first figure, so a report can be attached to an e-mail or a deliverable and
opened without a network connection.
"""

from __future__ import annotations

import base64
import html
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.io as pio

from .. import __app_name__, __version__

LOGO = Path(__file__).resolve().parents[2] / "assets" / "xmet-logo.png"

ACK = ("The project 25HLT01 XMET has received funding from the European Partnership on Metrology, "
       "co-financed from the European Union’s Horizon Europe Research and Innovation Programme and by the "
       "Participating States.")


def logo_tag() -> str:
    """Inline the project logo so the report stays a single self-contained file."""
    try:
        b64 = base64.b64encode(LOGO.read_bytes()).decode("ascii")
    except OSError:
        return ""
    return f'<img class="logo" src="data:image/png;base64,{b64}" alt="XMET">'


CSS = """
:root{--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--line:#e1e0d9;--accent:#1c5cab;--surface:#fcfcfb}
*{box-sizing:border-box} body{margin:0;background:#f9f9f7;color:var(--ink);
font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.5}
main{max-width:1080px;margin:0 auto;padding:40px 32px 64px;background:var(--surface)}
header{border-bottom:3px solid var(--accent);padding-bottom:16px;margin-bottom:24px}
header .logo{height:46px;display:block;margin-bottom:12px;border-radius:4px}
.kicker{color:var(--accent);font-weight:600;letter-spacing:.04em;text-transform:uppercase;font-size:12px}
h1{font-size:26px;margin:6px 0 4px} h2{font-size:19px;margin:36px 0 8px;border-bottom:1px solid var(--line);padding-bottom:6px}
h3{font-size:15px;margin:22px 0 6px} .meta{color:var(--ink2);font-size:13px}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0 16px}
th{background:#eef3fb;text-align:left;font-weight:600;padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:5px 8px;border-bottom:1px solid var(--line);vertical-align:top} td.num{text-align:right;font-variant-numeric:tabular-nums}
ul.findings li{margin:6px 0} .note{color:var(--ink2);font-size:12.5px}
.warn{background:#fff7e6;border:1px solid #e8c97a;border-radius:8px;padding:10px 14px;font-size:13px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0}
.kpi{border:1px solid var(--line);border-radius:8px;padding:12px 14px} .kpi b{display:block;font-size:24px}
.kpi span{color:var(--ink2);font-size:12px} footer{margin-top:40px;border-top:1px solid var(--line);padding-top:12px;color:var(--muted);font-size:12px}
@media print{body{background:white} main{padding:0} .pagebreak{page-break-before:always}}
"""


def _table(df: pd.DataFrame, max_rows: int = 60) -> str:
    if df is None or df.empty:
        return "<p class='note'>No data.</p>"
    d = df.head(max_rows)
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in d.columns)
    rows = []
    for _, r in d.iterrows():
        cells = []
        for v in r:
            if isinstance(v, (float, np.floating)):
                txt = "–" if not np.isfinite(v) else (f"{v:.3g}" if abs(v) < 1000 else f"{v:,.0f}")
                cells.append(f"<td class='num'>{txt}</td>")
            elif isinstance(v, (int, np.integer)):
                cells.append(f"<td class='num'>{v}</td>")
            else:
                cells.append(f"<td>{html.escape('' if v is None or v != v else str(v))}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    more = f"<p class='note'>Showing {max_rows} of {len(df)} rows – full table in the Excel export.</p>" if len(df) > max_rows else ""
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>{more}"


def _fig(fig, first: bool) -> str:
    return pio.to_html(fig, full_html=False, include_plotlyjs="inline" if first else False,
                       config={"displaylogo": False, "responsive": True})



def kpi_row(values: dict) -> str:
    """A row of headline numbers. Values are rendered as given, so format them
    before calling: the shell does not decide how many digits a figure deserves."""
    return "<div class='kpis'>" + "".join(
        f"<div class='kpi'><b>{html.escape(str(v))}</b><span>{html.escape(str(k))}</span></div>"
        for k, v in values.items()) + "</div>"


def shell(*, title: str, kicker: str, heading: str, meta: str, body: str, author: str = "") -> str:
    """Wrap a report body in the common page shell."""
    now = datetime.now().strftime("%d %B %Y, %H:%M")
    meta_line = " · ".join(x for x in [meta, f"generated {now}", html.escape(author) if author else ""] if x)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>
<header>{logo_tag()}<div class="kicker">{html.escape(kicker)}</div>
<h1>{html.escape(heading)}</h1>
<div class="meta">{meta_line}</div></header>
{body}
<footer>Prepared by TÜBİTAK UME with {__app_name__} v{__version__}. {html.escape(ACK)}</footer>
</main></body></html>"""
