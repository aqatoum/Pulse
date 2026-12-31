"""Local HTTP API that connects the PULSE Python engine to the React portal.

Run (from research/):   python -m pulse_api.app        -> http://127.0.0.1:8000
The portal's Vite dev server proxies /engine/* to this server.

Storage is in memory only (single local user, prototype). Restarting the
server forgets uploaded files and analyses. Nothing is written to disk.
See research/docs/API.md for the endpoint contract.
"""
from __future__ import annotations

import os
import sys
import uuid
from collections import OrderedDict
from pathlib import Path

from flask import Flask, Response, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pulse_engine import ENGINE_VERSION  # noqa: E402
from pulse_engine.config import DEFAULT_CONFIG, PROVISIONAL_NOTES  # noqa: E402
from pulse_engine.export import EXPORTERS  # noqa: E402
from pulse_engine.io import (SUPPORTED_EXTENSIONS, identifier_columns, preview, read_table,  # noqa: E402
                             refine_mapping, sha256, suggest_mapping)
from pulse_engine.config import resolve_config  # noqa: E402
from pulse_engine.hb import AGE_GROUPS, WHO_SOURCE  # noqa: E402
from pulse_engine import scenarios as sc  # noqa: E402
from pulse_engine import white_file as wf  # noqa: E402
from pulse_engine.pipeline import AnalysisError, _clean, prepare, run_analysis  # noqa: E402

SAMPLES_DIR = ROOT / "samples"
EXPERIMENTS_DIR = ROOT / "experiments" / "main"
SAMPLES = {
    "pulse_x_synthetic_hb_records.csv": {
        "ar": "نتائج Hb فردية اصطناعية، 104 أسابيع، مع العمر والجنس والحمل، وتغيّر معروف في فئة 5–11 سنة من الأسبوع 79 (CSV)",
        "en": "Synthetic individual Hb results with known change (CSV)"},
    "pulse_x_synthetic_hb_records.xlsx": {
        "ar": "البيانات الاصطناعية نفسها بصيغة Excel",
        "en": "Same synthetic data as Excel"},
    "pulse_x_synthetic_hb_weekly_means.csv": {
        "ar": "متوسطات Hb أسبوعية اصطناعية لجميع الأعمار (بيانات مجمّعة)",
        "en": "Synthetic weekly Hb means, all ages (aggregated)"},
    "pulse_x_synthetic_hb_messy.csv": {
        "ar": "ملف اصطناعي فيه أخطاء متعمدة لتجربة فحص جودة البيانات",
        "en": "Synthetic file with deliberate data errors"},
}
MAX_ITEMS = 20


class _Store(OrderedDict):
    def put(self, key, value):
        self[key] = value
        while len(self) > MAX_ITEMS:
            self.popitem(last=False)


DATASETS: _Store = _Store()
ANALYSES: _Store = _Store()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 21 * 1024 * 1024


def _err(message, status=400, **extra):
    return jsonify({"ok": False, "error": message, **extra}), status


def _register(data: bytes, filename: str, synthetic_sample: bool = False):
    df = read_table(data, filename)
    personal = identifier_columns(list(df.columns))
    if personal:
        raise ValueError("Identifying columns are not allowed: " + ", ".join(personal))
    ds_id = uuid.uuid4().hex[:12]
    meta = {"dataset_id": ds_id, "filename": filename, "sha256": sha256(data),
            "n_rows": int(len(df)), "columns": list(df.columns),
            "synthetic_sample": synthetic_sample}
    DATASETS.put(ds_id, {"df": df, "meta": meta})
    return {"ok": True, **meta, "preview": preview(df),
            "suggested_mapping": refine_mapping(df, suggest_mapping(list(df.columns)))}


@app.get("/engine/health")
def health():
    return jsonify({"ok": True, "engine_version": ENGINE_VERSION})


@app.get("/engine/defaults")
def defaults():
    return jsonify({"ok": True, "config": DEFAULT_CONFIG, "provisional_notes": PROVISIONAL_NOTES,
                    "engine_version": ENGINE_VERSION})


