# PULSE X

Statistical early warning for **groups of people** from existing **white blood cell**
results — a student research prototype for **JISETF 2027**.
PULSE X never diagnoses individuals or recommends treatment.

Team: Osama Qatoum (أسامة قطوم), Zaid Jbour (زيد جبور), Ali Saeed (علي سعيد),
supervised by Ahmad Qatoum (أحمد قطوم). AI assistance is disclosed in
[`AI_CONTRIBUTION_LOG.md`](AI_CONTRIBUTION_LOG.md).

- **One public link, nothing to install (Arabic guide):** [`docs/ONE_LINK_AR.md`](docs/ONE_LINK_AR.md)
- **The site (since 2026-12-31): three simple pages**, `apps/pulse-portal/src/pages/site`: the idea in drawings (`#home`), the analysis (`#analysis`: load a white-cell file or ready data, automatic cleaning and unit conversion, weekly points, usual level, one result) and the method (`#method`). One idea: one patient may look fine, 1000 results together may show a signal.
- **Rule:** EWMA, CUSUM and Farrington each vote every week; 0 = normal, 1 = watch, 2 or 3 = alert. Farrington needs three past years and otherwise does not vote (`research/pulse_engine/white_file.py`, `farrington.py`).
- **Final test on real data:** early target not met. Protocol: [`research/docs/PROTOCOL_WHITE_CELLS.md`](research/docs/PROTOCOL_WHITE_CELLS.md).
- **Earlier pages** are kept but no longer linked: `#problem` (white-cell story), `#hb` and `#try-hb` (hemoglobin, synthetic), `#lab` (detailed analysis).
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
