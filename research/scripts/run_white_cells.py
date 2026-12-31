"""White-cell early warning on real public data. Rules: docs/PROTOCOL_WHITE_CELLS.md

    python scripts/run_white_cells.py aggregate RAW_DIR HOSPITAL [...]   raw Zenodo JSON -> weekly totals
    python scripts/run_white_cells.py evaluate                           weekly totals -> results.json

RAW_DIR holds the files of Zenodo record 21876478 (1101.json, 1101_2.json, ...). Raw files are never
committed; weekly totals contain no person-level data.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pulse_engine.early_warning import analyse, monitor, weekly_share  # noqa: E402

DIR = ROOT / "experiments/white_cells"
EXPLORED, TEST = ("1147", "1151"), ("1101", "1285", "11101", "11121", "6")
REFERENCE, WATCH_FROM = ("2024-05-06", "2024-09-23"), "2024-09-30"
WINDOW, QUIET = ("2024-10-14", "2024-12-02"), ("2025-05-05", "2025-09-22")
START_PCT, SIMS, SEED = 10.0, 10_000, 20261231


def aggregate(raw: Path, hospital: str) -> pd.DataFrame:
    rows = {}
    files = [f for f in raw.glob("*.json") if re.fullmatch(rf"{hospital}(_\d+)?", f.stem)]
    for f in sorted(files):
        for day, sites in json.loads(f.read_text(encoding="utf-8")).items():
            for people in sites.values():
                for person, tests in people.items():
                    if tests.get("WBC") is not None:
                        rows.setdefault((day, person), tests["WBC"])
    r = pd.DataFrame([(d, w) for (d, _), w in rows.items()], columns=["date", "wbc"])
    print(hospital, [f.name for f in sorted(files)], len(r), "results")
    return weekly_share(r)


def flu() -> pd.Series:
    d = pd.read_csv(DIR / "flunet_china_weekly.csv", index_col="week_start", parse_dates=True)
    return 100 * d["positive"] / d["tested"]


def luck(n_ref: int, usable: np.ndarray, first: int, last: int, rho: float) -> float:
    """Share of simulated hospitals WITHOUT any signal whose first alert still falls in the target window."""
    rng = np.random.default_rng(SEED)
    T, hits = n_ref + usable.size, 0
    for _ in range(SIMS):
        x = rng.standard_normal(T)
        for t in range(1, T):
            x[t] = rho * x[t - 1] + np.sqrt(1 - rho ** 2) * x[t]
        ref, z = x[:n_ref], np.where(usable, x[n_ref:], np.nan)
        a = np.flatnonzero(monitor((z - ref.mean()) / ref.std(ddof=1))["level"] == 2)
        hits += bool(a.size and first <= a[0] <= last)
    return hits / SIMS


def one(h: str, start: pd.Timestamp, sims: bool) -> dict:
    w = pd.read_csv(DIR / f"weekly_{h}.csv", index_col="week_start", parse_dates=True)
    n_ref = int(w.loc[REFERENCE[0]:REFERENCE[1], "pct_high"].notna().sum())
    early = w.loc[WATCH_FROM:WINDOW[1], "pct_high"].reindex(pd.date_range(WATCH_FROM, WINDOW[1], freq="W-MON"))
    out = {"hospital": h, "role": "explored" if h in EXPLORED else "test", "tests": int(w["n"].sum()),
           "median_tests_per_week": float(w["n"][w["n"] > 0].median()), "first_week": str(w.index[0].date()),
           "last_week": str(w.index[-1].date()), "reference_weeks": n_ref, "early_weeks": int(early.notna().sum()),
           "quiet_weeks": int(w.loc[QUIET[0]:QUIET[1], "pct_high"].notna().sum())}
    out["eligible"] = n_ref >= 12 and out["early_weeks"] >= 7
    if not out["eligible"]:
        return out
    r = analyse(w, REFERENCE, WATCH_FROM)
    m, alerts = r["monitoring"], r["alerts"]
    first = lambda s: str(m.index[s][0].date()) if s.any() else None  # noqa: E731
    lead = (start - alerts[0]).days // 7 if alerts else None
    winter = m.loc["2024-12-16":"2025-01-20", "pct_high"]
    out.update({"usual": r["usual"], "sd": r["sd"], "winter": float(winter.mean()) if winter.notna().any() else None,
                "first_ewma": first(m["ewma_over"]), "first_cusum": first(m["cusum_over"]),
                "first_alert": str(alerts[0].date()) if alerts else None, "lead_weeks": lead,
                "early_ok": lead is not None and 1 <= lead <= 8,
                "alerts": [str(a.date()) for a in alerts],
                "quiet_alerts": sum(pd.Timestamp(QUIET[0]) <= a <= pd.Timestamp(QUIET[1]) for a in alerts)
                if out["quiet_weeks"] >= 12 else None})
    if sims:
        grid = pd.date_range(WATCH_FROM, WINDOW[1], freq="W-MON")
        a, b = grid.get_loc(pd.Timestamp(WINDOW[0])), len(grid) - 1
        out["luck"] = {str(rho): luck(n_ref, early.notna().to_numpy(), a, b, rho) for rho in (0.0, 0.3)}
    return out


def evaluate(sims: bool = True) -> dict:
    f = flu().loc[WATCH_FROM:]
    start = f.index[f >= START_PCT][0]
    rows = [one(h, start, sims) for h in (*EXPLORED, *TEST) if (DIR / f"weekly_{h}.csv").exists()]
    ok = [r for r in rows if r["role"] == "test" and r["eligible"]]
    q = [r for r in ok if r["quiet_alerts"] is not None]
    n_ok, n_q = sum(r["early_ok"] for r in ok), sum(r["quiet_alerts"] <= 1 for r in q)
    return {"official_start": str(start.date()), "hospitals": rows,
            "target_early": {"eligible": len(ok), "met_by": n_ok, "met": 2 * n_ok > len(ok) if ok else None},
            "target_quiet": {"eligible": len(q), "met_by": n_q, "met": 2 * n_q > len(q) if q else None}}


if __name__ == "__main__":
    if sys.argv[1] == "aggregate":
        for h in sys.argv[3:]:
            aggregate(Path(sys.argv[2]), h).to_csv(DIR / f"weekly_{h}.csv", float_format="%.4f")
    else:
        res = evaluate()
        (DIR / "results.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(res, indent=1))
