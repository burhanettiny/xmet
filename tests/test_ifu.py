import math
from pathlib import Path

import numpy as np
import pytest

from xmet_wb.core import metrology as m
from xmet_wb.ifu.loader import WorkbookError, _safe_arith, load_workbook
from xmet_wb.ifu.processing import effective_unit, process, strain_spread, target_group
from xmet_wb.ifu.quality import run_checks
from xmet_wb.ifu.report import to_excel, to_html

DEMO = Path(__file__).resolve().parents[1] / "sample_data" / "demo_workbook.xlsx"


# --- metrology ---------------------------------------------------------------

def test_cv_from_sd_ct_reference_values():
    # SD Ct = 0.5, E = 100 %: sigma_ln = 0.5 ln2 = 0.34657; CV = sqrt(exp(0.12011)-1) = 35.73 %
    assert m.cv_from_sd_ct(0.5) == pytest.approx(35.73, abs=0.01)
    assert m.cv_from_sd_ct(0.0) == 0.0
    assert math.isnan(m.cv_from_sd_ct(-1))


def test_cv_and_sd_are_inverse():
    for sd in (0.1, 0.33, 0.8):
        for e in (0.85, 1.0):
            assert m.sd_ct_from_cv(m.cv_from_sd_ct(sd, e), e) == pytest.approx(sd)


def test_lower_efficiency_gives_lower_cv():
    assert m.cv_from_sd_ct(0.5, 0.9) < m.cv_from_sd_ct(0.5, 1.0)


def test_sd_confidence_interval_brackets_estimate():
    lo, hi = m.sd_ct_confidence_interval(0.5, 30)
    assert lo < 0.5 < hi
    assert lo == pytest.approx(0.398, abs=0.002)
    assert hi == pytest.approx(0.672, abs=0.002)
    assert all(math.isnan(x) for x in m.sd_ct_confidence_interval(0.5, 1))


def test_pooled_sd():
    assert m.pooled_sd([0.3, 0.4], [11, 11]) == pytest.approx(math.sqrt((0.09 + 0.16) / 2))


def test_copies_conversion():
    f, _ = m.copies_per_ml_factor("copies/reaction", 200, 100, 10)
    assert f == pytest.approx(50.0)  # (100/10)/(0.2 mL)
    f, why = m.copies_per_ml_factor("TCID50/mL")
    assert f is None and "not convertible" in why


def test_budget():
    assert m.combine(3, 4) == pytest.approx(5)
    assert m.remaining_budget(5, 3) == pytest.approx(4)
    assert math.isnan(m.remaining_budget(5, 6))
    assert m.max_reference_uncertainty(20, 1 / 3)["U_ref_k2"] == pytest.approx(13.333, abs=1e-3)
    assert m.kit_variance_share(10, 20) == pytest.approx(25)


# --- parsing ---------------------------------------------------------------

def test_safe_arith():
    assert _safe_arith("69/0.295") == pytest.approx(233.898, abs=1e-3)
    assert _safe_arith("__import__('os')") is None
    assert _safe_arith("A1*2") is None


def test_unit_resolution_prefers_first_mention():
    assert effective_unit("Other", "A/HK/45/2019; unit FFU/mL", "not comparable with TCID50")[0] == "FFU/mL"
    assert effective_unit("Other", "B/FL/04/06; CEID50/mL")[0] == "CEID50/mL"
    assert effective_unit("TCID50/mL")[0] == "TCID50/mL"


@pytest.mark.parametrize("text,group", [
    ("Influenza A (matrix gene)", "Influenza A"),
    ("Influenza B (NS1 gene)", "Influenza B"),
    ("Influenza A / B (panel-level LoD)", "Influenza A/B"),
    ("Influenza A (H5N1 material)", "Influenza A(H5)"),
    ("MPXV F3L", "Mpox (MPXV)"),
])
def test_target_group(text, group):
    assert target_group(text) == group


# --- end to end on the demo workbook ----------------------------------------

@pytest.fixture(scope="module")
def processed():
    return process(load_workbook(DEMO))


def test_demo_loads(processed):
    assert len(processed.inventory) == 24
    assert processed.lod["lod_value"].gt(0).all()
    assert processed.precision["cv_used"].notna().all()
    assert processed.lod["lod_cpml"].notna().sum() == 4  # copies/reaction rows with volumes


def test_checks_and_exports(processed):
    checks = run_checks(processed)
    assert set(checks["Severity"]) <= {"Error", "Warning", "Info"}
    xlsx = to_excel(processed, checks=checks)
    assert xlsx[:2] == b"PK"
    page = to_html(processed, 20, [("RMP", 6.67), ("Calibrator", 3)], m.remaining_budget(20, 6.67, 3), checks)
    assert page.startswith("<!DOCTYPE html>") and "Key findings" in page


def test_strain_spread(processed):
    sp = strain_spread(processed.lod)
    assert (sp["Fold range"] >= 1).all()


def test_rejects_wrong_file(tmp_path):
    from openpyxl import Workbook
    p = tmp_path / "x.xlsx"
    Workbook().save(p)
    with pytest.raises(WorkbookError):
        load_workbook(p)
