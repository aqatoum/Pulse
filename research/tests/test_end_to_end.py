import json
from pathlib import Path

import pandas as pd
import pytest

from pulse_engine.export import EXPORTERS, comparison_frame
from pulse_engine.io import read_table, suggest_mapping
from pulse_engine.pipeline import AnalysisError, run_analysis
from pulse_engine.synthetic import weekly_hb

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def _run(name, kind="aggregated", config=None):
    data = (SAMPLES / name).read_bytes()
    df = read_table(data, name)
    m = {**suggest_mapping(list(df.columns)), "data_kind": kind, "value_type": "mean"}
    return run_analysis(df, m, config or {}, source={"filename": name})


def test_sample_files_match_generator():
    """Samples are reproducible from the fixed seed."""
    on_disk = pd.read_csv(SAMPLES / "synthetic_hb_weekly_aggregated.csv")
    gen = weekly_hb()
    pd.testing.assert_frame_equal(on_disk, gen, check_dtype=False)
    xl = pd.read_excel(SAMPLES / "synthetic_hb_weekly_aggregated.xlsx", sheet_name="data")
    pd.testing.assert_frame_equal(xl, on_disk, check_dtype=False)


@pytest.mark.parametrize("name", ["synthetic_hb_weekly_aggregated.csv",
                                  "synthetic_hb_weekly_aggregated.xlsx"])
def test_weekly_sample_end_to_end(name):
    r = _run(name)
    assert r["indicator"] == "HB" and r["truth_source"] == "label_column"
    assert r["baseline"]["n_periods"] == 52
    assert r["baseline"]["monitoring_start"] > r["baseline"]["calibration_end"]
    series = r["series"]
    assert len(series) == 104                              # 3 missing weeks kept as rows
    assert sum(s["missing"] for s in series) == 3
    assert all(s["value"] is None for s in series if s["missing"])
    assert not any(s["ewma_alarm"] or s["cusum_alarm"] for s in series
                   if s["phase"] == "calibration")         # detectors never run on calibration
    for s in series:
        assert s["hybrid_alarm"] == (s["ewma_alarm"] or s["cusum_alarm"])
    assert set(d["detector"] for d in r["comparison"]) == {"ewma", "cusum", "hybrid_or"}
    json.dumps(r)


def test_exports_consistent_with_result():
    r = _run("synthetic_hb_weekly_aggregated.csv")
    for fmt, (fn, _, _) in EXPORTERS.items():
        assert len(fn(r)) > 100, fmt
    assert json.loads(EXPORTERS["json"][0](r))["comparison"] == r["comparison"]
    html = EXPORTERS["html"][0](r).decode()
    assert "does not diagnose" in html and "<svg" in html
    assert comparison_frame(r)["n_alarms"].tolist() == [c["n_alarms"] for c in r["comparison"]]


def test_records_sample():
    r = _run("synthetic_hb_records.csv", kind="records")
    assert r["baseline"]["n_periods"] == 20


def test_messy_sample_blocks_then_runs_with_policy():
    with pytest.raises(AnalysisError, match="repeat a date"):
        _run("synthetic_hb_weekly_messy.csv")
    r = _run("synthetic_hb_weekly_messy.csv", config={"duplicate_policy": "first"})
    counts = {c["key"]: c["count"] for c in r["quality"]["checks"]}
    assert counts["invalid_dates"] == 1 and counts["invalid_values"] == 1
    assert counts["outliers"] >= 1 and counts["exact_duplicates"] == 1
    assert r["truth_source"] is None and "sensitivity" not in r["comparison"][0]


def test_injection_end_to_end_and_baseline_unchanged():
    plain = _run("synthetic_hb_weekly_messy.csv", config={"duplicate_policy": "first"})
    cfg = {"duplicate_policy": "first", "injection": {"enabled": True, "shift_sd": -2,
                                                      "onset": "2024-09-02"}}
    inj = _run("synthetic_hb_weekly_messy.csv", config=cfg)
    assert inj["baseline"]["mean"] == plain["baseline"]["mean"]
    assert inj["baseline"]["sd"] == plain["baseline"]["sd"]
    assert inj["truth_source"] == "injection"
    assert all(c["onset_period"] == "2024-W36" for c in inj["comparison"])


def test_same_input_same_output():
    a, b = _run("synthetic_hb_weekly_aggregated.csv"), _run("synthetic_hb_weekly_aggregated.csv")
    strip = lambda r: [{k: v for k, v in c.items() if k != "runtime_ms"} for c in r["comparison"]]  # noqa: E731
    assert strip(a) == strip(b) and a["series"] == b["series"]


def test_invalid_config_rejected():
    with pytest.raises(ValueError):
        _run("synthetic_hb_weekly_aggregated.csv", config={"ewma": {"lambda": 1.5}})
