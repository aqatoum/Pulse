"""The rule with three methods on generated four-year data: false alerts and detection. SYNTHETIC only.

    python scripts/three_methods.py      (about one minute; writes experiments/white_cells/three_methods.json)

Same generator as the ready examples of the site (white_file.generated_high): three years to learn, one year watched,
1000 results a week. Nothing here was used to choose settings. "two" is the older rule with EWMA and CUSUM only.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pulse_engine import white_file as wf  # noqa: E402
from pulse_engine.early_warning import LIMITS, monitor  # noqa: E402
from pulse_engine.farrington import farrington  # noqa: E402

RUNS, REF = 1000, wf.THREE_YEARS
WAYS = ("ewma", "cusum", "farrington", "two", "three")


def one(job: tuple[str, int]) -> dict:
    key, run = job
    high = wf.generated_high(np.random.default_rng([wf.SEED, 99, run]), key)
    x = 100 * high / wf.PER_WEEK
    z = (x[REF:] - x[:REF].mean()) / x[:REF].std(ddof=1)
    far = farrington(high, np.full(high.size, float(wf.PER_WEEK)))["over"][REF:]
    a, b = monitor(z), monitor(z, far)
    return {"ewma": a["ewma_over"], "cusum": a["cusum_over"], "farrington": far,
            "two": a["level"] == 2, "three": b["level"] == 2}


def summary(key: str, pool) -> dict:
    runs = list(pool.map(one, [(key, i) for i in range(RUNS)], chunksize=20))
    out = {}
    for w in WAYS:
        m = np.array([r[w] for r in runs])
        if key == "rise":
            k = slice(wf.RISE_WEEKS[0] - REF, wf.RISE_WEEKS[1] - REF)
            hit = m[:, k].any(axis=1)
            out[w] = {"detected": round(float(hit.mean()), 3),
                      "median_week_of_first_signal": float(np.median(m[hit][:, k].argmax(axis=1) + 1)) if hit.any() else None}
        else:
            out[w] = {"years_with_a_signal": round(float(m.any(axis=1).mean()), 3), "weeks_with_a_signal": round(float(m.mean()), 4)}
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        out = {"data": "SYNTHETIC", "runs": RUNS, "seed": wf.SEED, "limits": LIMITS, "results_per_week": wf.PER_WEEK,
               "learned_weeks": REF, "watched_weeks": wf.YEARS4 - REF, "rise_size": wf.RISE, "winter_size": wf.WINTER,
               **{key: summary(key, pool) for key in ("stable", "season", "rise")}}
    (ROOT / "experiments/white_cells/three_methods.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))
