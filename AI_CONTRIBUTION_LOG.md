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
