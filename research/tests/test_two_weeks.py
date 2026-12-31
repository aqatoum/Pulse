"""The exploratory two-week rule (scripts/two_weeks.py)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from two_weeks import alerts  # noqa: E402

from pulse_engine.early_warning import monitor  # noqa: E402


def test_one_week_version_is_the_rule_of_the_site():
    rng = np.random.default_rng(8)
    for _ in range(200):
        z, far = rng.standard_normal(52) + rng.choice([0, 1]), rng.random(52) < 0.1
        z[rng.random(52) < 0.05] = np.nan
        far &= np.isfinite(z)
        assert (alerts(z, far, 1) == (monitor(z, far)["level"] == 2)).all()


def test_second_of_two_weeks_in_a_row():
    big = lambda *weeks: np.where(np.isin(np.arange(12), weeks), 5.0, np.where(np.arange(12) < 3, 0.0, -3.0))  # noqa: E731
    none = np.zeros(12, bool)
    # one very high week, then low again: no second week, no alert
    z = big(3)
    assert alerts(z, none, 1).any() and not alerts(z, none, 2).any()
    z = big(3, 4, 5)
    assert np.flatnonzero(alerts(z, none, 2))[0] == 4
    z = big(3, 5)
    z[4] = np.nan                                # a missing week is skipped, not counted as quiet
    assert np.flatnonzero(alerts(z, none, 2))[0] == 5
