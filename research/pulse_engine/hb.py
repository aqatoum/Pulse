"""Hemoglobin (Hb) specifics: units, WHO 2024 age groups and anaemia cutoffs.

Two concepts are kept strictly separate in PULSE X:

A. Clinical reference cutoffs (this module). Used only to DESCRIBE how many
   records fall below the WHO population cutoff for their group. They never
   enter the statistical baseline or the detectors.
B. Statistical baseline (baseline.py). Estimated from the dataset's own stable
   calibration period and used by EWMA / CUSUM.

Source of every cutoff below:
    World Health Organization. Guideline on haemoglobin cutoffs to define
    anaemia in individuals and populations. Geneva: WHO; 2024.
    ISBN 978-92-4-008854-2. https://www.who.int/publications/i/item/9789240088542
    Table 2 (anaemia cutoffs, g/L, "based on the 5th percentile") and Table 3
    (severity). The guideline gives no cutoff below 6 months or above 65 years.
    It also recommends altitude and smoking adjustments; PULSE X does NOT apply
    them (no such data), which is a documented limitation.
"""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

WHO_SOURCE = {
    "title": "Guideline on haemoglobin cutoffs to define anaemia in individuals and populations",
    "publisher": "World Health Organization",
    "year": 2024,
    "isbn": "978-92-4-008854-2",
    "url": "https://www.who.int/publications/i/item/9789240088542",
    "tables": "Table 2 (cutoffs), Table 3 (severity)",
}

# ---------------------------------------------------------------- units
# Canonical unit inside the engine: g/L (the unit WHO uses).
# mmol/L exists in two forms that differ by a factor of 4: amount of haem iron / single
# chains, "Hb(Fe)" (16 114.5 g/mol, the usual laboratory form, about 7-12 in adults), and
# amount of whole molecules, "Hb4" (64 458 g/mol, about 2-3). Molar masses: BIPM CCQM-P201
# report. The two forms are confused in print (Lodemann et al. 2010, Ann Hematol 89:209),
# so the file or the user must say which one is meant.
MMOL_FE, MMOL_HB4 = "mmol/L (Fe)", "mmol/L (Hb4)"
UNIT_FACTORS_TO_G_L = {"g/l": 1.0, "g/dl": 10.0, "mmol/l (fe)": 16.1145, "mmol/l (hb4)": 64.458}
UNIT_ALIASES = {
    "g/l": "g/L", "gl": "g/L", "g per l": "g/L", "غ/ل": "g/L", "غم/لتر": "g/L",
    "g/dl": "g/dL", "gdl": "g/dL", "g%": "g/dL", "g/100ml": "g/dL", "غ/دل": "g/dL",
    "غم/دسل": "g/dL", "gm/dl": "g/dL", "gm/l": "g/L", "غم/دل": "g/dL", "غم/ل": "g/L",
    "غرام/لتر": "g/L", "غرام/ديسيلتر": "g/dL",
    "mmol/l": "mmol/L", "mmoll": "mmol/L", "مليمول/لتر": "mmol/L",      # form not stated
    "mmol/l(fe)": MMOL_FE, "mmol/lfe": MMOL_FE, "mmol/lhb(fe)": MMOL_FE,
    "mmol/l(hb4)": MMOL_HB4, "mmol/lhb4": MMOL_HB4,
}
SUPPORTED_UNITS = ("g/dL", "g/L", MMOL_FE, MMOL_HB4)


_LATIN = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")


def latin(v):
    """Arabic digits and decimal mark -> Latin ("١٣٫٥" -> "13.5"). Other values unchanged."""
    return v.translate(_LATIN) if isinstance(v, str) else v


def normalise_unit(raw) -> str | None:
    """Return the unit name, or None when it is missing or not supported.

    A plain "mmol/L" stays "mmol/L": its form (Fe or Hb4) must still be chosen.
    """
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return None
    key = re.sub(r"\s+", "", str(raw).strip().lower())
    return UNIT_ALIASES.get(key)


