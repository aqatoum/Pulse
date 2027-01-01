# PULSE X — methods, assumptions, sources and limitations

PULSE X is a research and educational prototype for **JISETF 2027**
(Jordan International Science, Engineering and Technology Fair). It analyses
**hemoglobin (Hb) results that already exist**. It does not perform blood tests,
does not diagnose any person and does not recommend treatment. It looks for
unusual changes in **group averages** over time.

Team: Osama Qatoum (أسامة قطوم), Zaid Jbour (زيد جبور), Ali Saeed (علي سعيد),
supervised by Ahmad Qatoum (أحمد قطوم). Software was written with AI assistance;
see [`AI_CONTRIBUTION_LOG.md`](../../AI_CONTRIBUTION_LOG.md).

This file describes what the code does **now** (engine 0.1.0, PULSE X). Items
marked **provisional** are starting values chosen so the prototype runs; they are
team decisions still to be made and justified. Every exported result records the
exact settings used.

Two kinds of statements are kept apart:

- **Published evidence** (section 12, with links): WHO cutoffs, the EWMA and CUSUM definitions and their textbook run lengths.
- **Our own results** (section 10): produced by this software on synthetic data. They describe the methods under a model; they are not evidence about real populations.

---

## 1. Research question

Does combining EWMA and CUSUM in a hybrid rule detect persistent changes in
aggregated laboratory indicators (here: weekly mean Hb) better than either method
alone, under different noise levels, missing-data rates and sample sizes, **when all
three methods have the same false-alarm rate**?

## 2. Units

- Supported units: **g/dL**, **g/L** and **mmol/L**. 1 g/dL = 10 g/L. Other units are rejected and the rows are excluded with the reason recorded.
- **mmol/L has two forms** that differ fourfold: Hb(Fe), single chains, 16 114.5 g/mol, so 1 mmol/L = 1.61145 g/dL; and Hb4, whole molecules, 64 458 g/mol, so 1 mmol/L = 6.4458 g/dL (molar masses: BIPM report CCQM-P201; monomer factor also at unitslab.com/node/7; the confusion is described by Lodemann et al. 2010, *Ann Hematol* 89:209). The form is proposed only when the group median fits one of them (4–12.5 or 1.2–3.5); otherwise the user must choose, and until then those rows are excluded.
- **Unclear units are asked, not guessed.** Order: unit column, then the column title ("Hb (g/L)"), then the median size when only one unit is possible for a group average (50–250 → g/L, 11.5–20 → g/dL, 1.2–3.5 → mmol/L Hb4). Between 5 and 11.5 both g/dL and mmol/L (Fe) are possible, so the user must choose. The limits are **provisional**.
- Every conversion is shown before the analysis: number of rows, factor, and a real example from the file. The numbers in the file are never changed in any other way.
- Dates: ISO dates, ISO weeks, Excel day numbers, and day/month/year or month/day/year. If the order cannot be seen in the file, day first is proposed and the user is told to check it. Arabic digits and decimal marks are read.
- Files with identifying columns (name, patient number, national number, phone, email) are refused.
- Internally every value is converted to g/L (`value_g_l`) and also to the chosen display unit (g/dL by default). WHO cutoffs are stored in g/L as published.
- A unit/size mismatch check catches obvious mix-ups: a "g/L" value below 30 looks like g/dL, and a "g/dL" value above 30 looks like g/L. Those rows are **excluded and reported**, never silently "fixed" (adult Hb is about 120–170 g/L = 12–17 g/dL).
- If the unit is still unknown, the analysis is blocked.

## 3. Age groups and WHO reference cutoffs (descriptive only)

Source: WHO (2024) *Guideline on haemoglobin cutoffs to define anaemia in
individuals and populations*, ISBN 978-92-4-008854-2, Table 2 (cutoffs in g/L).

| Group (code) | WHO anaemia cutoff (Hb below) |
|---|---|
| under 6 months (`u6m`) | none given |
| 6–23 months (`m6_23`) | 105 g/L |
| 24–59 months (`m24_59`) | 110 g/L |
| 5–11 years (`y5_11`) | 115 g/L |
| 12–14 years (`y12_14`) | 120 g/L |
| 15–65 years, women, not pregnant (`y15_65_f`) | 120 g/L |
| 15–65 years, men (`y15_65_m`) | 130 g/L |
| 15–65 years, sex not recorded (`y15_65_u`) | none applied |
| over 65 years (`y65p`) | none given |
| pregnancy, 1st / 2nd / 3rd trimester | 110 / 105 / 110 g/L |

