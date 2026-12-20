"""End-to-end analysis: validate -> aggregate -> baseline -> (inject) -> detect -> evaluate.

The result is a plain JSON-serialisable dictionary so that the API, the
exporters and the tests all see exactly the same numbers.
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import ENGINE_VERSION
from .aggregation import aggregate
from .baseline import establish
from .config import PROVISIONAL_NOTES, resolve_config
from .descriptive import describe_series
from .detectors import cusum, ewma, hybrid_or, standardize
from .injection import inject_step
from .metrics import evaluate
from .validation import validate

DISCLAIMERS = {
    "en": [
        "PULSE is a population-level statistical early-warning prototype. It does not "
        "diagnose individuals and does not recommend treatment.",
        "An alarm means a statistical deviation from the calibration baseline, not a "
        "confirmed health event. Alarms require review by qualified people.",
        "No clinical reference ranges or medical interpretations are applied.",
        "Detector settings are provisional textbook defaults, not calibrated values. "
        "The Hybrid OR detector is experimental.",
        "Results on synthetic data do not demonstrate real-world outbreak prediction.",
    ],
    "ar": [
        "PULSE نموذج أولي للإنذار المبكر الإحصائي على مستوى المجتمع. لا يشخّص الأفراد "
        "ولا يوصي بأي علاج.",
        "الإنذار يعني انحرافًا إحصائيًا عن خط الأساس المحسوب من فترة المعايرة، وليس حدثًا "
        "صحيًا مؤكدًا. تحتاج الإنذارات إلى مراجعة من مختصين مؤهلين.",
        "لا تُطبَّق أي نطاقات مرجعية سريرية ولا أي تفسيرات طبية.",
        "إعدادات الكواشف افتراضات مؤقتة من المراجع، وليست قيمًا معايَرة. كاشف Hybrid OR تجريبي.",
        "النتائج على بيانات اصطناعية لا تثبت القدرة على التنبؤ بالأحداث الحقيقية.",
    ],
}


class AnalysisError(ValueError):
    def __init__(self, message: str, quality: dict | None = None):
        super().__init__(message)
        self.quality = quality


def _clean(obj):
    """Make numpy / pandas values JSON-safe (NaN -> None)."""
    if isinstance(obj, dict):
        # numpy arrays (internal masks) are dropped; per-period data is in "series"
        return {k: _clean(v) for k, v in obj.items() if not isinstance(v, np.ndarray)}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        return None if not math.isfinite(float(obj)) else float(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.date().isoformat()
    return obj


def _timed(fn, *args, **kwargs):
    t0 = time.perf_counter()
    out = fn(*args, **kwargs)
    return out, (time.perf_counter() - t0) * 1000.0


def run_analysis(raw: pd.DataFrame, mapping: dict, user_config: dict | None = None,
                 source: dict | None = None) -> dict:
    cfg = resolve_config(user_config)
    clean, quality = validate(raw, mapping, cfg["outlier_threshold"], cfg["duplicate_policy"],
                              cfg["drop_exact_duplicates"])
    if not quality["ok"]:
        raise AnalysisError("; ".join(quality["blocking_errors"]), quality)

    names = [i["name"] for i in quality["indicators"]]
    indicator = cfg["indicator"] or names[0]
    if indicator not in names:
        raise AnalysisError(f"Indicator '{indicator}' not found. Available: {names}", quality)
    cfg["indicator"] = indicator
    kind = mapping.get("data_kind", "aggregated")
    try:
        series = aggregate(clean, indicator, kind, mapping.get("value_type", "mean"),
                           cfg["period"], cfg["statistic"])
        base = establish(series, cfg["baseline"])  # on untouched data
    except ValueError as err:
        raise AnalysisError(str(err), quality) from err

    calib, monitor = base["calibration_mask"], base["monitoring_mask"]
    original = series["value"].to_numpy(float)
    values = original.copy()
    warnings: list[str] = []

    truth = None
    truth_source = None
    if series["label"].notna().any():
        truth = np.where(monitor, series["label"].to_numpy(float), np.nan)
        truth_source = "label_column"
        warnings.append("Ground truth taken from the label column. Labels are only meaningful "
                        "for synthetic data whose true shift is known.")
    inj = cfg["injection"]
    if inj.get("enabled"):
        if not inj.get("onset"):
            raise AnalysisError("Shift injection needs an onset period", quality)
        shift_abs = float(inj["shift_sd"]) * base["sd"]
        try:
            values, t_inj = inject_step(original, series["period_start"], monitor,
                                        inj["onset"], shift_abs)
        except ValueError as err:
            raise AnalysisError(str(err), quality) from err
        if truth is not None:
            warnings.append("Injected shift overrides the label column as ground truth.")
        truth = np.where(monitor, t_inj.astype(float), np.nan)
        truth_source = "injection"
        inj = {**inj, "shift_abs": shift_abs}
        warnings.append(f"A synthetic step of {inj['shift_sd']} baseline SD "
                        f"({shift_abs:.4g} units) was added from {inj['onset']}. "
                        "The baseline was estimated before injection.")

    mu, sd = base["mean"], base["sd"]
    z = standardize(values, mu, sd)
    mon_idx = np.flatnonzero(monitor)
    zm = z[mon_idx]
    e_cfg, c_cfg, direction = cfg["ewma"], cfg["cusum"], cfg["direction"]
    e_res, e_ms = _timed(ewma, zm, float(e_cfg["lambda"]), float(e_cfg["L"]),
                         bool(e_cfg["exact_limits"]), direction,
                         bool(e_cfg["reset_after_alarm"]))
    c_res, c_ms = _timed(cusum, zm, float(c_cfg["k"]), float(c_cfg["h"]), direction,
                         bool(c_cfg["reset_after_alarm"]))
    h_res, h_ms = _timed(hybrid_or, e_res["alarm"], c_res["alarm"])
    h_ms += e_ms + c_ms  # the hybrid needs both components

    observed_m = np.isfinite(values[mon_idx])
    truth_m = truth[mon_idx] if truth is not None else None
    labels_m = series["period_label"].to_numpy()[mon_idx]

    def _metrics(alarm, ms):
        m = evaluate(alarm, observed_m, truth_m)
        m["first_alarm_period"] = (labels_m[m["first_alarm_index"]]
                                   if m["first_alarm_index"] is not None else None)
        if m.get("onset_index") is not None:
            m["onset_period"] = labels_m[m["onset_index"]]
        m["runtime_ms"] = ms
        return m

    detectors = {
        "ewma": {"label_en": "EWMA", "label_ar": "EWMA (المتوسط المتحرك الموزون أسيًا)",
                 "experimental": False, "params": e_cfg,
                 "metrics": _metrics(e_res["alarm"], e_ms)},
        "cusum": {"label_en": "CUSUM", "label_ar": "CUSUM (المجموع التراكمي)",
                  "experimental": False, "params": c_cfg,
                  "metrics": _metrics(c_res["alarm"], c_ms)},
    }
    if cfg["hybrid_or"].get("enabled", True):
        detectors["hybrid_or"] = {
            "label_en": "Hybrid OR (experimental)", "label_ar": "Hybrid OR (تجريبي)",
            "experimental": True, "params": {"rule": "EWMA alarm OR CUSUM alarm"},
            "metrics": _metrics(h_res, h_ms)}

    # ---- per-period table
    T = len(series)
    full = lambda arr, fill=np.nan: _scatter(arr, mon_idx, T, fill)  # noqa: E731
    e_stat, e_lim = full(e_res["stat"]), full(e_res["limit"])
    phase = np.where(calib, "calibration", np.where(monitor, "monitoring", "excluded"))
    rows = []
    for t in range(T):
        lim = e_lim[t]
        rows.append({
            "period": series["period_label"].iat[t],
            "period_start": series["period_start"].iat[t],
            "phase": phase[t],
            "value": values[t], "original_value": original[t],
            "n": series["n"].iat[t], "n_rows": int(series["n_rows"].iat[t]),
            "missing": bool(series["missing"].iat[t]),
            "has_outlier": bool(series["has_outlier"].iat[t]),
            "truth": truth[t] if truth is not None else None,
            "z": z[t], "baseline_mean": mu,
            "ewma_z": e_stat[t], "ewma_limit_z": lim,
            "ewma": mu + sd * e_stat[t],
            "ewma_ucl": mu + sd * lim if direction != "down" else None,
            "ewma_lcl": mu - sd * lim if direction != "up" else None,
            "ewma_alarm": bool(full(e_res["alarm"], False)[t]),
            "cusum_plus": full(c_res["c_plus"])[t], "cusum_minus": full(c_res["c_minus"])[t],
            "cusum_h": float(c_cfg["h"]) if monitor[t] else None,
            "cusum_alarm": bool(full(c_res["alarm"], False)[t]),
            "hybrid_alarm": bool(full(h_res, False)[t]),
        })

    comparison = [{"detector": k, "label_en": d["label_en"], "label_ar": d["label_ar"],
                   "experimental": d["experimental"], **d["metrics"]}
                  for k, d in detectors.items()]

    result = {
        "engine_version": ENGINE_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": source or {},
        "mapping": mapping,
        "config": cfg,
        "provisional_notes": PROVISIONAL_NOTES,
        "indicator": indicator,
        "quality": quality,
        "baseline": base,
        "descriptive": describe_series(series, calib, monitor),
        "truth_source": truth_source,
        "detectors": detectors,
        "comparison": comparison,
        "series": rows,
        "warnings": quality.get("warnings", []) + warnings,
        "disclaimers": DISCLAIMERS,
    }
    return _clean(result)


def _scatter(arr, idx, T, fill):
    arr = np.asarray(arr)
    out = np.full(T, fill, dtype=arr.dtype if arr.dtype == bool else float)
    out[idx] = arr
    return out
