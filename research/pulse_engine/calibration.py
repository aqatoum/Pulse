"""Fair calibration: give EWMA, CUSUM and the Hybrid the SAME in-control false-alarm rate.

Why: a detector with a lower threshold alarms earlier but also alarms falsely
more often. Comparing detection delay is only fair when every method has the
same false-alarm rate when nothing has changed.

Target: the in-control average run length ARL₀ = average number of periods
until the first (false) alarm when there is no change. A per-period false-alarm
rate of about 1/ARL₀ follows.

Method (Monte Carlo with common random numbers):
1. Generate R in-control standardised series of length T. Source:
   * "bootstrap" (default): resample, with replacement, the standardised
     calibration-window values z = (x − μ₀)/σ₀. Only calibration data are used,
     never the monitoring data, so calibration is independent of the test period.
   * "normal": z ~ Normal(0, 1).
2. Compute each detector's statistic once (no restart). Its first-alarm time
   for any threshold is the first time the running maximum of the statistic
   exceeds that threshold, so ARL₀(threshold) is cheap to evaluate.
3. Bisection finds the threshold whose ARL₀ equals the target:
   EWMA → L (λ fixed), CUSUM → h (k fixed).
4. Hybrid OR rule, equal allocation: both components get the same individual
   ARL₀ = A; L_H(A) and h_H(A) come from step 3; A is then found by bisection so
   that the OR rule (alarm when either component alarms) has ARL₀ = target.
   Equal allocation is a documented design choice, not the only possible one.

Censoring: runs with no alarm within T periods count as T (T = 10 × target by
default), which slightly underestimates very long ARLs; the share of censored
runs is reported.
"""
from __future__ import annotations

import math

import numpy as np

DEFAULT_RUNS = 2000


def _check_direction(direction):
    if direction not in ("both", "up", "down"):
        raise ValueError("direction must be 'both', 'up' or 'down'")


