"""Module 6 – In-silico inclusivity / variant readiness (A1.5.2)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from xmet_wb import inclusivity as inc
from xmet_wb.core.theme import CRITICAL, GOOD, INK2, MUTED, SERIES, SURFACE, base_layout, empty_figure
from views.shared import col_labels, csv_button, excel_button, kpi, page_header, show, t

CAT_COLOUR = {
    "Perfect match": GOOD,
    "Mismatch away from the 3' end": SERIES[3],
    "Mismatch in the last 5 nt": SERIES[1],
    "Mismatch present": SERIES[1],
    "3'-terminal mismatch": CRITICAL,
    "Insertion or deletion": SERIES[6],
    "Not found": MUTED,
}


@st.cache_data(show_spinner="Matching oligonucleotides against the sequences…")
def _run(oligo_records, seq_items, max_mm, win, indels=False):
    oligos = pd.DataFrame(oligo_records)
    seqs = dict(seq_items)
    res = inc.analyse(oligos, seqs, max_mm, win, resolve_indels=indels)
    roll = inc.assay_rollup(res, seqs)
    return res, roll


def render():
    page_header(t("Module 6 · A1.5.2 · Rapid response"), t("page.variant.title"),
                t("When a new variant sequence appears, which assays would still detect it? Upload your own "
                "oligonucleotides and the sequences you want to test; the module places each oligo on both "
                "strands, maps the mismatches and reports where they fall relative to the 3' end."))
    st.caption(t("No primer, probe or pathogen sequence is built into this tool. Everything analysed here comes "
               "from the files you upload, and nothing is stored after the session."))

    with st.sidebar:
        st.markdown(t("**Variant readiness**"))
        st.download_button(t("Blank oligo table (.xlsx)"), inc.oligo_template(),
                           file_name="XMET_oligo_table_template.xlsx", icon=":material/download:",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           width="stretch")
        ol_up = st.file_uploader(t("Oligo table (.xlsx / .csv)"), type=["xlsx", "csv"], key="vr_ol")
        fa_up = st.file_uploader(t("Target sequences (FASTA)"), type=["fasta", "fa", "fna", "txt", "seq"],
                                 accept_multiple_files=True, key="vr_fa")
        st.markdown(t("**Matching settings**"))
        max_mm = st.slider(t("Report as 'not found' above this many mismatches"), 2, 12, 6,
                           help=t("An ungapped scan cannot resolve insertions or deletions inside a binding "
                                "site; such targets exceed the limit and are reported as not found."))
        indels = st.toggle(t("Resolve insertions and deletions"), value=False,
                           help=t("Re-examines only the placements the ungapped scan could not make, with a "
                                "semi-global alignment that allows gaps. An indel inside the binding site is "
                                "then reported as such instead of as a failure. Slower, because the "
                                "alignment is run for every unresolved oligo and sequence."))
        win = st.slider(t("Length of the 3'-end window (nt)"), 2, 10, 5,
                        help=t("A mismatch inside this window, but not at the terminal base, is reported "
                             "separately because it impairs extension without abolishing it."))

    if ol_up is None or not fa_up:
        _empty_state()
        return
    try:
        raw = pd.read_excel(ol_up) if ol_up.name.endswith("xlsx") else pd.read_csv(ol_up)
        oligos = inc.parse_oligos(raw)
    except inc.SequenceError as exc:
        st.error(str(exc), icon=":material/error:")
        return
    except Exception as exc:  # noqa: BLE001
        st.error(t("The oligo table could not be read: {error}").format(error=exc), icon=":material/error:")
        return
    seqs: dict[str, str] = {}
    for f in fa_up:
        try:
            part = inc.parse_fasta(f.getvalue())
        except inc.SequenceError as exc:
            st.error(f"{f.name}: {exc}", icon=":material/error:")
            return
        for k, v in part.items():
            key = k if k not in seqs else f"{k} [{f.name}]"
            seqs[key] = v

    results, roll = _run(oligos.to_dict("records"), tuple(seqs.items()), max_mm, win, indels)

    t1, t2, t3, t4 = st.tabs([t("Inclusivity"), t("Oligo detail"), t("All results"), t("Consequence & export")])
    with t1:
        _overview(oligos, seqs, roll)
    with t2:
        _oligo_detail(results, oligos, win)
    with t3:
        _all_results(results, roll)
    with t4:
        _consequence(results, roll, oligos, seqs)


def _empty_state():
    a, b = st.columns([3, 2], gap="large")
    with a:
        st.markdown(t("""