Rules in code (`pulse_engine/hb.py`):

- Age in **months** is classified exactly. Age in whole **years**: 0 → `unknown` (cannot tell <6 months from 6–11 months), 1 → 6–23 months, 2–4 → 24–59 months, 5–11, 12–14, 15–65 (65 included), 66+ → over 65.
- WHO lists 12–14 year-olds with one cutoff for both sexes; it is applied only when sex is recorded. Pregnant girls/women use the trimester cutoff.
- Females 12–65 with no recorded pregnancy status: **not classified** by default (`pregnancy_policy = do_not_classify`), or treated as not pregnant if the team chooses `assume_not_pregnant` (**provisional**, team decision).
- Altitude and smoking adjustments in the WHO guideline are **not applied** (no data on either).
- **These cutoffs are used only to describe the data** ("share below the WHO cutoff"). They are never used as the statistical baseline and never used by the detectors.

## 4. Clinical reference vs statistical baseline

| | Clinical reference (WHO cutoff) | Statistical baseline |
|---|---|---|
| Question | Is one person's Hb below a published threshold? | Is this week's **group average** unusual compared with this population's own recent stable period? |
| Comes from | Published guideline | The data's reference period |
| Used by detectors | Never | Always |

## 5. Data validation (nothing is silently repaired)

Checks (each with a count, Arabic and English labels, and example rows):
missing mapped columns or values, rows that are not Hb tests (`test_col`), invalid
dates, non-numeric Hb, zero/negative Hb, unsupported or missing units, unit
conversions, unit/size mismatch, invalid sample sizes, invalid sex, invalid
pregnancy values, pregnancy recorded for males (ignored), unusable ages, invalid
known-change labels, exact duplicate rows (kept by default, reported), repeated
dates in aggregated data (block the analysis unless "keep first row" is chosen),
statistical outliers (|modified z| > 3.5, **provisional**; reported only, never removed).

Every excluded row has a recorded reason. Missing values are never replaced by zero
or by a "normal" value.

## 6. Aggregation and missing periods

- Periods: ISO weeks (Monday start) or calendar months. Every period between the first and last date exists in the series.
- Individual records → period value = mean Hb of the selected group; n = number of tests.
- Aggregated input (one row per period) → used as provided; age groups are not possible.
- A period with fewer than `min_n_per_period` = 10 tests (**provisional**) is treated as **missing**.
- Missing periods are skipped; detectors keep their state; nothing is imputed; detection delay counts calendar periods.
- **Minimum data for a separate age-group baseline:** at least 80 % of periods must have ≥ `min_n_per_period` tests (**provisional**). Otherwise the group is marked "not sufficient" and its analysis is refused, with a message suggesting all ages, monthly periods or more data.

## 7. Statistical baseline

- Reference (calibration) period: the first min(52, T/2) periods (**provisional**: one full year when possible so all seasons are included), or a user-chosen start/end or length.
- Monitoring period: every period **after** the reference period. The baseline never uses monitoring data.
- μ₀ = mean of observed reference-period values; σ₀ = sample SD (ddof = 1) of those values (option: 1.4826 × MAD). At least 8 observed reference periods; σ₀ = 0 is an error.
- Stability check of the reference period: OLS slope with a 95 % CI and lag-1 autocorrelation; a CI excluding 0 or |r₁| > 0.3 (**provisional**) raises a warning.
- Chart: the baseline is drawn as one horizontal line at μ₀ labelled "خط الأساس"; the shaded band μ₀ ± 2σ₀ is labelled "المدى المعتاد" (where most weekly means fall when nothing changes); the reference period is shaded and labelled "فترة المرجع". The band is a visual guide only; detectors use their own limits.
- Synthetic changes, when injected, are added only **after** the baseline is estimated and only inside the monitoring period (enforced and tested).

## 8. Detectors (on zₜ = (xₜ − μ₀) / σ₀)

