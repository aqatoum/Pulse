"""Calibration (baseline) / monitoring split and baseline estimation.

* The calibration window is a contiguous block of periods chosen by the user
  (or the provisional default: the first min(52, T/2) periods).
* Monitoring starts strictly AFTER the calibration window. Detectors run only on
  monitoring periods, so calibration and test data never overlap.
* Baseline mean and SD are estimated from observed calibration periods only,
  BEFORE any synthetic shift is injected (see injection.py), so an injected
  shift can never contaminate the baseline.
* A zero or undefined SD is an error, not a silent "no alarm".
"""
from __future__ import annotations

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
        raise ValueError(f"Calibration window has {obs.size} observed periods; at least "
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


def establish(series: pd.DataFrame, cfg: dict) -> dict:
    calib, monitor = split_periods(series, cfg)
    if not monitor.any():
        raise ValueError("No monitoring periods remain after the calibration window.")
    est = estimate(series["value"].to_numpy(dtype=float), calib, cfg.get("method", "sd"),
                   int(cfg.get("min_observed", 8)))
    starts = series["period_start"]
    est.update({
        "calibration_mask": calib, "monitoring_mask": monitor,
        "calibration_start": pd.Timestamp(starts[calib].iloc[0]).date().isoformat(),
        "calibration_end": pd.Timestamp(starts[calib].iloc[-1]).date().isoformat(),
        "monitoring_start": pd.Timestamp(starts[monitor].iloc[0]).date().isoformat(),
        "monitoring_end": pd.Timestamp(starts[monitor].iloc[-1]).date().isoformat(),
        "n_monitoring_periods": int(monitor.sum()),
    })
    return est