@app.get("/engine/samples")
def samples():
    items = [{"name": k, "label_en": v["en"], "label_ar": v["ar"], "synthetic": True}
             for k, v in SAMPLES.items() if (SAMPLES_DIR / k).exists()]
    return jsonify({"ok": True, "samples": items})


@app.post("/engine/samples/<name>")
def load_sample(name):
    if name not in SAMPLES or not (SAMPLES_DIR / name).exists():
        return _err("Unknown sample", 404)
    return jsonify(_register((SAMPLES_DIR / name).read_bytes(), name, synthetic_sample=True))


@app.get("/engine/scenarios")
def scenario_list():
    """The ten synthetic test scenarios and the saved results of repeating each one."""
    import json as _json
    f = ROOT / "experiments" / "scenarios" / "results.json"
    return jsonify({"ok": True, "onset_date": sc.ONSET_DATE, "scenarios": [
        {"key": k, "name": v[0], "added": v[1], "expected": v[2], "real_change": v[3],
         "direction": v[4], "window": sc.WINDOW.get(k, sc.WEEKS)}
        for k, v in sc.SCENARIOS.items()],
        "repeated": _json.loads(f.read_text(encoding="utf-8")) if f.exists() else None})


def _scenario_csv(key):
    draw = request.args.get("draw", 1, type=int)
    if key not in sc.SCENARIOS or not 1 <= draw <= 1000:
        return None, None
    return sc.records(key, draw).to_csv(index=False).encode(), f"synthetic_{key}_{draw}.csv"


@app.post("/engine/scenarios/<key>")
def load_scenario(key):
    data, name = _scenario_csv(key)
    if data is None:
        return _err("Unknown sample", 404)
    return jsonify(_register(data, name, synthetic_sample=True))


