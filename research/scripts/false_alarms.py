"""How often would the white-cell rule alert when nothing changed? Synthetic data, final settings.

    python scripts/false_alarms.py      (about one minute; writes experiments/white_cells/false_alarms.json)

Each simulated year has 21 usual weeks (mean and SD estimated from them, as in the real run) and 52
watched weeks. "season" adds a yearly wave of 1 SD height. Nothing here was used to choose settings.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pulse_engine.early_warning import LIMITS, monitor  # noqa: E402

RUNS, SEED, REF, WATCH = 2000, 20261231, 21, 52


def rates(rho: float, season: float) -> dict:
    rng = np.random.default_rng(SEED)
    count = {"ewma": 0, "cusum": 0, "alert": 0}
    t = np.arange(REF + WATCH)
    # lowest point of the season falls in the middle of the usual weeks, as with a summer reference
    wave = -season * np.cos(2 * np.pi * (t - REF / 2) / 52)
    for _ in range(RUNS):
        e = rng.standard_normal(t.size)
        for i in range(1, t.size):
            e[i] = rho * e[i - 1] + np.sqrt(1 - rho ** 2) * e[i]
        x = e + wave
        m = monitor((x[REF:] - x[:REF].mean()) / x[:REF].std(ddof=1))
        count["ewma"] += bool(m["ewma_over"].any())
        count["cusum"] += bool(m["cusum_over"].any())
        count["alert"] += bool((m["level"] == 2).any())
    return {k: round(v / RUNS, 3) for k, v in count.items()}


if __name__ == "__main__":
    out = {"data": "SYNTHETIC", "limits": LIMITS, "runs": RUNS, "seed": SEED, "reference_weeks": REF, "watched_weeks": WATCH,
           "meaning": "share of simulated years with at least one signal",
           "stable": rates(0, 0), "stable_autocorrelated_0.3": rates(0.3, 0), "seasonal_1sd": rates(0, 1)}
    (ROOT / "experiments/white_cells/false_alarms.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))
