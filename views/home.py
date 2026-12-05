"""Workbench landing page."""

import streamlit as st

from xmet_wb import __app_name__, __version__
from views.shared import page_header, t

MODULES = [
    ("ifu", "A1.1.4 · M8", "ready", "ifu-overview"),
    ("altnaat", "A3.5.8 · M12", "ready", "altnaat"),
    ("dpcr", "A1.4.7 · M20 · A1.5.4 · A2.2.6", "ready", "dpcr"),
    ("lodu", "A3.5.9 · M26", "ready", "lod-uncertainty"),
    ("conformity", "A2.5.2–A2.5.4 · D5", "ready", "conformity"),
    ("variant", "A1.5.2 · M12", "ready", "variant"),
    ("commutability", "WP3", "ready", "commutability"),
    ("units", "A2.2.4–A2.2.5", "ready", "units"),
]


def render():
    page_header(t("home.kicker"), __app_name__, t("home.subtitle"))
    cols = st.columns(2, gap="medium")
    for i, (mid, act, status, url) in enumerate(MODULES):
        with cols[i % 2].container(border=True):
            badge = (f":blue-badge[{t('home.available')}]" if status == "ready"
                     else f":gray-badge[{t('home.planned')}]")
            st.markdown(f"**{t(f'module.{mid}.name')}** &nbsp; {badge} &nbsp; :gray[{act}]")
            st.caption(t(f"module.{mid}.desc"))
            if url and url in PAGES:
                st.page_link(PAGES[url], label=t("home.open"), icon=":material/arrow_forward:")
    st.info(t("home.privacy"), icon=":material/shield:")
    st.caption(f"v{__version__} · {t('home.footer')}")


PAGES: dict = {}
