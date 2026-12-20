import json
from pathlib import Path

import pandas as pd
import pytest

from pulse_engine.export import EXPORTERS, comparison_frame
from pulse_engine.experiments import run_experiments
from pulse_engine.io import read_table, suggest_mapping
from pulse_engine.pipeline import AnalysisError, run_analysis
from pulse_engine.synthetic import records_hb, weekly_hb

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
FAST = {"calibration": {"runs": 500}}


def _run(name, config=None, **mapping_over):
    df = read_table((SAMPLES / name).read_bytes(), name)
    m = {**suggest_mapping(list(df.columns)), **mapping_over}
    return run_analysis(df, m, {**FAST, **(config or {})}, source={"filename": name})


def test_samples_match_generator():
    on_disk = pd.read_csv(SAMPLES / "pulse_x_synthetic_hb_records.csv", keep_default_na=False)
    gen = records_hb().astype(str)
    pd.testing.assert_frame_equal(on_disk.astype(str), gen, check_dtype=False)
    w = pd.read_csv(SAMPLES / "pulse_x_synthetic_hb_weekly_means.csv")
    pd.testing.assert_frame_equal(w, weekly_hb(), check_dtype=False)


@pytest.mark.parametrize("name", ["pulse_x_synthetic_hb_records.csv",
                                  "pulse_x_synthetic_hb_records.xlsx"])
def test_records_end_to_end(name):
    r = _run(name)
    assert r["group"]["key"] == "all" and r["unit"] == "g/dL"
    series = r["series"]
    assert len(series) == 104 and sum(s["missing"] for s in series) == 3
    assert all(s["value"] is None for s in series if s["missing"])
    cal = [s for s in series if s["phase"] == "calibration"]
    assert not any(s["ewma_alarm"] or s["cusum_alarm"] or s["hybrid_alarm"] for s in cal)
    for s in series:
        if s["hybrid_alarm"]:
            assert max(s["hybrid_ewma_ratio"], s["hybrid_cusum_ratio"]) > 1
    assert r["calibration"]["ewma"]["L"] > 0 and r["truth_source"] == "label_column"
    d = {x["group"]: x for x in r["groups"]["distribution"]}
    assert d["y5_11"]["n"] > 0 and r["groups"]["who_reference"]["source"]["isbn"]
    json.dumps(r)


def test_age_group_selection_and_insufficient_group_blocked():
    r = _run("pulse_x_synthetic_hb_records.csv", {"group": "y5_11"})
    assert r["group"]["key"] == "y5_11"
    hy = next(c for c in r["comparison"] if c["detector"] == "hybrid")
    assert hy["onset_period"] == "2025-W27"
    with pytest.raises(AnalysisError, match="Not enough data"):
        _run("pulse_x_synthetic_hb_records.csv", {"group": "m6_23"})


def test_unit_choice_changes_scale_not_signals():
    a = _run("pulse_x_synthetic_hb_records.csv", {"analysis_unit": "g/dL"})
    b = _run("pulse_x_synthetic_hb_records.csv", {"analysis_unit": "g/L"})
    assert b["baseline"]["mean"] == pytest.approx(10 * a["baseline"]["mean"])
    assert [s["ewma_alarm"] for s in a["series"]] == [s["ewma_alarm"] for s in b["series"]]


def test_messy_file_quality_report():
    r = _run("pulse_x_synthetic_hb_messy.csv")
    c = {x["key"]: x["count"] for x in r["quality"]["checks"]}
    for key in ("invalid_dates", "invalid_values", "unit_magnitude", "unsupported_units",
                "other_tests", "invalid_sex", "pregnancy_male", "exact_duplicates"):
        assert c[key] >= 1, key
    assert c["unusable_age"] >= 1 and r["truth_source"] is None


def test_aggregated_input():
    r = _run("pulse_x_synthetic_hb_weekly_means.csv")
    assert r["baseline"]["n_periods"] == 52 and r["groups"]["who_reference"] is None
    with pytest.raises(AnalysisError):
        _run("pulse_x_synthetic_hb_weekly_means.csv", {"group": "y5_11"})


def test_injection_does_not_change_baseline():
    plain = _run("pulse_x_synthetic_hb_weekly_means.csv")
    inj = _run("pulse_x_synthetic_hb_weekly_means.csv",
               {"injection": {"enabled": True, "shift_sd": -2, "onset": "2025-03-03"}},
               label_col=None)
    assert inj["baseline"]["mean"] == plain["baseline"]["mean"]
    assert inj["truth_source"] == "injection"


def test_exports_and_arabic_report():
    r = _run("pulse_x_synthetic_hb_records.csv")
    for fmt, (fn, _, _) in EXPORTERS.items():
        assert len(fn(r)) > 100, fmt
    assert json.loads(EXPORTERS["json"][0](r))["comparison"] == r["comparison"]
    html = EXPORTERS["html"][0](r).decode()
    assert 'dir="rtl"' in html and "خط الأساس" in html and "أسامة قطوم" in html
    assert html.count("<svg") == 4 and "ISBN 978-92-4-008854-2" in html
    assert comparison_frame(r)["n_alarms"].tolist() == [c["n_alarms"] for c in r["comparison"]]


def test_same_input_same_output():
    a = _run("pulse_x_synthetic_hb_weekly_means.csv")
    b = _run("pulse_x_synthetic_hb_weekly_means.csv")
    assert a["series"] == b["series"] and a["calibration"]["ewma"]["L"] == b["calibration"]["ewma"]["L"]


def test_experiment_runner_smoke():
    res = run_experiments({"n_per_week": [30], "sd_individual": [10.0], "missing_rate": [0.0],
                           "delta": [0.0, -3.0]}, replicates=100, calibration_runs=300)
    rows = res["results"]
    assert len(rows) == 6
    shifted = [x for x in rows if x["delta_g_l"] == -3.0]
    assert all(x["detection_probability"] > 0.9 for x in shifted)
