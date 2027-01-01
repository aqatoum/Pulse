# AI contribution log

This log records work done by AI tools on PULSE, so that authorship is never
misrepresented. PULSE is registered in the student's name; the student must be
able to explain and defend everything listed here. Entries are factual: what
the AI produced, who directed it, and what still needs human checking.

Provenance codes: **AI** = produced by AI; **AI→S** = produced by AI, reviewed by the
student; **S+AI** = student work with AI help; **S** = student; **SUP** = supervisor.

---

## 2026-12-20 — Prototype v0.1 (branch `claude/project-thread-bop4ot`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.5, via Claude Code.
- **Directed by:** Ahmad Qatoum (project owner), written request "Build PULSE Prototype v0.1".
- **Student involvement in this session:** none yet. Nothing below has been reviewed by the student.

| Item | What the AI did | Provenance now | Human check still needed |
|---|---|---|---|
| Repository inspection | Read the repo layout, existing portal (`apps/pulse-portal`) and PULSE_CODEX rules | AI | – |
| `research/pulse_engine/*` | Wrote all engine code: reading files, validation, aggregation, baseline, injection, EWMA, CUSUM, Hybrid OR, metrics, descriptive stats, pipeline, export, synthetic data | AI | Student to study formulas in `docs/METHODS.md`, review code with supervisor guidance |
| Provisional defaults | Chose textbook defaults (λ = 0.2, L = 3, k = 0.5, h = 5, calibration = min(52, T/2), outlier 3.5) and labelled each as provisional | AI | Defaults are NOT protocol decisions; research team to decide |
| `research/pulse_api/app.py` | Wrote the local Flask API | AI | – |
| `research/tests/*` | Wrote 40 automated tests | AI | Student/supervisor to re-run and read them |
| `research/docs/REFERENCE_CASES.md` | Worked the hand-calculated EWMA/CUSUM/metric cases | AI | **Student and supervisor must re-calculate by hand** before using them as independent evidence |
| `research/samples/*` | Generated synthetic Hb datasets with fixed seeds (no real data) | AI | – |
| `apps/pulse-portal/src/pages/workspace/*` | Wrote the bilingual analysis workspace page, charts, styles | AI | Arabic wording: language reviewer + science teacher |
| `apps/pulse-portal/src/App.jsx`, `vite.config.js` | Added the workspace tab (default page) and the `/engine` proxy | AI | – |
| Docs | Wrote `research/README.md`, `docs/API.md`, `docs/METHODS.md`, this log entry | AI | – |

**Results produced in this session:** only software checks (tests passing, an
end-to-end browser run on synthetic data). No scientific results, no claims of
validation, and no evidence about EWMA vs CUSUM vs Hybrid performance.

---

## 2026-12-20 — PULSE X (Hb only, Arabic app) (branch `claude/project-thread-bop4ot`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.5, via Claude Code.
- **Directed by:** Ahmad Qatoum (project owner), written brief "PULSE X" and follow-up requests: Arabic-only app, professional home page, all analyses re-checked, a baseline chart that non-specialists understand.
- **Team:** Osama Qatoum, Zaid Jbour, Ali Saeed; educational supervisor. **Student involvement in this session: none.** Nothing below has been reviewed by the students or the supervisor yet. No individual roles are assigned here.

