"""Aggregation to weekly (or monthly) periods with explicit missing periods.

Rules (documented, no silent choices):
* Weekly periods are ISO weeks starting on Monday; monthly periods start on day 1.
* Record-level data: value = mean of results in the period, n = number of results.
* Aggregated "mean" data: if every row in a period has a sample size, the period
  value is the n-weighted mean; otherwise the unweighted mean (and the period is
  flagged ``weighted = False``).
* Aggregated "count" data: value = sum of counts; n = sum of sample sizes.
* Statistic "rate": sum(value) / sum(n); needs sample sizes.
* Every calendar period between the first and last observation is present.
  Periods with no usable data have value = NaN and missing = True. Missing is
  never replaced by zero or any other number.
* Labels (ground truth, synthetic data only): 1 if any row in the period is 1.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def period_start(dates: pd.Series, period: str) -> pd.Series:
    d = pd.to_datetime(dates).dt.normalize()
    if period == "W":
        return d - pd.to_timedelta(d.dt.day_of_week, unit="D")
    if period == "M":
        return d.dt.to_period("M").dt.to_timestamp()
    raise ValueError("period must be 'W' or 'M'")


def period_label(start: pd.Timestamp, period: str) -> str:
    if period == "W":
        iso = start.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return start.strftime("%Y-%m")


def aggregate(clean: pd.DataFrame, indicator: str, data_kind: str = "aggregated",
              value_type: str = "mean", period: str = "W",
              statistic: str = "value") -> pd.DataFrame:
    """Return one row per calendar period for a single indicator."""
    sub = clean[clean["indicator"] == indicator].copy()
    if sub.empty:
        raise ValueError(f"No usable rows for indicator '{indicator}'")
    if statistic == "rate" and (data_kind != "aggregated" or sub["n"].isna().all()):
        raise ValueError("The 'rate' statistic needs aggregated data with a sample-size column")
    sub["period_start"] = period_start(sub["date"], period)

    rows = []
    for start, grp in sub.groupby("period_start", sort=True):
        v, n = grp["value"], grp["n"]
        weighted = True
        if data_kind == "records":
            value, n_tot, weighted = v.mean(), float(len(grp)), True
        elif statistic == "rate":
            ok = n.notna()
            value = v[ok].sum() / n[ok].sum() if ok.any() else np.nan
            n_tot = float(n[ok].sum()) if ok.any() else np.nan
            weighted = bool(ok.all())
        elif value_type == "count":
            value = v.sum()
            n_tot = float(n.sum()) if n.notna().any() else np.nan
        else:  # aggregated mean
            if n.notna().all():
                value = float((v * n).sum() / n.sum())
                n_tot = float(n.sum())
            else:
                value, weighted = float(v.mean()), len(grp) == 1
                n_tot = float(n.sum()) if n.notna().any() else np.nan
        lab = grp["label"]
        rows.append({"period_start": start, "value": float(value), "n": n_tot,
                     "n_rows": int(len(grp)), "weighted": weighted,
                     "label": float(lab.max()) if lab.notna().any() else np.nan,
                     "has_outlier": bool(grp.get("outlier", pd.Series(False)).any())})
    obs = pd.DataFrame(rows).set_index("period_start")

    freq = "W-MON" if period == "W" else "MS"
    full = pd.date_range(obs.index.min(), obs.index.max(), freq=freq)
    series = obs.reindex(full)
    series.index.name = "period_start"
    series = series.reset_index()
    series["missing"] = series["value"].isna()
    series["n_rows"] = series["n_rows"].fillna(0).astype(int)
    series["weighted"] = series["weighted"].fillna(False).astype(bool)
    series["has_outlier"] = series["has_outlier"].fillna(False).astype(bool)
    series["period_label"] = [period_label(s, period) for s in series["period_start"]]
    return series[["period_start", "period_label", "value", "n", "n_rows", "missing",
                   "weighted", "has_outlier", "label"]]