def in_control_series(R: int, T: int, seed: int, source: str = "bootstrap",
                      residuals=None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if source == "normal":
        return rng.standard_normal((R, T))
    res = np.asarray(residuals, dtype=float)
    res = res[np.isfinite(res)]
    if res.size < 8:
        raise ValueError("Bootstrap calibration needs at least 8 calibration values")
    return rng.choice(res, size=(R, T), replace=True)


def ewma_scores(z: np.ndarray, lam: float, exact_limits: bool = True,
                direction: str = "both") -> np.ndarray:
    """Score s_t = E_t / c_t (signed per direction). Alarm when s_t > L."""
    _check_direction(direction)
    R, T = z.shape
    e = np.zeros(R)
    out = np.empty((R, T))
    asym = math.sqrt(lam / (2 - lam))
    for t in range(T):
        e = lam * z[:, t] + (1 - lam) * e
        c = math.sqrt(lam / (2 - lam) * (1 - (1 - lam) ** (2 * (t + 1)))) if exact_limits else asym
        s = e / c
        out[:, t] = np.abs(s) if direction == "both" else (s if direction == "up" else -s)
    return out


def cusum_scores(z: np.ndarray, k: float, direction: str = "both") -> np.ndarray:
    """Score = C+ (up), C- (down) or max(C+, C-) (both). Alarm when score > h."""
    _check_direction(direction)
    R, T = z.shape
    cp = np.zeros(R)
    cm = np.zeros(R)
    out = np.empty((R, T))
    for t in range(T):
        cp = np.maximum(0.0, cp + z[:, t] - k)
        cm = np.maximum(0.0, cm - z[:, t] - k)
        out[:, t] = np.maximum(cp, cm) if direction == "both" else (cp if direction == "up" else cm)
    return out


def run_lengths(running_max: np.ndarray, threshold: float) -> np.ndarray:
    """First period (1-based) with score > threshold; T when never (censored)."""
    # Each row never decreases, so a binary search per row gives the exact first crossing.
    R, T = running_max.shape
    rows = np.arange(R)
    lo, hi = np.zeros(R, dtype=int), np.full(R, T - 1)
    while (lo < hi).any():
        mid = (lo + hi) // 2
        over = running_max[rows, mid] > threshold
        hi = np.where(over, mid, hi)
        lo = np.where(over, lo, np.minimum(mid + 1, hi))
    return lo + 1


def arl(rl: np.ndarray, T: int) -> dict:
    return {"arl": float(rl.mean()), "se": float(rl.std(ddof=1) / math.sqrt(rl.size)),
            "censored_share": float((rl >= T).mean())}


def solve_threshold(running_max: np.ndarray, target: float, lo: float = 0.0,
                    hi: float = 50.0, iters: int = 40, seen: dict | None = None) -> float:
    """Smallest threshold whose ARL reaches the target (ARL is non-decreasing).

    ``seen`` remembers ARLs between calls on the same matrix: repeated searches start with
    the same midpoints. It changes the speed only, not the result.
    """
    seen = {} if seen is None else seen
    for _ in range(iters):
        mid = (lo + hi) / 2
        if mid not in seen:
            seen[mid] = run_lengths(running_max, mid).mean()
        if seen[mid] < target:
            lo = mid
        else:
            hi = mid
    return hi


def calibrate_from_z(z: np.ndarray, target_arl: float, lam: float, k: float,
                     direction: str = "both", exact_limits: bool = True) -> dict:
    """Calibrate the three methods on a matrix of in-control standardised series."""
    T = z.shape[1]
    me = np.maximum.accumulate(ewma_scores(z, lam, exact_limits, direction), axis=1)
    mc = np.maximum.accumulate(cusum_scores(z, k, direction), axis=1)
    seen_e, seen_c = {}, {}
    L = solve_threshold(me, target_arl, seen=seen_e)
    h = solve_threshold(mc, target_arl, seen=seen_c)

    def hybrid_arl(A):
        LA, hA = solve_threshold(me, A, seen=seen_e), solve_threshold(mc, A, seen=seen_c)
        rl = np.minimum(run_lengths(me, LA), run_lengths(mc, hA))
        return rl.mean(), LA, hA

    # equal allocation: each component gets ARL A >= target; find A for the OR rule
    lo, hi = float(target_arl), 4.0 * float(target_arl)
    for _ in range(30):
        mid = (lo + hi) / 2
        if hybrid_arl(mid)[0] < target_arl:
            lo = mid
        else:
            hi = mid
    _, LH, hH = hybrid_arl(hi)
    rl_h = np.minimum(run_lengths(me, LH), run_lengths(mc, hH))
    return {
        "target_arl": float(target_arl), "runs": int(z.shape[0]), "horizon": int(T),
        "direction": direction,
        "ewma": {"lambda": lam, "L": L, "exact_limits": exact_limits, **arl(run_lengths(me, L), T)},
        "cusum": {"k": k, "h": h, **arl(run_lengths(mc, h), T)},
        "hybrid_or": {"allocation_arl": hi, "lambda": lam, "L": LH, "k": k, "h": hH,
                      **arl(rl_h, T)},
    }


def calibrate(z_calibration_values, target_arl: float, lam: float, k: float,
              direction: str = "both", exact_limits: bool = True, source: str = "bootstrap",
              runs: int = DEFAULT_RUNS, seed: int = 20261220,
              horizon_factor: float = 10.0) -> dict:
    """Find L (EWMA), h (CUSUM) and (L_H, h_H) (Hybrid OR) for a common ARL₀ target,
    using only the calibration window (bootstrap) or N(0, 1) (normal)."""
    if target_arl < 2:
        raise ValueError("target ARL must be at least 2 periods")
    T = int(math.ceil(horizon_factor * target_arl))
    z = in_control_series(runs, T, seed, source, z_calibration_values)
    out = calibrate_from_z(z, target_arl, lam, k, direction, exact_limits)
    out.update({"source": source, "seed": seed})
    return out


def arl_for(z: np.ndarray, kind: str, threshold: float, lam=0.2, k=0.5,
            direction="both", exact_limits=True) -> dict:
    """ARL₀ of one detector at a given threshold (used by tests/experiments)."""
    s = (ewma_scores(z, lam, exact_limits, direction) if kind == "ewma"
         else cusum_scores(z, k, direction))
    rm = np.maximum.accumulate(s, axis=1)
    return arl(run_lengths(rm, threshold), z.shape[1])