| Item | What the AI did | Provenance now | Human check still needed |
|---|---|---|---|
| Audit | Read the legacy JS EWMA/CUSUM/consensus code and v0.1; wrote `research/docs/AUDIT_PULSE_X.md` | AI | Team re-checks each finding in the code |
| Hb reference research | Read WHO 2024 Hb cutoff guideline (Table 2, via a mirror copy because who.int was blocked) and coded the age groups and cutoffs (`hb.py`) | AI | Team checks the table against the official WHO PDF |
| Public dataset search | Searched for public Hb datasets (NHANES CBC, Mendeley tnswkb4bt8, Kaggle); found none with usable dates | AI | Team may repeat the search |
| Engine | Wrote `hb.py`, `calibration.py`, `experiments.py`; rewrote validation, aggregation, baseline, config, pipeline, export, synthetic; added `hybrid_or_rule` | AI | Study formulas in `docs/METHODS.md`; code review with supervisor |
| Settings | Chose provisional values: ARL₀ 104 weeks, λ 0.2, k 0.5, min 10 tests/period, 80 % sufficiency, reference period min(52, T/2), equal hybrid allocation | AI | **Team decisions**, not protocol decisions |
| Tests | Wrote/updated tests (105 passing on 2026-12-20) and hand cases HR1/HR2 | AI | Students re-calculate hand cases on paper |
| Simulation experiment | Designed and ran the synthetic experiment (`experiments/main/`) | AI | Results are exploratory; team interprets them |
| App | Rewrote the React app as an Arabic-only, seven-page PULSE X interface with custom SVG charts; added the IBM Plex Sans Arabic font (OFL licence) | AI | Arabic wording: language reviewer + science teacher; students approve every statement |
| Docs and scripts | `METHODS.md`, `API.md`, READMEs, `docs/RUN_WINDOWS_AR.md`, Windows `.bat` files, this entry | AI | – |

**Results produced in this session:** software checks (105 tests, browser run of
all seven pages) and one exploratory simulation on synthetic data. In that
simulation 68 of 72 hybrid-vs-single-method delay comparisons showed no clear
difference; 4 favoured the hybrid by about one day (unadjusted CIs). No claim of
hybrid superiority, clinical validity or real-world prediction is made.

---

## 2026-12-31 — One public link (branch `claude/project-thread-ssp5w6`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code.
- **Directed by:** Ahmad Qatoum, who asked for an easy way to run the project from one link that stays available.
- **Student involvement in this session: none.**

| Item | What the AI did | Provenance now | Human check still needed |
|---|---|---|---|
| `apps/pulse-portal/web-link/*`, `browserEngine.js` | Made a server-free version: the unchanged Python engine runs in the browser through Pyodide (WebAssembly) | AI | Team should be able to explain that the same Python code runs in the browser |
| `WorkspacePage.jsx`, `api.js`, `text.js`, `workspace.css` | Added the engine start-up message, the synthetic-data notice and browser-made downloads | AI | Arabic wording: language reviewer + science teacher |
| `.github/workflows/publish-web.yml` | Runs the tests, then builds and publishes the link | AI | – |
| `docs/ONE_LINK_AR.md`, METHODS limitation 8 | Wrote the guide and corrected the limitation | AI | – |

**Results produced in this session:** software checks only. For the sample file, the
browser version and the local server gave the same analysis values. No engine code,
method or default changed, and there are no new scientific results.

---

## 2026-12-31 — Simple story screens (branch `claude/project-thread-bos5dr`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code.
- **Directed by:** Ahmad Qatoum, who said the site and its charts were hard for school students and asked for an idea and results that are easy to explain to a non-specialist committee.
- **Student involvement in this session: none.**

| Item | What the AI did | Provenance now | Human check still needed |
|---|---|---|---|
| `apps/pulse-portal/src/pages/story/*` | Designed seven simple screens and wrote **all** their Arabic text, including the comparisons (school marks average for EWMA, money box for CUSUM, two guards for the hybrid) | AI | **Students rewrite or approve every sentence in their own words**; science teacher and Arabic reviewer check it |
| `research/scripts/make_story.py`, `tests/test_story.py` | Exported existing engine and experiment values for the screens, with tests that the shown facts match | AI | Team should be able to say where each number comes from |
| `App.jsx`, `browserEngine.js`, docs | Made the simple screens the first view; detailed pages kept at `#lab`; offline copy saved from the first view too | AI | – |

**Results produced in this session:** no new experiment. One synthetic demo series (project
seed 20261220, first and only seed used) was analysed with default settings; the comparison
numbers are copied from `research/experiments/main`. No engine code or method changed.

---

