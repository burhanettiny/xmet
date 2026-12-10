<img src="assets/xmet-logo.png" alt="XMET" height="64">

# XMET Metrology Workbench

**Metrological tools for the XMET reference measurement system for infectious-disease diagnostics (25HLT01)**

**Run it:** [xmetwp3.streamlit.app](https://xmetwp3.streamlit.app/) · [tests](../../actions) · MIT

The hosted instance is there to try the tool and to demonstrate it. Files uploaded to it are processed on
the server that runs it, so for confidential or unpublished material — consortium data before release
included — run the Workbench on your own machine instead; see *Quick start* below.

A modular Streamlit application developed at TÜBİTAK UME (National Metrology Institute of Türkiye), Bioanalysis
Laboratory. Each module serves an XMET activity and produces outputs that can go directly into reports and
deliverables. All calculations live in a pure-Python library (`xmet_wb`) with unit tests, so they can also be used
without the user interface.

## Modules

| # | Module | Activity | What it does |
|---|---|---|---|
| 1 | **IVD SoA Explorer** | A1.1.4 (M8) | Reads the A1.1.4 IFU review workbook: harmonised LoD, imprecision as CV of concentration with confidence intervals, strain dependence, APS → target uncertainty for the RMP along the ISO 17511 hierarchy, EQA comparison, EUDAMED landscape, data-quality checks, HTML report and Excel export |
| 2 | **altNAAT Selector** | A3.5.8 (M12) | Multi-rater, multi-criteria scoring of alternative NAAT technologies on anchored 1–5 scales; Excel rater forms; weighted ranking; Monte Carlo robustness to the weights (Dirichlet); Kendall's W; disagreement list; decision record as a self-contained HTML file carrying the decision, the reasoning, the weights it rested on and every individual score |
| 3 | **dPCR Value Assignment** | A1.4.7 (M20), A1.5.4 (M18), A2.2.6 (M24) | Single-reaction concentration and budget (counting, partition volume, pipetting, dilution) with GUM-S1 Monte Carlo check; replicate over-dispersion test; characterisation, homogeneity (ISO 33405 ANOVA, s_bb / u*_bb), long- and short-term stability; combined RM budget and assigned-value statement rounded to its uncertainty; value-assignment report as a self-contained HTML file |
| 4 | **LoD Uncertainty** | A3.5.9 (M26) | Probit/logit binomial GLM, LoD at any detection probability, delta-method and bootstrap intervals, Monte Carlo propagation of systematic and random uncertainty of the assigned input concentrations, Poisson limit, EP17-style empirical LoD |
| 5 | **MPU Conformity** | A2.5.2–A2.5.4 (D5) | Conformance probability from a result and its uncertainty; guard bands from a target risk or a multiplier (simple acceptance, guarded acceptance, guarded rejection); specific and global consumer's/producer's risk with an operating-characteristic curve and risk-versus-guard-band analysis; batch assessment of uploaded results; fitness of a procedure against the MPU derived from an APS |
| 6 | **Variant Readiness** | A1.5.2 (M12) | In-silico inclusivity: places the laboratory's own primers and probes on both strands of the sequences it uploads, maps mismatches with IUPAC handling, classifies them by distance from the 3' end, optionally resolves insertions and deletions with a semi-global alignment, derives the implied amplicon length, and converts an experimentally determined ΔCt into the factor by which quantity and LoD shift. No sequence is built into the tool |
| 7 | **Commutability** | WP3 | IFCC difference-in-bias assessment: Deming, Passing-Bablok or least-squares regression on paired clinical samples, the prediction interval those samples define, and a three-valued verdict — commutable, inconclusive or non-commutable — on each reference or EQA material, against either that interval or a stated performance specification |
| 8 | **Quantity Converter** | A2.2.4–A2.2.5 | Conversion between copies, mass, amount of substance, genome equivalents, CFU and IU, reporting every step and whether it is exact, a convention or material-specific; the workflow from sample through extraction to one reaction, with recovery stated rather than assumed; a measurand-name builder in the system–component–kind form; and a refusal to convert infectivity units |

## Quick start

```bash
git clone https://github.com/<account>/xmet-metrology-workbench.git
cd xmet-metrology-workbench
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Every module has a **Load synthetic example** (or **Demo**) button in the sidebar. Deploy on Streamlit Community
Cloud by pointing it at `app.py`; no secrets are needed.

## Key equations

| Quantity | Equation |
|---|---|
| CV from SD of Ct | CV = √(exp((SD<sub>Ct</sub>·ln(1+E))²) − 1) |
| dPCR copies per partition | λ = −ln(1 − k/n); u<sub>rel</sub>(λ) = √(p / (n(1−p))) / λ |
| Concentration in sample | c = λ / V<sub>partition</sub> × V<sub>reaction</sub>/V<sub>template</sub> × D |
| Between-unit homogeneity | s<sub>bb</sub> = √((MS<sub>B</sub> − MS<sub>W</sub>)/n<sub>0</sub>); u*<sub>bb</sub> = √(MS<sub>W</sub>/n<sub>0</sub>)·(2/ν<sub>W</sub>)<sup>1/4</sup> |
| Stability | u<sub>stab</sub> = s(b<sub>1</sub>) · t<sub>shelf</sub> |
| RM uncertainty | u<sub>CRM</sub> = √(u<sub>char</sub>² + u<sub>hom</sub>² + u<sub>lts</sub>² + u<sub>sts</sub>²) |
| Target uncertainty | u<sub>ref</sub> ≤ f·APS; u<sub>routine</sub> ≤ √(APS² − Σu<sub>i</sub>²) |
| LoD | P(detect) = F(a + b·log<sub>10</sub>c); LoD<sub>q</sub> = 10<sup>(F⁻¹(q) − a)/b</sup> |
| Conformance probability | p<sub>c</sub> = Φ((T<sub>U</sub> − y)/u) − Φ((T<sub>L</sub> − y)/u) |
| Guard band | w = g·u, with g = z<sub>1−α</sub> for a target specific risk α at the acceptance limit |
| Mismatch consequence | quantity and LoD shift by (1 + E)<sup>ΔCt</sup>, with ΔCt measured by the user |

## No invented values

Fields that describe the user's own system — volumes, uncertainties, partition counts, specification limits,
measured values, priors, ΔCt — start empty and the calculation waits until they are entered. Nothing is given a
plausible-looking default, because a default in a metrology tool is read as a recommendation. The levels of the
ISO 17511 hierarchy are offered as structure only, with no uncertainty filled in; a level left empty is omitted
from the budget rather than treated as zero.

What does carry a default is only a modelling choice, and it is labelled where it appears: the amplification
efficiency used when an IFU states none, the detection probability defining the LoD, the length of the 3'-end
window, the coverage factor, and the analytical performance specification read from the uploaded A1.1.4
workbook.

## Data protection

A file you upload is sent to whichever server is running the Workbench and processed there, in memory, for the
current session; it is not written to disk and not stored. Where that server is, is the one thing the software
cannot decide for you. On your own machine the data never leave your control, and that is the only arrangement
suitable for confidential or unpublished material, including consortium data before release. On the hosted
instance, or any other shared one, the data pass through infrastructure that belongs to whoever operates it.

Consortium data must not be committed either: `.gitignore` excludes all `.xlsx` files except the synthetic demo
workbook.

Any example data in the application are computer-generated and are labelled as such on screen wherever they are
loaded. No figure shown by a demonstration dataset comes from a real kit, material or measurement.

## Project structure

```
app.py                    entry point and navigation
xmet_wb/                  calculation library (no Streamlit dependency)
  core/                   metrology functions, visual system, generic charts, shared report shell
  i18n.py                 translation lookup with English fallback
  ifu/                    module 1 – workbook import, processing, checks, charts, report
  altnaat.py              module 2, with altnaat_report.py for the decision record
  dpcr.py                 module 3, with dpcr_report.py for the value-assignment report
  lodu.py                 module 4
  conformity.py           module 5
  inclusivity.py          module 6
  commutability.py        module 7
  units.py                module 8
locales/                  one JSON catalogue per language
views/                    Streamlit pages (one package per module) and shared layout
sample_data/              synthetic demonstration workbook
scripts/                  demo-data generator
tests/                    unit tests and page smoke tests
```

## Who it is for

| | What it gives them |
|---|---|
| National metrology institutes | How good a reference measurement procedure has to be, derived from an analytical performance specification along an ISO 17511 hierarchy, and where further improvement stops buying anything |
| Reference material producers (ISO 17034) | Characterisation, homogeneity, stability and the combined u_CRM from their own data, plus commutability |
| Reference measurement laboratories | Digital-PCR value assignment with a complete budget and a Monte Carlo check |
| EQA providers | Whether the distributed material is commutable, and how much of the between-laboratory spread the kit itself accounts for |
| Clinical laboratories | Precision claims translated from SD of Ct into the CV of concentration; results judged against a decision limit with a stated decision rule; a manufacturer's LoD checked against their own data |
| IVD manufacturers and regulatory affairs | State of the art from competitors' instructions for use; whether a procedure meets a maximum permissible uncertainty; an ILAC-G8 conformity statement |
| Public-health and reference virology laboratories | Which assays still match a new variant, and what the mismatches cost in sensitivity |
| Method developers and researchers | An LoD with an honest uncertainty; a documented, reproducible technology choice |

Section 2 of the instructions for use sets this out in full. It is not for anyone who needs a diagnostic
result: see section 1.

## Languages

The interface is translated into the working languages of the partner institutes — English, German, French,
Turkish, Korean, Slovenian, Swedish, Italian and Spanish — and the language is chosen in the sidebar.
Every string a user reads is translated — 716 of them in each language: page contents, method explanations,
chart titles, table headings and the sentences that carry numbers. Translations live in `locales/*.json`, keyed on the English source text, so adding a language means
adding one file and a missing phrase falls back to English rather than showing a key.

The instructions for use and **the contents of every exported file** stay in English, so that a report means
the same thing in every institute and spreadsheets from different partners remain comparable. Download file
names are not translated either.

The translations are the developer's own, not native speakers'. Corrections from the partner institutes are
welcome: each is one line in `locales/<code>.json`.

## Instructions for use

`docs/INSTRUCTIONS_FOR_USE.md` is the user document: intended use, what you must supply, how to read the
results, the limitations, the equations and the software identification to record with a result. It is also
shown inside the application under *Documentation → Instructions for use*. Read section 6, Limitations,
before relying on any output.

## Tests and verification

```bash
pip install -r requirements-dev.txt
pytest -q
```

`tests/test_validation.py` verifies the numerical core against independent implementations rather than against
itself: the binomial GLM against `statsmodels` (coefficients, standard errors and deviance), the Wilson interval
against `statsmodels.stats.proportion_confint`, the homogeneity ANOVA against `scipy.stats.f_oneway`, the
stability regression against `statsmodels` OLS, Kendall's W against the Friedman statistic in `scipy`, and the
conformity risks, the Ct-to-CV conversion, the chi-square interval for a standard deviation, the digital-PCR
counting uncertainty and the delta-method interval for the LoD against Monte Carlo simulation. The
oligonucleotide matching is checked against a brute-force scan written independently of the vectorised code,
and the homogeneity model is checked for its ability to recover a known between-unit standard deviation.

These tests confirm that the formulae are implemented correctly. Comparison against experimental reference
data — instrument software output for digital PCR, a published probit LoD study, the worked examples of
JCGM 106 — is a separate exercise and is still outstanding.

## References

ISO 17511:2020 · ISO 33405:2024 / ISO Guide 35 · JCGM 100:2008 (GUM), JCGM 101:2008 (GUM-S1) and
JCGM 106:2012 · ILAC-G8:2019 ·
CLSI EP05-A3, EP15-A3, EP17-A2 · Sandberg S. et al., Clin Chem Lab Med 2015;53:833–835 (EFLM APS consensus) ·
Braga F., Panteghini M., Clin Chem Lab Med 2020;58:1407–1413.

## Citation and acknowledgement

See `CITATION.cff`; archive releases on Zenodo for a DOI.

The project 25HLT01 XMET has received funding from the European Partnership on Metrology, co-financed from the
European Union’s Horizon Europe Research and Innovation Programme and by the Participating States.

## Licence

MIT – see `LICENSE`.