- **EWMA** (Roberts 1959): E₀ = 0, Eₜ = λzₜ + (1 − λ)Eₜ₋₁. Exact limit ±L·√(λ/(2−λ)·(1 − (1−λ)^{2i})), i = number of observed updates since start or last signal. λ = 0.2 (**provisional**).
- **CUSUM** (Page 1954), two-sided tabular: C⁺ₜ = max(0, C⁺ₜ₋₁ + zₜ − k), C⁻ₜ = max(0, C⁻ₜ₋₁ − zₜ − k); signal when C > h. k = 0.5 (**provisional**, tuned to a 1σ₀ shift).
- **Hybrid OR rule (PULSE X definition):** EWMA(λ, L_H) and CUSUM(k, h_H) run side by side on the same z; a signal at period t when **either** exceeds its own limit; after any signal **both** restart from zero. The chart shows each part as a fraction of its limit (a signal means a value above 1). It is a combination of two rules, not a new statistic. Related idea in the literature: combined Shewhart–CUSUM schemes (Lucas 1982).
- All methods restart after a signal; direction = both (increase or decrease).

## 9. Fair calibration (same false-alarm rate)

All three methods are calibrated to the same in-control average run length
ARL₀ = 104 weeks (**provisional**: on average one false alarm every two years when nothing changes; 24 months for monthly data).

- Data used: only the reference period. In-control series are drawn by resampling the reference-period z values (bootstrap, default) or from N(0, 1).
- For each simulated series the running maximum of each score gives the first-passage time for any threshold; bisection finds L and h with ARL₀ = target. Common random numbers, fixed seed 20261220, censoring at 10 × target, 2,000 series in the app (1,000 in experiments).
- Hybrid: equal allocation — both parts are set to the same single-method ARL A; A is then solved so the OR rule's ARL₀ equals the target. Typical result: A ≈ 130, L_H ≈ 2.45–2.55 versus L ≈ 2.37–2.45, h_H ≈ 3.65–3.85 versus h ≈ 3.45–3.6.
- Checks against published values (normal data, 4,000 runs, `tests/test_calibration.py`): two-sided CUSUM k = 0.5, h = 4 → ARL₀ ≈ 169 (published ≈ 168); EWMA λ = 0.2, L = 2.962 (asymptotic) → ≈ 504 (published 500, Lucas & Saccucci 1990).

## 10. Simulation experiment (our results, synthetic data only)

Script: `python scripts/run_experiments.py` → `experiments/main/` (results.csv,
paired_delays.csv, calibrations.json, manifest.json, SUMMARY.md). Engine 0.1.0, run
2026-12-20, 16.6 s.

- Model: weekly mean Hb, μ = 130 g/L, between-week SD τ = 1 g/L, individual SD 10 or 14 g/L, n = 30 or 100 tests/week, missing weeks 0 / 10 / 20 %, step change 0 / −1 / −2 / −3 g/L starting at monitoring week 27; reference period 52 weeks (estimated per replicate); monitoring 104 weeks; detection window 52 weeks.
- 1,000 replicates per cell (paired across methods, seed 2000); calibration on 1,000 independent null datasets per condition (seed 1000), including baseline estimation.
- Reported: false-alarm rate per stable week, detection probability, mean and median delay, missing share, run time.

Findings (full tables in `experiments/main/SUMMARY.md`):

1. Calibration reached ARL₀ ≈ 104 (within ±1 SE) for all three methods in all four conditions.
2. False alarms per stable week (no-change scenarios) were 0.013–0.017 for all methods, above 1/104 ≈ 0.0096, because the baseline is estimated from only 52 weeks. The three methods were similar.
3. Detection probability within 52 weeks: 0.70–0.98 for −1 g/L, 0.95–1.00 for −2 g/L, ≥ 0.999 for −3 g/L.
4. Hybrid minus single-method mean delay: 68 of 72 paired comparisons had a 95 % CI including 0. The 4 others (n = 100, −3 g/L, hybrid vs EWMA) favoured the hybrid by 0.12–0.18 weeks (about 1 day). The CIs are not adjusted for 72 comparisons. **This experiment does not show that the hybrid is better.**

These are exploratory results of a prototype; the research protocol (primary
endpoint, multiplicity control, practical-significance margin) has not been frozen.

## 11. Data sources and the public dataset search

