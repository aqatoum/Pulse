# PULSE X research engine

Python engine and local API behind the **PULSE X** app (`apps/pulse-portal`,
Arabic interface). PULSE X analyses existing **hemoglobin (Hb)** results only:
it validates the file, converts units (g/dL ↔ g/L), classifies ages with the
WHO 2024 groups, aggregates by week or month, estimates a statistical baseline
from a stable reference period, calibrates EWMA, CUSUM and a Hybrid OR rule to
the same false-alarm rate, runs them on the monitoring period, and exports an
Arabic HTML report, Excel, CSV and JSON.

> **Scope.** Population-level statistical early warning, for a student science-fair
> project (JISETF 2027). No diagnosis of individuals, no treatment advice. WHO
> cutoffs are shown only to describe the data. Bundled data are synthetic.
> Results on synthetic data say nothing about real-world prediction.

Simple Arabic step-by-step instructions for Windows: [`../docs/RUN_WINDOWS_AR.md`](../docs/RUN_WINDOWS_AR.md).

## 1. Setup (once)

Needs Python 3.10+ and Node.js 18+.

```bash
cd research
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cd ../apps/pulse-portal
npm install
```

## 2. Run

```bash
# Terminal 1 – Python engine (http://127.0.0.1:8000)
cd research && python -m pulse_api.app

# Terminal 2 – app (http://localhost:5173)
cd apps/pulse-portal && npm run dev
```

On Windows, double-click `setup-windows.bat` once, then `start-pulse-x.bat`.

The app has seven pages: نظرة عامة (overview), رفع البيانات (upload, preview,
column mapping), التحقق من البيانات (data validation), الفئات العمرية والإعدادات
(age groups, data sufficiency, WHO table, settings), التحليل الإحصائي (baseline
chart, EWMA, CUSUM, hybrid), النتائج والمقارنة (comparison, signals, simulation
experiment), التصدير (export).

## 3. Test

```bash
cd research
python -m pytest -q
```

105 tests (2026-12-20): hand-calculated EWMA / CUSUM / hybrid cases
(`docs/REFERENCE_CASES.md`), unit conversion, age classification and WHO cutoffs,
validation, aggregation, baseline separation, calibration against published
run lengths, missing data, end-to-end runs on every sample file, exports and the API.

## 4. Simulation experiment (separate from the tests)

```bash
python scripts/run_experiments.py            # 1,000 replicates per cell, ~20 s
python scripts/run_experiments.py --quick    # small check run
```

Writes `experiments/main/` (results.csv, paired_delays.csv, calibrations.json,
manifest.json, SUMMARY.md). The app shows the latest saved run.

Regenerate the synthetic samples (fixed seed 20261220):

```bash
python scripts/make_samples.py
```

## White cells: early warning on real data (main subject since 2026-12-31)

```bash
python scripts/run_white_cells.py aggregate RAW_DIR 1101 1285 11101 11121 6   # raw Zenodo JSON -> weekly totals
python scripts/run_white_cells.py evaluate                                    # -> experiments/white_cells/results.json
python scripts/make_white_story.py                                            # -> data for the five screens
```

Rules and targets: [`docs/PROTOCOL_WHITE_CELLS.md`](docs/PROTOCOL_WHITE_CELLS.md). Results and limits: `docs/METHODS.md` section 15.

## 5. Layout

```
research/
  pulse_engine/
    hb.py             units, WHO 2024 age groups and cutoffs, classification
    io.py             read CSV/Excel, suggest a column mapping
    validation.py     Hb-only validation, unit conversion, documented exclusions
    aggregation.py    weekly/monthly periods, missing periods, group sufficiency
    baseline.py       reference/monitoring split, μ₀, σ₀, stability check
    calibration.py    equal false-alarm calibration (EWMA, CUSUM, Hybrid OR)
    detectors.py      EWMA, CUSUM, Hybrid OR rule
    injection.py      optional synthetic step change (monitoring period only)
    metrics.py        sensitivity, precision, false-alarm rate, delay
    descriptive.py    descriptive statistics
    experiments.py    simulation experiment
    pipeline.py       end-to-end analysis -> one JSON-safe result
    export.py         Arabic HTML report, Excel, CSV, JSON
    synthetic.py      labelled synthetic Hb generators
    config.py         settings and provisional defaults
  pulse_api/app.py    Flask API used by the app (docs/API.md)
  samples/            synthetic CSV and Excel files
  experiments/main/   saved simulation results
  scripts/            sample generator, experiment runner
  tests/              pytest suite
  docs/               METHODS.md, AUDIT_PULSE_X.md, API.md, REFERENCE_CASES.md
```

The legacy Node API (`apps/pulse-api`) and its JavaScript detectors are not
changed; the audit (`docs/AUDIT_PULSE_X.md`) explains why they are not used.