## 2026-12-31 — Upload page, test scenarios, explanation, units (branch `claude/project-thread-omh5ie`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code.
- **Directed by:** Ahmad Qatoum (project owner and supervisor), who asked for his name as supervisor, a place to upload tests and see their curves, a scientific explanation, trials of stable, low and other cases as in comparable studies, automatic unit conversion, and results shown without adjustment.
- **Student involvement in this session: none.**

| Item | What the AI did | Provenance now | Human check still needed |
|---|---|---|---|
| `pages/try/*`, `App.jsx` | Built the "try it" page and wrote its Arabic text | AI | Language reviewer, science teacher; students approve every sentence |
| `pulse_engine/interpret.py` | Wrote the rules and sentences of the automatic explanation | AI | **Team decision**: rules and limits are provisional |
| `pulse_engine/scenarios.py`, `scripts/run_scenarios.py` | Designed ten synthetic scenarios from published study designs and repeated each 500 times | AI | Team should be able to explain each scenario; click each source |
| `hb.py`, `io.py`, `validation.py` | Added mmol/L, unit questions, day/month order, Excel dates, Arabic digits, refusal of identifying columns | AI | Check the two mmol/L factors by hand |
| `calibration.py` | Faster search for the first crossing; same results as before | AI | – |
| `tests/test_scenarios.py` | New tests | AI | – |

**Results produced in this session:** `research/experiments/scenarios/results.json`, one run, saved as it came out.
It shows two weaknesses: more false alarms than the target (about 54 % of stable samples in a year) and false alarms
in seasonal data (about 97 %). EWMA, CUSUM, hybrid rules and their settings were not changed.

---

## 2026-12-31 — White cells as main subject, final test on real data, five new screens (branch `claude/project-thread-sn7erl`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code.
- **Directed by:** Ahmad Qatoum (project owner and supervisor), who dropped "the hybrid is better" as the goal, chose inflammatory markers / white cells as an early warning before cases are registered, set the rule none = normal, one method = watch, two or more = alert, and approved the plan before the work started.
- **Student involvement in this session: none.**

| Item | What the AI did | Provenance now | Human check still needed |
|---|---|---|---|
| `research/docs/PROTOCOL_WHITE_CELLS.md` | Proposed marker, limits, dates and targets; committed (0b6b90d) before the test hospitals' white-cell results were opened | AI, direction from Ahmad Qatoum | **Team** must be able to explain every rule |
| `pulse_engine/early_warning.py`, `scripts/run_white_cells.py`, `scripts/false_alarms.py`, tests | Wrote the weekly share, the three-level rule, the final test and the false-alarm simulation | AI | Work one week by hand |
| `experiments/white_cells/*` | Downloaded public data, kept weekly totals only, ran the final test once | AI | Check two weekly totals against the source |
| `pages/story/WhiteStory.jsx`, `Deck.jsx`, `make_white_story.py` | Designed five screens and wrote **all** their Arabic text; the older hemoglobin screens moved to `#hb` | AI | **Students rewrite or approve every sentence in their own words**; science teacher and Arabic reviewer check it |
| `App.jsx`, README files, `ONE_LINK_AR.md`, METHODS section 15 | Updated to match | AI | – |

**Results produced in this session:** `research/experiments/white_cells/results.json`, one run, saved as it came out.
**The early-warning target was not met:** four of the five test hospitals had no 2024 data, and the alert of the only
eligible one came in the start week of the wave, not before it. No rule was changed after the result. False-alarm rates
are in `false_alarms.json` (synthetic data).

---

## 2026-12-31 — Upload page for white-cell files (branch `claude/project-thread-sn7erl`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code.
- **Directed by:** Ahmad Qatoum, who asked whether the site analyses tests that are added to it, after asking earlier for uploaded tests to be analysed with automatic unit conversion.
- **Student involvement in this session: none.**