- No identifiable patient data are used. All sample files in `research/samples/` are **synthetic** (seed 20261220) and say so in every row (`data_origin`) and in the app.
- Public Hb datasets checked (2026-12-20):
  - **NHANES 2017–2018 Complete Blood Count (CBC_J)**, US CDC/NCHS, variable `LBXHGB` (g/dL), ages 1+, US government public-domain data. Records have no examination date (only a 6-month period), so a weekly time series cannot be built. <https://wwwn.cdc.gov/Nchs/Nhanes/2017-2018/CBC_J.htm>
  - **Mendeley Data, "Raw Hematological Dataset for Anemia Analysis and Classification"**, DOI 10.17632/tnswkb4bt8.1, Bangladesh, CC BY 4.0, ≈1,000 rows. No dates and units not stated. <https://data.mendeley.com/datasets/tnswkb4bt8/1>
  - Kaggle anaemia datasets: licence or provenance unclear; not used.
- Conclusion: no public Hb dataset with usable test dates was found, so the time-series work uses clearly labelled synthetic data. The cross-sectional sets could later serve only for unit/age checks, not for surveillance validation.
- Public-data validation has therefore **not** been performed.

## 12. References (published evidence)

1. World Health Organization (2024). *Guideline on haemoglobin cutoffs to define anaemia in individuals and populations.* Geneva: WHO. ISBN 978-92-4-008854-2. <https://www.who.int/publications/i/item/9789240088542>
2. Roberts, S. W. (1959). Control chart tests based on geometric moving averages. *Technometrics*, 1(3), 239–250. <https://www.jstor.org/stable/1271439>
3. Page, E. S. (1954). Continuous inspection schemes. *Biometrika*, 41(1–2), 100–115. <https://academic.oup.com/biomet/issue/41/1-2>
4. Lucas, J. M., & Saccucci, M. S. (1990). Exponentially weighted moving average control schemes: properties and enhancements. *Technometrics*, 32(1), 1–12. <https://www.stat.cmu.edu/technometrics/90-00/vol-32-01/v3201001.pdf>
5. Lucas, J. M. (1982). Combined Shewhart–CUSUM quality control schemes. *Journal of Quality Technology*, 14(2), 51–59. <https://doi.org/10.1080/00224065.1982.11978790>
6. Montgomery, D. C. *Introduction to Statistical Quality Control* (textbook; EWMA and CUSUM chapters, two-sided CUSUM ARL tables).

Links were found by web search on 2026-12-20; this build environment could not open
who.int, doi.org, cdc.gov or mendeley.com directly, so the team should click each link once.

## 13. Limitations

1. Synthetic data only; no real-world or public-data validation; no claim of outbreak or anaemia prediction.
2. Constant baseline: no seasonality or trend model. Autocorrelation is checked but not modelled.
3. σ₀ is the SD of period means; weeks with fewer tests are noisier than assumed (no n-adjusted standardisation).
4. False-alarm rate in practice is above the target because μ₀, σ₀ are estimated from a short reference period.
5. One hybrid rule (OR, equal allocation) is implemented; others (AND, CUSUM of EWMA) are not.
6. Single-file results in the app describe one series only; they are not statistical comparisons.
7. In "all ages" analyses of the sample file, the known change affects only the 5–11 group, so it is diluted; the label marks the change period for every row.
8. The API server is local, single-user, in-memory and without authentication: do not put it on a public server. The public link (`docs/ONE_LINK_AR.md`) has no server; the same engine runs inside each visitor's browser and files stay on the device. Neither version is for real patient data.
9. Arabic wording should be reviewed by a language reviewer and a science teacher; the team must be able to explain every statement.

## 14. Test scenarios and automatic explanation (added 2026-12-31)

**Standards followed.** There is no single world standard for this kind of tool. The test design copies
what published evaluations in the same field have in common:

| Practice | Source | In PULSE X |
|---|---|---|
| Separate a reference period from the monitored period | Woodall 2006 (Phase I / Phase II) | weeks 1–52, then 53–104 |
| Tune on one part of the data, verify on another | Loh et al. 2020 (IFCC) | limits come from the reference weeks only |
| Add an artificial change of known size, in both directions, for a sustained time | Loh et al. 2020 | drop, rise |
| Run on data with no change and count false alarms | Loh et al. 2020; Jackson et al. 2007 | stable, low from the start |
| Changes of different sizes, lengths and shapes | Jackson et al. 2007 | small, large, temporary, one week |
| Seasonality in the background | Bédubourg & Le Strat 2017 | seasonal |
| Abrupt and gradual errors | Zhaxi et al. 2026 | step and gradual |
| Report detection, timeliness and false alarms | all of the above | same three measures |

