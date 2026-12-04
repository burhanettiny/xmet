"""Decision record for the alternative-amplification-technology selection (A3.5.8).

A multi-criteria score is not a decision; it is evidence that a decision was
taken on stated grounds and can be revisited. This record therefore sets out
who scored, against which criteria and weights, what the scores produced, how
far the ranking survives a change in the weights, how far the raters agreed,
and where they did not — and then leaves room for the decision itself and for
who took it.
"""

from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go

from .core.report import _fig, _table, kpi_row, shell


def _block(title: str, body: str) -> str:
    return f"<h2>{html.escape(title)}</h2>{body}"


def _p(text: str, cls: str = "") -> str:
    return f"<p class='{cls}'>{text}</p>" if cls else f"<p>{text}</p>"


def narrative(ranking: pd.DataFrame, stability: pd.DataFrame, kendall: dict | None,
              n_raters: int, disagreements: int) -> list[str]:
    """Plain-language statements, each one traceable to a number in the tables."""
    out = []
    top = ranking.index[0]
    score = ranking.iloc[0]["Score (0–100)"]
    if len(ranking) > 1:
        margin = score - ranking.iloc[1]["Score (0–100)"]
        out.append(f"{html.escape(str(top))} scores highest at {score:.0f} out of 100, "
                   f"{margin:.0f} points ahead of {html.escape(str(ranking.index[1]))}.")
    else:
        out.append(f"{html.escape(str(top))} scores {score:.0f} out of 100; it was the only candidate scored.")
    p1 = stability.loc[top, "P(rank 1) %"]
    out.append(f"Under weights perturbed around those agreed, it stays first in {p1:.0f} % of draws. "
               + ("The ranking does not depend on the exact weights." if p1 >= 80 else
                  "The ranking is sensitive to the weights, so the weighting deserves to be agreed explicitly "
                  "before the result is relied on." if p1 >= 50 else
                  "The leading position is not robust: a different but defensible set of weights would "
                  "produce a different winner."))
    if kendall:
        w = kendall["W"]
        strength = ("strong" if w >= 0.7 else "moderate" if w >= 0.5 else "weak" if w >= 0.3 else "very weak")
        out.append(f"The {n_raters} raters show {strength} agreement (Kendall's W = {w:.2f}, "
                   f"χ² = {kendall['chi2']:.1f}, df = {kendall['df']}, p = {kendall['p']:.3f}).")
    else:
        out.append(f"Only {n_raters} rater scored, so agreement between raters could not be assessed and "
                   "the result carries one person's judgement.")
    if disagreements:
        out.append(f"{disagreements} criterion-by-candidate cells differ between raters by two points or "
                   "more; these were the points to settle before deciding.")
    return out


