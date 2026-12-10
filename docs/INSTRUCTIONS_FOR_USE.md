# Instructions for Use

**XMET Metrology Workbench** — metrological tools for the XMET reference measurement system for
infectious-disease diagnostics (EURAMET project 25HLT01).

Developed at TÜBİTAK UME (Ulusal Metroloji Enstitüsü), Bioanalysis Laboratory, Kocaeli, Türkiye.

---

## 1 Intended use

The Workbench supports the metrological evaluation of nucleic-acid in vitro diagnostic tests and of the
reference materials and reference measurement procedures that underpin them. It is a calculation and
documentation aid for metrologists, reference laboratories and quality managers.

It is **for research, method development and reference-measurement work**. It is not an in vitro diagnostic
medical device, it does not process patient data, and no output of it may be used to diagnose, treat or
monitor a patient, nor to release a batch of product, without independent review by a qualified person.

Every number the Workbench produces is a consequence of the data entered into it. It does not measure
anything, it does not consult any database, and it does not make decisions.

## 2 Who it is for

The Workbench was written for people who have to put a number on how good a measurement is, and to defend
that number. Each group below gets something different out of it.

**National metrology institutes and designated institutes.** The central case. Before a reference
measurement procedure is developed, the Workbench answers how good it has to be: from an analytical
performance specification, through the fraction allotted to the reference, to the maximum uncertainty the
procedure may carry along an ISO 17511 calibration hierarchy — and how much budget is then left for the
routine kit. The sensitivity curve shows where further improvement of the reference stops buying anything,
which is a resource decision as much as a metrological one.

**Reference material producers working to ISO 17034.** Characterisation from several runs, between-unit
homogeneity by ANOVA with the repeatability-limited floor u*bb, long- and short-term stability from the
regression slope, and the combined u_CRM with its coverage factor — the four terms a certificate has to
state, computed from the producer's own data and exported as a record of how the value was assigned. The
commutability module then answers the question a certificate cannot: whether the material behaves like a
clinical sample between two procedures.

**Reference measurement laboratories, including JCTLM-listed laboratories.** Value assignment by digital
PCR with a complete budget — counting statistics, partition volume as a systematic term that does not
average out, pipetting and dilution — with a Monte Carlo check that the linear GUM combination is adequate.
The replicate test shows whether the spread between wells is what partition counting alone would produce,
or whether something else is contributing.

**External quality assessment providers.** Whether the material distributed in a scheme is commutable, and
therefore whether differences between participants using different methods mean anything. The EQA
comparison also sets the between-laboratory dispersion observed in the field against the reproducibility
manufacturers claim in their instructions for use, and estimates how much of the observed variability the
kit itself accounts for.

**Clinical and diagnostic laboratories.** Instructions for use state precision as a standard deviation of
Ct. The Workbench converts it into the dispersion of concentration that the laboratory actually faces: an
SD of 0.5 cycles is a CV of about 36 %, which is not what most readers assume. A result near a clinical
decision limit can be judged with its uncertainty, using a stated decision rule and guard band rather than
a bare comparison, and a manufacturer's limit of detection can be checked against the laboratory's own
hit-rate data.

**IVD manufacturers and regulatory affairs.** The IVDR requires metrological traceability of calibrator
values where higher-order references exist, and a performance evaluation that reflects the state of the
art. The Workbench assembles that state of the art from the instructions for use of competing products,
shows whether a procedure's uncertainty meets a maximum permissible uncertainty, and documents the
conformity decision rule in the form ILAC-G8 expects.

**Public-health and reference virology laboratories.** When a new variant sequence appears, the variant
readiness module answers the first question asked in a rapid response: do the assays in use still match it,
where do the mismatches sit relative to the 3' end, and — given a delay measured in the laboratory — how
much sensitivity is lost.

**Method developers and researchers.** A limit of detection with an honest uncertainty, including the
contribution of the uncertainty of the concentrations the dilution series was built from, which is usually
ignored. A documented, reproducible basis for choosing between candidate technologies, with the robustness
of that choice to the weighting made explicit.

