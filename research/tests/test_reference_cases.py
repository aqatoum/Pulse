"""Hand-calculated reference cases for EWMA, CUSUM, Hybrid OR and metrics.

Every expected number below is worked out step by step in
research/docs/REFERENCE_CASES.md so it can be checked with a calculator.
"""
import math

import numpy as np
import pytest

from pulse_engine.detectors import cusum, ewma, hybrid_or, standardize
from pulse_engine.metrics import evaluate

TOL = 1e-6


# ---- Case S1: standardisation  mu0 = 10, sigma0 = 2
def test_s1_standardize():
    z = standardize([10, 12, 14, 8, 18], mu=10, sigma=2)
    assert z.tolist() == [0, 1, 2, -1, 4]


def test_standardize_rejects_zero_sigma():
    with pytest.raises(ValueError):
        standardize([1, 2], 1, 0)


Z = [0, 1, 2, -1, 4]


# ---- Case E1: EWMA lambda = 0.5, L = 3, exact limits
def test_e1_ewma_exact_limits():
    r = ewma(Z, lam=0.5, L=3, exact_limits=True)
    assert r["stat"] == pytest.approx([0, 0.5, 1.25, 0.125, 2.0625], abs=TOL)
    assert r["limit"] == pytest.approx([1.5, 1.6770510, 1.7184659, 1.7286646, 1.7312049], abs=1e-6)
    assert r["alarm"].tolist() == [False, False, False, False, True]


# ---- Case E1b: same, asymptotic limit 3 * sqrt(0.5 / 1.5) = 1.7320508
def test_e1b_ewma_asymptotic_limit():
    r = ewma(Z, lam=0.5, L=3, exact_limits=False)
    assert np.allclose(r["limit"], 1.7320508, atol=1e-6)
    assert r["alarm"].tolist() == [False, False, False, False, True]


# ---- Case E2: missing period is skipped and state is kept
def test_e2_ewma_missing_keeps_state():
    r = ewma([1, np.nan, 1], lam=0.5, L=3)
    assert r["stat"][0] == pytest.approx(0.5)
    assert math.isnan(r["stat"][1]) and not r["alarm"][1]
    assert r["stat"][2] == pytest.approx(0.75)         # 0.5*1 + 0.5*0.5
    assert r["limit"][2] == pytest.approx(1.6770510)    # second OBSERVED update, i = 2


# ---- Case E3: one-sided directions
def test_e3_ewma_direction():
    down = [-4, -4]
    assert ewma(down, 0.5, 3, direction="up")["alarm"].tolist() == [False, False]
    assert ewma(down, 0.5, 3, direction="down")["alarm"].tolist() == [True, True]  # -2, -3


# ---- Case E4: reset after alarm
def test_e4_ewma_reset():
    r = ewma([4, 0], 0.5, 3, reset_after_alarm=True)
    assert r["alarm"].tolist() == [True, False]
    assert r["stat"][1] == pytest.approx(0.0)           # restarted from 0
    assert r["limit"][1] == pytest.approx(1.5)          # i restarted at 1


# ---- Case C1: CUSUM k = 0.5, h = 2 (strict ">" at the boundary)
def test_c1_cusum():
    r = cusum(Z, k=0.5, h=2)
    assert r["c_plus"] == pytest.approx([0, 0.5, 2.0, 0.5, 4.0])
    assert r["c_minus"] == pytest.approx([0, 0, 0, 0.5, 0])
    assert r["alarm"].tolist() == [False, False, False, False, True]


# ---- Case C2: downward shift detected by C-
def test_c2_cusum_down():
    r = cusum([-1, -2, -3], k=0.5, h=3)
    assert r["c_minus"] == pytest.approx([0.5, 2.0, 4.5])
    assert r["c_plus"] == pytest.approx([0, 0, 0])
    assert r["alarm"].tolist() == [False, False, True]
    assert cusum([-1, -2, -3], 0.5, 3, direction="up")["alarm"].tolist() == [False] * 3