def to_html(*, ranking: pd.DataFrame, stability: pd.DataFrame, probabilities: pd.DataFrame,
            aggregated: pd.DataFrame, criteria: pd.DataFrame, candidates: pd.DataFrame,
            rater_rankings: pd.DataFrame | None = None, kendall: dict | None = None,
            disagreement: pd.DataFrame | None = None, scores: dict[str, pd.DataFrame] | None = None,
            figures: list[tuple[str, go.Figure]] | None = None, aggregation: str = "median",
            concentration: int | None = None, decision: str = "", rationale: str = "",
            taken_by: str = "", occasion: str = "", author: str = "", synthetic: bool = False) -> str:
    scores = scores or {}
    n_dis = 0 if disagreement is None else len(disagreement)
    parts: list[str] = []

    if synthetic:
        parts.append(_p("<b>Computer-generated data.</b> This record was produced from the module's "
                        "synthetic example, not from a real assessment. It illustrates the format and must "
                        "not be presented as a decision.", "warn"))

    top = ranking.index[0]
    parts.append(kpi_row({
        "Highest weighted score": f"{html.escape(str(top))} ({ranking.iloc[0]['Score (0–100)']:.0f}/100)",
        "Stays first in": f"{stability.loc[top, 'P(rank 1) %']:.0f} % of draws",
        "Raters": len(scores) or "–",
        "Kendall's W": f"{kendall['W']:.2f}" if kendall else "–",
    }))

    parts.append(_block("What the assessment found", "<ul class='findings'>" + "".join(
        f"<li>{s}</li>" for s in narrative(ranking, stability, kendall, len(scores), n_dis)) + "</ul>"))

    if decision or rationale or taken_by:
        body = ""
        if decision:
            body += _p(f"<b style='font-size:17px'>{html.escape(decision)}</b>")
        if rationale:
            body += "".join(_p(html.escape(para)) for para in rationale.split("\n") if para.strip())
        if taken_by or occasion:
            body += _p("<span class='note'>" + html.escape(" · ".join(
                x for x in [taken_by, occasion] if x)) + "</span>")
        parts.append(_block("Decision", body))
    else:
        parts.append(_block("Decision", _p(
            "No decision was recorded with this analysis. The ranking below is evidence for a decision, "
            "not the decision itself.", "warn")))

    parts.append(_block("Criteria and weights", _table(criteria, max_rows=40) + _p(
        "<span class='note'>Weights are the ones agreed for this assessment; the robustness analysis below "
        "shows how far the ranking depends on them.</span>")))
    parts.append(_block("Candidates", _table(candidates, max_rows=40)))

    parts.append(_block("Ranking", _table(ranking.reset_index(), max_rows=40) + _p(
        f"<span class='note'>Raters aggregated by {html.escape(aggregation)}"
        + (f"; weights perturbed with a Dirichlet concentration of {concentration}." if concentration
           else ".") + "</span>")))
    parts.append(_block("Robustness of the ranking", _table(stability.reset_index(), max_rows=40)))
    parts.append(_block("Probability of each rank", _table(
        (probabilities * 100).round(0).reset_index(), max_rows=40)))

    for i, (title, fig) in enumerate(figures or []):
        parts.append(f"<h3>{html.escape(title)}</h3>" + _fig(fig, first=(i == 0)))

    agree = ""
    if rater_rankings is not None and len(rater_rankings):
        agree += "<h3>Ranking each rater's own scores produce</h3>" + _table(rater_rankings.reset_index())
    if disagreement is not None and len(disagreement):
        agree += ("<h3>Cells where raters differ by two points or more</h3>"
                  + _table(disagreement, max_rows=60))
    if agree:
        parts.append(_block("Agreement between raters", agree))

    parts.append(_block("Aggregated scores", _table(aggregated.reset_index(), max_rows=40)))
    for rater, mat in scores.items():
        parts.append(f"<h3>Scores · {html.escape(str(rater))}</h3>" + _table(mat.reset_index()))

    parts.append(_block("Method", "".join([
        _p("<b>Weighted score.</b> Each candidate's scores on the 1–5 scale are aggregated across raters, "
           "rescaled to 0–100 and combined as a weighted sum of the agreed criterion weights."),
        _p("<b>Robustness.</b> The weights are redrawn many times from a Dirichlet distribution centred on "
           "the agreed ones, and the ranking recomputed each time. The reported probability is the share of "
           "draws in which a candidate takes a given rank, so it answers how much the conclusion depends on "
           "a weighting that was itself a judgement."),
        _p("<b>Agreement.</b> Kendall's W on the rankings each rater's own scores produce, with its "
           "χ² test. W near 1 means the raters ordered the candidates alike; it says nothing about "
           "whether they were right."),
        _p("<b>What this cannot do.</b> The scores are judgements, not measurements, and they carry no "
           "uncertainty of their own. A score that nobody could justify from evidence will still produce a "
           "confident-looking ranking, which is why the criteria, the weights and the individual scores are "
           "printed here in full.", "note"),
    ])))

    return shell(title="XMET – altNAAT selection decision record",
                 kicker="XMET (25HLT01) · Activity A3.5.8",
                 heading="Selection of an alternative amplification technology",
                 meta=f"{len(candidates)} candidates · {len(criteria)} criteria · "
                      f"{len(scores)} rater{'s' if len(scores) != 1 else ''}",
                 body="\n".join(parts), author=author)
