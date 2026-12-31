"""Repeat every synthetic scenario many times and record what really happens.

    python scripts/run_scenarios.py [--replicates 500]      -> experiments/scenarios/

One file per scenario can be lucky or unlucky; repetition shows how often the tool is right.
Each replicate is a new synthetic laboratory analysed exactly as the app does it: baseline
and limits come from its own 52 reference weeks only (same target ARL0, bootstrap, runs and
seed as config.py). Seeds 500000+ are used nowhere else in the project. Results are saved as
they come out; nothing is tuned on them.

Scenarios with a real change ("in time" = within WINDOW weeks of the start):
    correct         an alarm in the right direction in time (alarms before the start do not count)
    delay_mean      mean weeks from the start to that alarm, only when correct
Every scenario:
    false_any       at least one alarm in the 12 monitored weeks before the change; in
                    scenarios without a real change, in all 52 monitored weeks
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pulse_engine import ENGINE_VERSION  # noqa: E402
from pulse_engine.calibration import calibrate  # noqa: E402
from pulse_engine.config import resolve_config  # noqa: E402
from pulse_engine.detectors import cusum, ewma, hybrid_or_rule  # noqa: E402
from pulse_engine.interpret import classify  # noqa: E402
from pulse_engine.scenarios import (ONSET, REFERENCE, SCENARIOS, SD_WEEK, WEEKS, WINDOW,  # noqa: E402
                                    weekly_means)

OUT = ROOT / "experiments" / "scenarios"
SEED0 = 500_000
CFG = resolve_config({})
METHODS = ("ewma", "cusum", "hybrid")


def analyse(x: np.ndarray, cache: dict) -> dict:
    """Signal direction per monitored week for the three methods, plus the pattern."""
    ref = x[:REFERENCE]
    ref_obs = ref[np.isfinite(ref)]
    mu, sd = ref_obs.mean(), ref_obs.std(ddof=1)
    z = (x - mu) / sd
    lam, k, cal = CFG["ewma"]["lambda"], CFG["cusum"]["k"], CFG["calibration"]
    key = np.round(z[:REFERENCE], 9).tobytes()      # scenarios sharing a reference period
    if key not in cache:
        cache[key] = calibrate(z[:REFERENCE], cal["target_arl"], lam, k, CFG["direction"], True,
                               cal["source"], cal["runs"], cal["seed"])
    lim, zm = cache[key], z[REFERENCE:]
    e = ewma(zm, lam, lim["ewma"]["L"], True, "both", True)
    c = cusum(zm, k, lim["cusum"]["h"], "both", True)
    h = hybrid_or_rule(zm, lam, lim["hybrid_or"]["L"], k, lim["hybrid_or"]["h"])
    return {"ewma": np.where(e["alarm"], np.sign(np.nan_to_num(e["stat"])), 0).astype(int),
            "cusum": np.where(c["alarm"], np.where(c["c_plus"] > c["c_minus"], 1, -1), 0),
            "hybrid": h["direction"],
            "pattern": classify(zm, h["direction"], ref_obs.size, k)["pattern"]}


def replicate(r: int) -> list[dict]:
    cache, rows, on = {}, [], ONSET - REFERENCE - 1
    for key, (_, _, _, real, side) in SCENARIOS.items():
        a = analyse(weekly_means(key, SEED0 + r), cache)
        for m in METHODS:
            sig = a[m]
            row = {"scenario": key, "method": m, "pattern": a["pattern"]}
            if real:
                hit = np.flatnonzero(sig[on:on + WINDOW.get(key, WEEKS)] == side)
                row.update(correct=bool(hit.size), delay=int(hit[0]) if hit.size else None,
                           false_any=bool(sig[:on].any()))
            else:
                row.update(correct=None, delay=None, false_any=bool(sig.any()))
            rows.append(row)
    return rows


def summarise(rows: list[dict], R: int) -> dict:
    out = {}
    for key, s in SCENARIOS.items():
        out[key] = {}
        for m in METHODS:
            sel = [r for r in rows if r["scenario"] == key and r["method"] == m]
            d = [r["delay"] for r in sel if r["delay"] is not None]
            false_any = sum(r["false_any"] for r in sel) / R
            res = {"false_any": round(false_any, 3)}
            if s[3]:
                p = sum(r["correct"] for r in sel) / R
                res.update(correct=round(p, 3), correct_se=round(math.sqrt(p * (1 - p) / R), 3),
                           delay_mean=round(float(np.mean(d)), 2) if d else None,
                           delay_median=float(np.median(d)) if d else None)
            out[key][m] = res
        pats = [r["pattern"] for r in rows if r["scenario"] == key and r["method"] == "hybrid"]
        out[key]["pattern"] = {p: round(pats.count(p) / R, 3) for p in sorted(set(pats))}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replicates", type=int, default=500)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    with ProcessPoolExecutor() as ex:
        rows = [x for part in ex.map(replicate, range(a.replicates), chunksize=4) for x in part]
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "results.json").write_text(json.dumps({
        "engine_version": ENGINE_VERSION, "replicates": a.replicates, "first_seed": SEED0,
        "sd_week": round(SD_WEEK, 4), "target_arl": CFG["calibration"]["target_arl"],
        "scenarios": summarise(rows, a.replicates)}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
