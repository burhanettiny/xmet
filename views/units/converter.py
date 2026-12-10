"""Module 8 – Nucleic-acid quantity nomenclature and unit conversion (A2.2.4, A2.2.5)."""

import pandas as pd
import streamlit as st

from xmet_wb import units as un
from xmet_wb.core.theme import CRITICAL, GOOD, SERIES
from views.shared import col_labels, csv_button, kpi, page_header, t

BASIS_NOTE = {
    "exact": ("Exact", GOOD,
              "Every step rests on a defined constant or a volume ratio. The converted value is as good as "
              "the value you started from."),
    "convention": ("Rests on a convention", SERIES[3],
                   "A nominal average molar mass was used. The true molar mass depends on the base "
                   "composition of the molecule, so the converted value carries an extra, unquantified "
                   "uncertainty of a few per cent."),
    "measured": ("Rests on a measured quantity", SERIES[3], "One step uses a value you measured."),
    "material-specific": ("Rests on a material-specific factor", CRITICAL,
                          "One step uses a factor that belongs to this organism, this preparation or this "
                          "international standard. The converted value is not transferable to another "
                          "material, and the factor's own uncertainty is not included here."),
}


def render():
    page_header(t("Module 8 · A2.2.4 · A2.2.5"), t("page.units.title"),
                t("The same material can be reported in copies, in mass, in amount of substance, in genome "
                "equivalents, in colony-forming units or in International Units. Those conversions are not "
                "all of the same kind: some are exact, some rest on a convention, some need a property of "
                "the particular organism, and some do not exist."))
    t1, t2, t3, t4 = st.tabs([t("Convert"), t("Through the workflow"), t("Nomenclature"), t("Unit reference")])
    with t1:
        _convert()
    with t2:
        _workflow()
    with t3:
        _nomenclature()
    with t4:
        st.markdown(t("What each unit is, and what a conversion to a copy number would require."))
        ref = un.unit_reference()
        st.dataframe(ref, hide_index=True, width="stretch", column_config=col_labels(ref))
        csv_button(ref, "unit_reference.csv")
        st.caption(t("A unit marked *not available* is not an obstacle to be worked around. Infectivity units "
                   "count what grows or infects; no general relation to a number of molecules exists, and "
                   "inventing one would misstate the measurand."))


def _convert():
    c = st.columns([1.2, 1.4, 1.4])
    value = c[0].number_input(t("Value"), value=None, step=1.0, format="%g", key="un_v",
                              placeholder=t("your result"))
    from_unit = c[1].selectbox(t("From"), un.ALL_UNITS, key="un_from")
    to_unit = c[2].selectbox(t("To"), un.ALL_UNITS, index=1, key="un_to")

    kinds = {un._kind_of(u) for u in (from_unit, to_unit) if u not in un.NOT_CONVERTIBLE}
    kw = {}
    if "mass" in kinds:
        st.markdown(t("**The mass step needs the molecule**"))
        m = st.columns(2)
        kind = m[0].selectbox(t("Nucleic acid"), list(un.MW_PER_UNIT), key="un_na")
        kw["mw_per_unit"] = m[0].number_input(t("Molar mass per residue (g/mol)"), 1.0, 2000.0,
                                              value=un.MW_PER_UNIT[kind], step=1.0, key="un_mw",
                                              help=t("A nominal average. Change it if you have a value for "
                                                   "your own sequence."))
        kw["length"] = m[1].number_input(t("Length (base pairs or nucleotides)"), 1.0, 1e9, value=None,
                                         step=1.0, format="%g", key="un_len",
                                         placeholder=t("of the molecule you measured"))
    if "ge" in kinds:
        kw["copies_per_genome"] = st.number_input(t("Copies of the target per genome"), 0.001, 1e6, value=None,
                                                  step=1.0, format="%g", key="un_cpg",
                                                  placeholder=t("ploidy × copies of the target"))
    if "cfu" in kinds:
        kw["copies_per_cfu"] = st.number_input(t("Genome copies per CFU"), 0.001, 1e9, value=None, step=1.0,
                                               format="%g", key="un_cpc",
                                               placeholder=t("from your own paired counts"))
    if "iu" in kinds:
        kw["copies_per_iu"] = st.number_input(t("Copies per IU"), 1e-9, 1e12, value=None, step=0.1,
                                              format="%g", key="un_cpi",
                                              placeholder=t("from the international standard's report"))
    if value is None:
        st.info(t("Enter the value to convert."), icon=":material/edit:")
        return
    try:
        res = un.convert(value, from_unit, to_unit, **kw)
    except un.ConversionError as exc:
        st.warning(str(exc), icon=":material/info:")
        return

    label, colour, note = BASIS_NOTE[res.weakest_basis]
    k = st.columns(3)
    kpi(k[0], f"{res.result:.6g}", to_unit, f"from {value:g} {from_unit}")
    kpi(k[1], f"{res.total_factor:.6g}", t("Overall factor"))
    kpi(k[2], label, t("What the conversion rests on"))
    st.write("")
    st.markdown(f":{'green' if res.weakest_basis == 'exact' else 'orange' if res.weakest_basis != 'material-specific' else 'red'}[**{label}.**] {note}")
    st.markdown(t("**Each step, and what it rests on**"))
    st.dataframe(res.table(), hide_index=True, width="stretch",
                 column_config=col_labels(res.table(), **{"Factor": st.column_config.NumberColumn(format="%.6g"),
                                "Rests on": st.column_config.TextColumn(width="large")}))
    csv_button(res.table(), "conversion_steps.csv")