@app.get("/engine/scenarios/<key>/file")
def scenario_file(key):
    data, name = _scenario_csv(key)
    if data is None:
        return _err("Unknown sample", 404)
    return Response(data, mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.post("/engine/datasets")
def upload():
    f = request.files.get("file")
    if f is None or not f.filename:
        return _err("No file received (form field 'file')")
    if not f.filename.lower().endswith(SUPPORTED_EXTENSIONS):
        return _err("Unsupported file type. Use .csv or .xlsx")
    try:
        return jsonify(_register(f.read(), f.filename))
    except ValueError as err:
        return _err(str(err))


@app.post("/engine/datasets/<ds_id>/validate")
def validate_dataset(ds_id):
    ds = DATASETS.get(ds_id)
    if ds is None:
        return _err("Dataset not found. Please upload it again.", 404)
    body = request.get_json(force=True, silent=True) or {}
    try:
        cfg = resolve_config(body.get("config") or {})
    except ValueError as err:
        return _err(str(err))
    _, quality, groups = prepare(ds["df"], body.get("mapping") or {}, cfg)
    return jsonify({"ok": True, "quality": _clean(quality), "groups": _clean(groups)})


@app.get("/engine/reference")
def reference():
    return jsonify({"ok": True, "who_source": WHO_SOURCE,
                    "age_groups": [{"key": k, "label_en": en, "label_ar": ar, "who_cutoff_g_l": c}
                                   for k, en, ar, c in AGE_GROUPS],
                    "pregnancy_cutoffs_g_l": {"1": 110, "2": 105, "3": 110}})


@app.get("/engine/experiments")
def experiments():
    """Latest saved simulation experiment (research/experiments/main)."""
    import json as _json

    import pandas as pd
    f = EXPERIMENTS_DIR / "results.csv"
    if not f.exists():
        return _err("No experiment results yet. Run: python scripts/run_experiments.py", 404)
    df = pd.read_csv(f)
    paired = []
    pf = EXPERIMENTS_DIR / "paired_delays.csv"
    if pf.exists():
        pdf = pd.read_csv(pf)
        pdf["ci95"] = pdf["ci95"].map(lambda s: _json.loads(s) if isinstance(s, str) else None)
        paired = _clean(pdf.to_dict(orient="records"))
    return jsonify({"ok": True, "results": _clean(df.to_dict(orient="records")),
                    "paired_delays": paired,
                    "manifest": _json.loads((EXPERIMENTS_DIR / "manifest.json").read_text()),
                    "calibrations": _json.loads((EXPERIMENTS_DIR / "calibrations.json").read_text())})


@app.post("/engine/analyses")
def analyse():
    body = request.get_json(force=True, silent=True) or {}
    ds = DATASETS.get(body.get("dataset_id", ""))
    if ds is None:
        return _err("Dataset not found. Please upload it again.", 404)
    try:
        result = run_analysis(ds["df"], body.get("mapping") or {}, body.get("config") or {},
                              source=ds["meta"])
    except AnalysisError as err:
        return _err(str(err), 422, quality=_clean(err.quality) if err.quality else None)
    except ValueError as err:
        return _err(str(err), 422)
    an_id = uuid.uuid4().hex[:12]
    result["analysis_id"] = an_id
    ANALYSES.put(an_id, result)
    return jsonify({"ok": True, "result": result})


@app.get("/engine/analyses/<an_id>/export/<fmt>")
def export(an_id, fmt):
    result = ANALYSES.get(an_id)
    if result is None:
        return _err("Analysis not found. Please run it again.", 404)
    if fmt not in EXPORTERS:
        return _err("Unknown format. Use csv, json, xlsx or html")
    fn, mime, ext = EXPORTERS[fmt]
    name = f"pulse_{result['indicator']}_{an_id}.{ext}".replace(" ", "_")
    disposition = "inline" if fmt == "html" and request.args.get("inline") else "attachment"
    return Response(fn(result), mimetype=mime,
                    headers={"Content-Disposition": f'{disposition}; filename="{name}"'})


# --- white cells (main subject): weekly share of results above 10, three levels

def _white_register(data: bytes, filename: str, reference=None):
    df = read_table(data, filename)
    personal = identifier_columns(list(df.columns))
    if personal:
        raise ValueError("Identifying columns are not allowed: " + ", ".join(personal))
    ds_id = uuid.uuid4().hex[:12]
    DATASETS.put(ds_id, {"df": df, "meta": {"dataset_id": ds_id, "filename": filename}})
    m = wf.suggest(df)
    return {"ok": True, "dataset_id": ds_id, "filename": filename, "columns": list(df.columns),
            "mapping": m, "min_tests": wf.MIN_TESTS, **_clean(wf.run(df, m, reference))}


@app.get("/engine/white")
def white_examples():
    return jsonify({"ok": True, "examples": [{"key": k, **v}
                                             for k, v in wf.EXAMPLES.items()]})


@app.post("/engine/white/files")
def white_upload():
    f = request.files.get("file")
    if f is None or not f.filename:
        return _err("No file received (form field 'file')")
    if not f.filename.lower().endswith(SUPPORTED_EXTENSIONS):
        return _err("Unsupported file type. Use .csv or .xlsx")
    try:
        return jsonify(_white_register(f.read(), f.filename))
    except ValueError as err:
        return _err(str(err))


@app.route("/engine/white/examples/<key>", methods=["GET", "POST"])
def white_example(key):
    draw = request.args.get("draw", 1, type=int)
    if key not in wf.EXAMPLES or not 1 <= draw <= 1000:
        return _err("Unknown sample", 404)
    data, name = wf.example_csv(key, draw), f"white_cells_{key}.csv"
    if request.method == "GET":
        return Response(data, mimetype="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})
    return jsonify(_white_register(data, name, wf.REAL_REFERENCE if wf.EXAMPLES[key].get("hospital") in ("1151", "1285") else None))


@app.post("/engine/white/files/<ds_id>")
def white_run(ds_id):
    ds = DATASETS.get(ds_id)
    if ds is None:
        return _err("Dataset not found. Please upload it again.", 404)
    body = request.get_json(force=True, silent=True) or {}
    min_tests = body.get("min_tests") if body.get("min_tests") in (50, 100, 200) else wf.MIN_TESTS
    return jsonify({"ok": True, **_clean(wf.run(ds["df"], body.get("mapping") or {}, body.get("reference"), min_tests))})


@app.errorhandler(413)
def too_large(_):
    return _err("File is too large (limit 20 MB)", 413)


def main():
    host = os.environ.get("PULSE_ENGINE_HOST", "127.0.0.1")
    port = int(os.environ.get("PULSE_ENGINE_PORT", "8000"))
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
