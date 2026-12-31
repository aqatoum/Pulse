# PULSE X

Statistical early warning for **population-level hemoglobin (Hb)** averages from
existing laboratory results — a student research prototype for **JISETF 2027**.
PULSE X never diagnoses individuals or recommends treatment.

Team: Osama Qatoum (أسامة قطوم), Zaid Jbour (زيد جبور), Ali Saeed (علي سعيد),
supervised by Ahmad Qatoum (أحمد قطوم). AI assistance is disclosed in
[`AI_CONTRIBUTION_LOG.md`](AI_CONTRIBUTION_LOG.md).

- **One public link, nothing to install (Arabic guide):** [`docs/ONE_LINK_AR.md`](docs/ONE_LINK_AR.md)
- **Main story (default view):** early warning from white blood cells, five screens for students and non-specialist judges, `apps/pulse-portal/src/pages/story/WhiteStory.jsx`. It only draws `white_story.json`, made by `research/scripts/make_white_story.py` from real public weekly totals. Rules and targets, fixed before the final test: [`research/docs/PROTOCOL_WHITE_CELLS.md`](research/docs/PROTOCOL_WHITE_CELLS.md).
- **Upload white-cell results:** `#try` (`pages/try/TryWhite.jsx`, `research/pulse_engine/white_file.py`), same rule as the five screens.
- **Second example, hemoglobin (synthetic data):** seven screens at `#hb`, upload page at `#try-hb`, detailed analysis pages at `#lab`.
- **Run on Windows (Arabic, step by step):** [`docs/RUN_WINDOWS_AR.md`](docs/RUN_WINDOWS_AR.md) — `setup-windows.bat`, then `start-pulse-x.bat`
- Engine, tests and experiment: [`research/README.md`](research/README.md)
- Methods, sources and limitations: [`research/docs/METHODS.md`](research/docs/METHODS.md)
- Audit of the earlier EWMA/CUSUM/hybrid code: [`research/docs/AUDIT_PULSE_X.md`](research/docs/AUDIT_PULSE_X.md)
- Engine API: [`research/docs/API.md`](research/docs/API.md)
- Project codex: [`PULSE_CODEX/`](PULSE_CODEX/) · Arabic overview: [`README_PULSE.md`](README_PULSE.md)

Quick start (two terminals):

```bash
cd research && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m pulse_api.app                      # engine on http://127.0.0.1:8000

cd apps/pulse-portal && npm install && npm run dev   # app on http://localhost:5173
```

The app interface is Arabic only. The legacy Node API (`apps/pulse-api`) and its
dashboard pages are kept unchanged in the repository but are not part of PULSE X.
