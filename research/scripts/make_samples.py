"""Regenerate the SYNTHETIC sample datasets in research/samples/ (fixed seeds).

Run from the research/ folder:  python scripts/make_samples.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pulse_engine.synthetic import ORIGIN, SEED, messy_weekly_hb, records_hb, weekly_hb  # noqa: E402

OUT = ROOT / "samples"

README_ROWS = [
    ("Origin", ORIGIN),
    ("Generator", "research/pulse_engine/synthetic.py, function weekly_hb"),
    ("Seed", str(SEED)),
    ("Content", "104 weekly synthetic Hb means; weeks 20, 61, 88 removed (missing)"),
    ("Known truth", "true_shift = 1 from week 79: mean lowered by 0.2 g/dL (synthetic)"),
    ("Use", "Demonstration and software testing only. Not real data, no clinical meaning."),
]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    weekly = weekly_hb()
    weekly.to_csv(OUT / "synthetic_hb_weekly_aggregated.csv", index=False)
    with pd.ExcelWriter(OUT / "synthetic_hb_weekly_aggregated.xlsx") as xw:
        weekly.to_excel(xw, sheet_name="data", index=False)
        pd.DataFrame(README_ROWS, columns=["field", "value"]).to_excel(
            xw, sheet_name="README_synthetic", index=False)
    records_hb().to_csv(OUT / "synthetic_hb_records.csv", index=False)
    messy_weekly_hb().to_csv(OUT / "synthetic_hb_weekly_messy.csv", index=False)
    for p in sorted(OUT.iterdir()):
        print(p.name, p.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
