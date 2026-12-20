import io

import numpy as np
import pandas as pd
import pytest

from pulse_engine.aggregation import aggregate
from pulse_engine.baseline import establish, estimate, split_periods
from pulse_engine.injection import inject_step
from pulse_engine.io import read_table, suggest_mapping
from pulse_engine.validation import parse_dates, validate

AGG_MAP = {"data_kind": "aggregated", "date_col": "date", "indicator_col": "ind",
           "value_col": "v", "sample_size_col": "n", "value_type": "mean"}


def _df(rows):
    return pd.DataFrame(rows, columns=["date", "ind", "v", "n"]).astype(object)


def test_parse_dates_iso_week_and_invalid():
    s = pd.Series(["2025-W03", "2025-01-13", "not a date", None, "2025-13-45"])
    d = parse_dates(s)
    assert d[0] == pd.Timestamp("2025-01-13") and d[1] == pd.Timestamp("2025-01-13")
    assert d[2:].isna().all()


def test_validation_reports_problems():
    df = _df([["2025-01-06", "HB", "13.1", "100"], ["bad", "HB", "13.0", "90"],
              ["2025-01-13", "HB", "abc", "90"], ["2025-01-20", "HB", None, "90"],
              ["2025-01-27", "HB", "13.2", "-5"]])
    clean, rep = validate(df, AGG_MAP)
    counts = {c["key"]: c["count"] for c in rep["checks"]}
    assert counts["invalid_dates"] == 1
    assert counts["invalid_values"] == 1
    assert counts["missing_value_col"] == 1
    assert counts["invalid_sample_size"] == 1
    assert rep["n_usable_rows"] == 2 and rep["ok"]
    assert np.isnan(clean.loc[clean["date"] == pd.Timestamp("2025-01-27"), "n"]).all()


def test_duplicate_policy():
    df = _df([["2025-01-06", "HB", "13.1", "100"], ["2025-01-06", "HB", "13.4", "100"]])
    _, rep = validate(df, AGG_MAP, duplicate_policy="error")
    assert not rep["ok"]
    clean, rep = validate(df, AGG_MAP, duplicate_policy="first")
    assert rep["ok"] and clean["value"].tolist() == [13.1]


def test_missing_mapping_is_blocking():
    _, rep = validate(_df([["2025-01-06", "HB", "1", "1"]]), {"data_kind": "aggregated"})
    assert not rep["ok"] and rep["blocking_errors"]


def test_outliers_reported_not_removed():
    vals = [13.0, 13.1, 12.9, 13.2, 13.0, 13.1, 25.0]
    df = _df([[f"2025-01-{6 + 7 * i:02d}" if i < 4 else f"2025-02-{3 + 7 * (i - 4):02d}",
               "HB", v, 100] for i, v in enumerate(vals)])
    clean, rep = validate(df, AGG_MAP)
    assert {c["key"]: c["count"] for c in rep["checks"]}["outliers"] == 1
    assert len(clean) == 7 and clean["outlier"].sum() == 1


def test_weekly_aggregation_weighted_and_missing_not_zero():
    clean = pd.DataFrame({
        "row": [2, 3, 4], "indicator": "HB", "label": np.nan,
        "date": pd.to_datetime(["2025-01-06", "2025-01-08", "2025-01-20"]),
        "value": [10.0, 13.0, 12.0], "n": [100.0, 50.0, 80.0]})
    s = aggregate(clean, "HB", "aggregated", "mean", "W")
    assert s["period_label"].tolist() == ["2025-W02", "2025-W03", "2025-W04"]
    assert s["value"][0] == pytest.approx((10 * 100 + 13 * 50) / 150)   # n-weighted
    assert s["n"][0] == 150
    assert s["missing"].tolist() == [False, True, False]
    assert np.isnan(s["value"][1])                                     # NOT zero


