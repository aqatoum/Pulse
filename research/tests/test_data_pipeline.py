import numpy as np
import pandas as pd
import pytest

from pulse_engine.aggregation import aggregate, group_sufficiency
from pulse_engine.baseline import establish, estimate, split_periods, stability
from pulse_engine.injection import inject_step
from pulse_engine.io import read_table, suggest_mapping
from pulse_engine.validation import parse_dates, validate

MAP = {"data_kind": "records", "date_col": "date", "value_col": "hb", "unit_col": "unit",
       "age_col": "age", "sex_col": "sex"}


def _df(rows):
    return pd.DataFrame(rows, columns=["date", "hb", "unit", "age", "sex"]).astype(object)


def test_parse_dates_iso_week_and_invalid():
    d = parse_dates(pd.Series(["2025-W03", "2025-01-13", "not a date", None, "2025-13-45"]))
    assert d[0] == pd.Timestamp("2025-01-13") and d[1] == pd.Timestamp("2025-01-13")
    assert d[2:].isna().all()


def test_validation_reports_and_converts():
    df = _df([["2025-01-06", "13.1", "g/dL", 30, "M"],      # ok
              ["bad", "13.0", "g/dL", 30, "F"],               # invalid date
              ["2025-01-07", "abc", "g/dL", 30, "F"],         # non-numeric
              ["2025-01-07", None, "g/dL", 30, "F"],          # missing
              ["2025-01-08", "128", "g/L", 8, "F"],           # g/L -> 12.8 g/dL
              ["2025-01-08", "135", "g/dL", 40, "M"],         # size does not match unit
              ["2025-01-09", "13.0", "mmol/L", 40, "M"],      # unsupported unit
              ["2025-01-09", "-1", "g/dL", 40, "M"]])         # non-positive
    clean, rep = validate(df, MAP, analysis_unit="g/dL")
    c = {x["key"]: x["count"] for x in rep["checks"]}
    assert c["invalid_dates"] == 1 and c["invalid_values"] == 1 and c["missing_value_col"] == 1
    assert c["unit_magnitude"] == 1 and c["unsupported_units"] == 1 and c["non_positive"] == 1
    assert rep["n_usable_rows"] == 2 and rep["ok"]
    assert sorted(clean["value"].round(3).tolist()) == [12.8, 13.1]
    assert sorted(clean["value_g_l"].round(1).tolist()) == [128.0, 131.0]
    assert set(clean["age_group"]) == {"y15_65_m", "y5_11"}


def test_declared_unit_and_other_tests():
    df = pd.DataFrame({"d": ["2025-01-06"] * 3, "t": ["Hb", "WBC", "HGB"], "v": [130, 7.1, 125]})
    clean, rep = validate(df, {"data_kind": "records", "date_col": "d", "value_col": "v",
                               "test_col": "t", "declared_unit": "g/L"}, analysis_unit="g/L")
    assert {x["key"]: x["count"] for x in rep["checks"]}["other_tests"] == 1
    assert clean["value"].tolist() == [130, 125]


def test_unit_required_when_no_unit_column():
    _, rep = validate(pd.DataFrame({"d": ["2025-01-06"], "v": [13]}),
                      {"date_col": "d", "value_col": "v"})
    assert not rep["ok"]


def test_aggregated_duplicate_policy():
    df = pd.DataFrame({"d": ["2025-01-06", "2025-01-06"], "v": [13.1, 13.4], "n": [100, 100]})
    m = {"data_kind": "aggregated", "date_col": "d", "value_col": "v", "sample_size_col": "n",
         "declared_unit": "g/dL"}
    assert not validate(df, m, duplicate_policy="error")[1]["ok"]
    clean, rep = validate(df, m, duplicate_policy="first")
    assert rep["ok"] and clean["value"].tolist() == [13.1]


def _clean(dates, values, groups=None, n=None):
    k = len(values)
    return pd.DataFrame({"row": range(k), "date": pd.to_datetime(dates), "value": values,
                         "value_g_l": np.asarray(values) * 10, "n": n if n is not None else np.nan,
                         "label": np.nan, "age_group": groups or ["all"] * k, "sex": None,
                         "pregnancy": None, "outlier": False})


def test_weekly_records_mean_missing_is_nan_not_zero():
    c = _clean(["2025-01-06", "2025-01-07", "2025-01-20"], [12.0, 14.0, 13.0])
    s = aggregate(c, "records", "W")
    assert s["period_label"].tolist() == ["2025-W02", "2025-W03", "2025-W04"]
    assert s["value"][0] == 13.0 and s["n"][0] == 2
    assert s["missing"].tolist() == [False, True, False] and np.isnan(s["value"][1])