def convert(values, from_unit: str, to_unit: str):
    """Convert Hb concentration between supported units (1 g/dL = 10 g/L)."""
    f = UNIT_FACTORS_TO_G_L[from_unit.lower()] / UNIT_FACTORS_TO_G_L[to_unit.lower()]
    return np.asarray(values, dtype=float) * f


def magnitude_mismatch(values_g_l, declared_unit: str):
    """Flag values whose size suggests the other unit (a factor-10 slip).

    Data-quality heuristic, not a clinical range: in g/L a whole-blood Hb below
    30 looks like a g/dL number; in g/dL a value above 30 looks like g/L.
    Applied to the value AS WRITTEN in the file.
    """
    v = np.asarray(values_g_l, dtype=float)
    as_written = v / UNIT_FACTORS_TO_G_L[declared_unit.lower()]
    if declared_unit == MMOL_FE:
        return (as_written < 1.5) | (as_written > 18)
    if declared_unit == MMOL_HB4:
        return as_written > 5
    if declared_unit == "g/L":
        return as_written < 30
    return as_written > 30


# ---------------------------------------------------------------- age groups
# key, English label, Arabic label, WHO cutoff (g/L) or None
AGE_GROUPS = [
    ("u6m", "Under 6 months", "أقل من 6 أشهر", None),
    ("m6_23", "6–23 months", "6–23 شهرًا", 105),
    ("m24_59", "24–59 months", "24–59 شهرًا", 110),
    ("y5_11", "5–11 years", "5–11 سنة", 115),
    ("y12_14", "12–14 years", "12–14 سنة", 120),
    ("y15_65_f", "15–65 years, women", "15–65 سنة، إناث", 120),
    ("y15_65_m", "15–65 years, men", "15–65 سنة، ذكور", 130),
    ("y15_65_u", "15–65 years, sex not recorded", "15–65 سنة، الجنس غير مسجل", None),
    ("y65p", "Over 65 years", "أكثر من 65 سنة", None),
    ("unknown", "Age not usable", "العمر غير صالح", None),
]
GROUP_LABELS = {k: (en, ar) for k, en, ar, _ in AGE_GROUPS}
GROUP_ORDER = [k for k, *_ in AGE_GROUPS]
PREGNANCY_CUTOFF = {1: 110, 2: 105, 3: 110}   # WHO 2024 Table 2, by trimester

_SEX = {"m": "M", "male": "M", "man": "M", "boy": "M", "ذكر": "M", "1": "M",
        "f": "F", "female": "F", "woman": "F", "girl": "F", "أنثى": "F", "انثى": "F", "2": "F"}


def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def normalise_sex(raw) -> str | None:
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return None
    return _SEX.get(str(raw).strip().lower())


def normalise_pregnancy(raw):
    """Return 0 (not pregnant), 1/2/3 (trimester), 'unknown_trimester', or None."""
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return None
    s = str(raw).strip().lower()
    if s in ("0", "no", "n", "false", "not pregnant", "لا"):
        return 0
    m = re.fullmatch(r"(?:t|trimester\s*)?([123])(?:\.0)?", s)
    if m:
        return int(m.group(1))
    if s in ("yes", "y", "true", "pregnant", "نعم"):
        return "unknown_trimester"
    return None


def age_in_months(age, unit: str = "years"):
    """Convert ages to months. Whole-year ages are kept as whole years (see classify)."""
    a = pd.to_numeric(pd.Series(age), errors="coerce").to_numpy(float)
    return a if unit == "months" else a * 12.0


