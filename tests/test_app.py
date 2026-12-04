"""Smoke test: every page renders without exceptions on the demo workbook."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
DEMO = (ROOT / "sample_data" / "demo_workbook.xlsx").read_bytes()
PAGES = ["overview", "inventory", "lod", "precision", "target_uncertainty", "eqa", "eudamed", "quality", "export",
         "methods"]


def _script(page):
    return f"""
import sys; sys.path.insert(0, {str(ROOT)!r})
from views.ifu import {page}
{page}.render()
"""


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page):
    at = AppTest.from_string(_script(page), default_timeout=60)
    at.session_state["file_bytes"] = DEMO
    at.session_state["file_name"] = "demo.xlsx"
    at.run()
    assert not at.exception, at.exception


def test_overview_without_data():
    at = AppTest.from_string(_script("overview"), default_timeout=30)
    at.run()
    assert not at.exception


@pytest.mark.parametrize("module,page,demo_key", [
    ("views.altnaat", "selector", None),
    ("views.dpcr", "value_assignment", None),
    ("views.lodu", "lod_uncertainty", None),
    ("views.conformity", "mpu", None),
    ("views.variant", "inclusivity", None),
    ("views.commutability", "assessment", None),
    ("views.units", "converter", None),
    ("views", "instructions", None),
    ("views", "home", None),
])
def test_workbench_pages(module, page, demo_key):
    script = f"""
import sys; sys.path.insert(0, {str(ROOT)!r})
from {module} import {page}
{page}.render() if hasattr({page}, 'render') else None
"""
    at = AppTest.from_string(script, default_timeout=60)
    at.run()
    assert not at.exception, at.exception


def test_workbench_pages_with_demo_data():
    script = f"""
import sys; sys.path.insert(0, {str(ROOT)!r})
import streamlit as st
from xmet_wb import altnaat, dpcr, lodu
c, r = altnaat.demo_scores()
st.session_state.setdefault("alt_candidates", c); st.session_state.setdefault("alt_scores", r)
for k, v in dpcr.demo_data().items():
    st.session_state.setdefault("dp_" + k, v)
st.session_state.setdefault("lu_base", lodu.demo_data())
st.session_state.update(dp_v_nl=0.85, dp_u_v=2.5, dp_v_rxn=20.0, dp_v_tmp=5.0, dp_u_tmp=1.0,
                        dp_dil=1.0, dp_shelf=12.0, dp_transport=1.0)
from views.altnaat import selector
from views.dpcr import value_assignment
from views.lodu import lod_uncertainty
selector.render(); value_assignment.render(); lod_uncertainty.render()
"""
    at = AppTest.from_string(script, default_timeout=120)
    at.run()
    assert not at.exception, at.exception


def test_full_app_starts():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
