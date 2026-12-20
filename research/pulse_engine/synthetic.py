"""Labelled SYNTHETIC haemoglobin (Hb) example data.

Everything here is generated from a fixed random seed. None of it comes from
real people or laboratories. Numbers are chosen to look plausible for a
weekly mean, not to represent any population or clinical threshold.

Weekly aggregated model (one row per week):
    n_t      ~ Poisson(n_mean)                       tests in week t
    m_t      = mu + delta * 1[t >= onset] + u_t,  u_t ~ Normal(0, tau)
    xbar_t   ~ Normal(m_t, sd_individual / sqrt(n_t))  reported weekly mean
    true_shift_t = 1[t >= onset]
Selected weeks are removed entirely to create missing periods.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEED = 20261220
ORIGIN = "SYNTHETIC - generated, not real data"


def weekly_hb(n_weeks: int = 104, start: str = "2024-01-01", mu: float = 13.2,
              sd_individual: float = 1.3, tau: float = 0.05, n_mean: int = 100,
              delta: float = -0.2, onset_week: int = 79,
              missing_weeks: tuple[int, ...] = (20, 61, 88), seed: int = SEED) -> pd.DataFrame:
    """Weekly aggregated synthetic Hb means. Week numbers in arguments are 1-based."""
    rng = np.random.default_rng(seed)
    weeks = pd.date_range(start, periods=n_weeks, freq="W-MON")
    n = rng.poisson(n_mean, n_weeks).clip(min=5)
    step = np.where(np.arange(1, n_weeks + 1) >= onset_week, delta, 0.0)
    m = mu + step + rng.normal(0, tau, n_weeks)
    xbar = rng.normal(m, sd_individual / np.sqrt(n))
    df = pd.DataFrame({
        "week_start": weeks.strftime("%Y-%m-%d"),
        "indicator": "HB",
        "unit": "g/dL",
        "mean_value": np.round(xbar, 3),
        "n_tests": n,
        "true_shift": (step != 0).astype(int),
        "data_origin": ORIGIN,
    })
    keep = ~np.isin(np.arange(1, n_weeks + 1), missing_weeks)
    return df[keep].reset_index(drop=True)


def records_hb(n_weeks: int = 40, start: str = "2024-01-01", per_week: int = 60,
               mu: float = 13.2, sd_individual: float = 1.3, delta: float = -0.4,
               onset_week: int = 30, seed: int = SEED + 1) -> pd.DataFrame:
    """Individual-level synthetic Hb results with no identifiers of any kind."""
    rng = np.random.default_rng(seed)
    rows = []
    for w in range(n_weeks):
        monday = pd.Timestamp(start) + pd.Timedelta(weeks=w)
        k = rng.poisson(per_week)
        shift = delta if (w + 1) >= onset_week else 0.0
        days = rng.integers(0, 7, k)
        vals = rng.normal(mu + shift, sd_individual, k)
        for d, v in zip(days, vals):
            rows.append({"collected_date": (monday + pd.Timedelta(days=int(d))).strftime("%Y-%m-%d"),
                         "test_code": "HB", "result_value": round(float(v), 2), "unit": "g/dL",
                         "true_shift": int(shift != 0), "data_origin": ORIGIN})
    return pd.DataFrame(rows).sort_values("collected_date", kind="stable").reset_index(drop=True)


def messy_weekly_hb(seed: int = SEED + 2) -> pd.DataFrame:
    """A short weekly file with deliberate quality problems, for the quality report demo."""
    df = weekly_hb(n_weeks=60, onset_week=999, missing_weeks=(15,), seed=seed).drop(
        columns="true_shift").astype(object)
    df.loc[3, "week_start"] = "2024-13-45"          # invalid date
    df.loc[7, "mean_value"] = "thirteen"            # non-numeric value
    df.loc[11, "n_tests"] = None                    # missing sample size
    df.loc[25, "mean_value"] = 19.9                 # statistical outlier
    df.loc[30, "mean_value"] = None                 # missing value
    df = pd.concat([df, df.iloc[[40]]], ignore_index=True)   # exact duplicate row
    return df
