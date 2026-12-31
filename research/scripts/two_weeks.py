"""Exploratory: would asking for two weeks in a row cut false alerts, and what would it cost? SYNTHETIC only.

    python scripts/two_weeks.py      (about one minute; writes experiments/white_cells/two_weeks.json)

RULES, fixed and committed before the first run (2026-12-31):
  now        alert in any week with two or more votes; then EWMA and CUSUM start again (the rule of the site)
  two weeks  alert only in the second of two consecutive usable weeks that both have two or more votes.
             The first of them is "watch". EWMA and CUSUM start again only after an alert.
Limits, generator and usual level are those of the site. Seeds are new (stream 2027, not used before).
SCENARIOS: stable; ordinary winter (+4 %); a ten-week rise of +4 % and of +2 %. 2000 samples each.
MEASURES: share of watched years with at least one alert (stable, winter); share of rises with an alert inside the
ten weeks; week of the first such alert; extra weeks in the samples that both rules find.
The final test on real data has already been used, so nothing here is a confirmation.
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
from pulse_engine.detectors import cusum, ewma  # noqa: E402
from pulse_engine.early_warning import LIMITS  # noqa: E402
from pulse_engine.farrington import farrington  # noqa: E402

RUNS, STREAM, REF = 2000, 2027, wf.THREE_YEARS
SCENARIOS = {"stable": ("stable", 0), "winter": ("season", 0), "rise_4": ("rise", 0.04), "rise_2": ("rise", 0.02)}


def alerts(z, third, weeks: int) -> np.ndarray:
    """True in alert weeks. weeks=1 is the rule of the site, weeks=2 asks for two consecutive usable weeks."""
    z, third = np.asarray(z, dtype=float), np.asarray(third, dtype=bool)
    out, use, start = np.zeros(z.size, dtype=bool), np.flatnonzero(np.isfinite(z)), 0
    z, third = z[use], third[use]
    while start < z.size:
        e = ewma(z[start:], LIMITS["lam"], LIMITS["L"], direction="up")["alarm"]
        c = cusum(z[start:], LIMITS["k"], LIMITS["h"], direction="up", reset_after_alarm=False)["alarm"]
        hit = (e.astype(int) + c + third[start:]) >= 2
        if weeks == 2:
            hit = hit & np.r_[False, hit[:-1]]
        if not hit.any():
            break
        start += int(hit.argmax()) + 1
        out[use[start - 1]] = True
    return out


def one(job: tuple[str, int]) -> tuple[np.ndarray, np.ndarray]:
    name, run = job
    key, size = SCENARIOS[name]
    wf.RISE = size
    high = wf.generated_high(np.random.default_rng([wf.SEED, STREAM, list(SCENARIOS).index(name), run]), key)
    x = 100 * high / wf.PER_WEEK
    z = (x[REF:] - x[:REF].mean()) / x[:REF].std(ddof=1)
    far = farrington(high, np.full(high.size, float(wf.PER_WEEK)))["over"][REF:]
    return alerts(z, far, 1), alerts(z, far, 2)


def summary(name: str, pool) -> dict:
    a, b = map(np.array, zip(*pool.map(one, [(name, i) for i in range(RUNS)], chunksize=25)))
    if not name.startswith("rise"):
        return {k: {"years_with_an_alert": round(float(m.any(axis=1).mean()), 3),
                    "alerts_per_year": round(float(m.sum(axis=1).mean()), 2)} for k, m in (("now", a), ("two_weeks", b))}
    k = slice(wf.RISE_WEEKS[0] - REF, wf.RISE_WEEKS[1] - REF)
    a, b = a[:, k], b[:, k]
    both = a.any(axis=1) & b.any(axis=1)
    extra = b[both].argmax(axis=1) - a[both].argmax(axis=1)
    out = {n: {"detected": round(float(m.any(axis=1).mean()), 3),
               "median_week_of_first_alert": float(np.median(m[m.any(axis=1)].argmax(axis=1) + 1))} for n, m in (("now", a), ("two_weeks", b))}
    return {**out, "extra_weeks_mean": round(float(extra.mean()), 2), "extra_weeks_median": float(np.median(extra))}


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        out = {"data": "SYNTHETIC, exploratory", "runs": RUNS, "seed": [wf.SEED, STREAM], "limits": LIMITS,
               **{name: summary(name, pool) for name in SCENARIOS}}
    (ROOT / "experiments/white_cells/two_weeks.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))