#### What to upload

**1 · Oligo table** (`.xlsx` or `.csv`) with four columns:

| assay | name | role | sequence |
|---|---|---|---|
| *your assay name* | *oligo name* | forward primer / reverse primer / probe | *5'→3' as ordered* |

Group the oligos of one assay under the same assay name. Reverse primers are entered exactly as
ordered; the module searches both strands, so you do not reverse-complement anything yourself.

**2 · Target sequences** in FASTA format – the variant or variants you want to test, plus any
reference sequences you want to compare them with. Several files can be uploaded at once.

#### What you get

* the worst mismatch category per assay and per sequence, and the share of sequences each assay still covers;
* for every oligo, where along its length the mismatches fall and how far they sit from the 3' end;
* the amplicon length implied by the primer positions, as a check that the pair is correctly oriented;
* the metrological consequence, expressed as the factor by which a given delay in amplification would
  make the measured quantity and the detection limit shift.
        """))
    with b:
        st.markdown(t("""
#### How the matching works

Each oligo is slid along both strands of each target and the placement with the fewest mismatches
is reported. IUPAC ambiguity codes are honoured on both sides; a position where the target is
ambiguous and the oligo is not is counted as ambiguous, not as a mismatch.

The scan is **ungapped** by default, so an insertion or deletion inside a binding site is not
resolved: those targets exceed the mismatch limit and appear as *not found*. Treat such cases as
requiring a manual alignment rather than as evidence of non-detection.

Switching on **Resolve insertions and deletions** re-examines exactly those placements — and only
those — with a semi-global Needleman-Wunsch alignment in which end gaps on the target are free, so
every base of the oligo has to be placed somewhere while the oligo itself may sit anywhere. The
alignment minimises a cost of 1 per mismatched base and 1.5 per inserted or deleted base, and the
result is reported as *insertion or deletion* with the number of gapped bases. The gap cost is a
convention chosen so that a single indel is preferred to two substitutions, not a measured
quantity; a placement that depends on it should be inspected by eye.