The sizes, the 104-week length and the missing-weeks scenario are our own choices.

**Data** (`pulse_engine/scenarios.py`): individual Hb of an imaginary laboratory, ages 5–11, mean 12.8 g/dL,
person SD 1.1, ~60 tests a week, between-week SD 0.05 (illustrative values). The usual SD of a weekly
mean is 0.15 g/dL. Changes start in week 65: small 1 SD, large and rise 2 SD, gradual to 2 SD in 26 weeks,
temporary 2 SD for 8 weeks, one week 4 SD, seasonal ±1 SD over 52 weeks. The same sample number uses the same
random results in every scenario. The first sample shown is the project seed 20261220; it was not chosen for
its result, and it contains false alarms.

**Repetition** (`scripts/run_scenarios.py`, 500 new samples per scenario, analysed as in the app;
`experiments/scenarios/results.json`):

- Sustained changes were detected in 99.6–100 % of samples by every method (missing weeks: 99.6–99.8 %). Mean delay: large drop 1.8–1.9 weeks, small drop 5.9–6.2, small drop with missing weeks about 7.5, gradual about 11.4–11.5.
- One odd week (4 SD) was caught in that week in 52 % (EWMA), 63 % (CUSUM), 59 % (hybrid) of samples. These methods are built for lasting changes.
- **False alarms are more frequent than the target suggests.** In stable data 53–54 % of samples had at least one false alarm in 52 weeks; with an ARL₀ of exactly 104 about 39 % would be expected. The limits treat μ₀ and σ₀ as known although they are estimated from 52 weeks, a known effect (Jones et al. 2001; Jones-Farmer et al. 2004).
- **Seasonal data break the constant baseline**: 96–97 % of samples had a false alarm in a year. PULSE X warns when the reference weeks are autocorrelated but does not model seasons.
- The three methods were close in every scenario. No superiority of the hybrid is claimed, and no test between methods was made here.

**Explanation** (`pulse_engine/interpret.py`): rules sort the hybrid signals into none, isolated, new,
persistent, ended or mixed, then fill fixed Arabic sentences with the numbers of the analysis. No AI runs in the app.
The rules are **provisional** and were written before the repetition was run. Measured quality: stable data were called
"persistent change" in 5 % of samples; a real small drop was called "temporary, back to usual" in 29 %, which is wrong,
because the last 8 weeks alone cannot always separate a small shift from the usual level.

Sources: Jackson ML et al. 2007, *BMC Med Inform Decis Mak* 7:6, <https://pmc.ncbi.nlm.nih.gov/articles/PMC1821319/> ·
Bédubourg G, Le Strat Y 2017, *PLoS ONE* 12(7):e0181227, <https://pmc.ncbi.nlm.nih.gov/articles/PMC5513450/> ·
Loh TP et al. 2020 (IFCC), *Clin Chem Lab Med* 58(8):1205–1213, <https://doi.org/10.1515/cclm-2019-1024> ·
Woodall WH 2006, *J Qual Technol* 38(2):89–104 ·
Zhaxi B et al. 2026, <https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12839619/> ·
Jones LA et al. 2001, *Technometrics* 43(2):156–167 (abstract read) ·
Jones-Farmer LA et al. 2004, *J Qual Technol* 36:95–108 (abstract read).

## 15. White cells: early warning on real data (added 2026-12-31)

Rules, targets and limits were committed in `PROTOCOL_WHITE_CELLS.md` before the test data were opened, and were not
changed afterwards. One run; output in `experiments/white_cells/results.json`.

| Hospital | Role | Results | Usual → wave (16 Dec–20 Jan) | First alert | Lead before 2024-12-09 | Alerts May–Sep 2025 |
|---|---|---|---|---|---|---|
| 1147 | explored | 47,850 | 6.3 % → 8.1 % | 2024-11-25 | 2 weeks | 3 |
| 1151 (corrected 2027-01-01) | explored | 194,201 | 6.2 % → 7.8 % | 2024-12-02 | 1 week | 4 |
| **1285** | **final test** | 128,515 | 6.8 % → 8.7 % | 2024-12-09 | **0 weeks** | 0 |
| 1101, 11101, 11121, 6 | final test, **not eligible** | 223,553 | – | – | – | – |

