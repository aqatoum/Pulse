import io
from pathlib import Path

from pulse_api.app import app

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def test_api_full_workflow_with_upload():
    c = app.test_client()
    assert c.get("/engine/health").json["ok"]
    assert c.get("/engine/defaults").json["config"]["ewma"]["lambda"] == 0.2
    data = (SAMPLES / "synthetic_hb_weekly_aggregated.xlsx").read_bytes()
    up = c.post("/engine/datasets", data={"file": (io.BytesIO(data), "hb.xlsx")},
                content_type="multipart/form-data").json
    assert up["ok"] and up["n_rows"] == 101 and len(up["preview"]) == 20
    mapping = {**up["suggested_mapping"], "data_kind": "aggregated", "value_type": "mean"}
    q = c.post(f"/engine/datasets/{up['dataset_id']}/validate", json={"mapping": mapping}).json
    assert q["quality"]["ok"]
    res = c.post("/engine/analyses", json={"dataset_id": up["dataset_id"], "mapping": mapping,
                                           "config": {"indicator": "HB"}}).json
    assert res["ok"]
    aid = res["result"]["analysis_id"]
    for fmt in ("csv", "json", "xlsx", "html"):
        r = c.get(f"/engine/analyses/{aid}/export/{fmt}")
        assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]


def test_api_errors():
    c = app.test_client()
    assert c.post("/engine/datasets").status_code == 400
    bad = c.post("/engine/datasets", data={"file": (io.BytesIO(b"x"), "a.pdf")},
                 content_type="multipart/form-data")
    assert bad.status_code == 400
    assert c.post("/engine/analyses", json={"dataset_id": "nope"}).status_code == 404
    s = c.post("/engine/samples/synthetic_hb_weekly_messy.csv").json
    r = c.post("/engine/analyses", json={"dataset_id": s["dataset_id"],
                                         "mapping": s["suggested_mapping"]})
    assert r.status_code == 422 and r.json["quality"]["blocking_errors"]
    assert c.get("/engine/analyses/nope/export/csv").status_code == 404
