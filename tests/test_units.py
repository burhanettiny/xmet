import math

import pytest

from xmet_wb import units as un


def test_avogadro_and_molar_mass():
    assert un.AVOGADRO == 6.02214076e23
    assert un.molar_mass(150, 650) == pytest.approx(97500)
    with pytest.raises(un.ConversionError):
        un.molar_mass(0, 650)


def test_mass_to_copies_hand_calculation():
    # 1 ng/uL of a 150 bp duplex: 1e-9 g / 97500 g/mol * N_A
    c = un.convert(1.0, "ng/µL", "copies/µL", length=150, mw_per_unit=650)
    expected = 1e-9 / (150 * 650) * un.AVOGADRO
    assert c.result == pytest.approx(expected, rel=1e-9)


def test_copies_to_amount_is_exact_and_uses_avogadro():
    c = un.convert(1e6, "copies/mL", "fmol/µL")
    assert c.result == pytest.approx(1e9 / un.AVOGADRO / 1e-9, rel=1e-9)
    assert c.weakest_basis == "exact"


def test_round_trip_returns_the_original_value():
    for a, b, kw in [("copies/µL", "ng/µL", dict(length=5000, mw_per_unit=650)),
                     ("copies/mL", "nmol/L", {}),
                     ("IU/mL", "copies/mL", dict(copies_per_iu=5.2)),
                     ("genome equivalents/mL", "copies/mL", dict(copies_per_genome=2))]:
        there = un.convert(1234.0, a, b, **kw)
        back = un.convert(there.result, b, a, **kw)
        assert back.result == pytest.approx(1234.0, rel=1e-9)


def test_mass_conversion_is_flagged_as_a_convention():
    c = un.convert(1000, "copies/µL", "ng/µL", length=5000, mw_per_unit=650)
    assert c.weakest_basis == "convention"
    assert any(s.basis.startswith("convention") for s in c.steps)


def test_entity_conversions_are_flagged_as_material_specific():
    for kw, a in [(dict(copies_per_genome=1), "genome equivalents/mL"),
                  (dict(copies_per_cfu=4), "CFU/mL"), (dict(copies_per_iu=5), "IU/mL")]:
        c = un.convert(10, a, "copies/mL", **kw)
        assert c.weakest_basis == "material-specific"


def test_infectivity_units_are_refused_in_either_direction():
    for a, b in [("TCID50/mL", "copies/mL"), ("copies/mL", "PFU/mL"), ("CEID50/mL", "ng/µL")]:
        with pytest.raises(un.ConversionError) as e:
            un.convert(10, a, b)
        assert "activity" in str(e.value)


def test_missing_factors_are_reported_rather_than_assumed():
    with pytest.raises(un.ConversionError, match="length"):
        un.convert(1.0, "ng/µL", "copies/µL")
    with pytest.raises(un.ConversionError, match="per genome"):
        un.convert(1.0, "genome equivalents/mL", "copies/mL")
    with pytest.raises(un.ConversionError, match="per CFU"):
        un.convert(1.0, "CFU/mL", "copies/mL")
    with pytest.raises(un.ConversionError, match="IU"):
        un.convert(1.0, "IU/mL", "copies/mL")


def test_volume_scaling_between_copy_units():
    assert un.convert(1.0, "copies/µL", "copies/mL").result == pytest.approx(1000.0)
    assert un.convert(1.0, "copies/mL", "copies/L").result == pytest.approx(1000.0)


def test_genome_equivalents_with_multicopy_target():
    # a target present twice per genome gives two copies per genome equivalent
    c = un.convert(100, "genome equivalents/mL", "copies/mL", copies_per_genome=2)
    assert c.result == pytest.approx(200)


def test_per_reaction_and_extraction_chain():
    assert un.per_reaction(50, 5) == pytest.approx(250)
    out = un.extraction_chain(100, 200, 60, 0.8)
    assert out["copies in the sample taken"] == pytest.approx(20000)
    assert out["copies/µL of eluate"] == pytest.approx(16000 / 60)
    with pytest.raises(un.ConversionError):
        un.extraction_chain(100, 0, 60)
    with pytest.raises(un.ConversionError):
        un.extraction_chain(100, 200, 60, recovery=1.5)


def test_measurand_name_requires_all_three_parts():
    assert un.measurand_name("Plasma", "HIV-1 RNA", "number concentration", "copies/mL") == \
        "Plasma—HIV-1 RNA; number concentration = ? copies/mL"
    with pytest.raises(un.ConversionError):
        un.measurand_name("Plasma", "", "number concentration")


def test_reference_tables_cover_every_unit():
    ref = un.unit_reference()
    assert set(ref["Unit"]) == set(un.ALL_UNITS)
    assert len(un.nomenclature_table()) == len(un.KINDS)
