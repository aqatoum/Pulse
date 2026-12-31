"""Synthetic scenarios, plain-language interpretation, unit conversion and file reading."""
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pulse_api.app import app
from pulse_engine import scenarios as sc
from pulse_engine.interpret import FALSE_IN_A_YEAR, classify
from pulse_engine.io import identifier_columns, refine_mapping, suggest_mapping
from pulse_engine.pipeline import run_analysis
from pulse_engine.synthetic import SEED
from pulse_engine.validation import parse_dates, validate

RESULTS = Path(__file__).resolve().parents[1] / "experiments" / "scenarios" / "results.json"
FAST = {"calibration": {"runs": 200}}


def mapped(df):
    return refine_mapping(df, suggest_mapping(list(df.columns)))


# ------------------------------------------------------------ scenarios

def test_scenarios_differ_only_by_the_added_change():
    base = sc.weekly_means("stable", SEED)
    for key in ("small_drop", "large_drop", "rise", "temporary", "one_week", "gradual"):
        diff = sc.weekly_means(key, SEED) - base
        assert np.allclose(diff, sc.effect(key) * sc.SD_WEEK, atol=0.03)   # rounding of single tests
        assert (diff[:sc.ONSET - 1] == 0).all()
    assert np.isnan(sc.weekly_means("missing", SEED)).sum() == 20


@pytest.mark.parametrize("key", list(sc.SCENARIOS))
def test_every_scenario_file_runs_through_the_app(key):
    df = sc.records(key)
    assert df["data_origin"].str.startswith("SYNTHETIC").all()
    r = run_analysis(df, mapped(df), FAST)
    means = [row["value"] for row in r["series"]]
    want = sc.weekly_means(key, SEED)
    want = want[np.isfinite(want).argmax():]
    assert np.array(means, float) == pytest.approx(want[:len(means)], nan_ok=True)
    it = r["interpretation"]
    assert it["headline"] and it["points"] and "تشخيص" in it["cautions"][-1]


def test_same_draw_same_file_and_new_draw_new_file():
    assert sc.records("stable").equals(sc.records("stable"))
    assert not sc.records("stable", 2)["hb_value"].equals(sc.records("stable")["hb_value"])


def test_saved_repetition_covers_every_scenario():
    saved = json.loads(RESULTS.read_text(encoding="utf-8"))
    assert set(saved["scenarios"]) == set(sc.SCENARIOS) and saved["replicates"] == 500
    assert round(saved["scenarios"]["stable"]["hybrid"]["false_any"], 2) == FALSE_IN_A_YEAR


# ------------------------------------------------------------ interpretation (hand-made series)

def signs(n, **at):
    d = np.zeros(n, int)
    for k, v in at.items():
        d[int(k[1:])] = v
    return d


def test_patterns():
    z = np.zeros(40)
    assert classify(z, signs(40), 52)["pattern"] == "none"
    assert classify(z, signs(40, _10=1), 52)["pattern"] == "isolated"
    assert classify(z, signs(40, _38=1), 52)["pattern"] == "new"
    assert classify(z, signs(40, _5=1, _9=1, _20=-1, _25=-1), 52)["pattern"] == "mixed"
    down = np.where(np.arange(40) >= 12, -2.0, 0.0)
    c = classify(down, signs(40, _13=-1, _16=-1, _30=-1, _39=-1), 52)
    assert (c["pattern"], c["direction"], c["first"], c["start"]) == ("persistent", -1, 30, 12)
    c = classify(down, signs(40, _13=-1, _16=-1, _28=-1, _39=-1), 52)
    assert (c["first"], c["start"], c["size_sd"]) == (13, 12, -2.0)
    back = np.where((np.arange(40) >= 12) & (np.arange(40) < 20), -2.0, 0.0)
    assert classify(back, signs(40, _13=-1, _16=-1), 52)["pattern"] == "ended"


# ------------------------------------------------------------ units and files

def table(values, unit=None, title="hb"):
    d = pd.DataFrame({"date": pd.date_range("2025-01-06", periods=len(values)).strftime("%Y-%m-%d"),
                      title: [str(v) for v in values]})
    if unit:
        d["unit"] = unit
    return d


@pytest.mark.parametrize("values,unit,want", [
    ([135, 128], "g/L", [13.5, 12.8]),
    ([8.0, 8.4], "mmol/L", [12.892, 13.536]),        # Hb(Fe): x 1.61145
    ([2.0, 2.1], "mmol/L", [12.892, 13.536]),        # Hb4:    x 6.4458
    ([2.0, 2.1], "mmol/L (Hb4)", [12.892, 13.536]),
])
def test_units_are_converted_and_reported(values, unit, want):
    df = table(values, unit)
    clean, rep = validate(df, mapped(df))
    assert clean["value"].tolist() == pytest.approx(want, abs=0.001)
    c = rep["conversions"][0]
    assert c["rows"] == 2 and c["example_to"] == pytest.approx(want[0], abs=0.005)


def test_unclear_unit_is_asked_not_guessed():
    m = mapped(table([8.4, 9.0, 8.8]))                    # low g/dL or normal mmol/L?
    assert m["declared_unit"] is None
    assert not validate(table([8.4, 9.0, 8.8]), m)[1]["ok"]
    m = mapped(table([12.5, 13.0], "mmol/L"))              # impossible group mean in either form
    assert m["mmol_form"] is None
    assert mapped(table([135, 128]))["declared_unit"] == "g/L"
    assert mapped(table([12.9, 13.4]))["declared_unit"] == "g/dL"
    assert mapped(table([8.4, 9.0], title="Hb (g/dL)"))["declared_unit"] == "g/dL"


def test_dates_and_arabic_digits():
    got = parse_dates(pd.Series(["45292", "٢٠٢٥-٠١-٠٦", "2025-W02"]))
    assert [str(d.date()) for d in got] == ["2024-01-01", "2025-01-06", "2025-01-06"]
    df = pd.DataFrame({"تاريخ الفحص": ["03/04/2025", "15/04/2025"], "نتيجة الفحص": ["١٣٫٥", "12,8"]})
    m = mapped(df)
    assert (m["value_col"], m["dayfirst"], m["date_guess"]) == ("نتيجة الفحص", True, "day_first")
    clean, _ = validate(df, m)
    assert clean["value"].tolist() == [13.5, 12.8]
    assert str(clean["date"].iloc[0].date()) == "2025-04-03"
    us = pd.DataFrame({"date": ["04/03/2025", "04/15/2025"], "hb": ["13", "12"]})
    assert mapped(us)["dayfirst"] is False


def test_files_with_identities_are_refused():
    assert identifier_columns(["اسم المريض", "Patient ID", "phone", "الرقم الوطني"]) != []
    assert identifier_columns(["test_name", "اسم الفحص", "hb_value", "sex", "age_years", "unit"]) == []
    r = app.test_client().post("/engine/datasets", content_type="multipart/form-data",
                               data={"file": (io.BytesIO(b"patient_name,date,hb\nx,2025-01-01,13\n"), "a.csv")})
    assert r.status_code == 400 and "Identifying" in r.json["error"]


def test_scenario_api():
    c = app.test_client()
    body = c.get("/engine/scenarios").json
    assert len(body["scenarios"]) == 10 and body["onset_date"] == "2025-03-24"
    f = c.get("/engine/scenarios/rise/file?draw=2")
    assert f.status_code == 200 and f.data.count(b"SYNTHETIC") > 5000
    assert c.post("/engine/scenarios/nope").status_code == 404
