"""Optional synthetic shift injection, for evaluating detectors on known truth.

The shift is added only to monitoring periods at or after ``onset``, and only
after the baseline has been estimated from the untouched calibration data.
Missing periods stay missing. Injected data are synthetic by definition and
results on them say nothing about real-world outbreak detection.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def inject_step(values: np.ndarray, starts: pd.Series, monitoring_mask: np.ndarray,
                onset, shift_abs: float) -> tuple[np.ndarray, np.ndarray]:
    """Add a persistent step of ``shift_abs`` from ``onset``.

    Returns (new_values, truth) where truth[t] = 1 for shifted periods.
    Raises if the onset is not inside the monitoring window.
    """
    starts = pd.to_datetime(starts).reset_index(drop=True)
    onset = pd.Timestamp(onset)
    hit = (starts >= onset).to_numpy()
    if not hit.any():
        raise ValueError("Shift onset is after the last period")
    first = int(hit.argmax())
    if not monitoring_mask[first]:
        raise ValueError("Shift onset must fall inside the monitoring window, after the "
                         "calibration window, so it cannot contaminate the baseline.")
    truth = (hit & monitoring_mask).astype(int)
    out = np.asarray(values, dtype=float).copy()
    out[truth == 1] += shift_abs  # NaN + shift stays NaN (missing stays missing)
    return out, truth
