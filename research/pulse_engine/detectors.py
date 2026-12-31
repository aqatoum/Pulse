"""EWMA, CUSUM and the experimental Hybrid OR detector.

All detectors work on standardised values z_t = (x_t - mu0) / sigma0, where
mu0 and sigma0 come from the calibration window. NaN means a missing period:
it is skipped, the detector state is kept unchanged, and no alarm is raised.

EWMA (Roberts 1959; Montgomery, Introduction to Statistical Quality Control):
    E_0 = 0
    E_t = lambda * z_t + (1 - lambda) * E_{t-1}
    limit_t = L * sqrt( lambda / (2 - lambda) * (1 - (1 - lambda)^(2 i)) )
        where i = number of observed updates since start (or last reset);
        asymptotic limit (exact_limits = False): L * sqrt(lambda / (2 - lambda))
    alarm up   if E_t >  limit_t
    alarm down if E_t < -limit_t

Tabular CUSUM (Page 1954; Montgomery):
    C+_0 = C-_0 = 0
    C+_t = max(0, C+_{t-1} + z_t - k)
    C-_t = max(0, C-_{t-1} - z_t - k)
    alarm up if C+_t > h; alarm down if C-_t > h

Hybrid OR (EXPERIMENTAL, uncalibrated):
    alarm_t = EWMA alarm_t OR CUSUM alarm_t
"""
from __future__ import annotations

import math

import numpy as np


def standardize(x, mu: float, sigma: float) -> np.ndarray:
    if not sigma or sigma <= 0 or not math.isfinite(sigma):
        raise ValueError("sigma must be a positive finite number")
    return (np.asarray(x, dtype=float) - mu) / sigma


def _check_direction(direction: str):
    if direction not in ("both", "up", "down"):
        raise ValueError("direction must be 'both', 'up' or 'down'")


def ewma(z, lam: float = 0.2, L: float = 3.0, exact_limits: bool = True,
         direction: str = "both", reset_after_alarm: bool = False) -> dict:
    """Run EWMA over standardised values. Returns arrays of equal length."""
    _check_direction(direction)
    if not 0 < lam <= 1:
        raise ValueError("lambda must be in (0, 1]")
    z = np.asarray(z, dtype=float)
    T = z.size
    stat = np.full(T, np.nan)
    limit = np.full(T, np.nan)
    alarm = np.zeros(T, dtype=bool)
    e, i = 0.0, 0
    asym = L * math.sqrt(lam / (2 - lam))
    for t in range(T):
        if not math.isfinite(z[t]):
            continue  # missing period: skip, keep state
        i += 1
        e = lam * z[t] + (1 - lam) * e
        lim = (L * math.sqrt(lam / (2 - lam) * (1 - (1 - lam) ** (2 * i)))
               if exact_limits else asym)
        stat[t], limit[t] = e, lim
        up, down = e > lim, e < -lim
        alarm[t] = (up and direction != "down") or (down and direction != "up")
        if alarm[t] and reset_after_alarm:
            e, i = 0.0, 0
    return {"stat": stat, "limit": limit, "alarm": alarm}


def cusum(z, k: float = 0.5, h: float = 5.0, direction: str = "both",
          reset_after_alarm: bool = True) -> dict:
    """Run a two-sided (or one-sided) tabular CUSUM over standardised values."""
    _check_direction(direction)
    z = np.asarray(z, dtype=float)
    T = z.size
    cp = np.full(T, np.nan)
    cm = np.full(T, np.nan)
    alarm = np.zeros(T, dtype=bool)
    sp = sm = 0.0
    for t in range(T):
        if not math.isfinite(z[t]):
            continue  # missing period: skip, keep state
        sp = max(0.0, sp + z[t] - k)
        sm = max(0.0, sm - z[t] - k)
        cp[t], cm[t] = sp, sm
        up = sp > h and direction != "down"
        down = sm > h and direction != "up"
        alarm[t] = up or down
        if alarm[t] and reset_after_alarm:
            sp = sm = 0.0
    if direction == "up":
        cm[:] = np.where(np.isfinite(cm), 0.0, np.nan)
    elif direction == "down":
        cp[:] = np.where(np.isfinite(cp), 0.0, np.nan)
    return {"c_plus": cp, "c_minus": cm, "h": float(h), "alarm": alarm}


def hybrid_or(alarm_ewma, alarm_cusum) -> np.ndarray:
    """EXPERIMENTAL: alarm when either component alarms in the same period."""
    a, b = np.asarray(alarm_ewma, dtype=bool), np.asarray(alarm_cusum, dtype=bool)
    if a.shape != b.shape:
        raise ValueError("alarm arrays must have the same length")
    return a | b


def hybrid_or_rule(z, lam: float, L: float, k: float, h: float, direction: str = "both",
                   exact_limits: bool = True, reset_after_alarm: bool = True) -> dict:
    """Hybrid OR rule (PULSE X definition).

    Run an EWMA(λ, L) and a tabular CUSUM(k, h) side by side on the same
    standardised series. Signal at period t when EITHER exceeds its own limit.
    After a signal BOTH restart from zero (when reset_after_alarm is True).

    It is a combination of two alarm rules, not a new statistic. Its limits
    (L, h) are calibrated jointly so that the combined rule has the same
    in-control ARL as EWMA and CUSUM alone (calibration.py).

    Returns, per period, the two scores divided by their limits ("fraction of
    limit": a signal means a value above 1), the alarm, which part fired, and the
    direction of the signal (+1 up, -1 down, 0 no signal).
    """
    _check_direction(direction)
    z = np.asarray(z, dtype=float)
    T = z.size
    ew_ratio = np.full(T, np.nan)
    cu_ratio = np.full(T, np.nan)
    alarm = np.zeros(T, dtype=bool)
    source = np.full(T, "", dtype=object)
    side = np.zeros(T, dtype=int)
    e, i, cp, cm = 0.0, 0, 0.0, 0.0
    for t in range(T):
        if not math.isfinite(z[t]):
            continue
        i += 1
        e = lam * z[t] + (1 - lam) * e
        c = (math.sqrt(lam / (2 - lam) * (1 - (1 - lam) ** (2 * i))) if exact_limits
             else math.sqrt(lam / (2 - lam)))
        s = e / c
        es = abs(s) if direction == "both" else (s if direction == "up" else -s)
        cp = max(0.0, cp + z[t] - k)
        cm = max(0.0, cm - z[t] - k)
        cs = max(cp, cm) if direction == "both" else (cp if direction == "up" else cm)
        ew_ratio[t], cu_ratio[t] = es / L, cs / h
        a_e, a_c = es > L, cs > h
        alarm[t] = a_e or a_c
        source[t] = "both" if (a_e and a_c) else "ewma" if a_e else "cusum" if a_c else ""
        if alarm[t]:
            up = s > 0 if a_e else cp > cm
            side[t] = {"up": 1, "down": -1}.get(direction, 1 if up else -1)
        if alarm[t] and reset_after_alarm:
            e, i, cp, cm = 0.0, 0, 0.0, 0.0
    return {"ewma_ratio": ew_ratio, "cusum_ratio": cu_ratio, "alarm": alarm, "source": source,
            "direction": side}
