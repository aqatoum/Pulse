"""Hand-checked cases for the white-cell early warning."""
import numpy as np
import pandas as pd
import pytest

from pulse_engine.early_warning import analyse, decision, monitor, weekly_share


def test_decision_levels():
    over = [[0, 1, 0, 1, 1], [0, 0, 1, 1, 1], [0, 0, 0, 0, 1]]
    assert decision(over).tolist() == [0, 1, 1, 2, 2]


def test_weekly_share_by_hand():
    # Monday and Sunday are the same week. 10.0 is not high; 70 and 0.1 are errors and are dropped.
    r = pd.DataFrame({"date": ["2024-05-06", "2024-05-12", "2024-05-07", "2024-05-08", "2024-05-08", "2024-05-20"],
                      "wbc": [12, 10.0, 6, 70, 0.1, 11]})
    w = weekly_share(r, min_tests=3)
    assert w["n"].tolist() == [3, 0, 1]
    assert w["n_high"].tolist() == [1, 0, 1]
    assert w["pct_high"].iloc[0] == pytest.approx(100 / 3)
    assert w["pct_high"].iloc[1:].isna().all()          # empty week and too-small week are missing


def test_monitor_by_hand_and_restart():
    # z = 2 every week. CUSUM: 1.5, 3.0, 4.5 > 3.55 in week 3.
    # EWMA: 0.4, 0.72, 0.976; limits 2.40*sqrt(1/9*(1-0.64^i)) = 0.48, 0.615, 0.687 -> over from week 2.
    r = monitor([2.0] * 6)
    assert r["cusum"][:3].tolist() == pytest.approx([1.5, 3.0, 4.5])
    assert r["ewma"][:3].tolist() == pytest.approx([0.4, 0.72, 0.976])
    assert r["level"].tolist() == [0, 1, 2, 0, 1, 2]     # normal, watch, alert, then both start again


def test_monitor_ignores_falls_and_skips_missing():
    assert monitor([-3.0] * 20)["level"].max() == 0
    a = monitor([2.0, np.nan, 2.0, 2.0])
    assert a["level"].tolist() == [0, 0, 1, 2]           # the missing week keeps the state


def test_usual_level_never_uses_watched_weeks():
    idx = pd.date_range("2024-01-01", periods=30, freq="W-MON", name="week_start")
    base = pd.DataFrame({"pct_high": [5.0, 7.0] * 15}, index=idx)
    changed = base.copy()
    changed.iloc[20:] += 50
    a, b = (analyse(d, ("2024-01-01", str(idx[19].date())), str(idx[20].date())) for d in (base, changed))
    assert (a["usual"], a["sd"]) == (b["usual"], b["sd"])
    assert not a["alerts"] and b["alerts"][0] == idx[20]
