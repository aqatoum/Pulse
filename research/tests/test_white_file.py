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


def hospital(h):
    return read_table((wf.REAL / f"weekly_{h}.csv").read_bytes(), "x.csv")[["week_start", "n", "n_high"]]


def records(shift_from=99, unit="10^9/L"):
    """60 weeks, 300 single results a week, as text like a real file."""
    rng = np.random.default_rng(5)
    week = np.repeat(np.arange(60), 300)
    x = 6.6 * np.exp(0.274 * rng.standard_normal(week.size) + 0.12 * (week >= shift_from))
    day = (pd.Timestamp("2025-01-06") + pd.to_timedelta(7 * week, unit="D")).strftime("%Y-%m-%d")
    v = pd.Series(np.round(x * 1000).astype(int) if unit == "cells/uL" else np.round(x, 1)).astype(str)
    return pd.DataFrame({"test_date": day, "wbc": v, "unit": unit})


@pytest.mark.parametrize("raw,unit", [
    ("10^9/L", "10^9/L"), ("×10⁹/L", "10^9/L"), ("x10^3/µL", "10^9/L"), ("K/uL", "10^9/L"), ("10*3/uL", "10^9/L"),
    ("G/L", "10^9/L"), ("cells/µL", "cells/uL"), ("/mm3", "cells/uL"), ("cells/mm³", "cells/uL"),
    ("/cmm", "cells/uL"), ("g/dL", None), ("%", None), (None, None)])
def test_units(raw, unit):
    assert wf.unit_name(raw) == unit


@pytest.mark.parametrize("h,first", [("1285", "2024-12-09"), ("1151", "2024-12-02")])
def test_real_file_gives_the_result_of_the_final_test(h, first):
    df = hospital(h)
    m = wf.suggest(df)
    assert (m["kind"], m["n_col"], m["high_col"]) == ("weekly", "n", "n_high")
    r = wf.run(df, m, wf.REAL_REFERENCE)["result"]
    saved = {x["hospital"]: x for x in json.loads((wf.REAL / "results.json").read_text())["hospitals"]}[h]
    alerts = [s["week"] for s in r["series"] if s.get("level") == "alert"]
    assert alerts == saved["alerts"] and alerts[0] == first
    assert r["usual"] == pytest.approx(saved["usual"], abs=0.006)


def test_individual_results_same_as_engine_and_unit_free():
    df = records(40, "cells/uL")
    out = wf.run(df, wf.suggest(df))
    assert out["check"]["conversions"][0]["rows"] == len(df)
    direct = weekly_share(pd.DataFrame({"date": df["test_date"], "wbc": df["wbc"].astype(float) / 1000}), first_day=6)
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
    df = records().head(9000)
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
    d = hospital("1285")
    n, h = d["n"].astype(float), d["n_high"].astype(float)
    want = wf.run(d, wf.suggest(d))["result"]["explain"]
    for scale, name in ((100, "نسبة المرتفع %"), (1, "share_high")):
        p = pd.DataFrame({"الأسبوع": d["week_start"], "عدد الفحوص": d["n"], name: (scale * h / n.clip(lower=1)).astype(str)})
        assert wf.run(p, wf.suggest(p))["result"]["explain"] == want


def test_unclear_or_wrong_files_are_refused_not_guessed():
    d = records()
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


def test_example_texts_are_true():
    from pulse_engine.white_file import _d
    onset = pd.Timestamp(wf.FIRST) + pd.Timedelta(weeks=wf.RISE_WEEKS[0])
    assert "4%" in wf.EXAMPLES["rise"]["about"] and wf.RISE == 0.04
    assert _d("2025-10-12") in wf.EXAMPLES["messy"]["about"]
    assert pd.Timestamp("2025-01-05") + pd.Timedelta(weeks=40) == pd.Timestamp("2025-10-12")
    assert pd.Timestamp(wf.EXAMPLES["rise"]["until"]) == onset + pd.Timedelta(weeks=2)      # "last 3 weeks"
    r = wf.run(d := table("real_year"), wf.suggest(d), wf.REAL_REFERENCE)["result"]
    assert _d("2024-12-09") in r["explain"]["past"] and _d("2024-12-09") in wf.EXAMPLES["real_year"]["about"]


@pytest.mark.parametrize("key,level", [("real_calm", "normal"), ("real_first", "watch"), ("real_alert", "alert"),
                                       ("real_year", "normal"), ("real_long", "normal"), ("rise", "alert"), ("stable", "alert"), ("season", "alert"), ("messy", "alert")])
def test_examples_show_what_their_text_says(key, level):
    d = table(key)
    r = wf.run(d, wf.suggest(d), wf.REAL_REFERENCE if wf.EXAMPLES[key].get("hospital") in ("1151", "1285") else None)["result"]
    last = [s for s in r["series"] if "level" in s][-1]
    assert last["level"] == level and r["explain"]["headline"] == {"normal": "طبيعي", "watch": "مراقبة", "alert": "تنبيه"}[level]
    if key in ("real_calm", "real_first", "real_alert", "stable", "season"):
        assert r["explain"]["past"] == ""          # the first alert of the file, or none before


