# Methods, assumptions and limitations — Prototype v0.1

Everything below describes what the code does now. Items marked
**provisional** are convenience choices, not research-protocol decisions; they
are configurable and recorded in every exported result.

## 1. Input types (not interchangeable)

| Input | One row is | Period value | Period n |
|---|---|---|---|
| Aggregated, `mean` | a summary for one date/period | n-weighted mean of rows in the period if every row has n, otherwise the unweighted mean (flagged `weighted = false`) | Σ n |
| Aggregated, `count` | a count for one date/period | Σ counts | Σ n |
| Aggregated, statistic `rate` | as above | Σ counts / Σ n | Σ n |
| Individual records | one de-identified result | mean of results in the period | number of results |

No clinical reference ranges or medical interpretations are applied to any value.

## 2. Validation (nothing is silently repaired)

- Missing values are counted per mapped column.
- Dates: ISO dates, ISO weeks (`2025-W03`), Excel dates, and other formats (with an optional day-first switch or explicit format). Unreadable dates are reported and those rows excluded.
- Values: non-numeric values are reported and excluded. A single decimal comma (`13,1`) is read as `13.1`. Negative counts are excluded.
- Sample sizes ≤ 0 or non-numeric are reported and treated as unknown.
- Duplicates: fully identical rows are reported. In aggregated data a repeated date + indicator **blocks the analysis** unless the user chooses "keep the first row".
- Outliers: |modified z| = |0.6745 (x − median) / MAD| > 3.5 per indicator (**provisional** threshold). Reported only, never removed. Statistical flag, not a clinical judgement.

## 3. Periods and missing data

Weekly periods are ISO weeks starting Monday; monthly periods start on day 1.
Every calendar period between the first and last observation exists in the
series. Periods with no usable data are **missing**: they are never replaced by
zero or any other value. Detectors skip them and keep their state; delays are
counted in calendar periods (fixed v0.1 policy, matches the user-proposed
protocol item, not yet frozen).

## 4. Calibration (baseline) and monitoring

- Calibration window: user-chosen start/end, or the first min(52, T/2) periods (**provisional**).
- Monitoring window: every period after the calibration window. Detectors run on monitoring periods only, so calibration and test data never overlap.
- μ₀ = mean of observed calibration periods; σ₀ = sample SD (ddof = 1), or 1.4826 × MAD (option).
- At least 8 observed calibration periods (**provisional**). σ₀ = 0 is an error, not "no alarms".
- The baseline is estimated **before** any synthetic shift is injected; injection can only start inside the monitoring window (enforced, and tested).

## 5. Detectors (on z = (x − μ₀) / σ₀)

- **EWMA**: E₀ = 0, Eₜ = λzₜ + (1 − λ)Eₜ₋₁; limit L·√(λ/(2 − λ)·(1 − (1 − λ)^(2i))) with i = observed updates (exact) or the asymptotic L·√(λ/(2 − λ)). Alarm when Eₜ > limit (increase) or Eₜ < −limit (decrease). Defaults λ = 0.2, L = 3 (**provisional**, textbook values, not calibrated). No restart after alarm by default (**provisional**).
- **CUSUM** (tabular): C⁺ₜ = max(0, C⁺ₜ₋₁ + zₜ − k), C⁻ₜ = max(0, C⁻ₜ₋₁ − zₜ − k). Alarm when C > h. Defaults k = 0.5, h = 5 (**provisional**). Restart to 0 after alarm by default (**provisional**).
- **Hybrid OR** (**experimental**): alarm when EWMA or CUSUM alarms in the same period, each with its own uncalibrated limits. Its false-alarm rate is therefore expected to be higher than either component. It is *not* calibrated to an equal false-alarm rate in v0.1.
- Direction: both (default), increase only, or decrease only.

## 6. Metrics

Only computed when a known truth exists (a 0/1 label column in synthetic data,
or an injected shift). Period level on observed monitoring periods:
sensitivity = TP/(TP+FN), precision = TP/(TP+FP), false alarm rate = FP/(FP+TN).
Event level: detection delay = first alarm at/after onset − onset (calendar periods);
false alarms before onset. Compute time is wall-clock milliseconds for one run.
Undefined ratios (0/0) are reported as empty, not 0.

## 7. Known limitations

1. **Single-run numbers.** Metrics describe one series. They are not statistical estimates and cannot support claims that one method is better. The research question needs many simulated replicates, equal false-alarm calibration on separate calibration data, and pre-specified analysis (research protocol, not implemented in v0.1).
2. **Uncalibrated defaults.** λ, L, k, h are textbook values. EWMA and CUSUM are not tuned to the same in-control false-alarm rate, so their comparison here is not fair in the protocol sense.
3. **Hybrid OR is uncalibrated and experimental.**
4. **σ₀ ignores varying sample size.** The weekly series SD is used for every week; weeks with a smaller n are noisier than assumed. No n-adjusted standardisation yet.
5. **No seasonality or trend model.** The baseline is a constant mean.
6. **Autocorrelation** in weekly data is not modelled; it can raise false-alarm rates.
7. **Period-level precision/sensitivity** count every alarm period, so persistent alarms after detection inflate TP when there is no restart.
8. **Engine messages** (quality notes, errors) are partly English-only; screen labels are bilingual. Arabic wording needs review by a language reviewer and a science teacher.
9. **In-memory API** for one local user; no authentication; not for deployment or real patient data.
10. **Synthetic data** use simple Normal/Poisson models chosen to look plausible; they are not calibrated to any real population.
