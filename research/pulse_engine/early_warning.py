"""Early warning from the weekly share of high white-cell results.

Three-level decision (approved 2026-12-31): each method runs alone, then
    no method over its limit = "normal", one = "watch", two or more = "alert".
The methods are the engine's own EWMA and CUSUM (detectors.py), upward only.
Rules and limits are fixed in docs/PROTOCOL_WHITE_CELLS.md.
A third method, Farrington (farrington.py), votes in the weeks that have three past years; elsewhere the
rule is unchanged, so the results of the protocol stay the same.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .detectors import cusum, ewma, standardize

HIGH = 10.0                     # ×10⁹/L; a result above this is "high"
VALID = (0.5, 60.0)             # values outside are treated as entry errors
MIN_TESTS = 200                 # fewer results in a week: the week is missing
LIMITS = {"lam": 0.2, "L": 2.40, "k": 0.5, "h": 3.55}
LEVELS = ("normal", "watch", "alert")


FREQ = ("W-MON", "W-TUE", "W-WED", "W-THU", "W-FRI", "W-SAT", "W-SUN")


def week_start(dates: pd.Series, first_day: int) -> pd.Series:
    """The first day of each date's week. first_day: 0 = Monday (the protocol), 6 = Sunday (the site)."""
    d = dates.dt.normalize()
    return d - pd.to_timedelta((d.dt.weekday - first_day) % 7, unit="D")


def weekly_share(records: pd.DataFrame, min_tests: int = MIN_TESTS, first_day: int = 0) -> pd.DataFrame:
    """records: columns date, wbc. Returns weeks with n, n_high, pct_high (NaN if too few)."""
    r = records.assign(date=pd.to_datetime(records["date"]), wbc=pd.to_numeric(records["wbc"], errors="coerce"))
    r = r[(r["wbc"] > VALID[0]) & (r["wbc"] < VALID[1])]
    week = week_start(r["date"], first_day)
    g = (r["wbc"] > HIGH).groupby(week).agg(["size", "sum"])
    g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq=FREQ[first_day]), fill_value=0)
    g.columns = ["n", "n_high"]
    g.index.name = "week_start"
    g["pct_high"] = np.where(g["n"] >= min_tests, 100 * g["n_high"] / g["n"].clip(lower=1), np.nan)
    return g


def decision(over_limit) -> np.ndarray:
    """over_limit: methods × weeks (True = over its limit). Returns 0 normal, 1 watch, 2 alert."""
    return np.minimum(np.asarray(over_limit, dtype=bool).sum(axis=0), 2)


def monitor(z, third=None) -> dict:
    """Run EWMA and CUSUM on standardised weeks. After an alert (two votes) both start again from zero.

    third: optional True/False per week, the vote of a method that needs no restart (Farrington).
    """
    z = np.asarray(z, dtype=float)
    third = np.zeros(z.size, dtype=bool) if third is None else np.asarray(third, dtype=bool)
    out = {k: np.full(z.size, np.nan) for k in ("ewma", "ewma_limit", "cusum")}
    over = np.zeros((2, z.size), dtype=bool)
    start = 0
    while start < z.size:
        e = ewma(z[start:], LIMITS["lam"], LIMITS["L"], direction="up")
        c = cusum(z[start:], LIMITS["k"], LIMITS["h"], direction="up", reset_after_alarm=False)
        both = np.flatnonzero(decision([e["alarm"], c["alarm"], third[start:]]) == 2)
        stop = start + both[0] + 1 if both.size else z.size
        part, m = slice(start, stop), stop - start
        out["ewma"][part], out["ewma_limit"][part] = e["stat"][:m], e["limit"][:m]
        out["cusum"][part] = c["c_plus"][:m]
        over[0, part], over[1, part] = e["alarm"][:m], c["alarm"][:m]
        start = stop
    return {**out, "ewma_over": over[0], "cusum_over": over[1], "level": decision([*over, third])}


def analyse(weeks: pd.DataFrame, reference: tuple[str, str], start: str, third: pd.Series | None = None) -> dict:
    """weeks: output of weekly_share. The usual level comes from the reference weeks only."""
    ref = weeks.loc[reference[0]:reference[1], "pct_high"].dropna()
    if len(ref) < 2:
        raise ValueError("Not enough usable reference weeks")
    mu, sd = float(ref.mean()), float(ref.std(ddof=1))
    mon = weeks.loc[start:].copy()
    r = monitor(standardize(mon["pct_high"], mu, sd), None if third is None else third.loc[start:])
    for k, v in r.items():
        mon[k] = v
    return {"usual": mu, "sd": sd, "reference_weeks": len(ref), "monitoring": mon,
            "alerts": list(mon.index[mon["level"] == 2])}
