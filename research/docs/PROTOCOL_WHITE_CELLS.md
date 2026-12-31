# Protocol: early warning from white blood cells (fixed 2026-12-31)

Direction and method approved by Ahmad Qatoum (supervisor) on 2026-12-31. Written by AI (Claude) and committed
**before** the white-cell results of the five test hospitals were downloaded. Changes after this commit go
in the amendment log at the end, with a date and a reason. Students still have to review and be able to explain it.

## Question
Does the weekly share of high white-cell results in a laboratory rise before the officially registered
influenza cases rise, and by how many weeks?

Claim we may make: "before cases are officially registered". Never "before symptoms", never a diagnosis.

## Data
- Blood counts: Zenodo 21876478 (outpatients, Zhejiang, China, CC BY 4.0). Only weekly totals are kept in this repository.
- Answer key: WHO FluNet, China, share of influenza tests that are positive (national, all sources added).
- **Exploration** (already seen, never counted as a test): hospitals 1147 and 1151.
- **Final test** (white cells not seen before this commit): hospitals 1101, 1285, 11101, 11121 and 6.
  Their hemoglobin files were opened in earlier work, so the hospitals are not completely unknown to us.

## Rules
| Item | Rule |
|---|---|
| Marker | % of results above 10 ×10⁹/L in a Monday–Sunday week; same date and patient counted once; values outside 0.5–60 dropped |
| Usable week | at least 200 results; other weeks are missing and skipped |
| Usual level | mean and SD of usable weeks from 2024-05-06 to 2024-09-23 |
| Watch from | 2024-09-30 |
| Methods | EWMA (λ 0.2, L 2.40) and CUSUM (k 0.5, h 3.55), upward, each run alone |
| Decision | no method over its limit = normal; one = watch; both in the same week = alert; both restart after an alert |
| Official start | first week from 2024-09-30 with ≥10 % positive influenza tests: 2024-12-09 (already known) |
| Farrington | not run: it needs at least three past years and there are fewer than two |

A hospital is **eligible** with ≥12 usable reference weeks and ≥7 usable weeks among the ten from 2024-09-30 to 2024-12-02.

## Targets
1. **Early:** the first alert falls 1 to 8 weeks before the official start (weeks 2024-10-14 to 2024-12-02) in more
   than half of the eligible hospitals. An alert before 2024-10-14 counts as a false alarm, so that hospital fails.
2. **Quiet:** at most one alert per hospital from 2025-05-05 to 2025-09-22, in more than half of the hospitals that
   have ≥12 usable weeks in that period.

Also reported, without a target: EWMA alone, CUSUM alone, weeks of lead, tests per week, and **how often luck alone
would succeed** on target 1 (10 000 simulated hospitals with no signal: independent weeks, and weeks with
autocorrelation 0.3; seed 20261231).

One run. Results are published whatever they are.

## Known limits
One influenza wave, one province, national answer key, outpatients who often already feel ill. A usual winter rise
could look the same as a warning; one winter cannot separate them. The hospitals may share the same season, so they
are not five independent proofs.

## Amendment log
None.
