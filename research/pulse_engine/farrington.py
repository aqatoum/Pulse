"""Farrington method for weekly counts of high results: is this week above the same weeks of past years?

Farrington et al. (1996), J R Stat Soc A 159:547-563, as in algo.farrington of the R package surveillance:
quasi-Poisson log-linear model on the same week ±3 in the last 3 to 5 years, past outbreaks given less weight,
a trend only if it is significant and does not extrapolate, and an upper limit on the 2/3-power scale.
Two choices of ours: the number of results is an offset, so a busy week is not a signal by itself, and the limit is
one-sided at 1 %, about one false signal in 100 weeks, close to EWMA and CUSUM (one in 104 each).
Checked against R in tests/test_farrington.py.
"""
from __future__ import annotations

import math

import numpy as np

YEARS_MIN, YEARS_MAX, HALF_WINDOW, YEAR = 3, 5, 3, 52
WEEKS_PER_YEAR_MIN = 4           # of the 7 weeks taken from each past year
Z = 2.3263478740408408           # normal 99 % point
CASES_MIN, CASES_WEEKS = 5, 4    # no signal with fewer than 5 high results in 4 weeks (usual rule of the method)


def _fit(X, y, offset, w):
    """Weighted Poisson log-linear fit. Returns coefficients, unscaled covariance, means and leverages."""
    eta = np.log(y + 0.1)
    beta = None
    for _ in range(50):
        mu = np.exp(eta)
        W = w * mu
        cov = np.linalg.inv((X.T * W) @ X)
        new = cov @ (X.T @ (W * (eta - offset + (y - mu) / mu)))
        eta = X @ new + offset
        if beta is not None and np.max(np.abs(new - beta)) < 1e-10:
            break
        beta = new
    mu = np.exp(eta)
    cov = np.linalg.inv((X.T * (w * mu)) @ X)
    return new, cov, mu, w * mu * np.einsum("ij,jk,ik->i", X, cov, X)


def _dispersion(y, mu, w, p):
    return float(np.sum(w * (y - mu) ** 2 / mu) / (y.size - p))


def _p_value(t: float, df: int) -> float:
    """Two-sided p-value of Student's t (numerical integral, so that SciPy is not needed in the browser)."""
    x = np.linspace(0, min(abs(t), 60.0), 4001)
    f = np.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi) * (1 + x * x / df) ** (-(df + 1) / 2)
    return max(0.0, 1 - 2 * float(np.sum((f[1:] + f[:-1]) / 2 * np.diff(x))))


def _model(X, y, offset):
    w = np.ones(y.size)
    _, _, mu, hat = _fit(X, y, offset, w)
    phi = max(1.0, _dispersion(y, mu, w, X.shape[1]))
    s = 1.5 * (y ** (2 / 3) * mu ** (-1 / 6) - np.sqrt(mu)) / np.sqrt(phi * (1 - hat))
    w = np.where(s > 1, 1 / np.maximum(s, 1) ** 2, 1.0)
    w *= y.size / w.sum()
    beta, cov, mu, _ = _fit(X, y, offset, w)
    return beta, cov, _dispersion(y, mu, w, X.shape[1])


def limit(high, n, t: int) -> tuple[float, float] | None:
    """(expected, upper limit) for the number of high results in week t, or None without three past years.

    high and n are weekly counts on a full weekly calendar; a week that may not be used is NaN.
    """
    high, n = np.asarray(high, dtype=float), np.asarray(n, dtype=float)
    if not (np.isfinite(high[t]) and n[t] > 0):
        return None
    past, years = [], 0
    for b in range(1, YEARS_MAX + 1):
        c = t - b * YEAR
        k = [i for i in range(c - HALF_WINDOW, c + HALF_WINDOW + 1) if i >= 0 and np.isfinite(high[i]) and n[i] > 0]
        if len(k) >= WEEKS_PER_YEAR_MIN:
            past, years = past + k, years + 1
    if years < YEARS_MIN:
        return None
    past = np.array(sorted(past))
    y, offset = high[past], np.log(n[past])
    if y.sum() == 0:
        return None
    time = (past - t) / YEAR                       # so that the intercept is the present week
    now = math.log(n[t])
    X = np.column_stack([np.ones(y.size), time])
    beta, cov, phi = _model(X, y, offset)
    keep = _p_value(beta[1] / math.sqrt(phi * cov[1, 1]), y.size - 2) < 0.05 and \
        math.exp(beta[0]) <= np.max(y / n[past])
    if not keep:
        beta, cov, phi = _model(X[:, :1], y, offset)
    mu = math.exp(beta[0] + now)
    tau = max(1.0, phi) * (1 + cov[0, 0] * mu)            # new week + uncertainty of the expected value
    return mu, (mu ** (2 / 3) + Z * math.sqrt(4 / 9 * mu ** (1 / 3) * tau)) ** 1.5


def farrington(high, n) -> dict:
    """Runs the method on every week. 'votes' is False where three past years are missing."""
    high, n = np.asarray(high, dtype=float), np.asarray(n, dtype=float)
    expected, upper = np.full(high.size, np.nan), np.full(high.size, np.nan)
    over = np.zeros(high.size, dtype=bool)
    for t in range(high.size):
        r = limit(high, n, t)
        if r is None:
            continue
        expected[t], upper[t] = r
        enough = np.nansum(high[max(0, t - CASES_WEEKS + 1):t + 1]) >= CASES_MIN
        over[t] = enough and high[t] > upper[t]
    return {"expected": expected, "limit": upper, "over": over, "votes": np.isfinite(upper)}
