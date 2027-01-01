"""The five main screens must show exactly what the real-data run gave."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import make_white_story  # noqa: E402
import run_white_cells  # noqa: E402

STORY = json.loads(make_white_story.OUT.read_text(encoding="utf-8"))
RESULTS = json.loads((run_white_cells.DIR / "results.json").read_text(encoding="utf-8"))


def test_story_file_matches_results():
    assert make_white_story.build() == STORY


def test_results_file_matches_weekly_totals():
    fresh = run_white_cells.evaluate(sims=False)
    for a, b in zip(fresh["hospitals"], RESULTS["hospitals"], strict=True):
        assert a.keys() == b.keys() - {"luck"}
        for k, v in a.items():
            assert v == (pytest.approx(b[k]) if isinstance(v, float) else b[k]), k
    assert fresh["target_early"] == RESULTS["target_early"]
    assert fresh["target_quiet"] == RESULTS["target_quiet"]


def test_wording_still_true():
    """Facts written as words on the last screens. If one fails, the Arabic text must change too."""
    h = {x["hospital"]: x for x in RESULTS["hospitals"]}
    new = [x for x in RESULTS["hospitals"] if x["role"] == "test"]
    assert len(new) == 5 and [x["hospital"] for x in new if x["eligible"]] == ["1285"]
    assert (h["1147"]["lead_weeks"], h["1151"]["lead_weeks"], h["1285"]["lead_weeks"]) == (2, 1, 0)
    assert (h["1147"]["quiet_alerts"], h["1151"]["quiet_alerts"], h["1285"]["quiet_alerts"]) == (3, 4, 0)
    assert RESULTS["target_early"]["met"] is False
