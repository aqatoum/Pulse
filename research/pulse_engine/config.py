"""Analysis settings and their PROVISIONAL defaults.

None of the defaults below is a frozen research-protocol decision. They are
textbook starting values so the prototype can run. Every value can be changed
by the user, and every analysis result records the exact settings used.
"""
from __future__ import annotations

import copy
from typing import Any

# Each entry: default value, whether it is provisional, and a short reason.
DEFAULT_CONFIG: dict[str, Any] = {
    "indicator": None,            # chosen by the user from the indicators found
    "period": "W",                # "W" = ISO week (Monday start), "M" = calendar month
    "statistic": "value",         # "value" = aggregated value; "rate" = value / sample size
    "duplicate_policy": "error",  # aggregated data: "error" (stop) or "first" (keep first row)
    "drop_exact_duplicates": False,  # record-level data: drop fully identical rows
    "outlier_threshold": 3.5,     # modified z-score; outliers are REPORTED, never removed
    "direction": "both",          # "both", "up" (increase only), "down" (decrease only)
    "baseline": {
        "start": None,            # first calibration period (None = first period in data)
        "end": None,              # last calibration period (None = use n_periods)
        "n_periods": None,        # None = min(52, half of all periods)
        "method": "sd",           # "sd" (sample SD) or "mad" (1.4826 x MAD, robust)
        "min_observed": 8,        # minimum non-missing calibration periods
    },
    "ewma": {
        "lambda": 0.2,
        "L": 3.0,
        "exact_limits": True,     # time-varying limits (True) or asymptotic (False)
        "reset_after_alarm": False,
    },
    "cusum": {
        "k": 0.5,                 # reference value in baseline-SD units
        "h": 5.0,                 # decision interval in baseline-SD units
        "reset_after_alarm": True,
    },
    "hybrid_or": {"enabled": True},
    "injection": {
        "enabled": False,         # synthetic shift for evaluation only
        "shift_sd": 1.0,          # size in baseline-SD units (sign = direction)
        "onset": None,            # first shifted period; must be in the monitoring window
    },
}

PROVISIONAL_NOTES: dict[str, str] = {
    "period": "Weekly is the initial supported aggregation; monthly is offered for exploration.",
    "baseline.n_periods": "min(52, half the series) is a convenience default, not a protocol decision.",
    "baseline.method": "Sample SD is conventional; MAD is offered as a robust alternative.",
    "baseline.min_observed": "8 is a minimum to allow a variance estimate, not a recommendation.",
    "ewma.lambda": "0.2 is a common textbook value; not calibrated for PULSE data.",
    "ewma.L": "3.0 is a common textbook value; not calibrated to a target false-alarm rate.",
    "ewma.reset_after_alarm": "Post-alarm behaviour is an unresolved protocol choice.",
    "cusum.k": "0.5 targets a 1-SD shift (k = shift/2); not calibrated.",
    "cusum.h": "5.0 is a common textbook value; not calibrated to a target false-alarm rate.",
    "cusum.reset_after_alarm": "Post-alarm behaviour is an unresolved protocol choice.",
    "hybrid_or": "EXPERIMENTAL. Alarm if EWMA OR CUSUM alarms, using their own uncalibrated "
                 "limits, so its false-alarm rate is expected to be higher than either alone.",
    "missing_periods": "Fixed policy in v0.1: missing periods are skipped, detector state is "
                       "kept, nothing is imputed, delays are counted in calendar periods.",
    "outlier_threshold": "3.5 is the Iglewicz-Hoaglin convention; outliers are only reported.",
}


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, val in (override or {}).items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], val)
        else:
            out[key] = val
    return out


def resolve_config(user_config: dict | None) -> dict:
    """Merge user settings over the provisional defaults and validate them."""
    cfg = _merge(DEFAULT_CONFIG, user_config or {})
    errors = []
    if cfg["period"] not in ("W", "M"):
        errors.append("period must be 'W' or 'M'")
    if cfg["statistic"] not in ("value", "rate"):
        errors.append("statistic must be 'value' or 'rate'")
    if cfg["duplicate_policy"] not in ("error", "first"):
        errors.append("duplicate_policy must be 'error' or 'first'")
    if cfg["direction"] not in ("both", "up", "down"):
        errors.append("direction must be 'both', 'up' or 'down'")
    lam = float(cfg["ewma"]["lambda"])
    if not 0 < lam <= 1:
        errors.append("ewma.lambda must be in (0, 1]")
    if float(cfg["ewma"]["L"]) <= 0:
        errors.append("ewma.L must be > 0")
    if float(cfg["cusum"]["k"]) < 0:
        errors.append("cusum.k must be >= 0")
    if float(cfg["cusum"]["h"]) <= 0:
        errors.append("cusum.h must be > 0")
    if cfg["baseline"]["method"] not in ("sd", "mad"):
        errors.append("baseline.method must be 'sd' or 'mad'")
    if int(cfg["baseline"]["min_observed"]) < 2:
        errors.append("baseline.min_observed must be >= 2")
    if errors:
        raise ValueError("; ".join(errors))
    return cfg