- **Target 1 (early): not met.** Only one of the five test hospitals had data before April 2025, and its alert came in
  the start week, not before it. The start dates of the other four should have been checked before the protocol was fixed.
- **Target 2 (quiet): met by the one hospital that could be judged.** That is too little to generalise.
- **Correction, 2027-01-01.** The weekly file of 1151 lacked two source files, so 41 weeks of 2025 were empty and two were partial. The completed
  file comes from another project thread; we checked that the 45 untouched weeks are identical and that no week lost results, not the raw files. Rules unchanged.
  The first alert and both targets are unchanged (1151 was explored, never a test). Its wave level falls from 8.4 % to 7.8 %, and it has
  4 alerts in the quiet months, when influenza positivity was at most 3.2 %. Both explored hospitals therefore miss the quiet level (at most one).
  1285 has no usable week after 25 August 2025 (17 of 21 quiet weeks); the cause was not checked.
- EWMA alone and CUSUM alone first signalled in: 1147 both 25 Nov; 1151 EWMA 25 Nov, CUSUM 2 Dec; 1285 both 9 Dec.
- **Luck:** with no signal at all, 6 % of simulated hospitals (13 % with autocorrelation 0.3) would still have met target 1.
- **False alarms** (`scripts/false_alarms.py`, synthetic, final limits, usual level estimated from 21 weeks, 52 watched
  weeks): at least one alert in 27 % of stable years (EWMA alone 32 %, CUSUM alone 32 %), 46 % with autocorrelation 0.3,
  and 100 % when a yearly season of 1 SD is added.
