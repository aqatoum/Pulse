"""White-cell files: reading, units, the protocol rule, and the API used by the page."""
import io
import json

import numpy as np
import pandas as pd
import pytest

from pulse_api.app import app
from pulse_engine import white_file as wf
from pulse_engine.early_warning import analyse, weekly_share
from pulse_engine.io import read_table

table = lambda key: read_table(wf.example_csv(key), "x.csv")  # noqa: E731


@pytest.mark.parametrize("raw,unit", [
    ("10^9/L", "10^9/L"), ("×10⁹/L", "10^9/L"), ("x10^3/µL", "10^9/L"), ("K/uL", "10^9/L"), ("10*3/uL", "10^9/L"),
    ("G/L", "10^9/L"), ("cells/µL", "cells/uL"), ("/mm3", "cells/uL"), ("cells/mm³", "cells/uL"),
    ("/cmm", "cells/uL"), ("g/dL", None), ("%", None), (None, None)])
def test_units(raw, unit):
    assert wf.unit_name(raw) == unit


@pytest.mark.parametrize("h,first", [("1285", "2024-12-09"), ("1151", "2024-12-02")])
def test_real_file_gives_the_result_of_the_final_test(h, first):
    df = table(f"real_{h}")
    m = wf.suggest(df)
    assert (m["kind"], m["n_col"], m["high_col"]) == ("weekly", "n", "n_high")
    r = wf.run(df, m, wf.REAL_REFERENCE)["result"]
    saved = {x["hospital"]: x for x in json.loads((wf.REAL / "results.json").read_text())["hospitals"]}[h]
    alerts = [s["week"] for s in r["series"] if s.get("level") == "alert"]
    assert alerts == saved["alerts"] and alerts[0] == first
    assert r["usual"] == pytest.approx(saved["usual"], abs=0.006)


def test_individual_results_same_as_engine_and_unit_free():
    df = table("rise")                         # cells/uL
    out = wf.run(df, wf.suggest(df))
    assert out["check"]["conversions"][0]["rows"] == len(df)
    direct = weekly_share(pd.DataFrame({"date": df["test_date"], "wbc": df["wbc"].astype(float) / 1000}))
    a, b = out["check"]["reference"]
    start = str((pd.Timestamp(b) + pd.Timedelta(weeks=1)).date())
    want = [str(t.date()) for t in analyse(direct, (a, b), start)["alerts"]]
    assert [s["week"] for s in out["result"]["series"] if s.get("level") == "alert"] == want
    # the same values in 10^9/L, with no unit written anywhere
    k = pd.DataFrame({"date": df["test_date"], "WBC": (df["wbc"].astype(float) / 1000).astype(str)})
    m = wf.suggest(k)
    assert (m["unit"], m["unit_guess"]) == ("10^9/L", "size")
    assert wf.run(k, m)["result"]["series"] == out["result"]["series"]


def test_mixed_units_arabic_digits_and_other_tests():
    df = table("stable").head(9000).reset_index(drop=True)
    base = wf.run(df, wf.suggest(df))["result"]["series"]
    odd = df.index % 2 == 1
    v = df["wbc"].astype(float)
    ar = str.maketrans("0123456789.", "٠١٢٣٤٥٦٧٨٩٫")
    mixed = pd.DataFrame({"التاريخ": pd.to_datetime(df["test_date"]).dt.strftime("%d/%m/%Y %H:%M"), "test_name": "WBC",
                          "result": np.where(odd, (v * 1000).round().astype(int).astype(str), v.astype(str)),
                          "unit": np.where(odd, "/mm3", "K/uL")})
    mixed["result"] = mixed["result"].str.translate(ar)
    other = mixed.head(500).assign(test_name="Hemoglobin", result="13.5", unit="g/dL")
    out = wf.run(d := pd.concat([mixed, other], ignore_index=True), wf.suggest(d))
    assert out["check"]["excluded"] == {"صفوف لفحوص أخرى": 500}
    assert out["result"]["series"] == base


def test_percent_file_equals_count_file():
    d = table("real_1285")
    n, h = d["n"].astype(float), d["n_high"].astype(float)
    want = wf.run(d, wf.suggest(d))["result"]["explain"]
    for scale, name in ((100, "نسبة المرتفع %"), (1, "share_high")):
        p = pd.DataFrame({"الأسبوع": d["week_start"], "عدد الفحوص": d["n"], name: (scale * h / n.clip(lower=1)).astype(str)})
        assert wf.run(p, wf.suggest(p))["result"]["explain"] == want


def test_unclear_or_wrong_files_are_refused_not_guessed():
    d = table("stable")
    odd = pd.DataFrame({"date": d["test_date"], "wbc": (d["wbc"].astype(float) * 100).astype(str)})
    m = wf.suggest(odd)
    assert m["unit"] is None and "وحدة" in wf.run(odd, m)["check"]["errors"][0]
    hb = pd.DataFrame({"date": d["test_date"], "hb_value": "13.5"})
    assert wf.run(hb, wf.suggest(hb))["result"] is None
    forced = {**wf.suggest(hb), "value_col": "hb_value", "unit": "10^9/L"}
    assert "فحص آخر" in wf.run(hb, forced)["check"]["errors"][0]
    short = d.head(3000)
    assert "الأسابيع" in wf.run(short, wf.suggest(short))["check"]["errors"][0]


def test_api():
    c = app.test_client()
    assert len(c.get("/engine/white").json["examples"]) == len(wf.EXAMPLES)
    for key in wf.EXAMPLES:
        r = c.post(f"/engine/white/examples/{key}").json
        assert r["ok"] and r["result"], key
        assert c.get(f"/engine/white/examples/{key}").data == wf.example_csv(key)
    again = c.post(f"/engine/white/files/{r['dataset_id']}", json={"mapping": r["mapping"], "min_tests": 100}).json
    assert again["check"]["min_tests"] == 100 and again["result"]
    up = c.post("/engine/white/files", data={"file": (io.BytesIO(wf.example_csv("stable")), "a.csv")}).json
    assert up["result"]
    bad = c.post("/engine/white/files", data={"file": (io.BytesIO(b"patient_name,date,wbc\nx,2025-01-01,7\n"), "a.csv")})
    assert bad.status_code == 400


def test_rise_example_text_is_true():
    first = pd.Timestamp("2025-01-06") + pd.Timedelta(weeks=wf.ONSET)
    assert str(first.date()) in wf.EXAMPLES["rise"][1]