| Item | What the AI did | Provenance now | Human check still needed |
|---|---|---|---|
| `pulse_engine/white_file.py`, `pulse_api/app.py`, `tests/test_white_file.py` | File reading, unit conversion, fixed explanation sentences, examples, tests | AI | Convert one value by hand; check the sentences |
| `pages/try/TryWhite.jsx`, `TryKind.jsx` | Built the page and wrote its Arabic text | AI | **Students rewrite or approve every sentence** |

**Results produced in this session:** none new. The real example gives the same alerts as the final test (checked by a test).

---

## 2026-12-31 — Site rebuilt as three simple pages, Farrington added (branch `claude/project-thread-ylrbx6`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code.
- **Directed by:** Ahmad Qatoum, who found the earlier site confusing and asked for one simple idea, a drawing page, an analysis page with automatic cleaning, a method page, three methods (one = watch, two or more = alert), ready data, and the ten-year view.
- **Student involvement in this session: none.**

| Item | What the AI did | Provenance now | Human check still needed |
|---|---|---|---|
| `pages/site/*`, `App.jsx` | Designed the three pages and wrote **all** their Arabic text; older pages kept, not linked | AI | **Students rewrite or approve every sentence**; science teacher and Arabic reviewer |
| `pulse_engine/farrington.py` | Wrote the method and compared it with R | AI | Team should explain it in one sentence; limit of 1 % is provisional |
| `early_warning.py`, `white_file.py` | Third vote, three-year usual level, generated four-year examples, new fixed sentences | AI | **Team decision**: three-year usual level |
| `scripts/three_methods.py`, tests, METHODS 15.2 | Simulation, tests, documentation | AI | – |

**Results produced in this session:** `experiments/white_cells/three_methods.json` (synthetic, saved as it came out). The third
method brought no clear gain and slightly more false alerts. The final test on real data is unchanged: early target not met.

---

## 2026-12-31 — False alerts: two-week rule tested, clearer sentence (branch `claude/project-thread-ylrbx6`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code.
- **Directed by:** Ahmad Qatoum, who asked why "nothing changes" shows an alert. The two-week rule was proposed by the AI.
- **Student involvement in this session: none.**
- **AI did:** wrote and ran `scripts/two_weeks.py` once (rule committed first), its tests, METHODS 15.3, and two Arabic sentences in
  `pages/site/Analysis.jsx`. **Human check still needed:** students approve or rewrite the sentences.

---

## 2026-12-31 — Sunday weeks, three-colour examples, baseline explained (branch `claude/project-thread-ylrbx6`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code.
- **Directed by:** Ahmad Qatoum: weeks from Sunday to Saturday, examples in green, orange and red from real data if possible, a clear goal,
  and an explanation of the baseline and its numbers.
- **Student involvement in this session: none.**
- **AI did:** week grouping, incomplete-week rule, headline for the last week, choice of the example weeks, baseline section, goal and benefit
  texts, tests, METHODS 15.1. **Human check still needed:** students approve or rewrite the sentences; the team confirms the
  incomplete-week rule (half of a typical week) and the chosen example weeks.
- **Also (same day):** a real German file (Klinikum Lippe) prepared by the AI in another thread was added as an example with week numbers.

---

## 2027-01-01 — Hospital 1151 data completed (branch `claude/project-thread-ylrbx6`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code. The gap was found by the AI in another project thread.
- **Student involvement in this session: none.**
- **AI did:** replaced `weekly_1151.csv`, reran `run_white_cells.py evaluate` with unchanged rules, corrected METHODS 15 and the method page, and
  added the alerts in quiet months to the page. **Human check still needed:** students approve or rewrite the new sentences.

---

## 2027-01-01 — Analysis page made easier to present (branch `claude/project-thread-ylrbx6`)

- **Tool:** Claude (Anthropic), model Claude Opus 5.6, via Claude Code. **Directed by:** Ahmad Qatoum, who asked what would make explaining easier.
- **Student involvement in this session: none.**
- **AI did:** result and curve before the cleaning steps, four numbered examples, Arabic everyday names beside EWMA, CUSUM and Farrington, other
  examples and data details folded. No calculation changed. **Human check still needed:** students choose the everyday names.
