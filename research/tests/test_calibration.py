"""Calibration checked against published in-control ARL values.

Literature values (normal data, known parameters):
* Two-sided tabular CUSUM, k = 0.5: h = 4 -> ARL0 ≈ 168, h = 5 -> ARL0 ≈ 465
  (Montgomery, Introduction to Statistical Quality Control, CUSUM chapter).
* One-sided CUSUM, k = 0.5, h = 5: Siegmund's approximation ≈ 938
  (= twice the two-sided value).
* EWMA with asymptotic limits, lambda = 0.2, L = 2.962 -> ARL0 ≈ 500
  (Lucas & Saccucci 1990, as tabulated by Montgomery).
Monte Carlo tolerance: ±8 %.
"""
import numpy as np
import pytest

from pulse_engine.calibration import arl_for, calibrate, in_control_series

Z = in_control_series(4000, 3000, seed=11, source="normal")


@pytest.mark.parametrize("h,direction,expected", [(4.0, "both", 168), (5.0, "both", 465),
                                                  (5.0, "up", 938)])
def test_cusum_arl_matches_literature(h, direction, expected):
    r = arl_for(Z, "cusum", h, k=0.5, direction=direction)
    assert r["arl"] == pytest.approx(expected, rel=0.08)


def test_ewma_arl_matches_literature():
    r = arl_for(Z, "ewma", 2.962, lam=0.2, exact_limits=False)
    assert r["arl"] == pytest.approx(500, rel=0.08)


def test_calibration_reaches_common_target():
    rng = np.random.default_rng(5)
    c = calibrate(rng.standard_normal(52), 104, lam=0.2, k=0.5, runs=1500, seed=7)
    for m in ("ewma", "cusum", "hybrid_or"):
        assert abs(c[m]["arl"] - 104) < 4 * c[m]["se"]
    # an OR of two rules alarms more often, so its parts need wider limits
    assert c["hybrid_or"]["L"] > c["ewma"]["L"] and c["hybrid_or"]["h"] > c["cusum"]["h"]


def test_calibration_is_reproducible_and_uses_only_given_values():
    v = np.random.default_rng(1).standard_normal(52)
    a = calibrate(v, 52, 0.2, 0.5, runs=500, seed=3)
    b = calibrate(v, 52, 0.2, 0.5, runs=500, seed=3)
    assert a["ewma"]["L"] == b["ewma"]["L"] and a["cusum"]["h"] == b["cusum"]["h"]
    with pytest.raises(ValueError):
        calibrate(v[:5], 52, 0.2, 0.5, runs=500)   # too few calibration values
