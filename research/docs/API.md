# PULSE engine API (Prototype v0.1)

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
| GET | `/engine/samples` | – | list of synthetic sample files |
| POST | `/engine/samples/<name>` | – | same as upload, for a bundled synthetic sample |
| POST | `/engine/datasets` | multipart form, field `file` (.csv/.txt/.xlsx/.xlsm) | `{dataset_id, filename, sha256, n_rows, columns, preview[20], suggested_mapping}` |
| POST | `/engine/datasets/<id>/validate` | `{mapping, config?}` | `{quality}` data-quality report |
| POST | `/engine/analyses` | `{dataset_id, mapping, config}` | `{result}` full analysis (see below); 422 with `quality` if blocked |
| GET | `/engine/analyses/<id>/export/<fmt>` | `fmt` = `csv`, `xlsx`, `json`, `html`; `?inline=1` shows HTML in the browser | file download |

## `mapping`

```json
{
  "data_kind": "aggregated",        // or "records" (one row = one de-identified result)
  "date_col": "week_start",         // dates (2025-01-06) or ISO weeks (2025-W02)
  "indicator_col": "indicator",     // optional; else indicator_name is used
  "indicator_name": "HB",
  "value_col": "mean_value",
  "value_type": "mean",             // aggregated only: "mean" or "count"
  "sample_size_col": "n_tests",     // optional
  "label_col": "true_shift",        // optional 0/1 known truth (synthetic data only)
  "dayfirst": false,                // for ambiguous dates like 03/04/2025
  "date_format": null               // optional explicit format, e.g. "%d/%m/%Y"
}
```

## `config`

Any subset of the defaults returned by `/engine/defaults`; missing keys use
the (provisional) defaults. See `research/pulse_engine/config.py`.

## `result` (main keys)

- `engine_version`, `created_at`, `source` (file name, SHA-256), `mapping`, `config` (resolved)
- `quality`: checks with counts, severities and example row numbers
- `baseline`: calibration and monitoring windows, μ₀, σ₀, observed/missing counts
- `descriptive`: overall / calibration / monitoring statistics
- `truth_source`: `null`, `"label_column"` or `"injection"`
- `detectors`: `ewma`, `cusum`, `hybrid_or` with parameters and metrics
- `comparison`: one row of metrics per detector
- `series`: one row per calendar period (value, n, missing, phase, z, EWMA and limits, CUSUM C⁺/C⁻, alarms, truth)
- `warnings`, `disclaimers` (English and Arabic)
- `analysis_id`
