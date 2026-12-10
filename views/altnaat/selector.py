"""Module 2 – altNAAT candidate selection (A3.5.8)."""

import numpy as np
import pandas as pd
import streamlit as st

from xmet_wb import altnaat as an
from xmet_wb import altnaat_report as ar
from xmet_wb.core import charts as cc
from views.shared import col_labels, csv_button, excel_button, kpi, page_header, show, synthetic_banner, t


def _init():
    ss = st.session_state
    ss.setdefault("alt_criteria", an.CRITERIA[["Criterion", "Weight", "Scale anchors"]].copy())
    ss.setdefault("alt_candidates", an.CANDIDATES.copy())
    ss.setdefault("alt_scores", {})


def _sync_scores():
    """Keep every rater matrix aligned with the current candidates and criteria."""
    ss = st.session_state
    cands = [c for c in ss.get("alt_candidates_cur", ss["alt_candidates"])["Candidate"].dropna().astype(str)
             if c.strip()]
    crits = [c for c in ss.get("alt_criteria_cur", ss["alt_criteria"])["Criterion"].dropna().astype(str)
             if c.strip()]
    for r, m in list(ss["alt_scores"].items()):
        ss["alt_scores"][r] = m.reindex(index=cands, columns=crits)
        ss["alt_scores"][r].index.name = "Candidate"
    return cands, crits