def test_german_file_has_three_votes_and_the_numbers_the_page_states():
    d = table("real_long")
    out = wf.run(d, wf.suggest(d))
    seen = [s for s in out["result"]["series"] if "level" in s]
    assert len(d) == 172 and out["check"]["first_day"] == 6 and len(seen) == 16
    assert all(s["level"] == "normal" and s["farrington"] is not None for s in seen)
    weeks = out["check"]["week_list"]
    levels = [s["level"] for s in wf.run(d, wf.suggest(d), [weeks[0], weeks[20]])["result"]["series"] if "level" in s]
    assert [levels.count(k) for k in ("normal", "watch", "alert")] == [138, 6, 7]      # METHODS 15.1


def test_stopping_a_file_early_changes_nothing_before_that_week():
    whole, short = hospital("1151"), table("real_alert")
    a, b = (wf.run(d, wf.suggest(d), wf.REAL_REFERENCE)["result"]["series"] for d in (whole, short))
    assert a[:len(b)] == b


def test_weeks_run_from_sunday_to_saturday():
    d = pd.DataFrame({"date": ["2025-01-04", "2025-01-05", "2025-01-11", "2025-01-12"], "wbc": [7, 7, 12, 7]})
    w = weekly_share(d, 1, first_day=6)               # Saturday | Sunday … Saturday | Sunday
    assert [str(t.date()) for t in w.index] == ["2024-12-29", "2025-01-05", "2025-01-12"] and list(w["n"]) == [1, 2, 1]
    q = wf.run(d := records(), wf.suggest(d))["check"]
    assert q["first_day"] == 6 and all(pd.Timestamp(t).day_name() == "Sunday" for t in q["week_list"])
    # daily totals are grouped the same way; a file that is already weekly keeps its own weeks
    daily = pd.DataFrame({"date": pd.date_range("2025-01-05", periods=210).astype(str), "n": "100", "n_high": [str(5 + i % 4) for i in range(210)]})
    assert wf.run(daily, wf.suggest(daily))["check"]["first_day"] == 6
    d = hospital("1285")
    assert wf.run(d, wf.suggest(d))["check"]["first_day"] == 0


def test_incomplete_first_and_last_week_are_left_out():
    d = records()
    day = pd.to_datetime(d["test_date"]) + pd.to_timedelta(np.arange(len(d)) % 6, unit="D")      # Monday to Saturday
    d["test_date"] = day.dt.strftime("%Y-%m-%d")
    whole = wf.run(d, wf.suggest(d), min_tests=50)["check"]
    assert (whole["usable_weeks"], whole["partial_weeks"]) == (60, 0)
    cut = d[(day >= day.min() + pd.Timedelta(days=4)) & (day <= day.max() - pd.Timedelta(days=4))]
    q = wf.run(cut, wf.suggest(cut), min_tests=50)["check"]
    assert (q["usable_weeks"], q["partial_weeks"], q["weeks"]) == (58, 2, 60)


def test_long_file_learns_three_years_and_all_three_vote():
    out = wf.run(d := table("rise"), wf.suggest(d))
    r = out["result"]
    assert r["reference_weeks"] == 156 and [y["year"] for y in r["years"]] == [2022, 2023, 2024, 2025]
    seen = [s for s in r["series"] if "level" in s]
    assert len(seen) == 29 and all(s["over"]["farrington"] is not None for s in seen)
    for s in seen:
        votes = sum(bool(v) for v in s["over"].values())
        assert s["level"] == ("normal", "watch", "alert")[min(votes, 2)]
        assert (s["farrington"] > 1) == s["over"]["farrington"]


def test_short_file_says_farrington_does_not_vote():
    d = hospital("1285")
    seen = [s for s in wf.run(d, wf.suggest(d), wf.REAL_REFERENCE)["result"]["series"] if "level" in s]
    assert all(s["over"]["farrington"] is None and s["farrington"] is None for s in seen)


def test_constant_share_gives_a_clear_message():
    d = pd.DataFrame({"week": pd.date_range("2025-01-06", periods=30, freq="W-MON").astype(str), "n": "300", "n_high": "20"})
    out = wf.run(d, wf.suggest(d))
    assert out["result"] is None and "ثابتة" in out["check"]["errors"][0]


def test_messy_file_is_cleaned_and_everything_is_counted():
    d = table("messy")
    q = wf.run(d, wf.suggest(d))["check"]
    assert set(q["excluded"]) == {"نتيجة فارغة", "بلا تاريخ واضح"}
    assert q["used"] + sum(q["excluded"].values()) == q["rows"] == len(d)
    assert q["conversions"][0]["rows"] > 8000


def test_false_alarm_numbers_shown_on_the_site():
    """Facts written as words on the method page."""
    r = json.loads((wf.REAL / "three_methods.json").read_text())
    assert (r["runs"], r["results_per_week"], r["rise"]["three"]["median_week_of_first_signal"]) == (1000, 1000, 2)
    assert (wf.RISE, wf.WINTER, r["learned_weeks"], r["watched_weeks"]) == (0.04, 0.04, 156, 52)
