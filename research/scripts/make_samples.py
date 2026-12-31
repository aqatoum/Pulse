"""Regenerate the SYNTHETIC sample datasets in research/samples/ (fixed seeds).

Run from the research/ folder:  python scripts/make_samples.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pulse_engine.synthetic import ORIGIN, SEED, messy_records_hb, records_hb, weekly_hb  # noqa: E402

OUT = ROOT / "samples"

README_ROWS = [
    ("Origin", ORIGIN),
    ("Generator", "research/pulse_engine/synthetic.py, function records_hb"),
    ("Seed", str(SEED)),
    ("Content", "Synthetic individual Hb results, 104 weeks, ~120 per week; weeks 20, 61, 88 empty"),
    ("Known truth", "true_shift = 1: age group 5-11 years, Hb lowered by 6 g/L from week 79"),
    ("Units", "Mostly g/dL, about 5% of rows in g/L (to test conversion)"),
    ("Use", "Demonstration and software testing only. Not real data, no clinical meaning."),
]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*"):
        old.unlink()
    rec = records_hb()
    rec.to_csv(OUT / "pulse_x_synthetic_hb_records.csv", index=False)
    with pd.ExcelWriter(OUT / "pulse_x_synthetic_hb_records.xlsx") as xw:
        rec.to_excel(xw, sheet_name="data", index=False)
        pd.DataFrame(README_ROWS, columns=["field", "value"]).to_excel(
            xw, sheet_name="README_synthetic", index=False)
    weekly_hb().to_csv(OUT / "pulse_x_synthetic_hb_weekly_means.csv", index=False)
    messy_records_hb().to_csv(OUT / "pulse_x_synthetic_hb_messy.csv", index=False)
    for p in sorted(OUT.iterdir()):
        print(p.name, p.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