def classify_age(age, sex, unit: str = "years") -> np.ndarray:
    """Assign WHO 2024 age groups.

    Ages in YEARS are treated as completed years (age 1 = 12–23 months), so
    age 0 cannot be placed (it mixes under-6 and 6–11 months) and goes to
    'unknown'. Ages in MONTHS are exact. Boundaries: 6–23 months, 24–59 months,
    5–11 years, 12–14 years, 15–65 years (65 included), over 65.
    """
    a = pd.to_numeric(pd.Series(age), errors="coerce").to_numpy(float)
    sex = list(sex) if sex is not None else [None] * len(a)
    out = []
    for i, v in enumerate(a):
        if not np.isfinite(v) or v < 0 or v > 130 * (12 if unit == "months" else 1):
            out.append("unknown")
            continue
        if unit == "months":
            months = v
            years = math.floor(v / 12)
            if months < 6:
                out.append("u6m"); continue
            if months < 24:
                out.append("m6_23"); continue
            if months < 60:
                out.append("m24_59"); continue
        else:
            years = math.floor(v)
            if years == 0:
                out.append("unknown"); continue       # cannot tell <6 from 6–11 months
            if years == 1:
                out.append("m6_23"); continue
            if years <= 4:
                out.append("m24_59"); continue
        if years <= 11:
            out.append("y5_11")
        elif years <= 14:
            out.append("y12_14")
        elif years <= 65:
            s = sex[i]
            out.append("y15_65_f" if s == "F" else "y15_65_m" if s == "M" else "y15_65_u")
        else:
            out.append("y65p")
    return np.array(out, dtype=object)


def who_cutoff(group: str, sex, pregnancy, pregnancy_policy: str = "do_not_classify"):
    """WHO 2024 cutoff (g/L) for one record, or (None, reason).

    pregnancy_policy applies to females aged 12–65 whose pregnancy status is not
    recorded: 'do_not_classify' (default) or 'assume_not_pregnant'.
    """
    sex = None if _missing(sex) else sex
    pregnancy = None if _missing(pregnancy) else pregnancy
    base = {k: c for k, _, _, c in AGE_GROUPS}[group]
    if group == "y15_65_u":
        return None, "sex not recorded"
    if group in ("y12_14", "y15_65_f", "y15_65_m"):
        if sex is None:
            return None, "sex not recorded"
        if sex == "F":
            if pregnancy in (1, 2, 3):
                return PREGNANCY_CUTOFF[pregnancy], None
            if pregnancy == "unknown_trimester":
                return None, "pregnant, trimester not recorded"
            if pregnancy is None and pregnancy_policy != "assume_not_pregnant":
                return None, "pregnancy status not recorded"
    if base is None:
        return None, "no WHO cutoff for this age group"
    return base, None


def reference_summary(groups, sexes, pregnancies, hb_g_l,
                      pregnancy_policy: str = "do_not_classify") -> dict:
    """Count records below the WHO cutoff per age group (descriptive only)."""
    rows = {}
    for g, s, p, v in zip(groups, sexes, pregnancies, hb_g_l):
        r = rows.setdefault(g, {"n": 0, "classified": 0, "below": 0, "reasons": {}})
        r["n"] += 1
        cut, reason = who_cutoff(g, s, p, pregnancy_policy)
        if cut is None:
            r["reasons"][reason] = r["reasons"].get(reason, 0) + 1
            continue
        r["classified"] += 1
        r["below"] += int(v < cut)
    out = []
    for g in GROUP_ORDER:
        if g not in rows:
            continue
        r = rows[g]
        out.append({"group": g, "label_en": GROUP_LABELS[g][0], "label_ar": GROUP_LABELS[g][1],
                    "who_cutoff_g_l": {k: c for k, _, _, c in AGE_GROUPS}[g],
                    "n": r["n"], "classified": r["classified"], "below_cutoff": r["below"],
                    "share_below": (r["below"] / r["classified"]) if r["classified"] else None,
                    "not_classified": r["n"] - r["classified"], "reasons": r["reasons"]})
    return {"source": WHO_SOURCE, "pregnancy_policy": pregnancy_policy, "groups": out}
