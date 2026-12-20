# PULSE

Population-level statistical early warning from routine laboratory data
(research prototype). PULSE never diagnoses individuals or recommends treatment.

- **Prototype v0.1 (upload → analyse → report):** see [`research/README.md`](research/README.md) for setup, run and test instructions.
- Methods and limitations: [`research/docs/METHODS.md`](research/docs/METHODS.md)
- Engine API: [`research/docs/API.md`](research/docs/API.md)
- AI contribution log: [`AI_CONTRIBUTION_LOG.md`](AI_CONTRIBUTION_LOG.md)
- Project codex: [`PULSE_CODEX/`](PULSE_CODEX/) · Arabic overview: [`README_PULSE.md`](README_PULSE.md)

Quick start (two terminals):

```bash
cd research && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m pulse_api.app                      # engine on http://127.0.0.1:8000

cd apps/pulse-portal && npm install && npm run dev   # portal on http://localhost:5173
```
