"""Aggregation of Hb results to weekly or monthly periods (PULSE X).

Rules (documented, no silent choices):
* Weekly periods are ISO weeks starting on Monday; monthly periods start on day 1.
* Individual records: period value = mean Hb of the records in the period,
  n = number of records. The within-period SD is kept for information.
* Aggregated rows: n-weighted mean when every row in the period has n,
  otherwise the unweighted mean (flagged weighted = False).
* Every calendar period between the first and last observation is present.
  A period with no usable data is MISSING (value = NaN). Missing is never
  replaced by zero or any other number.
* Small periods: a period whose n is below ``min_n`` is flagged ``low_n``. With
  ``small_periods = "missing"`` (default, provisional) its mean is not used by
  the detectors, because a mean of very few tests is far noisier than the
  baseline SD assumes. The original mean stays in ``raw_value``.
* Truth labels (synthetic data only): 1 if any row in the period is 1.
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


def select_group(clean: pd.DataFrame, group: str) -> pd.DataFrame:
    """'all' keeps every usable row; otherwise one WHO age group."""
    if group in (None, "", "all"):
        return clean
    return clean[clean["age_group"] == group]


def aggregate(clean: pd.DataFrame, data_kind: str = "records", period: str = "W",
              min_n: int = 1, small_periods: str = "missing",
              start=None, end=None) -> pd.DataFrame:
    """Return one row per calendar period.

    ``start``/``end`` (optional) extend the calendar so that series for different
    age groups share the same periods.
    """
    if clean.empty:
        raise ValueError("No usable rows for this selection")
    sub = clean.assign(period_start=period_start(clean["date"], period))
    rows = []
    for st, grp in sub.groupby("period_start", sort=True):
        v, n = grp["value"], grp["n"]
        if data_kind == "records":
            value, n_tot, weighted = float(v.mean()), float(len(grp)), True
            sd = float(v.std(ddof=1)) if len(grp) > 1 else np.nan
        elif n.notna().all():
            value, n_tot, weighted, sd = float((v * n).sum() / n.sum()), float(n.sum()), True, np.nan
        else:
            value, weighted, sd = float(v.mean()), len(grp) == 1, np.nan
            n_tot = float(n.sum()) if n.notna().any() else np.nan
        lab = grp["label"]
        rows.append({"period_start": st, "raw_value": value, "n": n_tot, "within_sd": sd,
                     "n_rows": int(len(grp)), "weighted": weighted,
                     "label": float(lab.max()) if lab.notna().any() else np.nan,
                     "has_outlier": bool(grp["outlier"].any()) if "outlier" in grp else False})
    obs = pd.DataFrame(rows).set_index("period_start")
    freq = "W-MON" if period == "W" else "MS"
    first = obs.index.min() if start is None else min(obs.index.min(), pd.Timestamp(start))
    last = obs.index.max() if end is None else max(obs.index.max(), pd.Timestamp(end))
    series = obs.reindex(pd.date_range(first, last, freq=freq))
    series.index.name = "period_start"
    series = series.reset_index()
    series["n_rows"] = series["n_rows"].fillna(0).astype(int)
    series["weighted"] = series["weighted"].astype("boolean").fillna(False).astype(bool)
    series["has_outlier"] = series["has_outlier"].astype("boolean").fillna(False).astype(bool)
    series["low_n"] = series["raw_value"].notna() & series["n"].notna() & (series["n"] < min_n)
    series["value"] = series["raw_value"]
    if small_periods == "missing":
        series.loc[series["low_n"], "value"] = np.nan
    series["missing"] = series["value"].isna()
    series["period_label"] = [period_label(s, period) for s in series["period_start"]]
    return series[["period_start", "period_label", "value", "raw_value", "n", "within_sd",
                   "n_rows", "missing", "low_n", "weighted", "has_outlier", "label"]]


def group_sufficiency(clean: pd.DataFrame, period: str, min_n: int,
                      min_share: float = 0.8) -> list[dict]:
    """Per age group: is there enough data for a separate weekly/monthly series?

    A group is 'sufficient' when at least ``min_share`` of the calendar periods
    (over the whole data range) have n >= min_n. Provisional rule; it prevents
    building a baseline for groups that are too small.
    """
    if clean.empty:
        return []
    ps = period_start(clean["date"], period)
    freq = "W-MON" if period == "W" else "MS"
    cal = pd.date_range(ps.min(), ps.max(), freq=freq)
    out = []
    for g, grp in clean.assign(ps=ps).groupby("age_group"):
        counts = grp.groupby("ps").size().reindex(cal, fill_value=0)
        ok_share = float((counts >= min_n).mean())
        out.append({"group": g, "n_records": int(len(grp)), "n_periods": int(len(cal)),
                    "median_n_per_period": float(counts.median()),
                    "share_periods_ok": ok_share, "sufficient": ok_share >= min_share})
    return out
