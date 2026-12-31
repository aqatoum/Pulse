# PULSE X engine API (engine 0.1.0)

Local HTTP API in `research/pulse_api/app.py` (Flask). Default address
`http://127.0.0.1:8000`. All routes start with `/engine`. In development the
React portal's Vite server proxies `/engine/*` to this address
(`apps/pulse-portal/vite.config.js`). Set `VITE_ENGINE_URL` to point the
portal at another address.

Storage is in memory only: uploaded files and analyses disappear when the
server stops. Nothing is written to disk. At most 20 datasets and 20 analyses
are kept (oldest dropped first). Upload limit: 20 MB.

All JSON responses contain `"ok": true|false`. Errors contain `"error"` and,
for analysis errors, the `"quality"` report.

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/engine/health` | – | `{ok, engine_version}` |
| GET | `/engine/defaults` | – | `{config, provisional_notes}`: default settings and why each is provisional |
| GET | `/engine/samples` | – | list of synthetic sample files (Arabic and English labels) |
| GET | `/engine/reference` | – | WHO 2024 age groups and Hb cutoffs (g/L) with the source citation |
| GET | `/engine/experiments` | – | latest saved simulation experiment: `results`, `paired_delays` (with `ci95`), `manifest`, `calibrations`; 404 if none |
| POST | `/engine/samples/<name>` | – | same as upload, for a bundled synthetic sample |
| POST | `/engine/datasets` | multipart form, field `file` (.csv/.txt/.xlsx/.xlsm) | `{dataset_id, filename, sha256, n_rows, columns, preview[20], suggested_mapping}` |
| GET | `/engine/scenarios` | – | the ten synthetic test scenarios and the saved results of repeating each 500 times |
| POST | `/engine/scenarios/<key>?draw=1` | – | same as upload, for one scenario; another `draw` is another random sample |
| GET | `/engine/scenarios/<key>/file?draw=1` | – | the scenario as a CSV file |
| GET | `/engine/white` | – | the ready white-cell examples |
| POST | `/engine/white/files` | form field `file` | reads a white-cell file: `mapping`, `check` (what was read, conversions, errors) and `result` (weekly series, levels, explanation) or null |
| POST | `/engine/white/files/<id>` | `mapping`, `reference` [first, last week], `min_tests` | same file again with corrected choices |
| GET, POST | `/engine/white/examples/<key>?draw=1` | – | an example as CSV (GET) or analysed (POST) |
| POST | `/engine/datasets/<id>/validate` | `{mapping, config?}` | `{quality, groups}`: data-quality report; age distribution, per-group data sufficiency, WHO cutoff summary |
| POST | `/engine/analyses` | `{dataset_id, mapping, config}` | `{result}` full analysis (see below); 422 with `quality` if blocked |
| GET | `/engine/analyses/<id>/export/<fmt>` | `fmt` = `csv`, `xlsx`, `json`, `html`; `?inline=1` shows HTML in the browser | file download |

## `mapping`

```json
{
  "data_kind": "records",           // "records" (one row = one de-identified Hb result) or "aggregated" (one row = one period)
  "date_col": "test_date",          // dates (2025-01-06) or ISO weeks (2025-W02)
  "value_col": "hb_value",          // Hb value (aggregated: the period mean)
  "unit_col": "unit",               // optional; values "g/dL" or "g/L"
  "declared_unit": null,            // required if there is no unit column: "g/dL", "g/L", "mmol/L (Fe)" or "mmol/L (Hb4)"
  "mmol_form": null,                // "fe" or "hb4": what a plain "mmol/L" in the file means
  "test_col": "test_name",          // optional; rows that are not Hb are excluded
  "age_col": "age_years",           // optional (records only)
  "age_unit": "years",              // "years" or "months"
  "sex_col": "sex",                 // optional; M/F, male/female, ذكر/أنثى, 1/2
  "pregnancy_col": "pregnancy_status", // optional; 0 = not pregnant, 1–3 = trimester
  "sample_size_col": null,          // aggregated only: tests in the period
  "label_col": "true_shift",        // optional 0/1 known change (synthetic data only)
  "dayfirst": false,
  "date_format": null
}
```

## `config`

Any subset of the defaults returned by `/engine/defaults`; missing keys use
the (provisional) defaults. See `research/pulse_engine/config.py`.

## `result` (main keys)

- `engine_version`, `created_at`, `source` (file name, SHA-256), `mapping`, `config` (resolved)
- `indicator` ("Hb"), `unit`, `group` (`key`, `label_en`, `label_ar`), `groups`, `who_source`, `overview` (all-ages period means)
- `quality`: checks with counts, severities, Arabic/English labels and notes, example row numbers, exclusion reasons
- `baseline`: calibration and monitoring windows, μ₀, σ₀, observed/missing counts
- `descriptive`: overall / calibration / monitoring statistics
- `truth_source`: `null`, `"label_column"` or `"injection"`
- `calibration`: target ARL₀, calibrated L, h, (L_H, h_H), achieved ARL ± SE, seed, runs
- `detectors`: `ewma`, `cusum`, `hybrid` with parameters and metrics
- `comparison`: one row of metrics per detector
- `series`: one row per calendar period (value, n, missing, low_n, phase, z, baseline_mean, usual_low/usual_high = μ₀ ± 2σ₀, EWMA and limits, CUSUM C⁺/C⁻ and h, hybrid ratios, alarm and source, truth)
- `interpretation`: Arabic explanation (`pattern`, `headline`, `summary`, `points`, `cautions`)
- `warnings`, `disclaimers` (English and Arabic)
- `analysis_id`
