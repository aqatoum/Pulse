"""Controlled simulation experiments (separate from software tests).

Question: with all three methods calibrated to the SAME in-control false-alarm
rate, how do EWMA, CUSUM and the Hybrid OR rule compare in false-alarm rate,
detection probability and detection delay, under different sample sizes, noise
levels and missing-data rates?

Data-generating model (SYNTHETIC, weekly mean Hb of one age group, g/L):
    n_w     ~ Poisson(n_per_week), at least 1
    mean_w  =  mu + u_w + delta * 1[w >= onset],  u_w ~ N(0, tau)
    xbar_w  ~  N(mean_w, sd_individual / sqrt(n_w))
    each week is missing with probability ``missing_rate`` (no imputation)

Per condition (n_per_week, sd_individual):
  1. CALIBRATION (independent seed stream, no change, no missing data):
     ``calibration_runs`` null datasets. Each estimates mu0, sigma0 from its own
     52-week calibration window and is standardised with them, so the effect of
     estimating the baseline is included. Thresholds L, h, (L_H, h_H) are found so
     that each method's in-control ARL equals ``target_arl``.
  2. EVALUATION (different seed stream): ``replicates`` datasets per cell with
     the step change ``delta`` starting at monitoring week ``onset``. The same
     replicate datasets are used for all three methods (paired design).

Reported per cell and method:
    false_alarm_rate      false alarms / observed in-control monitoring weeks
    p_false_before_onset  share of replicates with >= 1 false alarm before onset
    detection_probability share of replicates with a first alarm in
                          [onset, onset + detection_window)
    mean / median delay   weeks from onset to first alarm, detected replicates only
    missing_share         realised share of missing monitoring weeks
    runtime_us            mean detector run time per series (microseconds)
"""
from __future__ import annotations

import itertools
import math
import time

import numpy as np

from .calibration import calibrate_from_z
from .detectors import cusum, ewma, hybrid_or_rule

DEFAULT_GRID = {
    "n_per_week": [30, 100],
    "sd_individual": [10.0, 14.0],
    "missing_rate": [0.0, 0.1, 0.2],
    "delta": [0.0, -1.0, -2.0, -3.0],
}
DEFAULTS = {"mu": 130.0, "tau": 1.0, "calibration_weeks": 52, "monitoring_weeks": 104,
            "onset": 26, "detection_window": 52, "target_arl": 104.0, "lam": 0.2, "k": 0.5,
            "direction": "both", "replicates": 500, "calibration_runs": 1000,
            "seed_calibration": 1000, "seed_evaluation": 2000}


def simulate_weeks(rng, R, W, n_per_week, sd, mu, tau, delta=0.0, onset_week=None,
                   missing_rate=0.0):
    """R x W matrix of weekly mean Hb (g/L); NaN = missing week."""
    n = np.maximum(rng.poisson(n_per_week, (R, W)), 1)
    mean = mu + rng.normal(0, tau, (R, W))
    if onset_week is not None and delta:
        mean[:, onset_week:] += delta
    x = rng.normal(mean, sd / np.sqrt(n))
    if missing_rate > 0:
        x[rng.random((R, W)) < missing_rate] = np.nan
    return x


def _standardise(x, cal_weeks):
    cal = x[:, :cal_weeks]
    mu0 = np.nanmean(cal, axis=1, keepdims=True)
    sd0 = np.nanstd(cal, axis=1, ddof=1, keepdims=True)
    return (x[:, cal_weeks:] - mu0) / sd0


def calibrate_condition(n_per_week, sd, p) -> dict:
    rng = np.random.default_rng([p["seed_calibration"], int(n_per_week), int(sd * 10)])
    W = p["calibration_weeks"] + int(10 * p["target_arl"])
    x = simulate_weeks(rng, p["calibration_runs"], W, n_per_week, sd, p["mu"], p["tau"])
    z = _standardise(x, p["calibration_weeks"])
    return calibrate_from_z(z, p["target_arl"], p["lam"], p["k"], p["direction"], True)


