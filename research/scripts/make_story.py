"""Build the result package shown by the simple "story" screens of the app.

    python scripts/make_story.py        (from the research/ folder)

The story screens never calculate a scientific value: they only draw this file.
  demo      one SYNTHETIC town, analysed by the normal pipeline with default settings.
            Its model is the experiment's own reference condition (100 tests a week,
            individual SD 10 g/L, tau 1 g/L, drop of 2 g/L from monitoring week 27), and it
            uses the project's fixed seed. It was not picked from several seeds.
  results   values copied from experiments/main (1000 simulated towns per condition).
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pulse_engine.io import suggest_mapping  # noqa: E402
from pulse_engine.pipeline import run_analysis  # noqa: E402
from pulse_engine.synthetic import SEED, weekly_hb  # noqa: E402

OUT = ROOT.parent / "apps/pulse-portal/src/pages/story/story_data.json"
METHODS = ("ewma", "cusum", "hybrid")
REFERENCE = {"n_per_week": 100, "sd_individual": 10.0, "missing_rate": 0.0, "delta_g_l": -2.0}


def demo() -> dict:
    df = weekly_hb(mu=13.0, sd_individual=1.0, tau=0.1, n_mean=100, delta=-0.2, missing_weeks=())
    r = run_analysis(df, suggest_mapping(list(df.columns)), {})
    base = [s for s in r["series"] if s["phase"] == "calibration"]
    mon = [s for s in r["series"] if s["phase"] == "monitoring"]
    first = r["series"][0]
    return {
        "seed": SEED,
        "baseline": round(r["baseline"]["mean"], 3),
        "usual_low": round(first["usual_low"], 3),
        "usual_high": round(first["usual_high"], 3),
        "cusum_limit": round(r["detectors"]["cusum"]["params"]["h"], 3),
        "onset_week": r["comparison"][0]["onset_index"] + 1,
        "first_signal_week": {c["detector"]: c["first_alarm_index"] + 1 for c in r["comparison"]},
        "false_alarms_before_onset": {c["detector"]: c["false_alarms_before_onset"]
                                      for c in r["comparison"]},
        "baseline_weeks": [round(s["value"], 3) for s in base],
        "weeks": [{"week": i + 1, "mean": round(s["value"], 3), "ewma": round(s["ewma"], 3),
                   "ewma_limit": round(s["ewma_lcl"], 3), "cusum": round(s["cusum_minus"], 3),
                   "hybrid_ewma": round(s["hybrid_ewma_ratio"], 3),
                   "hybrid_cusum": round(s["hybrid_cusum_ratio"], 3),
                   "signal": {m: s[f"{m}_alarm"] for m in METHODS}}
                  for i, s in enumerate(mon)],
    }


def results() -> dict:
    main = ROOT / "experiments/main"
    df = pd.read_csv(main / "results.csv")
    paired = pd.read_csv(main / "paired_delays.csv")

    def cell(method: str, **change) -> dict:
        q = {**REFERENCE, **change, "method": method}
        row = df[(df[list(q)] == pd.Series(q)).all(axis=1)]
        assert len(row) == 1
        return row.iloc[0]

    ci = paired["ci95"].map(ast.literal_eval)
    clear = paired[ci.map(lambda c: c[0] > 0 or c[1] < 0)]
    return {
        "replicates": int(cell("hybrid")["replicates"]),
        "reference": {m: {"mean_delay": round(cell(m)["mean_delay"], 2),
                          "detected": float(cell(m)["detection_probability"])} for m in METHODS},
        "hybrid_harder": {
            "missing_20": round(cell("hybrid", missing_rate=0.2)["mean_delay"], 2),
            "noisier": round(cell("hybrid", sd_individual=14.0)["mean_delay"], 2),
            "tests_30": round(cell("hybrid", n_per_week=30)["mean_delay"], 2)},
        "comparisons": len(paired),
        "clear": [{"versus": c.split(" - ")[1], "days": round(float(d) * 7, 1)}
                  for c, d in zip(clear["comparison"], clear["mean_delay_difference"])],
    }


def build() -> dict:
    return {"data": "SYNTHETIC", "made_by": "research/scripts/make_story.py",
            "demo": demo(), "results": results()}


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
    print(OUT)
