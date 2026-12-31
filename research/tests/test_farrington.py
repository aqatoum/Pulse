"""Farrington against the R package surveillance, and the three-vote rule."""
import json
from pathlib import Path

import numpy as np
import pytest

from pulse_engine import farrington as fa
from pulse_engine.early_warning import monitor

R = json.loads((Path(__file__).parent / "data/farrington_r.json").read_text())


@pytest.mark.parametrize("years", [3, 5])
def test_same_limits_as_r(years, monkeypatch):
    monkeypatch.setattr(fa, "YEARS_MAX", years)
    rows = [r for r in R["limits"] if r[1] == years]
    assert any(r[4] for r in rows)                     # some weeks use the trend
    for key, _, week, upper, _ in rows:
        y = R["counts"][key]
        assert fa.limit(y, np.full(len(y), 1000.0), week - 1)[1] == pytest.approx(upper, rel=1e-5)


def test_votes_only_with_three_past_years():
    y = np.full(200, 65.0) + np.arange(200) % 7
    n = np.full(200, 1000.0)
    votes = fa.farrington(y, n)["votes"]
    assert votes.argmax() == 3 * 52 and votes[156:].all()          # week 157 is the first
    assert not fa.farrington(y[:88], n[:88])["votes"].any()        # the real files are this short
    y[4:60] = np.nan
    assert fa.limit(y, n, 160) is None


def test_more_tests_is_not_a_signal_but_more_high_results_is():
    rng = np.random.default_rng(3)
    y, n = rng.poisson(65, 160).astype(float), np.full(160, 1000.0)
    y[159] = 65
    a = fa.limit(y, n, 159)
    y2, n2 = y.copy(), n.copy()
    y2[159], n2[159] = 130, 2000
    assert not fa.farrington(y2, n2)["over"][159] and fa.limit(y2, n2, 159)[0] == pytest.approx(2 * a[0])
    y[159] = 130
    assert fa.farrington(y, n)["over"][159]


def test_three_votes():
    z = np.array([0, 0, 2.45, 0, 0, 0.0])              # EWMA alone (limit is lower in the first weeks)
    two = monitor(z)
    third = np.zeros(6, bool)
    assert (monitor(z, third)["level"] == two["level"]).all()
    third[4] = True
    assert monitor(z, third)["level"][4] == two["level"][4] + 1    # one more vote, never more than "alert"
    z = np.r_[np.zeros(3), np.full(8, 1.2)]
    single = int(np.argmax(monitor(z)["level"] == 1))
    assert monitor(z)["level"][single] == 1
    third = np.zeros(z.size, bool)
    third[single] = True
    r = monitor(z, third)
    assert r["level"][single] == 2 and r["cusum"][single + 1] == pytest.approx(0.7)      # both start again after an alert