def test_small_periods_treated_as_missing():
    c = _clean(["2025-01-06", "2025-01-07", "2025-01-13"], [12.0, 14.0, 13.0])
    s = aggregate(c, "records", "W", min_n=2)
    assert s["low_n"].tolist() == [False, True]
    assert np.isnan(s["value"][1]) and s["raw_value"][1] == 13.0
    assert aggregate(c, "records", "W", min_n=2, small_periods="keep")["value"][1] == 13.0


def test_monthly_and_weighted_aggregated():
    c = _clean(["2025-01-06", "2025-01-20", "2025-02-03"], [10.0, 13.0, 12.0], n=[100.0, 50.0, 80.0])
    s = aggregate(c, "aggregated", "M")
    assert s["period_label"].tolist() == ["2025-01", "2025-02"]
    assert s["value"][0] == pytest.approx((10 * 100 + 13 * 50) / 150)


def test_group_sufficiency():
    dates = list(pd.date_range("2025-01-06", periods=10, freq="W-MON").repeat(3))
    c = _clean(dates, [13.0] * 30, groups=["y5_11"] * 30)
    r = group_sufficiency(c, "W", min_n=3)[0]
    assert r["sufficient"] and r["median_n_per_period"] == 3
    assert not group_sufficiency(c, "W", min_n=4)[0]["sufficient"]


def _series(values):
    return pd.DataFrame({"period_start": pd.date_range("2025-01-06", periods=len(values),
                                                       freq="W-MON"), "value": values})


def test_baseline_split_and_estimate():
    s = _series([1.0, 2, 3, 4, np.nan, 6, 7, 8, 9, 10])
    cal, mon = split_periods(s, {"n_periods": 6})
    assert cal.sum() == 6 and mon.sum() == 4 and not (cal & mon).any()
    est = estimate(s["value"].to_numpy(), cal, "sd", 3)
    assert est["mean"] == pytest.approx(np.mean([1, 2, 3, 4, 6]))
    assert est["sd"] == pytest.approx(np.std([1, 2, 3, 4, 6], ddof=1))


def test_baseline_errors():
    with pytest.raises(ValueError, match="variability"):
        estimate(np.array([5.0] * 10), np.ones(10, bool), "sd", 3)
    with pytest.raises(ValueError, match="at least"):
        estimate(np.array([1.0, np.nan, np.nan]), np.ones(3, bool), "sd", 3)
    with pytest.raises(ValueError, match="No monitoring"):
        establish(_series([1.0, 2, 3]), {"n_periods": 5, "min_observed": 2})


def test_stability_detects_trend():
    y = np.arange(20, dtype=float)
    st = stability(y, np.ones(20, bool))
    assert st["slope_per_period"] == pytest.approx(1.0) and "trend" in st["flags"]
    rng = np.random.default_rng(3)
    assert "trend" not in stability(rng.normal(0, 1, 52), np.ones(52, bool))["flags"]


def test_injection_cannot_contaminate_baseline():
    rng = np.random.default_rng(1)
    s = _series(rng.normal(10, 1, 40))
    base = establish(s, {"n_periods": 20, "min_observed": 8})
    vals, truth = inject_step(s["value"].to_numpy(), s["period_start"], base["monitoring_mask"],
                              s["period_start"][30], 5.0)
    base2 = estimate(vals, base["calibration_mask"], "sd", 8)
    assert base2["mean"] == base["mean"] and base2["sd"] == base["sd"]
    assert truth[:30].sum() == 0 and truth[30:].all()
    with pytest.raises(ValueError, match="monitoring window"):
        inject_step(s["value"].to_numpy(), s["period_start"], base["monitoring_mask"],
                    s["period_start"][5], 5.0)


def test_read_table_and_mapping():
    data = "test_date;hb_value;unit;age_years;sex\n2025-01-06;13,1;g/dL;30;M\n".encode()
    df = read_table(data, "x.csv")
    m = suggest_mapping(list(df.columns))
    assert m["date_col"] == "test_date" and m["value_col"] == "hb_value"
    assert m["unit_col"] == "unit" and m["age_col"] == "age_years" and m["sex_col"] == "sex"
    clean, rep = validate(df, m)
    assert rep["n_usable_rows"] == 1 and clean["value"][0] == pytest.approx(13.1)


def test_read_table_rejects_unknown_type():
    with pytest.raises(ValueError):
        read_table(b"abc", "x.pdf")
