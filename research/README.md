# PULSE research engine — Prototype v0.1

Python engine and local API behind the **Analysis workspace** page of the React
portal (`apps/pulse-portal`). It validates uploaded laboratory data, aggregates
it by week (or month), estimates a baseline from a calibration window, runs
EWMA, CUSUM and an experimental Hybrid OR detector on the monitoring window,
computes metrics when a known truth exists, and exports CSV / Excel / JSON /
HTML reports.

> **Scope.** Population-level statistical early warning only. No diagnosis of
> individuals, no treatment advice, no clinical reference ranges. Bundled data
> are synthetic. Nothing here is scientifically validated, and results on
> synthetic data say nothing about real-world outbreak prediction.

## 1. Setup (once)

Needs Python 3.10+ and Node.js 18+.

```bash
# from the repository root
cd research
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cd ../apps/pulse-portal
npm install
```

## 2. Run

Two terminals:

```bash
# Terminal 1 – Python engine (http://127.0.0.1:8000)
cd research
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pulse_api.app

# Terminal 2 – portal (http://localhost:5173)
cd apps/pulse-portal
npm run dev
```

Open http://localhost:5173. The **Analysis workspace (v0.1)** page opens first.
"Engine connected" at the top right confirms the two parts are talking.

### Using the workspace

1. **Overview** → *Start with a synthetic example* (or go to *Data & mapping* and upload your own `.csv` / `.xlsx`).
2. **Data & mapping**: check the preview, confirm which column is the date, indicator, value, sample size (optional) and known-truth label (optional, synthetic data only). Choose *aggregated* or *individual records*.
3. **Data quality**: read the report. Blocking problems (for example two rows for the same week) must be fixed or handled with the duplicate policy.
4. **Analysis settings**: indicator, weekly/monthly, direction, calibration window, EWMA (λ, L), CUSUM (k, h), Hybrid OR on/off, optional synthetic shift injection. Every default is marked *provisional*.
5. **Detector results**: baseline, descriptive statistics, EWMA chart with limits and alarms, CUSUM chart, table view.
6. **Comparison**: metrics side by side and an alarm timeline.
7. **Export & report**: HTML report (print to PDF from the browser), Excel workbook, CSV, JSON.

## 3. Test

```bash
cd research
python -m pytest -q
```

40 tests: hand-calculated EWMA / CUSUM / Hybrid OR / metric cases
(`docs/REFERENCE_CASES.md`), validation, aggregation, baseline separation,
injection, end-to-end runs on every sample file, exports and the API.

Regenerate the synthetic samples (fixed seeds; a test checks the files match):

```bash
python scripts/make_samples.py
```

## 4. Layout

```
research/
  pulse_engine/       engine (pure functions, no web code)
    io.py             read CSV/Excel, suggest mapping
    validation.py     missing values, invalid dates/values, duplicates, outliers
    aggregation.py    weekly/monthly periods, explicit missing periods
    baseline.py       calibration/monitoring split, baseline mean and SD
    injection.py      optional synthetic step shift (monitoring window only)
    detectors.py      EWMA, CUSUM, Hybrid OR
    metrics.py        sensitivity, precision, false alarm rate, delay
    descriptive.py    descriptive statistics
    pipeline.py       end-to-end analysis -> one JSON-safe result
    export.py         CSV / Excel / JSON / HTML report
    synthetic.py      labelled synthetic Hb generators
    config.py         settings and provisional defaults
  pulse_api/app.py    Flask API used by the portal (docs/API.md)
  samples/            synthetic CSV and Excel files
  scripts/            sample generator
  tests/              pytest suite
  docs/               API.md, REFERENCE_CASES.md, METHODS.md
```

The existing Node API (`apps/pulse-api`) and its JavaScript detectors are not
changed or used by this workflow. The legacy *Dashboard* page still talks to
them. See `docs/METHODS.md` for formulas, assumptions and limitations.
