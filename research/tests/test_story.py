"""The simple story screens must show exactly what the engine and the experiment gave."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import make_story  # noqa: E402

STORY = json.loads(make_story.OUT.read_text(encoding="utf-8"))


def test_story_file_matches_engine_and_experiment():
    fresh = make_story.build()
    assert fresh["results"] == STORY["results"]
    a, b = fresh["demo"], STORY["demo"]
    for k in ("seed", "onset_week", "first_signal_week", "false_alarms_before_onset"):
        assert a[k] == b[k]
    for k in ("baseline", "usual_low", "usual_high", "cusum_limit"):
        assert a[k] == pytest.approx(b[k], abs=0.002)
    assert a["baseline_weeks"] == pytest.approx(b["baseline_weeks"], abs=0.002)
    for x, y in zip(a["weeks"], b["weeks"], strict=True):
        assert x["signal"] == y["signal"]
        for k in ("mean", "ewma", "ewma_limit", "cusum", "hybrid_ewma", "hybrid_cusum"):
            assert x[k] == pytest.approx(y[k], abs=0.002)


def test_story_wording_still_true():
    """Facts written as words on the screens. If one fails, the Arabic text must change too."""
    d, r = STORY["demo"], STORY["results"]
    assert d["onset_week"] == 27
    assert d["first_signal_week"] == {"ewma": 29, "cusum": 29, "hybrid": 29}
    assert set(d["false_alarms_before_onset"].values()) == {0}
    assert (r["comparisons"], len(r["clear"])) == (72, 4)
    # the four clear differences: hybrid faster than EWMA (never CUSUM), by about one day
    assert all(c["versus"] == "ewma" and -1.5 < c["days"] < -0.5 for c in r["clear"])
    # all three methods detect every simulated change in the reference condition
    assert all(m["detected"] == 1 for m in r["reference"].values())
