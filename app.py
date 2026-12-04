"""XMET Metrology Workbench – Streamlit entry point.

Run with:  streamlit run app.py
"""

from pathlib import Path

import streamlit as st

from xmet_wb import __app_name__
from views import home, instructions
from views.altnaat import selector
from views.commutability import assessment
from views.conformity import mpu
from views.dpcr import value_assignment
from views.ifu import eqa, eudamed, export, inventory, lod, methods, overview, precision, quality, target_uncertainty
from views.lodu import lod_uncertainty
from views.units import converter
from views.variant import inclusivity
from views.shared import CSS, brand_sidebar, sidebar_footer

st.set_page_config(page_title=__app_name__, page_icon=":material/biotech:", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)
st.logo(str(Path(__file__).parent / "assets" / "xmet-logo.png"), size="large",
        link="https://github.com/burhanettiny/xmet")

P = {
    "home": st.Page(home.render, title="Home", icon=":material/home:", url_path="home", default=True),
    "ifu-overview": st.Page(overview.render, title="Overview", icon=":material/dashboard:", url_path="ifu-overview"),
    "altnaat": st.Page(selector.render, title="altNAAT selector", icon=":material/how_to_vote:", url_path="altnaat"),
    "dpcr": st.Page(value_assignment.render, title="dPCR value assignment", icon=":material/grid_on:",
                    url_path="dpcr"),
    "lod-uncertainty": st.Page(lod_uncertainty.render, title="LoD uncertainty", icon=":material/target:",
                               url_path="lod-uncertainty"),
    "conformity": st.Page(mpu.render, title="MPU conformity", icon=":material/fact_check:",
                          url_path="conformity"),
    "variant": st.Page(inclusivity.render, title="Variant readiness", icon=":material/genetics:",
                       url_path="variant-readiness"),
    "commutability": st.Page(assessment.render, title="Commutability", icon=":material/compare_arrows:",
                             url_path="commutability"),
    "units": st.Page(converter.render, title="Quantity converter", icon=":material/swap_horiz:",
                     url_path="quantity-converter"),
    "instructions": st.Page(instructions.render, title="Instructions for use", icon=":material/menu_book:",
                            url_path="instructions"),
}
home.PAGES.update(P)

pages = {
    "": [P["home"]],
    "IVD SoA Explorer · A1.1.4": [
        P["ifu-overview"],
        st.Page(inventory.render, title="Kit inventory", icon=":material/inventory_2:", url_path="ifu-inventory"),
        st.Page(lod.render, title="Limit of detection", icon=":material/filter_center_focus:", url_path="ifu-lod"),
        st.Page(precision.render, title="Precision", icon=":material/scatter_plot:", url_path="ifu-precision"),
        st.Page(target_uncertainty.render, title="Target uncertainty", icon=":material/account_tree:",
                url_path="ifu-target-uncertainty"),
        st.Page(eqa.render, title="EQA comparison", icon=":material/groups:", url_path="ifu-eqa"),
        st.Page(eudamed.render, title="EUDAMED landscape", icon=":material/public:", url_path="ifu-eudamed"),
        st.Page(quality.render, title="Data quality", icon=":material/rule:", url_path="ifu-quality"),
        st.Page(export.render, title="Report & export", icon=":material/download:", url_path="ifu-export"),
        st.Page(methods.render, title="Methods", icon=":material/menu_book:", url_path="ifu-methods"),
    ],
    "Technology selection · A3.5.8": [P["altnaat"]],
    "Reference materials · A1.4.7": [P["dpcr"]],
    "Qualitative tests · A3.5.9": [P["lod-uncertainty"]],
    "Conformity · A2.5.2–A2.5.4": [P["conformity"]],
    "Rapid response · A1.5.2": [P["variant"]],
    "Reference materials · WP3": [P["commutability"]],
    "Nomenclature · A2.2.4–A2.2.5": [P["units"]],
    "Documentation": [P["instructions"]],
}

nav = st.navigation(pages, expanded=True)
brand_sidebar()
nav.run()
sidebar_footer()
