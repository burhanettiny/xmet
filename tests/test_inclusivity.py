"""Tests for module 6. Sequences here are constructed inside the tests; the
application itself ships no sequences."""
import numpy as np
import pandas as pd
import pytest

from xmet_wb import inclusivity as inc

FWD = "GGTCAATTCCGGATACTTAGC"          # 21 nt
REV_BINDING = "GCATTAGCCATTGACCTAGG"   # 20 nt, as it appears on the plus strand
FLANK = "ACGT" * 10


def target(fwd=FWD, rev=REV_BINDING, spacer="TTTT"):
    return FLANK + fwd + spacer + rev + FLANK


def oligo_table():
    return inc.parse_oligos(pd.DataFrame({
        "assay": ["A", "A", "A"],
        "name": ["A-F", "A-R", "A-P"],
        "role": ["forward", "reverse", "probe"],
        "sequence": [FWD, inc.revcomp(REV_BINDING), "CCGGATACTTAGCTTTTGCA"],
    }))


# --- parsing ---------------------------------------------------------------

def test_parse_fasta_and_cleanup():
    d = inc.parse_fasta(">s1 desc\nacgt\nACGU\n\n>s2\nAAAA\n")
    assert d == {"s1 desc": "ACGTACGT", "s2": "AAAA"}


def test_parse_fasta_rejects_empty_and_bad_characters():
    with pytest.raises(inc.SequenceError):
        inc.parse_fasta("no headers here")
    with pytest.raises(inc.SequenceError):
        inc.parse_fasta(">x\nACGTZZZ\n")


def test_duplicate_headers_are_kept_apart():
    d = inc.parse_fasta(">x\nAAAA\n>x\nCCCC\n")
    assert len(d) == 2


def test_parse_oligos_normalises_roles_and_validates():
    o = oligo_table()
    assert list(o["role"]) == ["forward primer", "reverse primer", "probe"]
    with pytest.raises(inc.SequenceError):
        inc.parse_oligos(pd.DataFrame({"assay": ["A"], "name": ["x"], "sequence": ["ACGTACGTAC"]}))
    with pytest.raises(inc.SequenceError):
        inc.parse_oligos(pd.DataFrame({"assay": ["A"], "name": ["x"], "role": ["sense"],
                                       "sequence": ["ACGTACGTAC"]}))
    with pytest.raises(inc.SequenceError):
        inc.parse_oligos(pd.DataFrame({"assay": ["A"], "name": ["x"], "role": ["probe"], "sequence": ["ACG"]}))


def test_revcomp_is_an_involution():
    assert inc.revcomp(inc.revcomp(FWD)) == FWD
    assert inc.revcomp("ACGTRY") == "RYACGT"


# --- matching --------------------------------------------------------------

def test_perfect_match_position_and_strand():
    h = inc.find_oligo(FWD, target())
    assert h.found and h.mismatches == 0 and h.strand == "+" and h.start == len(FLANK)
    hr = inc.find_oligo(inc.revcomp(REV_BINDING), target())
    assert hr.found and hr.mismatches == 0 and hr.strand == "-"
    assert hr.start == len(FLANK) + len(FWD) + 4


def test_single_mismatch_position_is_reported_from_the_5_prime_end():
    t = target(fwd=FWD[:-1] + "A")            # last base of the primer differs
    h = inc.find_oligo(FWD, t)
    assert h.mismatches == 1 and h.positions == (len(FWD),)
    t2 = target(fwd="A" + FWD[1:])            # first base differs
    assert inc.find_oligo(FWD, t2).positions == (1,)


def test_iupac_degenerate_oligo_matches_both_bases():
    degen = "R" + FWD[1:]                     # R = A or G; target has G
    assert inc.find_oligo(degen, target()).mismatches == 0


def test_target_ambiguity_counts_as_ambiguous_not_mismatch():
    t = target(fwd="N" + FWD[1:])
    h = inc.find_oligo(FWD, t)
    assert h.mismatches == 0 and h.ambiguous == 0
    t2 = target(fwd="Y" + FWD[1:])            # Y = C or T, oligo has G -> mismatch, ambiguous
    h2 = inc.find_oligo(FWD, t2)
    assert h2.mismatches == 1 and h2.ambiguous == 1


def test_not_found_above_the_mismatch_limit():
    h = inc.find_oligo("A" * 20, target(), max_mismatches=2)
    assert not h.found


def test_classification_by_distance_from_three_prime_end():
    L = len(FWD)
    assert inc.classify(inc.Hit("+", 0, 0, 0, (), True), L, "forward primer") == "Perfect match"
    assert inc.classify(inc.Hit("+", 0, 1, 0, (L,), True), L, "forward primer") == "3'-terminal mismatch"
    assert inc.classify(inc.Hit("+", 0, 1, 0, (L - 2,), True), L, "forward primer") == "Mismatch in the last 5 nt"
    assert inc.classify(inc.Hit("+", 0, 1, 0, (2,), True), L, "forward primer") == "Mismatch away from the 3' end"
    assert inc.classify(inc.Hit("+", 0, 1, 0, (2,), True), L, "probe") == "Mismatch present"


# --- roll-up ---------------------------------------------------------------

def test_amplicon_length_and_worst_category():
    seqs = {"ref": target(), "var": target(fwd=FWD[:-1] + "A")}
    res = inc.analyse(oligo_table(), seqs)
    roll = inc.assay_rollup(res, seqs).set_index("Sequence")
    assert roll.loc["ref", "Worst category"] == "Perfect match"
    assert roll.loc["var", "Worst category"] == "3'-terminal mismatch"
    expected = len(FWD) + 4 + len(REV_BINDING)
    assert roll.loc["ref", "Amplicon length (nt)"] == expected


def test_inclusivity_share():
    seqs = {"ref": target(), "var": target(fwd=FWD[:-1] + "A")}
    roll = inc.assay_rollup(inc.analyse(oligo_table(), seqs), seqs)
    row = inc.inclusivity(roll).iloc[0]
    assert row["Sequences tested"] == 2
    assert row["Within the chosen rule (%)"] == pytest.approx(50.0)


def test_position_profile_counts_each_sequence_once():
    seqs = {"a": target(fwd=FWD[:-1] + "A"), "b": target(fwd=FWD[:-1] + "A"), "c": target()}
    res = inc.analyse(oligo_table(), seqs)
    prof = inc.position_profile(res, "A-F")
    assert prof.loc[prof["Position (5'->3')"] == len(FWD), "Sequences with a mismatch"].iloc[0] == 2
    assert prof["Sequences with a mismatch"].sum() == 2


# --- consequence -----------------------------------------------------------

def test_apparent_loss_factor():
    out = inc.apparent_loss(3, 1.0)
    assert out["factor"] == pytest.approx(8.0)
    assert out["underestimate_percent"] == pytest.approx(87.5)
    assert inc.apparent_loss(0, 1.0)["factor"] == pytest.approx(1.0)
    assert inc.apparent_loss(1, 0.9)["factor"] == pytest.approx(1.9)


def test_template_is_a_workbook_without_sequences():
    import openpyxl, io
    wb = openpyxl.load_workbook(io.BytesIO(inc.oligo_template()))
    ws = wb["Oligos"]
    assert [ws.cell(4, j).value for j in range(1, 5)] == ["assay", "name", "role", "sequence"]
    assert all(ws.cell(r, 4).value is None for r in range(5, 20))