A mismatch is classified by where it sits in a primer, because the 3' end is what the polymerase
extends from: a terminal mismatch is the most damaging, a mismatch inside the last few bases is
serious, and one near the 5' end is often tolerated. For probes the position carries no such
hierarchy, so any mismatch is reported together.
        """))
        st.info(t("Upload both files in the sidebar to begin."), icon=":material/upload_file:")


def _overview(oligos, seqs, roll):
    incl = inc.inclusivity(roll)
    cats = set(roll["Worst category"])
    k = st.columns(4)
    kpi(k[0], oligos["assay"].nunique(), t("Assays"), f"{len(oligos)} oligonucleotides")
    kpi(k[1], len(seqs), t("Target sequences"),
        f"median length {int(np.median([len(s) for s in seqs.values()]))} nt")
    perfect = int((roll["Worst category"] == "Perfect match").sum())
    kpi(k[2], f"{100 * perfect / len(roll):.0f} %", t("Assay/sequence pairs with no mismatch"),
        f"{perfect} of {len(roll)}")
    risky = int(roll["Worst category"].isin(["3'-terminal mismatch", "Not found"]).sum())
    kpi(k[3], risky, t("Pairs needing attention"), t("3'-terminal mismatch or not found"))
    st.write("")
    st.markdown(t("**Outcome per assay**"))
    show(_stacked(inc.category_matrix(roll)), key="vr_stack")
    st.dataframe(incl, hide_index=True, width="stretch",
                 column_config=col_labels(incl, **{"Within the chosen rule (%)": st.column_config.NumberColumn(format="%.0f")}))
    st.caption(t("The rule counts a perfect match, or a mismatch away from the 3' end, as covered. Anything "
               "else should be confirmed experimentally before the assay is relied on for that variant."))
    worst = roll[roll["Worst category"].isin(["3'-terminal mismatch", "Not found", "Mismatch in the last 5 nt",
                                              "Mismatch present"])]
    if len(worst):
        st.markdown(t("**Sequences to look at first**"))
        st.dataframe(worst.sort_values("Worst category"), hide_index=True, width="stretch",
                     column_config=col_labels(worst.sort_values("Worst category"), **{"Amplicon length (nt)": st.column_config.NumberColumn(format="%.0f"),
                                    "Detail": st.column_config.TextColumn(t("Mismatches per oligo"),
                                                                          width="medium")}))
    else:
        st.success(t("Every assay matches every sequence without mismatches."), icon=":material/check_circle:")


def _stacked(mat: pd.DataFrame):
    if mat is None or mat.empty:
        return empty_figure("No results")
    fig = go.Figure()
    for c in mat.columns:
        fig.add_trace(go.Bar(y=mat.index, x=mat[c], orientation="h", name=c,
                             marker=dict(color=CAT_COLOUR.get(c, MUTED), line=dict(color=SURFACE, width=2)),
                             hovertemplate="%{y}: %{x} sequences<extra>" + c + "</extra>"))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(title="Target sequences")
    return base_layout(fig, None, height=130 + 46 * len(mat))


def _oligo_detail(results, oligos, win):
    names = list(oligos["name"])
    sel = st.selectbox(t("Oligonucleotide"), names,
                       format_func=lambda n: f"{n} – {oligos.loc[oligos['name'] == n, 'role'].iloc[0]}"
                                             f" ({oligos.loc[oligos['name'] == n, 'assay'].iloc[0]})")
    row = oligos[oligos["name"] == sel].iloc[0]
    d = results[results["Oligo"] == sel]
    prof = inc.position_profile(results, sel)
    c = st.columns(4)
    kpi(c[0], int((d["Mismatches"] == 0).sum()), t("Sequences with no mismatch"), f"of {len(d)}")
    kpi(c[1], f"{d['Mismatches'].max():.0f}", t("Most mismatches in one sequence"))
    worst_near = int((d["Distance of worst mismatch from 3' end"] < win).sum())
    kpi(c[2], worst_near, t("Sequences with a mismatch in the last {n} nt").format(n=win))
    kpi(c[3], int((d["Category"] == "Not found").sum()), t("Not found"), f"above {int(d['Length'].iloc[0])} nt scan")
    st.write("")
    st.markdown(f"**Where the mismatches fall along {sel}** (5'→3', {int(row['sequence'].__len__())} nt)")
    show(_profile_fig(prof, row["sequence"], win, row["role"]), key="vr_prof")
    st.caption(t("Bars show how many of the uploaded sequences differ at each position. For a primer the bases "
               "closest to the 3' end, shaded on the right, matter most."))
    st.dataframe(d[["Sequence", "Strand", "Start (plus strand)", "Mismatches", "Ambiguous positions",
                    "Mismatch positions (5'->3')", "Distance of worst mismatch from 3' end", "Category"]],
                 hide_index=True, width="stretch",
                 column_config=col_labels(d[["Sequence", "Strand", "Start (plus strand)", "Mismatches", "Ambiguous positions", "Mismatch positions (5'->3')", "Distance of worst mismatch from 3' end", "Category"]], **{"Start (plus strand)": st.column_config.NumberColumn(format="%.0f"),
                                "Distance of worst mismatch from 3' end":
                                    st.column_config.NumberColumn(t("Distance from 3' end"), format="%.0f")}))


def _profile_fig(prof, sequence, win, role):
    if prof is None or prof.empty:
        return empty_figure("No results for this oligo")
    L = len(prof)
    colours = [CRITICAL if (L - p) < win else SERIES[0] for p in prof["Position (5'->3')"]]
    if role == "probe":
        colours = [SERIES[0]] * L
    fig = go.Figure(go.Bar(
        x=prof["Position (5'->3')"], y=prof["Sequences with a mismatch"],
        marker=dict(color=colours, line=dict(color=SURFACE, width=1)),
        customdata=np.stack([prof["Share (%)"], prof["Distance from 3' end"]], axis=-1),
        hovertemplate=("Position %{x}<br>%{y} sequences (%{customdata[0]:.0f} %)"
                       "<br>%{customdata[1]:.0f} nt from the 3' end<extra></extra>"),
    ))
    fig.update_xaxes(title="Position along the oligonucleotide (5'→3')",
                     tickmode="array", tickvals=list(prof["Position (5'->3')"]),
                     ticktext=[f"{b}<br>{p}" for p, b in zip(prof["Position (5'->3')"], sequence)],
                     tickfont=dict(size=10))
    fig.update_yaxes(title="Sequences with a mismatch", rangemode="tozero", dtick=1)
    fig.update_layout(bargap=0.25)
    return base_layout(fig, None, height=330, legend=False)


def _all_results(results, roll):
    a, b = st.columns(2)
    assays = sorted(results["Assay"].unique())
    sel_a = a.multiselect(t("Assays"), assays, default=assays)
    cats = [c for c in inc.CATEGORIES + ["Mismatch present"] if c in set(results["Category"])]
    sel_c = b.multiselect(t("Categories"), cats, default=cats)
    d = results[results["Assay"].isin(sel_a) & results["Category"].isin(sel_c)]
    st.dataframe(d, hide_index=True, width="stretch", height=430,
                 column_config=col_labels(d, **{"Start (plus strand)": st.column_config.NumberColumn(format="%.0f"),
                                "Distance of worst mismatch from 3' end":
                                    st.column_config.NumberColumn(t("Distance from 3' end"), format="%.0f")}))
    csv_button(d, "inclusivity_results.csv")
    st.markdown(t("**Per assay and sequence**"))
    st.dataframe(roll, hide_index=True, width="stretch",
                 column_config=col_labels(roll, **{"Amplicon length (nt)": st.column_config.NumberColumn(format="%.0f")}))


def _consequence(results, roll, oligos, seqs):
    st.markdown(t("A mismatch does not simply switch detection on or off: it delays amplification. If your own "
                "experiments show that a given mismatch costs a certain number of cycles, the measured "
                "quantity is low, and the detection limit high, by the same factor."))
    c = st.columns(3)
    dct = c[0].number_input(t("Delay caused by the mismatch, ΔCt (cycles)"), 0.0, 15.0, value=None, step=0.5,
                            placeholder=t("from your own experiments"),
                            help=t("From your own experiments on this assay. Nothing here predicts ΔCt, so no "
                                 "value is pre-filled."))
    eff = c[1].number_input(t("Amplification efficiency E"), 0.5, 1.1, 1.0, 0.01)
    if dct is None:
        st.info(t("Enter the delay you measured for this mismatch. The effect on the measured quantity follows "
                "from it, but the delay itself has to be measured."), icon=":material/edit:")
        return
    out = inc.apparent_loss(dct, eff)
    c[2].metric(t("Factor (1 + E)^ΔCt"), f"{out['factor']:.1f} ×")
    st.markdown(
        t("With E = {efficiency}, a delay of **{cycles} cycles** means the quantity of such a variant is "
          "measured **{factor} times too low** (an underestimate of {percent} %), and the detection "
          "limit for it is **{factor} times higher** than the value stated for a matched target.")
        .format(efficiency=f"{eff:.0%}", cycles=f"{dct:g}", factor=f"{out['factor']:.1f}",
                percent=f"{out['underestimate_percent']:.0f}"))
    st.caption(t("The same relation is used in the LoD uncertainty and dPCR modules, so a mismatch found here "
               "can be carried straight into a target-uncertainty argument."))
    st.divider()
    excel_button({"Inclusivity_per_assay": inc.inclusivity(roll),
                  "Assay_by_sequence": roll,
                  "Oligo_by_sequence": results,
                  "Oligos": oligos,
                  "Sequences": pd.DataFrame({"Sequence": list(seqs), "Length (nt)": [len(s) for s in seqs.values()]}),
                  "Settings": pd.DataFrame({"Setting": ["ΔCt assumed", "Efficiency", "Factor"],
                                            "Value": [dct, eff, out["factor"]]})},
                 "XMET_A1.5.2_inclusivity.xlsx", t("Download the full analysis (.xlsx)"))


__all__ = ["render", "INK2"]
