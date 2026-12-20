"""PULSE X analysis settings and their PROVISIONAL defaults.

None of the defaults below is a frozen research-protocol decision. They are
documented starting values so the prototype can run. Every value can be
changed, and every result records the exact settings used. Choices marked
"team decision" should be made and justified by the student team.
"""
from __future__ import annotations

import copy
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "analysis_unit": "g/dL",        # unit shown and analysed ("g/dL" or "g/L")
    "group": "all",                 # "all" or one WHO age group key (hb.AGE_GROUPS)
    "period": "W",                  # "W" = ISO week (Monday start), "M" = calendar month
    "min_n_per_period": 10,         # periods with fewer tests are treated as missing
    "small_periods": "missing",     # "missing" or "keep"
    "min_share_sufficient": 0.8,    # share of periods with n >= min_n for a group to be analysable
    "pregnancy_policy": "do_not_classify",  # or "assume_not_pregnant" (WHO cutoff summary only)
    "duplicate_policy": "error",    # aggregated data: "error" or "first"
    "drop_exact_duplicates": False,
    "outlier_threshold": 3.5,       # modified z; outliers are REPORTED, never removed
    "direction": "both",            # "both", "up", "down"
    "baseline": {
        "start": None, "end": None,
        "n_periods": None,          # None = min(52, half of all periods)
        "method": "sd",             # "sd" or "mad"
        "min_observed": 8,
    },
    "calibration": {
        "enabled": True,            # equal false-alarm calibration of all three methods
        "target_arl": None,         # None = 104 weeks (weekly) or 24 months (monthly)
        "source": "bootstrap",      # "bootstrap" (calibration-window values) or "normal"
        "runs": 2000,
        "seed": 20261220,
    },
    "ewma": {"lambda": 0.2, "L": 3.0, "exact_limits": True},   # L used only if calibration off
    "cusum": {"k": 0.5, "h": 5.0},                             # h used only if calibration off
    "reset_after_alarm": True,      # all detectors restart after a signal
    "hybrid": {"enabled": True},
    "injection": {"enabled": False, "shift_sd": -1.0, "onset": None},
}

PROVISIONAL_NOTES: dict[str, str] = {
    "min_n_per_period": "10 tests per period is a convenience minimum, not a protocol decision.",
    "baseline.n_periods": "min(52, half the series): a full year when possible, so the "
                          "reference period covers all seasons. Team decision.",
    "baseline.method": "Sample SD is conventional; MAD is a robust alternative.",
    "calibration.target_arl": "104 weeks = on average one false alarm every two years when "
                              "nothing changes. Team decision.",
    "calibration.source": "Bootstrap uses only the calibration window, so it is independent "
                          "of the monitoring period.",
    "ewma.lambda": "0.2 is a common textbook value (weights recent weeks more). Team decision.",
    "cusum.k": "0.5 = half of a 1-SD shift, the textbook choice for detecting 1-SD changes.",
    "hybrid": "Hybrid OR rule: EWMA and CUSUM run together; a signal when either crosses its "
              "own limit; limits calibrated jointly so the rule has the same false-alarm rate.",
    "missing_periods": "Missing periods are skipped, detector state is kept, nothing is "
                       "imputed; delays count calendar periods.",
    "pregnancy_policy": "Without pregnancy status, WHO cutoffs are not applied to females "
                        "12–65 (default). Affects the descriptive WHO summary only.",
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
    if cfg["analysis_unit"] not in ("g/dL", "g/L"):
        errors.append("analysis_unit must be 'g/dL' or 'g/L'")
    if cfg["period"] not in ("W", "M"):
        errors.append("period must be 'W' or 'M'")
    if cfg["direction"] not in ("both", "up", "down"):
        errors.append("direction must be 'both', 'up' or 'down'")
    if cfg["duplicate_policy"] not in ("error", "first"):
        errors.append("duplicate_policy must be 'error' or 'first'")
    if cfg["small_periods"] not in ("missing", "keep"):
        errors.append("small_periods must be 'missing' or 'keep'")
    if cfg["pregnancy_policy"] not in ("do_not_classify", "assume_not_pregnant"):
        errors.append("pregnancy_policy must be 'do_not_classify' or 'assume_not_pregnant'")
    if not 0 < float(cfg["ewma"]["lambda"]) <= 1:
        errors.append("ewma.lambda must be in (0, 1]")
    if float(cfg["ewma"]["L"]) <= 0 or float(cfg["cusum"]["h"]) <= 0:
        errors.append("ewma.L and cusum.h must be > 0")
    if float(cfg["cusum"]["k"]) < 0:
        errors.append("cusum.k must be >= 0")
    if cfg["baseline"]["method"] not in ("sd", "mad"):
        errors.append("baseline.method must be 'sd' or 'mad'")
    if int(cfg["baseline"]["min_observed"]) < 2:
        errors.append("baseline.min_observed must be >= 2")
    if int(cfg["min_n_per_period"]) < 1:
        errors.append("min_n_per_period must be >= 1")
    cal = cfg["calibration"]
    if cal["source"] not in ("bootstrap", "normal"):
        errors.append("calibration.source must be 'bootstrap' or 'normal'")
    if cal["target_arl"] is None:
        cal["target_arl"] = 104 if cfg["period"] == "W" else 24
    if float(cal["target_arl"]) < 2:
        errors.append("calibration.target_arl must be >= 2")
    if not 100 <= int(cal["runs"]) <= 20000:
        errors.append("calibration.runs must be between 100 and 20000")
    if errors:
        raise ValueError("; ".join(errors))
    return cfg