**Teaching and training.** The relationships the modules expose are hard to convey in words: that a small
dispersion in cycles is a large dispersion in quantity, that counting precision in digital PCR is worst at
very low and very high occupancy, that a guard band protecting one party necessarily costs the other, and
that a mismatch at the 3' terminus is not the same kind of problem as one near the 5' end.

**The XMET consortium.** Each module serves a named activity, and its export is written to be attachable to
the corresponding deliverable. The table in section 4 gives the mapping.

It is **not** for people who need a diagnostic result. See section 1.

## 3 Principle

Each module implements published metrological models and shows the result together with its uncertainty.
Eight modules are provided; each serves a project activity and can be used on its own.

| Module | Computes |
|---|---|
| IVD SoA Explorer | Harmonised limits of detection and imprecision from manufacturers' instructions for use; the target uncertainty of a reference measurement procedure along an ISO 17511:2020 calibration hierarchy |
| altNAAT Selector | A weighted, multi-rater score for candidate technologies, its robustness to the choice of weights, and the agreement between raters |
| dPCR Value Assignment | Copy-number concentration from partition counts, with the uncertainty of counting, partition volume, pipetting and dilution, and the characterisation, homogeneity and stability contributions of a reference material |
| LoD Uncertainty | The limit of detection of a qualitative test from hit-rate data, and the uncertainty of that limit |
| MPU Conformity | Whether a result conforms to a specification given its uncertainty, with guard bands and the resulting risks |
| Variant Readiness | Where an assay's oligonucleotides mismatch a set of target sequences, and what that implies for the measured quantity |
| Commutability | Whether a reference or EQA material behaves like clinical samples in the comparison of two measurement procedures (IFCC difference in bias) |
| Quantity Converter | Conversion between the quantities and units used for nucleic acids, stating for every step whether it is exact, a convention or specific to the material |

The equations are given in section 11 and on the *Methods* page of the application.

## 4 What you must supply

The Workbench starts empty. Fields that describe a property of your own system — volumes, uncertainties,
partition counts, specification limits, measured values, prior distributions, measured ΔCt — are **not
pre-filled**, because a default value in a metrology tool is read as a recommendation. The calculation waits
until you enter them.

Values that do carry a default are modelling choices, not measurements, and each is labelled where it
appears: the amplification efficiency assumed when an instruction for use states none, the detection
probability that defines the limit of detection, the length of the 3'-end window, the coverage factor, and
the analytical performance specification read from an uploaded A1.1.4 workbook.

| Module | Input |
|---|---|
| IVD SoA Explorer | The A1.1.4 IFU review workbook (.xlsx). Columns are matched by header text, so added or reordered columns do not break the import |
| altNAAT Selector | Criteria, weights, candidates and 1–5 scores, typed in or returned on the Excel rater form the module generates |
| dPCR Value Assignment | Partition counts per reaction; optionally characterisation, homogeneity and stability tables (CSV/XLSX) |
| LoD Uncertainty | Concentration, replicates tested and replicates detected, at three levels or more |
| MPU Conformity | Specification limits, the result and its standard uncertainty; for global risk, a prior from your own production or survey data |
| Variant Readiness | Your own oligonucleotide table and your own target sequences in FASTA format |
| Commutability | Paired clinical-sample results on the two procedures (the IFCC recommendation asks for at least 30), and each material's mean result on each procedure with the uncertainty of those means |

## 5 Procedure

1. Open the module from the sidebar. The *Home* page lists all modules and the activity each one serves.
2. Upload your file or enter your values. Where a file is expected, a blank template can be downloaded from
   the module.
