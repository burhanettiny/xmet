import streamlit as st

from xmet_wb import __app_name__, __version__
from xmet_wb.ifu.report import ACK
from views.ifu.common import page_header, t


def render():
    page_header(t("Documentation"), t("Methods & about"))
    st.markdown(t("### Imprecision: from Ct to concentration"))
    st.markdown(t("For a reaction with amplification efficiency *E* (fraction; 1 = doubling per cycle) the natural "
                "logarithm of the initial quantity changes by ln(1 + E) per cycle. Assuming log-normally distributed "
                "concentrations:"))
    st.latex(r"\sigma_{\ln} = SD_{C_t}\,\ln(1+E), \qquad CV = \sqrt{e^{\sigma_{\ln}^2}-1}")
    st.markdown(t("The 95 % confidence interval of the SD uses the χ² distribution with ν = n − 1:"))
    st.latex(r"\left[\, s\sqrt{\nu/\chi^2_{0.975,\nu}}\;,\; s\sqrt{\nu/\chi^2_{0.025,\nu}} \,\right]")
    st.markdown(t("For nested precision designs (site × day × run) the effective degrees of freedom are fewer than "
                "n − 1, so the interval shown is a lower bound on the true uncertainty of the SD."))

    st.markdown(t("### Limit of detection"))
    st.markdown(t("""
* Units are taken as entered; when the template unit is *Other* the unit is read from the material details
  (first unit mentioned) and flagged in **Data quality**.
* Copy-based LoDs are converted to copies/mL of sample:
"""))
    st.latex(r"LoD_{\mathrm{copies/mL}} = LoD_{\mathrm{copies/reaction}}\times"
             r"\frac{V_{\mathrm{elution}}/V_{\mathrm{template}}}{V_{\mathrm{sample}}/1000}")
    st.markdown(t("assuming complete extraction recovery. Infectivity units (TCID50, PFU, CEID50, FFU) are "
                "**not** converted: their relation to copy number depends on the virus stock and is only known when "
                "the material has been characterised, e.g. by dPCR.\n"
                "* Strain dependence is the ratio of highest to lowest LoD for the same kit, target and unit."))

    st.markdown(t("### Target uncertainty and the calibration hierarchy"))
    st.markdown(t("The APS is the maximum allowable standard measurement uncertainty for the end-user result "
                "(Milan 2014 models: clinical outcome, biological variation, state of the art). A fraction *f* of it "
                "is allotted to the higher-order reference:"))
    st.latex(r"u_{\mathrm{ref}} \le f \cdot APS, \qquad U_{\mathrm{ref}} = 2\,u_{\mathrm{ref}}")
    st.markdown(t("Along the ISO 17511:2020 calibration hierarchy the relative standard uncertainties combine by "
                "root-sum-of-squares, leaving for the routine procedure"))
    st.latex(r"u_{\mathrm{routine}} \le \sqrt{APS^2 - \sum_i u_i^2}")
    st.markdown(t("### EQA comparison"))
    st.latex(r"\text{kit share} = 100\,\left(CV_{\mathrm{kit}}/CV_{\mathrm{EQA}}\right)^2")

    st.markdown(t("### Data handling"))
    st.markdown(t("The workbook is read in memory for the current session and is not stored. Formula cells of the "
                "template are recomputed by the application; simple arithmetic typed into input cells "
                "(e.g. `=69/0.295`) is evaluated."))

    st.markdown(t("### References"))
    st.markdown("""
1. ISO 17511:2020 – In vitro diagnostic medical devices – Requirements for establishing metrological traceability of
   values assigned to calibrators, trueness control materials and human samples.
2. Sandberg S. et al. Defining analytical performance specifications: Consensus Statement from the 1st Strategic
   Conference of the EFLM. *Clin Chem Lab Med* 2015;53:833–835.
3. Braga F., Panteghini M. The utility of measurement uncertainty in medical laboratories.
   *Clin Chem Lab Med* 2020;58:1407–1413.
4. CLSI EP05-A3 / EP15-A3 (precision) and EP17-A2 (detection capability).
5. JCGM 100:2008 (GUM) – Evaluation of measurement data.
""")
    st.markdown(t("### About"))
    st.markdown(f"""
**{__app_name__} v{__version__}** was developed at **TÜBİTAK UME** (National Metrology Institute of Türkiye),
Bioanalysis Laboratory, as a contribution to activity A1.1.4 of the XMET project (25HLT01).

*{ACK}*
""")
