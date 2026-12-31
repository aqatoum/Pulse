"""Ten labelled SYNTHETIC test scenarios for PULSE X ("does it behave correctly in every case?").

Each scenario is the same imaginary laboratory: individual Hb results of children aged
5–11, 104 weeks. Weeks 1–52 are the reference period. What happens afterwards differs.
With the same ``draw`` every scenario uses the same random results, so the ONLY difference
between two scenarios is the change that was added.

The shapes follow evaluation studies in the same field (full list in docs/METHODS.md, 14):
no change (false alarms) and artificial changes of known size, in both directions, long
and short, abrupt and gradual, with seasonality. Sizes are ours, in units of the usual
week-to-week SD of the mean (SD_WEEK). All means are illustrative, not population estimates.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .synthetic import ORIGIN, SEED

WEEKS, REFERENCE, ONSET = 104, 52, 65        # change starts in week 65 (13th monitored week)
START = "2024-01-01"
ONSET_DATE = (pd.Timestamp(START) + pd.Timedelta(weeks=ONSET - 1)).date().isoformat()
MEAN, SD_PERSON, TAU, PER_WEEK = 12.8, 1.1, 0.05, 60     # g/dL
SD_WEEK = math.sqrt(SD_PERSON ** 2 / PER_WEEK + TAU ** 2)  # about 0.15 g/dL

# key: (Arabic name, what was added, what a good tool should do, real change?, direction)
SCENARIOS = {
    "stable": ("مستقرة", "لم يُضَف أي تغيّر.", "ألا يظهر تنبيه", False, 0),
    "small_drop": ("انخفاض صغير مستمر", "انخفض المتوسط قليلًا من الأسبوع 65 وبقي منخفضًا.",
                   "أن يظهر تنبيه انخفاض", True, -1),
    "large_drop": ("انخفاض كبير مستمر", "انخفض المتوسط بوضوح من الأسبوع 65 وبقي منخفضًا.",
                   "أن يظهر تنبيه انخفاض بسرعة", True, -1),
    "rise": ("ارتفاع مستمر", "ارتفع المتوسط بوضوح من الأسبوع 65 وبقي مرتفعًا.",
             "أن يظهر تنبيه ارتفاع", True, 1),
    "gradual": ("انخفاض تدريجي", "بدأ المتوسط ينخفض ببطء من الأسبوع 65 على مدى نصف سنة.",
                "أن يظهر تنبيه انخفاض، ولو متأخرًا", True, -1),
    "temporary": ("انخفاض مؤقت", "انخفض المتوسط ثمانية أسابيع ثم عاد إلى المعتاد.",
                  "أن يظهر تنبيه خلال الأسابيع الثمانية", True, -1),
    "one_week": ("أسبوع واحد شاذ", "انخفض أسبوع واحد فقط انخفاضًا شديدًا.",
                 "أن يظهر تنبيه في ذلك الأسبوع", True, -1),
    "missing": ("بيانات ناقصة", "انخفاض صغير مستمر، مع فقدان 20 أسبوعًا من 104.",
                "أن يظهر تنبيه انخفاض رغم النقص", True, -1),
    "season": ("تغيّر موسمي", "يرتفع المتوسط وينخفض مع فصول السنة، ولا يوجد حدث غير معتاد.",
               "ألا يظهر تنبيه", False, 0),
    "low_start": ("منخفضة من البداية", "المتوسط منخفض منذ أول أسبوع ولم يتغيّر بعدها.",
                  "ألا يظهر تنبيه تغيّر، وأن يُذكر أن المستوى يُقرأ منفصلًا", False, 0),
}
LOW_START_MEAN = 11.6
WINDOW = {"temporary": 8, "one_week": 1}     # weeks in which an alarm is in time; else no limit


def effect(key: str) -> np.ndarray:
    """Change added to the mean of each week, in units of SD_WEEK (week 1 first)."""
    w = np.arange(1, WEEKS + 1)
    after = w >= ONSET
    if key in ("small_drop", "missing"):
        return np.where(after, -1.0, 0.0)
    if key == "large_drop":
        return np.where(after, -2.0, 0.0)
    if key == "rise":
        return np.where(after, 2.0, 0.0)
    if key == "gradual":
        return -2.0 * np.clip((w - ONSET + 1) / 26, 0, 1)
    if key == "temporary":
        return np.where(after & (w < ONSET + 8), -2.0, 0.0)
    if key == "one_week":
        return np.where(w == ONSET, -4.0, 0.0)
    if key == "season":
        return np.sin(2 * np.pi * (w - 1) / 52)
    if key in ("stable", "low_start"):
        return np.zeros(WEEKS)
    raise KeyError(key)


def _draw(key: str, seed: int):
    """Week number and Hb value (g/dL, one decimal as laboratories report) of every test."""
    rng = np.random.default_rng(seed)
    n = np.maximum(rng.poisson(PER_WEEK, WEEKS), 1).astype(np.intp)   # 32-bit in the browser
    week_noise = rng.normal(0, TAU, WEEKS)
    week = np.repeat(np.arange(1, WEEKS + 1), n)
    person = rng.normal(0, SD_PERSON, week.size)
    lost = np.isin(np.arange(WEEKS), rng.choice(WEEKS, 20, replace=False))   # about one fifth
    mean = (LOW_START_MEAN if key == "low_start" else MEAN) + week_noise + effect(key) * SD_WEEK
    hb = np.round(mean[week - 1] + person, 1)
    keep = ~lost[week - 1] if key == "missing" else np.ones(week.size, bool)
    return rng, week, hb, keep


def weekly_means(key: str, seed: int) -> np.ndarray:
    """Weekly mean Hb; NaN = no data. Equals what the pipeline computes from the file."""
    _, week, hb, keep = _draw(key, seed)
    n = np.bincount(week[keep], minlength=WEEKS + 1)[1:]
    total = np.bincount(week[keep], weights=hb[keep], minlength=WEEKS + 1)[1:]
    return np.divide(total, n, out=np.full(WEEKS, np.nan), where=n > 0)


def records(key: str, draw: int = 1) -> pd.DataFrame:
    """One row per synthetic test. draw = 1 is the project seed; 2, 3, … are new samples."""
    if key not in SCENARIOS:
        raise KeyError(key)
    rng, week, hb, keep = _draw(key, SEED + draw - 1)
    day = rng.integers(0, 7, week.size)
    date = pd.Timestamp(START) + pd.to_timedelta((week - 1) * 7 + day, unit="D")
    changed = (effect(key) != 0) if SCENARIOS[key][3] else np.zeros(WEEKS, bool)
    df = pd.DataFrame({
        "test_date": date.strftime("%Y-%m-%d"), "test_name": "Hb", "hb_value": hb,
        "unit": "g/dL", "age_years": rng.integers(5, 12, week.size),
        "sex": np.where(rng.random(week.size) < 0.5, "F", "M"),
        "true_shift": changed[week - 1].astype(int), "data_origin": ORIGIN})
    return df[keep].sort_values("test_date", kind="stable").reset_index(drop=True)