def test_records_and_count_and_rate():
    rec = pd.DataFrame({"row": range(4), "indicator": "HB", "label": np.nan, "n": np.nan,
                        "date": pd.to_datetime(["2025-01-06", "2025-01-07", "2025-01-08",
                                                "2025-01-13"]), "value": [12.0, 13.0, 14.0, 11.0]})
    s = aggregate(rec, "HB", "records", period="W")
    assert s["value"].tolist() == [13.0, 11.0] and s["n"].tolist() == [3, 1]
    cnt = rec.assign(n=[10.0, 10.0, 20.0, 5.0], value=[1.0, 2.0, 3.0, 1.0])
    assert aggregate(cnt, "HB", "aggregated", "count")["value"].tolist() == [6.0, 1.0]
    assert aggregate(cnt, "HB", "aggregated", "count", statistic="rate")["value"].tolist() == \
        pytest.approx([6 / 40, 1 / 5])
    with pytest.raises(ValueError):
        aggregate(rec, "HB", "records", statistic="rate")


def _series(values):
    return pd.DataFrame({"period_start": pd.date_range("2025-01-06", periods=len(values),
                                                       freq="W-MON"), "value": values})


def test_baseline_split_is_disjoint_and_estimates():
    s = _series([1.0, 2, 3, 4, np.nan, 6, 7, 8, 9, 10])
    cal, mon = split_periods(s, {"n_periods": 6})
    assert cal.sum() == 6 and mon.sum() == 4 and not (cal & mon).any()
    est = estimate(s["value"].to_numpy(), cal, "sd", 3)
    assert est["mean"] == pytest.approx(np.mean([1, 2, 3, 4, 6]))
    assert est["sd"] == pytest.approx(np.std([1, 2, 3, 4, 6], ddof=1))
    assert est["n_missing"] == 1


def test_baseline_errors():
    with pytest.raises(ValueError, match="variability"):
        estimate(np.array([5.0] * 10), np.ones(10, bool), "sd", 3)
    with pytest.raises(ValueError, match="at least"):
        estimate(np.array([1.0, np.nan, np.nan]), np.ones(3, bool), "sd", 3)
    with pytest.raises(ValueError, match="No monitoring"):
        establish(_series([1.0, 2, 3]), {"n_periods": 5, "min_observed": 2})


def test_injection_cannot_contaminate_baseline():
    rng = np.random.default_rng(1)
    s = _series(rng.normal(10, 1, 40))
    base = establish(s, {"n_periods": 20, "min_observed": 8})
    vals, truth = inject_step(s["value"].to_numpy(), s["period_start"],
                              base["monitoring_mask"], s["period_start"][30], 5.0)
    # values in the calibration window are untouched, so a re-estimate is identical
    base2 = estimate(vals, base["calibration_mask"], "sd", 8)
    assert base2["mean"] == base["mean"] and base2["sd"] == base["sd"]
    assert truth[:30].sum() == 0 and truth[30:].all()
    with pytest.raises(ValueError, match="monitoring window"):
        inject_step(s["value"].to_numpy(), s["period_start"], base["monitoring_mask"],
                    s["period_start"][5], 5.0)


def test_injection_keeps_missing():
    s = _series([1.0, 2, np.nan, 4])
    vals, _ = inject_step(s["value"].to_numpy(), s["period_start"],
                          np.array([False, True, True, True]), s["period_start"][1], 1.0)
    assert np.isnan(vals[2]) and vals[3] == 5.0


def test_read_table_csv_semicolon_and_mapping():
    data = "week_start;indicator;mean_value;n_tests\n2025-01-06;HB;13,1;100\n".encode()
    df = read_table(data, "x.csv")
    assert list(df.columns) == ["week_start", "indicator", "mean_value", "n_tests"]
    m = suggest_mapping(list(df.columns))
    assert m["date_col"] == "week_start" and m["value_col"] == "mean_value"
    assert m["sample_size_col"] == "n_tests" and m["indicator_col"] == "indicator"
    _, rep = validate(df, {**m, "data_kind": "aggregated"})
    assert rep["n_usable_rows"] == 1          # decimal comma "13,1" read as 13.1


def test_read_table_rejects_unknown_type():
    with pytest.raises(ValueError):
        read_table(b"abc", "x.pdf")
