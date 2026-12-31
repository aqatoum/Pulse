"""Run the PULSE X simulation experiments and save the results.

    python scripts/run_experiments.py                 # full default grid
    python scripts/run_experiments.py --quick         # small grid for a fast check
    python scripts/run_experiments.py --replicates 2000 --out experiments/my_run

Writes results.csv, paired_delays.csv, calibrations.json, manifest.json and
SUMMARY.md to the output folder. All data are SYNTHETIC; see
pulse_engine/experiments.py for the model and definitions.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pulse_engine import ENGINE_VERSION  # noqa: E402
from pulse_engine.experiments import run_experiments  # noqa: E402


def fmt(v, d=3):
    return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{d}f}"


def summary_md(res: dict) -> str:
    p = res["parameters"]
    df = pd.DataFrame(res["results"])
    lines = [
        "# PULSE X simulation experiment — summary",
        "",
        "**All data are synthetic.** These numbers describe the behaviour of the methods under "
        "the stated model; they are not evidence about real populations or real health events.",
        "",
        f"- Engine {ENGINE_VERSION}; run {datetime.now(timezone.utc).isoformat(timespec='seconds')}; "
        f"runtime {res['runtime_s']:.1f} s",
        f"- Replicates per cell: {p['replicates']}; calibration null datasets per condition: "
        f"{p['calibration_runs']}; target in-control ARL: {p['target_arl']:.0f} weeks",
        f"- Model: weekly mean Hb, mu = {p['mu']} g/L, between-week SD tau = {p['tau']} g/L; "
        f"calibration window {p['calibration_weeks']} weeks; monitoring {p['monitoring_weeks']} "
        f"weeks; change starts at monitoring week {p['onset'] + 1}; detection window "
        f"{p['detection_window']} weeks",
        f"- EWMA lambda = {p['lam']}; CUSUM k = {p['k']}; direction = {p['direction']}; all "
        "methods restart after a signal",
        "",
        "## Calibrated limits (same target false-alarm rate)",
        "",
        "| Condition | EWMA L | CUSUM h | Hybrid L_H | Hybrid h_H | achieved ARL (EWMA / CUSUM / Hybrid) |",
        "|---|---|---|---|---|---|",
    ]
    for name, c in res["calibrations"].items():
        lines.append(f"| {name} | {fmt(c['ewma']['L'])} | {fmt(c['cusum']['h'])} | "
                     f"{fmt(c['hybrid_or']['L'])} | {fmt(c['hybrid_or']['h'])} | "
                     f"{fmt(c['ewma']['arl'], 1)} / {fmt(c['cusum']['arl'], 1)} / "
                     f"{fmt(c['hybrid_or']['arl'], 1)} |")
    lines += ["", "## Results", "",
              "FAR = false alarms per observed in-control week. DP = detection probability within "
              "the detection window. Delay = weeks from change to first signal (detected runs).", "",
              "| n/week | SD | missing | change g/L (weekly SDs) | method | FAR | DP | mean delay | median delay |",
              "|---|---|---|---|---|---|---|---|---|"]
    for _, r in df.iterrows():
        lines.append(f"| {r.n_per_week} | {r.sd_individual:g} | {r.missing_rate:.0%} | "
                     f"{r.delta_g_l:g} ({r.delta_in_weekly_sd:.2f}) | {r.method} | "
                     f"{fmt(r.false_alarm_rate, 4)} | {fmt(r.detection_probability, 3)} | "
                     f"{fmt(r.mean_delay, 2)} | {fmt(r.median_delay, 1)} |")
    lines += ["", "## Hybrid minus single-method mean delay (exploratory)", "",
              "Mean delay among detected runs; normal-approximation 95% CI. A CI that includes 0 "
              "means no clear difference in this experiment.", "",
              "| n/week | SD | missing | change g/L | comparison | difference (weeks) | 95% CI |",
              "|---|---|---|---|---|---|---|"]
    for d in res["paired_delay_differences"]:
        lines.append(f"| {d['n_per_week']} | {d['sd_individual']:g} | {d['missing_rate']:.0%} | "
                     f"{d['delta_g_l']:g} | {d['comparison']} | {fmt(d['mean_delay_difference'], 2)} | "
                     f"[{fmt(d['ci95'][0], 2)}, {fmt(d['ci95'][1], 2)}] |")
    lines += ["", "## How to read this", "",
              "- Calibration targets the average time to the first false alarm (ARL). Because each "
              "dataset estimates its own baseline, the realised false-alarm rate per week is "
              "somewhat higher than 1/ARL; what matters for fairness is that the three methods "
              "have similar false-alarm rates in the same conditions.",
              "- These are results of one experiment design. Conclusions about which method is "
              "better must be limited to these conditions and checked for practical importance."]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--replicates", type=int, default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    over, grid = {}, None
    if a.quick:
        over = {"replicates": 200, "calibration_runs": 500}
        grid = {"n_per_week": [30], "sd_individual": [12.0], "missing_rate": [0.0, 0.2],
                "delta": [0.0, -2.0]}
    if a.replicates:
        over["replicates"] = a.replicates
    res = run_experiments(grid, **over)
    out = Path(a.out) if a.out else ROOT / "experiments" / ("quick" if a.quick else "main")
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(res["results"]).to_csv(out / "results.csv", index=False)
    pd.DataFrame(res["paired_delay_differences"]).to_csv(out / "paired_delays.csv", index=False)
    (out / "calibrations.json").write_text(json.dumps(res["calibrations"], indent=2))
    manifest = {"engine_version": ENGINE_VERSION, "parameters": res["parameters"],
                "grid": res["grid"], "runtime_s": res["runtime_s"],
                "python": platform.python_version(), "numpy": np.__version__,
                "pandas": pd.__version__, "data": "SYNTHETIC",
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (out / "SUMMARY.md").write_text(summary_md(res), encoding="utf-8")
    print(f"Saved to {out} ({res['runtime_s']:.1f} s)")


if __name__ == "__main__":
    main()
