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
from views.shared import CSS, brand_sidebar, sidebar_footer, t

st.set_page_config(page_title=__app_name__, page_icon=":material/biotech:", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)
st.logo(str(Path(__file__).parent / "assets" / "xmet-logo.png"), size="large",
        link="https://github.com/burhanettiny/xmet")
brand_sidebar()

P = {
    "home": st.Page(home.render, title=t("nav.home"), icon=":material/home:", url_path="home", default=True),
    "ifu-overview": st.Page(overview.render, title=t("nav.overview"), icon=":material/dashboard:", url_path="ifu-overview"),
    "altnaat": st.Page(selector.render, title=t("nav.altnaat"), icon=":material/how_to_vote:", url_path="altnaat"),
    "dpcr": st.Page(value_assignment.render, title=t("nav.dpcr"), icon=":material/grid_on:",
                    url_path="dpcr"),
    "lod-uncertainty": st.Page(lod_uncertainty.render, title=t("nav.lod_uncertainty"), icon=":material/target:",
                               url_path="lod-uncertainty"),
    "conformity": st.Page(mpu.render, title=t("nav.conformity"), icon=":material/fact_check:",
                          url_path="conformity"),
    "variant": st.Page(inclusivity.render, title=t("nav.variant"), icon=":material/genetics:",
                       url_path="variant-readiness"),
    "commutability": st.Page(assessment.render, title=t("nav.commutability"), icon=":material/compare_arrows:",
                             url_path="commutability"),
    "units": st.Page(converter.render, title=t("nav.units"), icon=":material/swap_horiz:",
                     url_path="quantity-converter"),
    "instructions": st.Page(instructions.render, title=t("nav.instructions"), icon=":material/menu_book:",
                            url_path="instructions"),
}
home.PAGES.update(P)

pages = {
    "": [P["home"]],
    t("group.ifu"): [
        P["ifu-overview"],
        st.Page(inventory.render, title=t("nav.inventory"), icon=":material/inventory_2:", url_path="ifu-inventory"),
        st.Page(lod.render, title=t("nav.lod"), icon=":material/filter_center_focus:", url_path="ifu-lod"),
        st.Page(precision.render, title=t("nav.precision"), icon=":material/scatter_plot:", url_path="ifu-precision"),
        st.Page(target_uncertainty.render, title=t("nav.target_uncertainty"), icon=":material/account_tree:",
                url_path="ifu-target-uncertainty"),
        st.Page(eqa.render, title=t("nav.eqa"), icon=":material/groups:", url_path="ifu-eqa"),
        st.Page(eudamed.render, title=t("nav.eudamed"), icon=":material/public:", url_path="ifu-eudamed"),
        st.Page(quality.render, title=t("nav.quality"), icon=":material/rule:", url_path="ifu-quality"),
        st.Page(export.render, title=t("nav.export"), icon=":material/download:", url_path="ifu-export"),
        st.Page(methods.render, title=t("nav.methods"), icon=":material/menu_book:", url_path="ifu-methods"),
    ],
    t("group.tech"): [P["altnaat"]],
    t("group.rm"): [P["dpcr"]],
    t("group.qual"): [P["lod-uncertainty"]],
    t("group.conformity"): [P["conformity"]],
    t("group.rapid"): [P["variant"]],
    t("group.rm_wp3"): [P["commutability"]],
    t("group.nomenclature"): [P["units"]],
    t("group.docs"): [P["instructions"]],
}

nav = st.navigation(pages, expanded=True)
nav.run()
sidebar_footer()
