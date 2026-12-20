"""Descriptive statistics of an aggregated series (no interpretation)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def describe(values, n=None) -> dict:
    x = np.asarray(values, dtype=float)
    obs = x[np.isfinite(x)]
    out = {"n_periods": int(x.size), "n_observed": int(obs.size),
           "n_missing": int(x.size - obs.size),
           "missing_share": float((x.size - obs.size) / x.size) if x.size else None}
    if obs.size:
        q1, med, q3 = np.percentile(obs, [25, 50, 75])
        out.update({"mean": float(obs.mean()),
                    "sd": float(obs.std(ddof=1)) if obs.size > 1 else None,
                    "min": float(obs.min()), "q1": float(q1), "median": float(med),
                    "q3": float(q3), "max": float(obs.max())})
    if n is not None:
        nn = np.asarray(n, dtype=float)
        nn = nn[np.isfinite(nn)]
        out["total_sample_size"] = float(nn.sum()) if nn.size else None
        out["mean_sample_size"] = float(nn.mean()) if nn.size else None
    return out


def describe_series(series: pd.DataFrame, calib, monitor) -> dict:
    v, n = series["value"].to_numpy(float), series["n"].to_numpy(float)
    return {"overall": describe(v, n), "calibration": describe(v[calib], n[calib]),
            "monitoring": describe(v[monitor], n[monitor])}
