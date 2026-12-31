# PULSE X audit: existing EWMA, CUSUM and hybrid code (2026-12-20)

Read-only audit of the code that existed before PULSE X, and the corrections made
in the Python engine. Audit and corrections were done by an AI assistant (see
`AI_CONTRIBUTION_LOG.md`); the student team should re-check each finding against
the code.

## A. Legacy Node API (`apps/pulse-api`, unchanged)

| # | File | Finding | Why it matters | PULSE X correction |
|---|---|---|---|---|
| 1 | `services/analytics/ewma.service.js` | EWMA is applied to the weekly **rate of results outside clinical bands** (`clinical.thresholds.js`), not to the Hb level. | Mixes clinical cutoffs into the surveillance statistic; the brief requires them to stay separate. | Detectors use only the statistical baseline of mean Hb. WHO cutoffs are descriptive only (`hb.py`). |
| 2 | same, `baselineN = 4` | Baseline = first 4 weeks, and those weeks are also monitored. | 4 points give a very unstable mean and SD; in-sample baseline. | Reference period = min(52, T/2) periods, monitoring strictly after it (`baseline.py`). |
| 3 | same | Asymptotic, upper-only limit `UCL = mean + L·σ_z`, although `direction` "both" is accepted. | Decreases (anaemia-type changes) are never signalled. | Exact two-sided limits; direction both/up/down (`detectors.py`). |
| 4 | same | `alert = sigmaZ > 0 ? z > UCL : false`. | A flat baseline (SD = 0) silently turns alarms off. | σ₀ = 0 is an error with a message (`baseline.py`). |
| 5 | same | No explicit missing weeks; weeks without data simply do not exist in the series. | Delays and run lengths are counted in observed weeks, not calendar weeks. | Every calendar period exists; missing periods are skipped with state kept (`aggregation.py`). |
| 6 | `services/analytics/cusum.service.js` | Upper-only CUSUM, in-sample baseline (`baselineN` 6), no restart after a signal. | Same issues as 2–3; persistent alarms after one change. | Two-sided tabular CUSUM with restart. |
| 7 | `services/analytics/consensus.service.js` vs `routes/analytics.routes.js` | The service documents a "≥ 2 methods" rule; the route recomputes the decision from per-method results with a different rule. | Two definitions of the "hybrid" decision; neither calibrated. | One documented Hybrid OR rule, calibrated to the same ARL₀ as EWMA and CUSUM (`calibration.py`). |
| 8 | `config/clinical.thresholds.js` | `sexBands` replace age bands when sex is present, so children with M/F sex are not classified by age; bands have no cited source. | Wrong age classification; undocumented clinical ranges. | WHO 2024 Table 2 groups with citation; sex only splits 15–65 (`hb.py`). |
| 9 | whole repo | No automated tests before this branch. | Nothing verified the formulas. | 105 pytest tests, including hand-calculated cases. |

The Node API and its pages are kept in the repository (not deleted), but the
PULSE X app no longer shows them.

## B. Prototype v0.1 (this branch, before PULSE X) — corrected

| # | v0.1 behaviour | Correction |
|---|---|---|
| 1 | Hybrid OR used EWMA and CUSUM with their own uncalibrated limits, so its false-alarm rate was higher than either method. | Joint calibration: equal allocation A, solved so the OR rule has ARL₀ = target. |
| 2 | EWMA L = 3 and CUSUM h = 5 textbook values; methods not on the same false-alarm rate. | L and h calibrated from the reference period (bootstrap) to the same ARL₀. |
| 3 | Any indicator, no units. | Hb only; g/dL and g/L with conversion and mismatch checks. |
| 4 | No age groups. | WHO 2024 groups, data-sufficiency rule, refusal for groups with too little data. |
| 5 | EWMA did not restart after a signal. | All methods restart after a signal. |
| 6 | No experiment runner. | `experiments.py` with independent calibration seeds and paired evaluation. |
| 7 | Bilingual UI, generic charts. | Arabic-only seven-page app; baseline chart with labelled baseline, usual range and reference period. |

## C. Checks performed

- Hand-calculated cases (`docs/REFERENCE_CASES.md`) for EWMA, CUSUM, hybrid, metrics.
- Calibration reproduces published ARLs within Monte Carlo error (two-sided CUSUM h = 4: 169 vs 168; EWMA λ = 0.2, L = 2.962: 504 vs 500).
- End-to-end runs on all sample files; browser run through all seven pages (Playwright) with no console errors.