- **Season is the main alternative explanation.** White cells are higher in winter–spring in the general US population
  (NHANES analysis, <https://pubmed.ncbi.nlm.nih.gov/26544180/>). One winter cannot separate season from wave.

What the data support: the weekly share rose in the same weeks as the influenza wave in all three hospitals that have
autumn 2024 data. What they do not support yet: that the alert reliably comes **before** the registered wave.

### 15.1 White-cell files uploaded by a user (`pulse_engine/white_file.py`)

- Individual results (date, value, unit) or weekly counts (results, results above 10 ×10⁹/L). Same marker, limits and three levels as above.
- Units: 10⁹/L, 10³/µL and K/µL are equal; cells/µL and /mm³ are divided by 1000. Order: unit column, column title, then the
  median (3–30 or 3,000–30,000). Anything else is asked, never guessed. Every conversion is shown.
- Usual period: the first 21 usable weeks when at least 29 exist, otherwise the first 12. The user can change it. This default
  is a convenience, not part of the protocol: only the user knows which months were quiet.
- **Weeks run from Sunday to Saturday** for files with dates of results or daily totals (requested by Ahmad Qatoum, 2026-12-31). A file
  whose dates all fall on one weekday is already weekly and keeps its weeks. The protocol and the real hospital files keep
  Monday weeks: only weekly totals were stored, so they cannot be regrouped, and the final-test results are unchanged.
- The first and last week of a file are left out when they hold fewer than half the results of the median week, because the file may
  start or stop mid-week. This is our choice, not tested in a simulation. It does not apply to files that are already weekly.
- The headline is the decision for the **last usable week**; earlier alerts are counted in a separate sentence.
- A week needs 200 results; 100 or 50 can be chosen, with a warning.
- Repeated results of one person cannot be removed, because files with patient identifiers are refused.
- Examples: hospital 1151 stopped at three weeks in a row (18 Nov normal, 25 Nov watch, 2 Dec 2024 alert), the whole file of 1285 (its data stop in August 2025), and
  four synthetic files (project seed). **The stopping weeks were chosen to show each outcome**, two of them to show a false alert, and
  the page says so. The levels are calculated from the data; nothing in the data was changed. 1151 was explored before the protocol, so it
  illustrates the rule and is not evidence. Other draws are shown as they come out.
- Blank results, unreadable dates and impossible values are left out; the number and the reason are always shown.

- Example with three votes on real data (added 2026-12-31): Klinikum Lippe, Germany (doi 10.5281/zenodo.15674541, CC BY 4.0), weekly totals in
  `experiments/white_cells/weekly_lippe.csv`, prepared in another project thread. 172 weeks; with the default of 156 usual weeks all 16
  watched weeks are normal. **With the first 21 weeks as usual level instead, 7 of 151 weeks are alerts and 6 are watch**, so the calm result
  depends on the long baseline. The three strongest are 52 weeks apart, when tests fall by about 30 %; a yearly holiday is a possible reason, not
  proven. The source moved its dates by an unknown amount; Saturday and Sunday were inferred from the two quiet days. The site shows week
  numbers only and compares them with no season or wave. Hospital patients, usual share 24 %: not a community.

### 15.2 Third vote: Farrington (added 2026-12-31, after the final test)

- **Method.** `pulse_engine/farrington.py`: quasi-Poisson log-linear model (Farrington et al. 1996, *J R Stat Soc A* 159:547–563) on
  the same week ±3 in the last 3 to 5 years, with down-weighting of past outbreaks, a trend only when p < 0.05 and it does not
  extrapolate, and an upper limit on the 2/3-power scale. No signal with fewer than 5 high results in 4 weeks.
- **Suitable for a share?** The method is for counts. We model the *number* of high results with the number of results as an
  offset, so the expected value is a rate and a busy week is not a signal. The improved method in R offers the same offset.
- **Limit.** One-sided 1 %, about one false signal in 100 weeks, to be close to EWMA and CUSUM (one in 104 each on normal noise).
  Fixed before the simulation below was run; not changed afterwards.
- **Check.** Limits equal those of `algo.farrington` (R package surveillance 1.22.1) to five digits on simulated counts with
  constant size, with and without trend (`tests/test_farrington.py`). The offset has its own test, not a comparison with R.
- **When it votes.** Only with at least 4 usable weeks out of 7 in each of three past years. The Chinese files are shorter than two
  years, so there it never votes and **the results of the final test are unchanged**.
- **Restart.** EWMA and CUSUM start again after any alert (two votes). Farrington has no memory.
- **Usual level of long files.** A file with more than three years learns from its first 156 weeks, so every season is included.
  Since 2026-12-31 this needs 4 further weeks to watch instead of 8, so that the short winter example uses the same rule as the others.

False alerts and detection (`scripts/three_methods.py`, synthetic, 1000 four-year samples, 1000 results a week):

| Share of watched years with at least one signal | EWMA | CUSUM | Farrington | EWMA + CUSUM rule | three-vote rule |
|---|---|---|---|---|---|
| Nothing changes | 26 % | 26 % | 50 % | 19 % | **23 %** |
| Ordinary winter, results 4 % higher | 84 % | 80 % | 46 % | 78 % | **78 %** |

A 4 % rise for ten weeks was found in every sample, by the median in week 2, with either rule. So **the third vote brought no clear
gain in these simulations**, and it adds a few false alerts. Farrington handles winter better, but EWMA and CUSUM together can
still outvote it. A seasonal usual level for EWMA and CUSUM is the obvious next improvement; it is not done and needs approval.

### 15.3 Would two weeks in a row be better? (exploratory, 2026-12-31; the site does not use it)

Rule tested: alert only in the second of two consecutive usable weeks with two or more votes. The rule and measures were committed
before the run (`scripts/two_weeks.py`); 2000 new synthetic samples per row, output in `experiments/white_cells/two_weeks.json`.

| | Rule of the site | Two weeks in a row |
|---|---|---|
| Years with a false alert, nothing changes | 23 % | 10 % |
| Years with a false alert, ordinary winter (+4 %) | 76 % | 61 % |
| Ten-week rise of 4 % found / median week | 100 % / week 2 | 100 % / week 3 |
| Ten-week rise of 2 % found / median week | 93 % / week 5 | 85 % / week 6 |

On the real files (already seen, so not a test) the first alert would move from 9 to 16 Dec 2024 (hospital 1285), from 2 to 9 Dec
(1151) and from 25 Nov 2024 to 6 Jan 2025 (1147); the wave started on 9 Dec. No hospital would then be ahead of the wave. The full first
draw of "nothing changes" would still show a false alert.
