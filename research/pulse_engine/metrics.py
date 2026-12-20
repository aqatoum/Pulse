"""Evaluation metrics for one detector on one monitored series.

Ground truth exists only for synthetic data (an injected shift, or a label
column in a labelled synthetic file). Without ground truth only alarm counts
are reported; sensitivity, precision and delay are not computable.

Definitions (period level, monitoring window, observed periods only):
    TP = alarm and truth = 1     FP = alarm and truth = 0
    FN = no alarm and truth = 1  TN = no alarm and truth = 0
    sensitivity       = TP / (TP + FN)
    precision         = TP / (TP + FP)
    false_alarm_rate  = FP / (FP + TN)   (alarms per in-control observed period)
Event level:
    onset             = first period with truth = 1
    detected          = any alarm at or after onset
    detection_delay   = (first alarm at or after onset) - onset, in calendar
                        periods, missing periods included (0 = same period)
    false_alarms_before_onset = number of alarm periods before onset

These are single-run descriptive numbers, not statistical estimates. Method
comparison needs many simulated replicates (the research protocol, not v0.1).
"""
from __future__ import annotations

import numpy as np


def _ratio(a: int, b: int):
    return None if b == 0 else a / b


def evaluate(alarm, observed, truth=None) -> dict:
    alarm = np.asarray(alarm, dtype=bool)
    observed = np.asarray(observed, dtype=bool)
    alarm_idx = np.flatnonzero(alarm & observed)
    out = {"n_periods": int(alarm.size), "n_observed": int(observed.sum()),
           "n_alarms": int(alarm_idx.size),
           "first_alarm_index": int(alarm_idx[0]) if alarm_idx.size else None,
           "alarm_share": _ratio(int(alarm_idx.size), int(observed.sum())),
           "has_truth": truth is not None}
    if truth is None:
        return out
    truth = np.asarray(truth, dtype=float)
    known = observed & np.isfinite(truth)
    t1 = truth == 1
    tp = int((alarm & t1 & known).sum())
    fp = int((alarm & ~t1 & known).sum())
    fn = int((~alarm & t1 & known).sum())
    tn = int((~alarm & ~t1 & known).sum())
    pos = np.flatnonzero(t1)
    onset = int(pos[0]) if pos.size else None
    if onset is not None:
        after = alarm_idx[alarm_idx >= onset]
        delay = int(after[0] - onset) if after.size else None
        fa_before = int((alarm_idx < onset).sum())
    else:
        delay, fa_before = None, int(alarm_idx.size)
    out.update({"tp": tp, "fp": fp, "fn": fn, "tn": tn,
                "sensitivity": _ratio(tp, tp + fn), "precision": _ratio(tp, tp + fp),
                "false_alarm_rate": _ratio(fp, fp + tn), "onset_index": onset,
                "detected": (delay is not None) if onset is not None else None,
                "detection_delay": delay, "false_alarms_before_onset": fa_before})
    return out
