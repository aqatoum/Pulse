"""Statistical baseline: calibration/monitoring split, estimation, stability check.

The statistical baseline is NOT a clinical reference interval. It describes how
this dataset's own period means behaved during a stable reference period:

* Calibration (reference) window: a contiguous block of periods chosen by the
  user, or by default the first min(52, T/2) periods (provisional).
* Monitoring (test) window: every period strictly AFTER the calibration window.
  Detectors and metrics use monitoring periods only, so the baseline is
  independent of the test period.
* μ₀ (baseline mean) and σ₀ (baseline SD of the period means) are estimated from
  observed calibration periods only, BEFORE any synthetic shift is injected.
* σ₀ = 0, too few observed calibration periods, or no monitoring periods stop
  the analysis with a clear message.
* Stability diagnostics (trend and lag-1 autocorrelation in the calibration
  window) are reported so the user can judge whether the window is stable.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

MAD_TO_SD = 1.4826


def split_periods(series: pd.DataFrame, cfg: dict) -> tuple[np.ndarray, np.ndarray]:
    """Return boolean masks (calibration, monitoring) over the series rows."""
    starts = pd.to_datetime(series["period_start"])
    T = len(series)
    first = pd.Timestamp(cfg["start"]) if cfg.get("start") else starts.iloc[0]
    if cfg.get("end"):
        last = pd.Timestamp(cfg["end"])
    else:
        n_periods = cfg.get("n_periods") or min(52, T // 2)
        idx0 = int((starts >= first).values.argmax())
        idx1 = min(idx0 + int(n_periods) - 1, T - 1)
        last = starts.iloc[idx1]
    calib = ((starts >= first) & (starts <= last)).values
    monitor = (starts > last).values
    return calib, monitor


def estimate(values: np.ndarray, calib: np.ndarray, method: str = "sd",
             min_observed: int = 8) -> dict:
    """Estimate baseline mean and SD from observed calibration periods."""
    x = np.asarray(values, dtype=float)[calib]
    obs = x[np.isfinite(x)]
    out = {"n_periods": int(calib.sum()), "n_observed": int(obs.size),
           "n_missing": int(calib.sum() - obs.size), "method": method}
    if obs.size < min_observed:
        raise ValueError(f"The calibration window has {obs.size} usable periods; at least "
                         f"{min_observed} are required. Choose a longer calibration window.")
    if method == "mad":
        mu = float(np.median(obs))
        sigma = float(MAD_TO_SD * np.median(np.abs(obs - mu)))
    else:
        mu = float(np.mean(obs))
        sigma = float(np.std(obs, ddof=1))
    if not np.isfinite(sigma) or sigma <= 0:
        raise ValueError("Calibration data show no variability (SD = 0), so values cannot be "
                         "standardised. Choose a different calibration window or method.")
    out.update({"mean": mu, "sd": sigma})
    return out


def stability(values: np.ndarray, calib: np.ndarray) -> dict:
    """Trend and lag-1 autocorrelation of the calibration window (diagnostics only).

    Trend: ordinary least-squares slope of value on period index, with a normal
    approximation 95% CI. The change over the whole window is expressed in
    baseline SDs. A CI that excludes 0, or |r1| > 0.3 (provisional), is flagged.
    """
    idx = np.flatnonzero(calib)
    y = np.asarray(values, dtype=float)[idx]
    ok = np.isfinite(y)
    t, y = idx[ok].astype(float), y[ok]
    out = {"slope_per_period": None, "slope_ci95": None, "change_over_window_sd": None,
           "lag1_autocorrelation": None, "flags": []}
    if y.size < 4:
        return out
    tc = t - t.mean()
    b = float((tc * (y - y.mean())).sum() / (tc ** 2).sum())
    resid = y - y.mean() - b * tc
    se = math.sqrt((resid ** 2).sum() / (y.size - 2) / (tc ** 2).sum())
    sd = float(np.std(y, ddof=1))
    yc = y - y.mean()
    r1 = float((yc[1:] * yc[:-1]).sum() / (yc ** 2).sum()) if (yc ** 2).sum() > 0 else None
    out.update({"slope_per_period": b, "slope_ci95": [b - 1.96 * se, b + 1.96 * se],
                "change_over_window_sd": (b * (idx[-1] - idx[0]) / sd) if sd > 0 else None,
                "lag1_autocorrelation": r1})
    if b - 1.96 * se > 0 or b + 1.96 * se < 0:
        out["flags"].append("trend")
    if r1 is not None and abs(r1) > 0.3:
        out["flags"].append("autocorrelation")
    return out


def establish(series: pd.DataFrame, cfg: dict) -> dict:
    calib, monitor = split_periods(series, cfg)
    if not monitor.any():
        raise ValueError("No monitoring periods remain after the calibration window.")
    values = series["value"].to_numpy(dtype=float)
    est = estimate(values, calib, cfg.get("method", "sd"), int(cfg.get("min_observed", 8)))
    starts = series["period_start"]
    est.update({
        "calibration_mask": calib, "monitoring_mask": monitor,
        "calibration_start": pd.Timestamp(starts[calib].iloc[0]).date().isoformat(),
        "calibration_end": pd.Timestamp(starts[calib].iloc[-1]).date().isoformat(),
        "monitoring_start": pd.Timestamp(starts[monitor].iloc[0]).date().isoformat(),
        "monitoring_end": pd.Timestamp(starts[monitor].iloc[-1]).date().isoformat(),
        "n_monitoring_periods": int(monitor.sum()),
        "stability": stability(values, calib),
    })
    return est
