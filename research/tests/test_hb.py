"""Units, WHO 2024 age groups and cutoffs (expected answers taken from WHO Table 2)."""
import numpy as np
import pytest

from pulse_engine.hb import (classify_age, convert, magnitude_mismatch, normalise_pregnancy,
                             normalise_sex, normalise_unit, reference_summary, who_cutoff)


def test_unit_conversion():
    assert convert([13.5], "g/dL", "g/L")[0] == pytest.approx(135)
    assert convert([120], "g/L", "g/dL")[0] == pytest.approx(12.0)
    assert convert([12.0], "g/dL", "g/dL")[0] == 12.0
    # unitslab.com/node/7: g/dL = mmol/L x 1.6115 for the monomer; the tetramer is 4 times that
    assert convert([8.0], "mmol/L (Fe)", "g/dL")[0] == pytest.approx(8 * 1.6115, abs=0.001)
    assert convert([2.0], "mmol/L (Hb4)", "g/dL")[0] == pytest.approx(2 * 6.4458, abs=0.001)


@pytest.mark.parametrize("raw,expected", [("g/dL", "g/dL"), (" G/DL ", "g/dL"), ("g/100mL", "g/dL"),
                                          ("g/L", "g/L"), ("gl", "g/L"), ("mmol/L", "mmol/L"), ("mmol/L (Fe)", "mmol/L (Fe)"), ("mg/dL", None),
                                          (None, None), (float("nan"), None)])
def test_normalise_unit(raw, expected):
    assert normalise_unit(raw) == expected


def test_magnitude_mismatch():
    # values are given in g/L internally; 135 g/dL as written = 1350 g/L
    assert magnitude_mismatch(np.array([1350.0, 135.0]), "g/dL").tolist() == [True, False]
    assert magnitude_mismatch(np.array([13.5, 135.0]), "g/L").tolist() == [True, False]


@pytest.mark.parametrize("age,sex,expected", [
    (0, "M", "unknown"), (1, "M", "m6_23"), (2, "F", "m24_59"), (4, "F", "m24_59"),
    (5, "M", "y5_11"), (11, "M", "y5_11"), (12, "F", "y12_14"), (14, "M", "y12_14"),
    (15, "F", "y15_65_f"), (15, "M", "y15_65_m"), (40, None, "y15_65_u"), (65, "M", "y15_65_m"),
    (66, "F", "y65p"), (-1, "F", "unknown"), (200, "M", "unknown"), (float("nan"), "M", "unknown"),
    (14.9, "M", "y12_14"),
])
def test_classify_age_years(age, sex, expected):
    assert classify_age([age], [sex], "years")[0] == expected


@pytest.mark.parametrize("months,expected", [(0, "u6m"), (5.9, "u6m"), (6, "m6_23"), (23, "m6_23"),
                                             (24, "m24_59"), (59, "m24_59"), (60, "y5_11")])
def test_classify_age_months(months, expected):
    assert classify_age([months], ["F"], "months")[0] == expected


@pytest.mark.parametrize("group,sex,preg,expected", [
    ("m6_23", "M", None, 105), ("m24_59", "F", None, 110), ("y5_11", "M", None, 115),
    ("y12_14", "M", None, 120), ("y15_65_m", "M", None, 130), ("y15_65_f", "F", 0, 120),
    ("y15_65_f", "F", 1, 110), ("y15_65_f", "F", 2, 105), ("y15_65_f", "F", 3, 110),
    ("y15_65_f", "F", None, None), ("y15_65_f", "F", "unknown_trimester", None),
    ("y15_65_u", None, None, None), ("y65p", "M", None, None), ("u6m", "F", None, None),
    ("y12_14", None, None, None),
])
def test_who_cutoffs(group, sex, preg, expected):
    assert who_cutoff(group, sex, preg)[0] == expected


def test_pregnancy_policy_assume():
    assert who_cutoff("y15_65_f", "F", None, "assume_not_pregnant")[0] == 120
    assert who_cutoff("y15_65_f", "F", float("nan"))[0] is None


def test_normalisers():
    assert normalise_sex("ذكر") == "M" and normalise_sex("female") == "F" and normalise_sex("X") is None
    assert normalise_pregnancy("0") == 0 and normalise_pregnancy("T2") == 2
    assert normalise_pregnancy("yes") == "unknown_trimester" and normalise_pregnancy("maybe") is None


def test_reference_summary_counts():
    s = reference_summary(["y15_65_m", "y15_65_m", "y15_65_f", "y65p"], ["M", "M", "F", "F"],
                          [None, None, None, None], [125.0, 140.0, 110.0, 100.0])
    g = {r["group"]: r for r in s["groups"]}
    assert g["y15_65_m"]["below_cutoff"] == 1 and g["y15_65_m"]["share_below"] == 0.5
    assert g["y15_65_f"]["classified"] == 0          # pregnancy not recorded
    assert g["y65p"]["classified"] == 0              # no WHO cutoff above 65
