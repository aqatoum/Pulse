import io
from pathlib import Path

from pulse_api.app import app

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def test_api_full_workflow_with_upload():
    c = app.test_client()
    assert c.get("/engine/health").json["ok"]
    assert c.get("/engine/reference").json["age_groups"][1]["who_cutoff_g_l"] == 105
    data = (SAMPLES / "pulse_x_synthetic_hb_records.xlsx").read_bytes()
    up = c.post("/engine/datasets", data={"file": (io.BytesIO(data), "hb.xlsx")},
                content_type="multipart/form-data").json
    assert up["ok"] and len(up["preview"]) == 20
    m = up["suggested_mapping"]
    v = c.post(f"/engine/datasets/{up['dataset_id']}/validate", json={"mapping": m}).json
    assert v["quality"]["ok"] and v["groups"]["sufficiency"][0]["group"] == "all"
    res = c.post("/engine/analyses", json={"dataset_id": up["dataset_id"], "mapping": m,
                                           "config": {"calibration": {"runs": 300}}}).json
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
    s = c.post("/engine/samples/pulse_x_synthetic_hb_records.csv").json
    r = c.post("/engine/analyses", json={"dataset_id": s["dataset_id"],
                                         "mapping": s["suggested_mapping"],
                                         "config": {"group": "m6_23"}})
    assert r.status_code == 422 and "Not enough data" in r.json["error"]