3. Read the result together with the uncertainty and the caveats shown beside it.
4. Export the analysis. Every module writes an Excel workbook containing the inputs, the derived quantities
   and the settings used, so that the calculation can be reconstructed. The IVD SoA Explorer, the dPCR value
   assignment and the altNAAT selector additionally produce a self-contained HTML report: one file that carries its own
   stylesheet, logo and figures, opens without a network connection and prints to PDF, so it can be attached
   to a certificate or a deliverable. The dPCR report sets out the settings, the study behind each
   uncertainty component, the budget and the data the numbers came from, and states the assigned value
   rounded to the uncertainty rather than past it. The altNAAT selector produces a decision record: the
   decision and the reasoning you enter, the criteria and weights it rested on, how far the ranking survives
   a change in those weights, where the raters disagreed, and every individual score. Leaving the decision
   empty is allowed, and the record then states that none was taken rather than letting the ranking stand in
   for one. Report contents are in English whatever language the interface is in.
5. Record the software version (section 12) with the result.

## 6 Interpretation

- An uncertainty is a standard uncertainty (k = 1) unless the screen says otherwise. Expanded uncertainties
  are labelled with their coverage factor.
- A conformity decision depends on the decision rule chosen. State the rule, including the guard band, with
  any pass/fail statement you report (ILAC-G8:2019).
- A category such as "3'-terminal mismatch" or "not found" in the Variant Readiness module is a flag for
  experimental follow-up, not a conclusion that the assay fails.
- Results computed from a demonstration dataset are marked on screen with a banner. Those datasets are
  computer-generated; no value in them comes from a real kit, material or measurement.

## 7 Limitations

Read these before relying on any output.

1. **Verification is not validation.** The calculations have been verified against independent
   implementations (section 8). They have not been compared against experimental reference data:
   instrument software output for digital PCR, a published probit LoD study, or the worked examples of
   JCGM 106. Until that is done, treat the Workbench as a calculation aid and check critical results by a
   second route.
2. **Ct to concentration** assumes log-normally distributed concentrations and a constant amplification
   efficiency across the measuring interval. Where an instruction for use states no efficiency, the value
   you set in the sidebar is used, and the result is only as good as that assumption.
3. **Confidence interval of a standard deviation** uses χ² with n − 1 degrees of freedom. For nested
   precision designs (site × day × run) the effective degrees of freedom are fewer, so the interval shown is
   narrower than the true one.
4. **Units of analytical sensitivity.** Infectivity units (TCID50, PFU, CEID50, FFU) are not converted to
   copies. Without a common, traceable reference material such a conversion has no defined value.
   Copy-based limits are converted assuming complete extraction recovery.
5. **Pooled precision** combines levels measured at different concentrations; read it as a typical value,
   not as the precision at any one level.
6. **Global risk** requires a prior distribution of true values. The result is as uncertain as that prior,
   which the Workbench does not estimate for you.
7. **Oligonucleotide matching is ungapped unless you ask for more.** By default an insertion or deletion
   inside a binding site is not resolved: the target exceeds the mismatch limit and is reported as "not
   found", which is a prompt for manual alignment rather than evidence of non-detection. Switching on
   *Resolve insertions and deletions* re-examines exactly those cases with a semi-global alignment that
   allows gaps, and reports them as an indel with the number of bases inserted or deleted. The alignment
   minimises a cost of 1 per mismatch and 1.5 per gap; it is not a thermodynamic model, and the gap cost is
   a convention, not a measured quantity. Either way the module reports where mismatches sit, not what they
   will do.
8. **ΔCt is never predicted.** The consequence of a mismatch is computed from a delay you have measured
   yourself.
9. **No sequences are built in.** The Workbench contains no pathogen, primer or probe sequence of any kind;
   everything analysed comes from the files you upload.
10. **Commutability is specific.** A verdict holds only for the two procedures, the measurand and the
    concentrations studied, and an *inconclusive* outcome is a statement about the study — too few samples
    or too few replicates — not about the material.
11. **Scope of the state-of-the-art data.** Figures produced by the IVD SoA Explorer describe the
    instructions for use that have been reviewed and entered, not the market as a whole. Entries that a
    second reviewer has not confirmed are preliminary and must not be cited as final.

