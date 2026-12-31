# Hand-calculated reference cases (EWMA, CUSUM, Hybrid OR, metrics)

These small cases can be checked with a pencil and a calculator. The automated
tests in `research/tests/test_reference_cases.py` assert exactly these numbers.

> Provenance: these cases and their arithmetic were prepared by an AI assistant
> (see `AI_CONTRIBUTION_LOG.md`). They should be re-checked by hand by the student
> and the supervisor before they are relied on as independent evidence.

## S1. Standardisation

Baseline from the calibration window: μ₀ = 10, σ₀ = 2. Formula z = (x − μ₀) / σ₀.

| t | x  | z = (x − 10) / 2 |
|---|----|------------------|
| 1 | 10 | 0  |
| 2 | 12 | 1  |
| 3 | 14 | 2  |
| 4 | 8  | −1 |
| 5 | 18 | 4  |

The cases below use z = [0, 1, 2, −1, 4].

## E1. EWMA, λ = 0.5, L = 3, exact (time-varying) limits

E₀ = 0, Eₜ = λ·zₜ + (1 − λ)·Eₜ₋₁ = 0.5·zₜ + 0.5·Eₜ₋₁

Limit at the i-th observed update: L·√( λ/(2 − λ) · (1 − (1 − λ)^(2i)) ) = 3·√( (1/3)·(1 − 0.25^i) )

| t | z  | Eₜ                         | 1 − 0.25^i | limit = 3·√(that/3) | alarm? (Eₜ > limit or Eₜ < −limit) |
|---|----|----------------------------|-----------|---------------------|------|
| 1 | 0  | 0.5·0 + 0.5·0 = **0**      | 0.75      | 3·√0.25 = **1.5**    | no |
| 2 | 1  | 0.5·1 + 0.5·0 = **0.5**    | 0.9375    | 3·√0.3125 = **1.677051** | no |
| 3 | 2  | 0.5·2 + 0.5·0.5 = **1.25** | 0.984375  | 3·√0.328125 = **1.718466** | no |
| 4 | −1 | −0.5 + 0.625 = **0.125**   | 0.99609375 | **1.728665** | no |
| 5 | 4  | 2 + 0.0625 = **2.0625**    | 0.9990234 | **1.731205** | **yes** (2.0625 > 1.7312) |

**E1b (asymptotic limit):** L·√(λ/(2 − λ)) = 3·√(1/3) = **1.732051** for every t; alarm again only at t = 5.

## E2. EWMA with a missing period (λ = 0.5)

z = [1, missing, 1]. The missing period is skipped and the state is kept.

- t = 1: E = 0.5·1 + 0.5·0 = 0.5; i = 1, limit 1.5
- t = 2: missing → no statistic, no alarm, E stays 0.5, i stays 1
- t = 3: E = 0.5·1 + 0.5·0.5 = **0.75**; i = 2 (second *observed* update), limit **1.677051**

## E3. EWMA direction (λ = 0.5, L = 3)

z = [−4, −4] → E = [−2, −3]; limits [1.5, 1.677]. Both are below −limit, so
"decrease only" alarms twice and "increase only" never alarms.

## E4. EWMA restart after alarm (λ = 0.5)

z = [4, 0]: E₁ = 2 > 1.5 → alarm, then E and i restart at 0. E₂ = 0.5·0 + 0.5·0 = **0**, limit back to **1.5**.

## C1. Tabular CUSUM, k = 0.5, h = 2

C⁺ₜ = max(0, C⁺ₜ₋₁ + zₜ − k), C⁻ₜ = max(0, C⁻ₜ₋₁ − zₜ − k), alarm when C⁺ > h or C⁻ > h (strictly greater).

| t | z  | C⁺                          | C⁻                          | alarm |
|---|----|-----------------------------|-----------------------------|-------|
| 1 | 0  | max(0, 0 + 0 − 0.5) = 0     | max(0, 0 − 0 − 0.5) = 0     | no |
| 2 | 1  | max(0, 0 + 1 − 0.5) = 0.5   | max(0, 0 − 1 − 0.5) = 0     | no |
| 3 | 2  | 0.5 + 2 − 0.5 = **2.0**     | 0                           | **no** (2.0 is not > 2) |
| 4 | −1 | 2.0 − 1 − 0.5 = 0.5         | 0 + 1 − 0.5 = 0.5           | no |
| 5 | 4  | 0.5 + 4 − 0.5 = **4.0**     | max(0, 0.5 − 4 − 0.5) = 0   | **yes** |

## C2. CUSUM downward shift, k = 0.5, h = 3

z = [−1, −2, −3]: C⁻ = 0.5, 2.0, **4.5** → alarm at t = 3. C⁺ stays 0. With "increase only" there is no alarm.

## C3. CUSUM restart after alarm, k = 0.5, h = 4

z = [3, 3, 3]
- with restart: C⁺ = 2.5, **5.0** (alarm, restart to 0), 2.5 → alarms [no, yes, no]
- without restart: C⁺ = 2.5, 5.0, 7.5 → alarms [no, yes, yes]

## C4. CUSUM with a missing period, k = 0.5

z = [1, missing, 1] → C⁺ = 0.5, (missing), **1.0**.

## H1. Hybrid OR (experimental)

EWMA alarms [0, 1, 0, 1], CUSUM alarms [0, 0, 1, 1] → Hybrid OR [0, 1, 1, 1].

## M1. Metrics

alarm = [0, 1, 0, 0, 1, 1], truth = [0, 0, 0, 1, 1, 1], all periods observed.

- TP = 2 (t5, t6), FP = 1 (t2), FN = 1 (t4), TN = 2 (t1, t3)
- sensitivity = 2/3, precision = 2/3, false alarm rate = FP/(FP+TN) = 1/3
- onset = index 3 (4th period); first alarm at or after onset = index 4 → **delay = 1 period**
- false alarms before onset = 1

## M2. Delay counts calendar periods

Same truth, alarms only at indices 4 and 5, but index 3 is missing (not observed):
delay is still **1** (calendar periods), and the missing period is not counted as a false negative.

## M4. Undefined values

With no alarms at all, precision = TP/(TP+FP) = 0/0 is **undefined** (reported as empty, not 0).

## HR1. Hybrid OR rule (PULSE X definition)

z = [0, 1, 2, −1, 4]; EWMA λ = 0.5, L = 3, exact limits; CUSUM k = 0.5, h = 2;
both restart after a signal. Each part is shown as a fraction of its own limit:
EWMA |Eₜ| / (L·cₜ) with cₜ = √(λ/(2−λ)·(1−(1−λ)^{2t})), CUSUM max(C⁺, C⁻) / h.

| t | z | Eₜ | cₜ | EWMA ratio | C⁺ | C⁻ | CUSUM ratio | signal |
|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 0 | 0.5 | 0 | 0 | 0 | 0 | no |
| 2 | 1 | 0.5 | 0.559017 | 0.298142 | 0.5 | 0 | 0.25 | no |
| 3 | 2 | 1.25 | 0.572822 | 0.727393 | 2.0 | 0 | 1.0 | no (1.0 is not > 1) |
| 4 | −1 | 0.125 | 0.576222 | 0.072310 | 0.5 | 0.5 | 0.25 | no |
| 5 | 4 | 2.0625 | 0.577068 | 1.191367 | 4.0 | 0 | 2.0 | **yes, both parts** |

## HR2. Hybrid restart and missing period

z = [4, missing, 0], same settings: signal at t = 1 (both parts restart), t = 2 is
skipped (no value, state kept), t = 3 both ratios are 0.