def render():
    _init()
    page_header(t("Module 2 · A3.5.8 · Alternative NAAT technologies"), t("page.altnaat.title"),
                t("A transparent multi-criteria decision: partners score each candidate on anchored 1–5 scales; the "
                "app aggregates the scores, weights them, tests whether the ranking survives other reasonable "
                "weightings and measures how much the raters agree."))
    with st.sidebar:
        st.markdown(t("**altNAAT selector**"))
        if st.button(t("common.demo"), icon=":material/science:", width="stretch",
                     help=t("Fictitious technologies A–E scored by four fictitious raters.")):
            c, r = an.demo_scores()
            st.session_state["alt_candidates"] = c
            st.session_state["alt_scores"] = r
            st.session_state["alt_is_demo"] = True
            st.session_state["alt_criteria"] = an.CRITERIA[["Criterion", "Weight", "Scale anchors"]].copy()
            for k in [k for k in st.session_state if str(k).startswith(("alt_crit_editor", "alt_cand_editor",
                                                                       "alt_ed_"))]:
                st.session_state.pop(k)
        if st.button(t("common.reset"), icon=":material/restart_alt:", width="stretch"):
            for k in [k for k in st.session_state if str(k).startswith("alt_")]:
                st.session_state.pop(k, None)
            st.rerun()

    if st.session_state.get("alt_is_demo"):
        synthetic_banner("Fictitious technologies and raters are loaded")
    t_setup, t_scores, t_results, t_export = st.tabs([t("1 · Set-up"), t("2 · Scores"), t("3 · Results"), t("4 · Export")])

    # ---- set-up -----------------------------------------------------------
    with t_setup:
        a, b = st.columns([3, 2], gap="large")
        with a:
            st.markdown(t("**Criteria and weights**"))
            crit = st.data_editor(st.session_state["alt_criteria"], num_rows="dynamic", hide_index=True,
                                  width="stretch", key="alt_crit_editor",
                                  column_config=col_labels(st.session_state["alt_criteria"], **{"Weight": st.column_config.NumberColumn(min_value=0, max_value=100,
                                                                                         step=1),
                                                 "Scale anchors": st.column_config.TextColumn(width="large")}))
            st.session_state["alt_criteria_cur"] = crit
            tot = pd.to_numeric(crit["Weight"], errors="coerce").sum()
            st.caption(t("Sum of weights: {total} (weights are normalised, so they need not add up to 100).")
                   .format(total=f"{tot:g}"))
        with b:
            st.markdown(t("**Candidates**"))
            cand = st.data_editor(st.session_state["alt_candidates"], num_rows="dynamic", hide_index=True,
                                  width="stretch", key="alt_cand_editor")
            st.session_state["alt_candidates_cur"] = cand
            st.caption(t("Candidate list from the kick-off; add or remove as the discussion evolves."))
    cands, crits = _sync_scores()
    crit_cur = st.session_state["alt_criteria_cur"].dropna(subset=["Criterion"])
    cand_cur = st.session_state["alt_candidates_cur"].dropna(subset=["Candidate"])
    weights = pd.to_numeric(crit_cur.set_index("Criterion")["Weight"], errors="coerce").fillna(0)

    # ---- scores -----------------------------------------------------------
    with t_scores:
        st.markdown(t("Enter scores here, or send each partner the Excel form and upload the returned files."))
        c1, c2 = st.columns(2, gap="large")
        with c1:
            ups = st.file_uploader(t("Returned rater forms (.xlsx)"), type=["xlsx"], accept_multiple_files=True,
                                   key="alt_forms")
            if ups and st.button(t("Import forms"), icon=":material/upload:"):
                for u in ups:
                    try:
                        rater, mat = an.read_rater_form(u.getvalue(), crit_cur)
                        st.session_state["alt_scores"][rater] = mat.reindex(index=cands, columns=crits)
                        st.toast(f"Imported {rater}")
                    except Exception as exc:  # noqa: BLE001
                        st.error(f"{u.name}: {exc}")
        with c2:
            st.download_button(t("Blank rater form (.xlsx)"),
                               an.rater_template(crit_cur.assign(key=crit_cur["Criterion"]), cand_cur),
                               file_name="XMET_A3.5.8_altNAAT_scoring_form.xlsx", icon=":material/download:",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            new = st.text_input(t("Add a rater"), placeholder=t("Name, institute"))
            if st.button(t("Add rater"), icon=":material/person_add:", disabled=not new.strip()):
                st.session_state["alt_scores"][new.strip()] = an.empty_matrix(cands, crits)
                st.rerun()

        raters = list(st.session_state["alt_scores"])
        if not raters:
            st.info(t("No scores yet – add a rater, import forms or load the synthetic example."),
                    icon=":material/edit_note:")
        else:
            r = st.segmented_control(t("Rater"), raters, default=raters[0], key="alt_rater")
            if r:
                cfg = {c: st.column_config.NumberColumn(c[:22] + ("…" if len(c) > 22 else ""), min_value=1,
                                                        max_value=5, step=1, format="%d", help=c)
                       for c in crits}
                ed = st.data_editor(st.session_state["alt_scores"][r], width="stretch", column_config=col_labels(st.session_state["alt_scores"][r], **cfg),
                                    key=f"alt_ed_{r}")
                st.session_state["alt_scores"][r] = ed
                filled = ed.notna().to_numpy().mean() * 100 if ed.size else 0
                d1, d2 = st.columns([3, 1])
                d1.caption(t("{pct} % of cells scored.").format(pct=f"{filled:.0f}"))
                if d2.button(t("Remove rater"), icon=":material/delete:", key=f"alt_rm_{r}"):
                    st.session_state["alt_scores"].pop(r)
                    st.rerun()

    # ---- results ----------------------------------------------------------
    scores = {k: v for k, v in st.session_state["alt_scores"].items() if v.notna().any().any()}
    with t_results:
        if not scores:
            st.info(t("Results appear once at least one rater has entered scores."))
        else:
            res = _results(scores, weights)
    with t_export:
        if not scores:
            st.info(t("Nothing to export yet."))
        else:
            res = res if "res" in locals() else None
            agg = an.aggregate(scores, st.session_state.get("alt_agg", "median"))
            ws = an.weighted_scores(agg, weights)
            stab, prob = an.rank_stability(agg, weights, concentration=st.session_state.get("alt_conc", 20))
            sheets = {"Ranking": ws.reset_index(), "Robustness": stab.reset_index(),
                      "Rank_probabilities": prob.reset_index(), "Aggregated_scores": agg.reset_index(),
                      "Criteria": crit_cur, "Candidates": cand_cur}
            for rater, m in scores.items():
                sheets[f"R_{rater}"[:31]] = m.reset_index()
            excel_button(sheets, "XMET_A3.5.8_altNAAT_selection.xlsx", t("Download full analysis (.xlsx)"))
            st.caption(t("Contains ranking, robustness, rank probabilities, aggregated and individual scores, "
                       "criteria and candidates – the data behind the selection."))

            st.markdown(t("##### Decision record"))
            st.caption(t("A score is evidence for a decision, not the decision. Write down what was decided "
                       "and why, and the record carries both: the reasoning, the criteria and weights it "
                       "rested on, how far the ranking survives a change in those weights, where the raters "
                       "disagreed, and every individual score. A single self-contained HTML file that opens "
                       "without a network connection and prints to PDF. Its contents are in English "
                       "whatever language the interface is in."))
            d1, d2 = st.columns(2)
            decision = d1.text_input(t("Decision taken"), key="alt_decision",
                                     placeholder=t("e.g. Technology E is taken forward to the feasibility study"))
            taken_by = d2.text_input(t("Taken by"), key="alt_takenby",
                                     placeholder=t("names, roles or the body that decided"))
            occasion = d1.text_input(t("Occasion"), key="alt_occasion",
                                     placeholder=t("e.g. WP3 meeting, 14 January 2027"))
            author = d2.text_input(t("Record prepared by"), key="alt_author", placeholder=t("name and institute"))
            rationale = st.text_area(t("Reasoning"), key="alt_rationale", height=120,
                                     placeholder=t("Why this candidate, what was traded away, and what would "
                                                 "have to change for the decision to be revisited."))
            if not decision:
                st.caption(t("Leaving the decision empty is allowed: the record then says plainly that none "
                           "was taken, rather than letting the ranking stand in for one."))
            rr = an.rater_rankings(scores, weights)
            record = ar.to_html(
                ranking=ws, stability=stab, probabilities=prob, aggregated=agg,
                criteria=crit_cur, candidates=cand_cur, rater_rankings=rr if len(rr) else None,
                kendall=an.kendall_w(rr) if len(rr) >= 2 else None, disagreement=an.disagreement(scores),
                scores=scores, aggregation=st.session_state.get("alt_agg", "median"),
                concentration=st.session_state.get("alt_conc", 20), decision=decision,
                rationale=rationale, taken_by=taken_by, occasion=occasion, author=author,
                synthetic=bool(st.session_state.get("alt_is_demo")))
            st.download_button(t("Download decision record (.html)"), record.encode("utf-8"),
                               file_name="XMET_A3.5.8_altNAAT_decision_record.html", mime="text/html",
                               icon=":material/download:", width="stretch")


def _results(scores, weights):
    ss = st.session_state
    c1, c2 = st.columns(2)
    agg_m = c1.radio(t("Aggregate raters by"), ["median", "mean"], horizontal=True, key="alt_agg",
                     help=t("Median is robust to a single outlying rater."), format_func=t)
    conc = c2.select_slider("Uncertainty about the weights", options=[5, 10, 20, 50, 100], value=20,
                            key="alt_conc", format_func=lambda v: {5: "very high", 10: "high", 20: "moderate",
                                                                   50: "low", 100: "very low"}[v],
                            help="Dirichlet concentration of the Monte Carlo weight perturbation.")
    agg = an.aggregate(scores, agg_m)
    ws = an.weighted_scores(agg, weights)
    stab, prob = an.rank_stability(agg, weights, concentration=conc)
    rr = an.rater_rankings(scores, weights)
    kw = an.kendall_w(rr) if len(rr) >= 2 else None

    top = ws.index[0]
    k = st.columns(4)
    kpi(k[0], top, t("Highest weighted score"), f"{ws.iloc[0]['Score (0–100)']:.0f} / 100")
    kpi(k[1], f"{stab.loc[top, 'P(rank 1) %']:.0f} %", t("Probability it stays first"),
        t("under perturbed weights"))
    kpi(k[2], len(scores), t("Raters"), t("{n} candidates · {k} criteria").format(n=len(agg), k=agg.shape[1]))
    kpi(k[3], f"{kw['W']:.2f}" if kw else "–", t("Kendall's W (agreement)"),
        (f"p = {kw['p']:.3f}" if kw else "needs ≥ 2 raters"))
    st.write("")

    left, right = st.columns([1, 1], gap="large")
    with left:
        st.markdown(t("**Weighted score** (bars) with 5th–95th percentile under perturbed weights"))
        s = stab.reindex(ws.index)
        show(cc.hbar_interval(ws.index, ws["Score (0–100)"], s["Score 5th pct"], s["Score 95th pct"],
                              xlabel=t("Weighted score (0–100)"), fmt=".0f"), key="alt_bar")
    with right:
        st.markdown(t("**Probability of each rank**"))
        show(cc.heatmap(prob * 100, 0, 100, fmt=".0f", text_suffix=" %", colorbar_title="%", tr=t), key="alt_prob")

    st.markdown(t("**Aggregated scores (1–5)**"))
    show(cc.heatmap(agg.rename(columns=lambda c: c if len(c) < 26 else c[:24] + "…"), 1, 5, fmt=".1f",
                    colorbar_title="score", tr=t), key="alt_heat")
    with st.expander(t("Contribution of each criterion to the weighted score")):
        st.dataframe(ws, width="stretch", column_config=col_labels(ws, **{c: st.column_config.NumberColumn(format="%.1f")
                                                         for c in ws.columns if c != "Rank"}))
        csv_button(ws.reset_index(), "altnaat_ranking.csv")

    st.markdown(t("**Agreement between raters**"))
    if kw:
        txt = ("strong" if kw["W"] >= 0.7 else "moderate" if kw["W"] >= 0.5 else "weak" if kw["W"] >= 0.3
               else "very weak")
        st.markdown(t("Kendall's W = **{w}** ({strength} agreement; χ² = {chi2}, df = {df}, p = {p}) on the "
                      "rankings each rater's own scores produce.")
                    .format(w=f"{kw['W']:.2f}", strength=txt, chi2=f"{kw['chi2']:.1f}",
                            df=kw["df"], p=f"{kw['p']:.3f}"))
        st.dataframe(rr, width="stretch", column_config=col_labels(rr, **{c: st.column_config.NumberColumn(format="%.1f")
                                                         for c in rr.columns}))
        dis = an.disagreement(scores)
        if len(dis):
            st.markdown(t("Cells where raters differ by **2 points or more** – worth discussing before deciding:"))
            st.dataframe(dis, hide_index=True, width="stretch", column_config=col_labels(dis))
    else:
        st.caption(t("Add a second rater to assess agreement."))
    return ws