def run_cell(cal, n_per_week, sd, missing, delta, p) -> list[dict]:
    rng = np.random.default_rng([p["seed_evaluation"], int(n_per_week), int(sd * 10),
                                 int(missing * 100), int(round(abs(delta) * 10))])
    W = p["calibration_weeks"] + p["monitoring_weeks"]
    onset_abs = p["calibration_weeks"] + p["onset"]
    x = simulate_weeks(rng, p["replicates"], W, n_per_week, sd, p["mu"], p["tau"], delta,
                       onset_abs if delta else None, missing)
    z = _standardise(x, p["calibration_weeks"])
    lam, k, d = p["lam"], p["k"], p["direction"]
    methods = {
        "ewma": lambda s: ewma(s, lam, cal["ewma"]["L"], True, d, True)["alarm"],
        "cusum": lambda s: cusum(s, k, cal["cusum"]["h"], d, True)["alarm"],
        "hybrid": lambda s: hybrid_or_rule(s, lam, cal["hybrid_or"]["L"], k, cal["hybrid_or"]["h"],
                                           d, True, True)["alarm"],
    }
    onset = p["onset"] if delta else p["monitoring_weeks"]   # null cells: all weeks in control
    out = []
    for name, fn in methods.items():
        fa = ic_weeks = fa_before = det = 0
        delays, t_total = [], 0.0
        for r in range(p["replicates"]):
            s = z[r]
            t0 = time.perf_counter()
            alarm = fn(s)
            t_total += time.perf_counter() - t0
            obs = np.isfinite(s)
            fa_r = int((alarm[:onset] & obs[:onset]).sum())
            fa += fa_r
            ic_weeks += int(obs[:onset].sum())
            fa_before += int(fa_r > 0)
            if delta:
                after = np.flatnonzero(alarm[onset:onset + p["detection_window"]])
                if after.size:
                    det += 1
                    delays.append(int(after[0]))
        miss = float(np.isnan(z).mean())
        out.append({
            "n_per_week": n_per_week, "sd_individual": sd, "missing_rate": missing,
            "delta_g_l": delta, "method": name, "replicates": p["replicates"],
            "false_alarm_rate": fa / ic_weeks if ic_weeks else None,
            "p_false_before_onset": fa_before / p["replicates"],
            "detection_probability": det / p["replicates"] if delta else None,
            "mean_delay": float(np.mean(delays)) if delays else None,
            "median_delay": float(np.median(delays)) if delays else None,
            "missing_share": miss, "runtime_us": 1e6 * t_total / p["replicates"],
            "delays": delays})
    return out


def run_experiments(grid: dict | None = None, **overrides) -> dict:
    p = {**DEFAULTS, **overrides}
    g = {**DEFAULT_GRID, **(grid or {})}
    t0 = time.perf_counter()
    calibrations, rows = {}, []
    for n, sd in itertools.product(g["n_per_week"], g["sd_individual"]):
        cal = calibrate_condition(n, sd, p)
        calibrations[f"n={n},sd={sd}"] = cal
        sigma_w = math.sqrt(p["tau"] ** 2 + sd ** 2 / n)
        for miss, delta in itertools.product(g["missing_rate"], g["delta"]):
            for row in run_cell(cal, n, sd, miss, delta, p):
                row["delta_in_weekly_sd"] = delta / sigma_w
                rows.append(row)
    paired = _paired_delays(rows)
    for r in rows:
        r.pop("delays", None)
    return {"parameters": p, "grid": g, "calibrations": calibrations, "results": rows,
            "paired_delay_differences": paired, "runtime_s": time.perf_counter() - t0}


def _paired_delays(rows) -> list[dict]:
    """Hybrid minus EWMA and Hybrid minus CUSUM mean delay (unpaired by detection).

    Delays exist only for detected replicates, so this compares mean delays among
    detected replicates with a normal-approximation 95% CI. Exploratory only.
    """
    out = []
    key = lambda r: (r["n_per_week"], r["sd_individual"], r["missing_rate"], r["delta_g_l"])  # noqa: E731
    cells = {}
    for r in rows:
        cells.setdefault(key(r), {})[r["method"]] = r
    for k_, m in cells.items():
        if not k_[3]:
            continue
        for other in ("ewma", "cusum"):
            a, b = m["hybrid"]["delays"], m[other]["delays"]
            if len(a) < 2 or len(b) < 2:
                continue
            diff = float(np.mean(a) - np.mean(b))
            se = math.sqrt(np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b))
            out.append({"n_per_week": k_[0], "sd_individual": k_[1], "missing_rate": k_[2],
                        "delta_g_l": k_[3], "comparison": f"hybrid - {other}",
                        "mean_delay_difference": diff, "ci95": [diff - 1.96 * se, diff + 1.96 * se]})
    return out