def _workflow():
    st.markdown(t("How a concentration in the sample becomes copies in one reaction. Recovery is stated, not "
                "assumed: unless you have measured it, leave it at 1 and read the result as an upper bound."))
    c = st.columns(4)
    conc = c[0].number_input(t("Copies/µL in the sample"), 0.0, 1e12, value=None, step=1.0, format="%g",
                             placeholder=t("your result"), key="un_wc")
    s_ul = c[1].number_input(t("Sample volume (µL)"), 0.1, 1e6, value=None, step=10.0, format="%g",
                             placeholder=t("extracted"), key="un_ws")
    e_ul = c[2].number_input(t("Elution volume (µL)"), 0.1, 1e6, value=None, step=10.0, format="%g",
                             placeholder=t("eluate"), key="un_we")
    rec = c[3].number_input(t("Extraction recovery (0–1)"), 0.001, 1.0, value=1.0, step=0.05,
                            key="un_wr", help=t("1 means complete recovery is assumed; say so when you "
                                              "report the result."))
    t_ul = st.number_input(t("Template volume in the reaction (µL)"), 0.01, 1000.0, value=None, step=1.0,
                           format="%g", placeholder=t("per reaction"), key="un_wt")
    if None in (conc, s_ul, e_ul, t_ul):
        st.info(t("Enter the sample concentration and the three volumes."), icon=":material/edit:")
        return
    try:
        ch = un.extraction_chain(conc, s_ul, e_ul, rec)
        per_rxn = un.per_reaction(ch["copies/µL of eluate"], t_ul)
    except un.ConversionError as exc:
        st.error(str(exc), icon=":material/error:")
        return
    k = st.columns(4)
    kpi(k[0], f"{ch['copies in the sample taken']:.4g}", t("Copies in the sample taken"),
        f"{conc:g} /µL × {s_ul:g} µL")
    kpi(k[1], f"{ch['copies recovered']:.4g}", t("Copies recovered"),
        f"recovery {rec:g}" + (" (assumed complete)" if rec == 1 else ""))
    kpi(k[2], f"{ch['copies/µL of eluate']:.4g}", t("Copies/µL of eluate"), f"in {e_ul:g} µL")
    kpi(k[3], f"{per_rxn:.4g}", t("Copies per reaction"), f"{t_ul:g} µL of template")
    st.caption("The concentration factor from sample to eluate is "
               f"{s_ul / e_ul:.3g}×, and the reaction sees "
               f"{100 * t_ul / e_ul:.3g} % of the eluate.")


def _nomenclature():
    st.markdown(t("A result is only interpretable if the kind of quantity is named. 'Copies' is a number, not "
                "a unit; an International Unit is traceable to a standard preparation rather than to the SI; "
                "and a mass concentration of a nucleic acid depends on the molecule's length."))
    st.dataframe(un.nomenclature_table(), hide_index=True, width="stretch",
                 column_config=col_labels(un.nomenclature_table(), **{"Note": st.column_config.TextColumn(width="large")}))
    st.markdown(t("**Compose a measurand name**"))
    c = st.columns(4)
    system = c[0].text_input(t("System"), placeholder=t("e.g. Nasopharyngeal swab"), key="un_sys")
    component = c[1].text_input(t("Component"), placeholder=t("e.g. Influenza A virus M gene"), key="un_comp")
    kind = c[2].selectbox(t("Kind of quantity"), [k.lower() for k in un.KINDS], key="un_kind")
    unit = c[3].text_input(t("Unit"), placeholder=t("e.g. copies/mL"), key="un_unit")
    if system and component:
        try:
            st.code(un.measurand_name(system, component, kind, unit), language=None)
        except un.ConversionError as exc:
            st.warning(str(exc))
        st.caption(t("System—Component; kind of quantity. Stating the measurand this way makes clear what was "
                   "measured, in what, and on which scale, which is what a traceability statement has to "
                   "refer to."))
    else:
        st.caption(t("Enter a system and a component to compose the name."))


__all__ = ["render", "pd"]