## 8 Languages

The interface is available in the working languages of the partner institutes: English, German, French,
Turkish, Korean, Slovenian, Swedish, Italian and Spanish. Choose one in the sidebar; the choice lasts for
the session.

The whole interface is translated, method explanations included. Two things stay in English on purpose:

* these instructions;
* **the contents of every exported file**. A report produced in Ljubljana and read in Seoul has to mean the
  same thing, and a spreadsheet whose column headings change with the author's interface setting cannot be
  compared with another. Exports are therefore always in English, whatever language the interface is in.

Download file names are not translated either, so that the same analysis does not arrive in a partner's inbox
under nine different names. Symbols, the sheet names of the A1.1.4 workbook and the bibliography are left as
they are, and so is anything that comes out of your own file: a manufacturer, a country or a target name is
shown as you wrote it.

Charts and tables are translated in what they show, not in what they hold. A table keeps its English column
names, because the same table is written to the Excel export; only the heading on screen is translated. The
same holds for the choices in a drop-down: the interface translates how an option is displayed and never what
it stands for, so a file exported from a Turkish session says the same as one exported from a German session.

The translations were made by the developer, not by native speakers of each language. The terminology follows
the ISO and JCGM vocabulary where it exists, but a partner institute reading its own language will be a better
judge: corrections are welcome through the repository, and each one is a single line in `locales/<code>.json`.

A translation that is missing a phrase falls back to English rather than showing a blank, so a partially
translated interface stays readable.

## 9 Data handling

A file you upload is sent to whichever server is running the Workbench and is processed there, in memory,
for the duration of your session. It is not written to disk, not stored, and not passed on anywhere else;
closing or reloading the page discards it. No consortium data are contained in the software or its
repository, and the only bundled dataset is a synthetic demonstration workbook.

Where that server is matters, and it is the one thing the software cannot decide for you:

* **On your own machine or your institute's server**, the data never leave your control. This is the only
  arrangement suitable for confidential or unpublished material, including consortium data before release.
* **On a shared or public instance**, the server belongs to whoever operates it, and the data pass through
  their infrastructure. Treat such an instance as a demonstration and a place to try the tool with material
  you could publish, not as somewhere to process a partner's unreleased results.

Running it locally takes three commands and needs no account; section 3 gives them. The home page of the
application states this in short form, in whichever language it is set to.

## 10 Verification

`tests/test_validation.py` checks the numerical core against independent implementations rather than against
itself:

- the binomial GLM (probit and logit) against `statsmodels` — coefficients, standard errors and deviance;
- the Wilson interval against `statsmodels.stats.proportion_confint`;
- the homogeneity ANOVA against `scipy.stats.f_oneway`, and its ability to recover a known between-unit
  standard deviation;
- the stability regression against `statsmodels` OLS;
- Kendall's W against the Friedman statistic in `scipy`;
- the Ct-to-CV conversion, the χ² interval for a standard deviation, the digital-PCR counting uncertainty,
  the GUM-S1 budget, the conformity risks, the operating characteristic and the delta-method interval for the
  LoD against Monte Carlo simulation;
- the oligonucleotide matching against a brute-force scan written independently of the vectorised code.

The optimum occupancy of a digital assay is recovered as λ ≈ 1.594, in agreement with the published value.
Run the suite with `pytest -q` after `pip install -r requirements-dev.txt`.

## 11 Equations