# ---- Case C3: reset versus no reset
def test_c3_cusum_reset():
    r = cusum([3, 3, 3], k=0.5, h=4, reset_after_alarm=True)
    assert r["c_plus"] == pytest.approx([2.5, 5.0, 2.5])
    assert r["alarm"].tolist() == [False, True, False]
    r = cusum([3, 3, 3], k=0.5, h=4, reset_after_alarm=False)
    assert r["c_plus"] == pytest.approx([2.5, 5.0, 7.5])
    assert r["alarm"].tolist() == [False, True, True]


# ---- Case C4: missing period
def test_c4_cusum_missing():
    r = cusum([1, np.nan, 1], k=0.5, h=5)
    assert r["c_plus"][0] == pytest.approx(0.5)
    assert math.isnan(r["c_plus"][1])
    assert r["c_plus"][2] == pytest.approx(1.0)


# ---- Case H1: Hybrid OR
def test_h1_hybrid_or():
    a = np.array([0, 1, 0, 1], bool)
    b = np.array([0, 0, 1, 1], bool)
    assert hybrid_or(a, b).tolist() == [False, True, True, True]
    with pytest.raises(ValueError):
        hybrid_or(a, b[:3])


# ---- Case M1: metrics
def test_m1_metrics():
    alarm = [0, 1, 0, 0, 1, 1]
    truth = [0, 0, 0, 1, 1, 1]
    m = evaluate(alarm, [True] * 6, truth)
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (2, 1, 1, 2)
    assert m["sensitivity"] == pytest.approx(2 / 3)
    assert m["precision"] == pytest.approx(2 / 3)
    assert m["false_alarm_rate"] == pytest.approx(1 / 3)
    assert m["onset_index"] == 3 and m["detection_delay"] == 1
    assert m["false_alarms_before_onset"] == 1 and m["detected"] is True


# ---- Case M2: missing period counts in the calendar delay but not in rates
def test_m2_metrics_missing():
    m = evaluate([0, 0, 0, 0, 1, 1], [True, True, True, False, True, True], [0, 0, 0, 1, 1, 1])
    assert m["detection_delay"] == 1
    assert (m["tp"], m["fn"]) == (2, 0)


def test_m3_metrics_without_truth():
    m = evaluate([0, 1, 1], [True] * 3)
    assert m["has_truth"] is False and m["n_alarms"] == 2 and "sensitivity" not in m


def test_m4_never_detected():
    m = evaluate([0, 0, 0], [True] * 3, [0, 1, 1])
    assert m["detected"] is False and m["detection_delay"] is None and m["sensitivity"] == 0
    assert m["precision"] is None   # no alarms: precision undefined, not zero


# ---- Case HR1: Hybrid OR rule (PULSE X definition), z = [0, 1, 2, -1, 4]
# EWMA lambda = 0.5, L = 3 (exact limits); CUSUM k = 0.5, h = 2; restart after a signal.
# Ratios are "fraction of own limit": EWMA |E_t| / (L c_t), CUSUM max(C+, C-) / h.
def test_hr1_hybrid_rule_hand_case():
    from pulse_engine.detectors import hybrid_or_rule
    r = hybrid_or_rule(Z, lam=0.5, L=3, k=0.5, h=2, direction="both", exact_limits=True)
    assert r["ewma_ratio"] == pytest.approx([0.0, 0.298142, 0.727393, 0.072310, 1.191367], abs=1e-5)
    assert r["cusum_ratio"] == pytest.approx([0.0, 0.25, 1.0, 0.25, 2.0])
    assert r["alarm"].tolist() == [False, False, False, False, True]   # 1.0 is not > 1
    assert r["source"][4] == "both"


def test_hr2_hybrid_rule_restart_and_missing():
    from pulse_engine.detectors import hybrid_or_rule
    r = hybrid_or_rule([4, np.nan, 0], lam=0.5, L=3, k=0.5, h=2)
    assert r["alarm"].tolist() == [True, False, False]
    assert math.isnan(r["ewma_ratio"][1])
    assert r["cusum_ratio"][2] == 0.0          # restarted after the signal at t = 1
    assert r["ewma_ratio"][2] == 0.0
