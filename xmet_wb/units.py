"""Module 8 – Nucleic-acid quantity nomenclature and unit conversion (A2.2.4, A2.2.5).

Results for the same material are reported in copies, in mass, in amount of
substance, in genome equivalents, in colony-forming units and in International
Units, and the conversions between them are not all of the same kind. Some are
exact, some rest on a conventional constant, some need a property of the
particular organism, and some are not conversions at all.

This module performs each conversion as an explicit chain of steps and states,
for every step, what it rests on. Nothing that requires a material-specific
factor is converted until that factor is supplied, and infectivity units are
not converted at all.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

MODULE_NAME = "Quantity Converter"

AVOGADRO = 6.02214076e23          # exact, SI definition (mol^-1)

# nominal average molar masses, g/mol per residue
MW_PER_UNIT = {
    "Double-stranded DNA (per base pair)": 650.0,
    "Single-stranded DNA (per nucleotide)": 330.0,
    "RNA (per nucleotide)": 340.0,
}

# unit -> (kind, factor to the kind's base per litre)
# base quantities: "count" (entities/L), "mass" (g/L), "amount" (mol/L)
UNITS: dict[str, tuple[str, float]] = {
    "copies/µL": ("count", 1e6),
    "copies/mL": ("count", 1e3),
    "copies/L": ("count", 1.0),
    "ng/µL": ("mass", 1e-3),            # 1 ng/µL = 1e-9 g / 1e-6 L = 1e-3 g/L
    "pg/µL": ("mass", 1e-6),
    "µg/mL": ("mass", 1e-3),
    "ng/mL": ("mass", 1e-6),
    "fmol/µL": ("amount", 1e-9),        # 1e-15 mol / 1e-6 L
    "pmol/µL": ("amount", 1e-6),
    "nmol/L": ("amount", 1e-9),
    "pmol/L": ("amount", 1e-12),
}
ENTITY_UNITS = {
    "genome equivalents/mL": ("ge", 1e3),
    "CFU/mL": ("cfu", 1e3),
    "IU/mL": ("iu", 1e3),
}
NOT_CONVERTIBLE = {
    "TCID50/mL": "50 % tissue-culture infectious dose",
    "PFU/mL": "plaque-forming units",
    "CEID50/mL": "50 % chicken-embryo infectious dose",
    "FFU/mL": "focus-forming units",
}
ALL_UNITS = list(UNITS) + list(ENTITY_UNITS) + list(NOT_CONVERTIBLE)


class ConversionError(ValueError):
    """Raised when a conversion is impossible or an input it needs is missing."""


@dataclass
class Step:
    description: str
    factor: float
    basis: str          # "exact", "convention", "material-specific", "measured"


@dataclass
class Conversion:
    value: float
    from_unit: str
    to_unit: str
    result: float
    steps: list = field(default_factory=list)

    @property
    def total_factor(self) -> float:
        f = 1.0
        for s in self.steps:
            f *= s.factor
        return f

    def table(self) -> pd.DataFrame:
        return pd.DataFrame([{"Step": s.description, "Factor": s.factor, "Rests on": s.basis}
                             for s in self.steps])

    @property
    def weakest_basis(self) -> str:
        """The least secure thing the whole conversion rests on."""
        order = ["exact", "convention", "measured", "material-specific"]
        present = {b for b in order for s in self.steps if s.basis.startswith(b)}
        for b in reversed(order):
            if b in present:
                return b
        return "exact"


# ---------------------------------------------------------------------------
# Elementary conversions
# ---------------------------------------------------------------------------

def molar_mass(length: float, mw_per_unit: float) -> float:
    """Molar mass of one molecule of the given length, g/mol."""
    if length <= 0 or mw_per_unit <= 0:
        raise ConversionError("Molecule length and molar mass per residue must be positive.")
    return float(length) * float(mw_per_unit)


def copies_per_gram(length: float, mw_per_unit: float) -> float:
    return AVOGADRO / molar_mass(length, mw_per_unit)


def convert(value: float, from_unit: str, to_unit: str, *, length: float | None = None,
            mw_per_unit: float | None = None, copies_per_genome: float | None = None,
            copies_per_cfu: float | None = None, copies_per_iu: float | None = None) -> Conversion:
    """Convert a concentration, recording every step and what it rests on."""
    for u in (from_unit, to_unit):
        if u in NOT_CONVERTIBLE:
            raise ConversionError(
                f"{u} ({NOT_CONVERTIBLE[u]}) measures biological activity, not the number of molecules. "
                "The relation to a copy number depends on the preparation and holds only if that "
                "preparation has been characterised, for example by digital PCR. Report it as it stands.")
    if from_unit not in ALL_UNITS or to_unit not in ALL_UNITS:
        raise ConversionError("Unknown unit.")
    if value is None or not math.isfinite(float(value)):
        raise ConversionError("Enter a finite value.")
    steps: list[Step] = []

    # --- 1. to entities per litre -----------------------------------------
    per_litre, kind = _to_per_litre(float(value), from_unit, steps)
    copies_l = _kind_to_copies(per_litre, kind, steps, length, mw_per_unit, copies_per_genome,
                               copies_per_cfu, copies_per_iu, forward=True)
    # --- 2. from copies per litre to the target ---------------------------
    out_kind = _kind_of(to_unit)
    target = _kind_to_copies(copies_l, out_kind, steps, length, mw_per_unit, copies_per_genome,
                             copies_per_cfu, copies_per_iu, forward=False)
    result = _from_per_litre(target, to_unit, steps)
    return Conversion(float(value), from_unit, to_unit, float(result), steps)


def _kind_of(unit: str) -> str:
    if unit in UNITS:
        return UNITS[unit][0]
    return ENTITY_UNITS[unit][0]


def _to_per_litre(value: float, unit: str, steps: list) -> tuple[float, str]:
    kind, f = (UNITS[unit] if unit in UNITS else ENTITY_UNITS[unit])
    if f != 1.0:
        steps.append(Step(f"{unit} to the same quantity per litre", f, "exact"))
    return value * f, kind


def _from_per_litre(value: float, unit: str, steps: list) -> float:
    kind, f = (UNITS[unit] if unit in UNITS else ENTITY_UNITS[unit])
    if f != 1.0:
        steps.append(Step(f"per litre to {unit}", 1 / f, "exact"))
    return value / f


def _kind_to_copies(value, kind, steps, length, mw, cpg, cpc, cpi, forward: bool):
    """Move between a kind of quantity and a copy number (both per litre)."""
    if kind == "count":
        return value
    if kind == "mass":
        if length is None or mw is None:
            raise ConversionError("A mass needs the molecule length and the molar mass per residue "
                                  "before it can be expressed as a number of copies.")
        f = copies_per_gram(length, mw)
        steps.append(Step(
            f"mass to copies: Avogadro constant / ({length:g} × {mw:g} g/mol)" if forward
            else f"copies to mass: ({length:g} × {mw:g} g/mol) / Avogadro constant",
            f if forward else 1 / f,
            "convention (nominal average molar mass; the true mass depends on base composition)"))
        return value * f if forward else value / f
    if kind == "amount":
        steps.append(Step("amount of substance to copies: Avogadro constant" if forward
                          else "copies to amount of substance: 1 / Avogadro constant",
                          AVOGADRO if forward else 1 / AVOGADRO, "exact"))
        return value * AVOGADRO if forward else value / AVOGADRO
    if kind == "ge":
        if cpg is None:
            raise ConversionError("Genome equivalents need the number of copies of the target per genome.")
        steps.append(Step(f"genome equivalents to copies of the target: × {cpg:g}" if forward
                          else f"copies of the target to genome equivalents: ÷ {cpg:g}",
                          cpg if forward else 1 / cpg,
                          "material-specific (ploidy and the copy number of the target in the genome)"))
        return value * cpg if forward else value / cpg
    if kind == "cfu":
        if cpc is None:
            raise ConversionError("Colony-forming units need the number of genome copies per CFU.")
        steps.append(Step(f"CFU to genome copies: × {cpc:g}" if forward
                          else f"genome copies to CFU: ÷ {cpc:g}", cpc if forward else 1 / cpc,
                          "material-specific (cells per colony, nucleic acid from non-viable cells, "
                          "growth phase)"))
        return value * cpc if forward else value / cpc
    if kind == "iu":
        if cpi is None:
            raise ConversionError("International Units need the copies-per-IU factor of the "
                                  "international standard for this measurand.")
        steps.append(Step(f"IU to copies: × {cpi:g}" if forward else f"copies to IU: ÷ {cpi:g}",
                          cpi if forward else 1 / cpi,
                          "material-specific (defined by a WHO International Standard; it is a unitage, "
                          "not an SI unit, and differs between measurands and between standards)"))
        return value * cpi if forward else value / cpi
    raise ConversionError(f"Unsupported kind of quantity: {kind}")


# ---------------------------------------------------------------------------
# Reaction-level helper
# ---------------------------------------------------------------------------

def per_reaction(conc_per_ul: float, template_ul: float) -> float:
    """Copies in one reaction from copies/µL of template."""
    if template_ul is None or template_ul <= 0:
        raise ConversionError("The template volume must be positive.")
    return float(conc_per_ul) * float(template_ul)


def extraction_chain(conc_per_ul_sample: float, sample_ul: float, elution_ul: float,
                     recovery: float = 1.0) -> dict:
    """Copies through an extraction, with recovery stated rather than assumed."""
    for name, v in (("sample volume", sample_ul), ("elution volume", elution_ul)):
        if v is None or v <= 0:
            raise ConversionError(f"The {name} must be positive.")
    if not 0 < recovery <= 1:
        raise ConversionError("Recovery must be greater than 0 and at most 1.")
    total = float(conc_per_ul_sample) * float(sample_ul)
    recovered = total * recovery
    return {"copies in the sample taken": total, "copies recovered": recovered,
            "copies/µL of eluate": recovered / float(elution_ul), "recovery": recovery}


# ---------------------------------------------------------------------------
# Nomenclature
# ---------------------------------------------------------------------------

KINDS = {
    "Number concentration": ("number of entities per volume", "copies/mL, copies/µL",
                             "The quantity a digital PCR measures directly. Dimension 1 per volume; the "
                             "entity must be named, because 'copies' on its own is not a unit."),
    "Amount-of-substance concentration": ("moles per volume", "fmol/µL, nmol/L",
                                          "The SI quantity. Obtained from a number concentration by the "
                                          "Avogadro constant, which is exact."),
    "Mass concentration": ("mass per volume", "ng/µL, µg/mL",
                           "Depends on the length and base composition of the molecule; a nominal average "
                           "molar mass is a convention, not a property of the sample."),
    "Arbitrary unit concentration": ("International Units per volume", "IU/mL",
                                     "Traceable to a WHO International Standard rather than to the SI. "
                                     "Values are comparable only between procedures calibrated against the "
                                     "same standard, and the relation to a copy number is material-specific."),
    "Catalytic / infectivity": ("biological activity per volume", "TCID50/mL, PFU/mL, CFU/mL",
                                "Counts what grows or infects, not what is present. No general relation to "
                                "a number of molecules exists."),
}


def measurand_name(system: str, component: str, kind: str, unit: str = "") -> str:
    """Compose a measurand name in the system–component–kind form (IUPAC/IFCC)."""
    parts = [p.strip() for p in (system, component, kind) if p and p.strip()]
    if len(parts) < 3:
        raise ConversionError("A measurand name needs the system, the component and the kind of quantity.")
    name = f"{parts[0]}—{parts[1]}; {parts[2]}"
    return f"{name} = ? {unit.strip()}" if unit.strip() else name


def nomenclature_table() -> pd.DataFrame:
    return pd.DataFrame([{"Kind of quantity": k, "Measures": v[0], "Typical unit": v[1], "Note": v[2]}
                         for k, v in KINDS.items()])


def unit_reference() -> pd.DataFrame:
    rows = []
    for u, (kind, _) in UNITS.items():
        need = {"count": "–", "mass": "molecule length and molar mass per residue",
                "amount": "–"}[kind]
        rows.append({"Unit": u, "Kind of quantity": kind, "Needs": need,
                     "Conversion to copies": "exact" if kind != "mass" else "convention"})
    for u, (kind, _) in ENTITY_UNITS.items():
        need = {"ge": "copies of the target per genome", "cfu": "genome copies per CFU",
                "iu": "copies per IU of the international standard"}[kind]
        rows.append({"Unit": u, "Kind of quantity": kind, "Needs": need,
                     "Conversion to copies": "material-specific"})
    for u, what in NOT_CONVERTIBLE.items():
        rows.append({"Unit": u, "Kind of quantity": "infectivity", "Needs": what,
                     "Conversion to copies": "not available"})
    return pd.DataFrame(rows)
