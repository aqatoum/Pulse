"""Result package for the main five-screen story (white cells).

    python scripts/make_white_story.py        (from the research/ folder)

The screens never calculate a scientific value: they only draw this file, which is copied from
experiments/white_cells (real public data; see docs/PROTOCOL_WHITE_CELLS.md).
The hospital drawn is 1151, the larger of the two explored hospitals.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from pulse_engine.early_warning import LEVELS, LIMITS, analyse  # noqa: E402
from run_white_cells import DIR, REFERENCE, WATCH_FROM, flu  # noqa: E402

OUT = ROOT.parent / "apps/pulse-portal/src/pages/story/white_story.json"
SHOWN, LAST = "1151", "2024-12-23"      # later weeks of 2024 are holiday weeks with few tests


def build() -> dict:
    res = json.loads((DIR / "results.json").read_text(encoding="utf-8"))
    w = pd.read_csv(DIR / f"weekly_{SHOWN}.csv", index_col="week_start", parse_dates=True)
    a = analyse(w, REFERENCE, WATCH_FROM)
    f, m = flu(), a["monitoring"]
    day = lambda t: str(t.date())  # noqa: E731
    line = w.loc[REFERENCE[0]:LAST]
    guards = m.loc["2024-10-14":day(a["alerts"][0])]
    keep = ("hospital", "role", "eligible", "median_tests_per_week", "usual", "winter", "first_alert",
            "lead_weeks", "early_ok", "quiet_alerts")
    return {
        "data": "REAL, weekly totals only", "made_by": "research/scripts/make_white_story.py",
        "hospital": SHOWN, "tests_per_week": round(float(line["n"].median()), -2),
        "usual": round(a["usual"], 2), "wave": round(float(m.loc["2024-12-16":"2025-01-20", "pct_high"].mean()), 2),
        "alert": day(a["alerts"][0]), "official_start": res["official_start"],
        "line": [{"week": day(t), "high": round(v, 2), "flu": round(float(f[t]), 2)} for t, v in line["pct_high"].items()],
        "guards": [{"week": day(t), "high": round(r["pct_high"], 2),
                    "ewma": round(max(0.0, r["ewma"] / r["ewma_limit"]), 3), "cusum": round(r["cusum"] / LIMITS["h"], 3),
                    "level": LEVELS[int(r["level"])]} for t, r in guards.iterrows()],
        "hospitals": [{k: (round(v, 2) if isinstance(v := h.get(k), float) else v) for k in keep} for h in res["hospitals"]],
        "three": json.loads((DIR / "three_methods.json").read_text(encoding="utf-8")),
        "target_early": res["target_early"], "target_quiet": res["target_quiet"],
    }


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
    print(OUT)