| Quantity | Equation |
|---|---|
| CV of concentration from SD of Ct | CV = √(exp((SD_Ct · ln(1+E))²) − 1) |
| Confidence interval of a standard deviation | [ s√(ν/χ²_0.975,ν) , s√(ν/χ²_0.025,ν) ], ν = n − 1 |
| Copies per partition | λ = −ln(1 − k/n) |
| Counting uncertainty | u_rel(λ) = √( p / (n(1−p)) ) / λ, p = k/n |
| Concentration in sample | c = λ / V_partition × V_reaction / V_template × D |
| Between-unit homogeneity | s_bb = √((MS_B − MS_W)/n₀); u*_bb = √(MS_W/n₀) · (2/ν_W)^(1/4) |
| Stability | u_stab = s(b₁) · t_shelf |
| Reference-material uncertainty | u_CRM = √(u_char² + u_hom² + u_lts² + u_sts²) |
| Target uncertainty | u_ref ≤ f · APS; u_routine ≤ √(APS² − Σu_i²) |
| Detection probability | P = F(a + b · log₁₀c); LoD_q = 10^((F⁻¹(q) − a)/b) |
| Conformance probability | p_c = Φ((T_U − y)/u) − Φ((T_L − y)/u) |
| Guard band | w = g · u, with g = z_(1−α) for a target specific risk α at the acceptance limit |
| Consequence of a mismatch | quantity and LoD shift by (1 + E)^ΔCt |
| Deming regression | b = [ (Syy − λSxx) + √((Syy − λSxx)² + 4λSxy²) ] / (2Sxy), λ = var(error y)/var(error x) |
| Difference of a material | D = y_RM − (a + b·x_RM); u(D)² = u_y² + (b·u_x)² |

## 12 Software identification and traceability

| Item | Value |
|---|---|
| Name | XMET Metrology Workbench |
| Version | 1.9.0 |
| Repository | https://github.com/burhanettiny/xmet |
| Licence | MIT |
| Author | Burhanettin Yalçınkaya, TÜBİTAK UME, Bioanalysis Laboratory |
| Citation | see `CITATION.cff` |

Record the version, and where possible the commit identifier, with any result you report. A release archived
on Zenodo carries a DOI that identifies the exact state of the code used.

## 13 Reporting a problem

Open an issue in the repository, stating the module, the version, what you entered and what you expected.
Do not attach confidential or consortium data to an issue.

## 14 References

1. ISO 17511:2020 — In vitro diagnostic medical devices. Requirements for establishing metrological
   traceability of values assigned to calibrators, trueness control materials and human samples.
2. ISO 33405:2024 and ISO Guide 35 — Reference materials: characterisation, homogeneity and stability.
3. JCGM 100:2008 (GUM) and JCGM 101:2008 (GUM Supplement 1).
4. JCGM 106:2012 — The role of measurement uncertainty in conformity assessment.
5. ILAC-G8:2019 — Guidelines on decision rules and statements of conformity.
6. CLSI EP05-A3, EP15-A3 and EP17-A2 — Precision and detection capability.
7. Sandberg S. et al. Defining analytical performance specifications: Consensus Statement from the 1st
   Strategic Conference of the EFLM. *Clin Chem Lab Med* 2015;53:833–835.
8. Braga F., Panteghini M. The utility of measurement uncertainty in medical laboratories.
   *Clin Chem Lab Med* 2020;58:1407–1413.

## 15 Revision history

| Version | Date | Change |
|---|---|---|
| 1.9.0 | 2026-12-10 | Interface complete in all nine languages (716 strings), sentences with numbers included. |
| 1.8.0 | 2026-12-10 | Chart labels and table headings translated; blank A1.1.4 workbook; demo loads on the first click. |
| 1.7.0 | 2026-12-08 | Interface fully translated: 561 strings in each of the nine languages, page contents included. |
| 1.6.0 | 2026-12-04 | Gapped alignment in the variant module; value-assignment report for dPCR; decision record for the altNAAT selector. |
| 1.5.0 | 2026-12-04 | Quantity converter added (eight modules); interface available in nine languages. |
| 1.4.0 | 2026-12-03 | Commutability module added (seven modules). |
| 1.3.0 | 2026-12-03 | First issue of these instructions. Six modules; invented default values removed; verification suite added. |

---

*The project 25HLT01 XMET has received funding from the European Partnership on Metrology, co-financed from
the European Union's Horizon Europe Research and Innovation Programme and by the Participating States.*
