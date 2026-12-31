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
        assert a == pytest.approx({k: v for k, v in b.items() if k != "luck"})
    assert fresh["target_early"] == RESULTS["target_early"]
    assert fresh["target_quiet"] == RESULTS["target_quiet"]
