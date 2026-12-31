"""PULSE X end-to-end analysis.

validate -> WHO age groups (descriptive) -> choose group -> aggregate ->
baseline (calibration window) -> optional synthetic shift -> calibrate thresholds
to a common false-alarm rate (calibration data only) -> EWMA, CUSUM, Hybrid OR on
the monitoring window -> metrics (only with known truth) -> one JSON-safe result.
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import ENGINE_VERSION
from .aggregation import aggregate, group_sufficiency, period_start, select_group
from .baseline import establish
from .calibration import calibrate
from .config import PROVISIONAL_NOTES, resolve_config
from .descriptive import describe_series
from .detectors import cusum, ewma, hybrid_or_rule, standardize
from .hb import GROUP_LABELS, GROUP_ORDER, WHO_SOURCE, reference_summary
from .injection import inject_step
from .interpret import interpret
from .metrics import evaluate
from .validation import validate

DISCLAIMERS = {
    "en": [
        "PULSE X is a research and educational prototype. It analyses laboratory results "
        "that already exist; it does not perform blood tests.",
        "It looks for unusual changes in GROUP AVERAGES over time. It does not diagnose any "
        "person and does not recommend treatment.",
        "A signal means a statistical change from the baseline, not a confirmed health event.",
        "WHO cutoffs are shown only to describe the data; they are not used by the detectors.",
        "Results on synthetic data do not show that real health events can be predicted.",
    ],
    "ar": [
        "PULSE X نموذج بحثي وتعليمي. يحلل نتائج مختبرية موجودة مسبقًا، ولا يُجري أي فحص دم.",
        "يبحث عن تغيّرات غير معتادة في متوسطات المجموعات عبر الزمن، ولا يشخّص أي شخص ولا يوصي بأي علاج.",
        "الإشارة تعني تغيّرًا إحصائيًا عن خط الأساس، وليست حدثًا صحيًا مؤكدًا.",
        "حدود منظمة الصحة العالمية تُعرض لوصف البيانات فقط، ولا تستخدمها طرق الرصد.",
        "النتائج على بيانات اصطناعية لا تثبت إمكانية التنبؤ بأحداث صحية حقيقية.",
    ],
}


class AnalysisError(ValueError):
    def __init__(self, message: str, quality: dict | None = None):
        super().__init__(message)
        self.quality = quality


def _clean(obj):
    """Make numpy / pandas values JSON-safe (NaN -> None). Arrays are dropped."""
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items() if not isinstance(v, np.ndarray)}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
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


def prepare(raw: pd.DataFrame, mapping: dict, cfg: dict):
    """Validation + age-group summaries (also used by the 'validate' API step)."""
    clean, quality = validate(raw, mapping, cfg["outlier_threshold"], cfg["duplicate_policy"],
                              cfg["drop_exact_duplicates"], cfg["analysis_unit"])
    if not quality["ok"]:
        return clean, quality, None
    kind = mapping.get("data_kind", "records")
    groups = {"available": ["all"], "sufficiency": [], "who_reference": None,
              "distribution": []}
    if kind == "records":
        suff = group_sufficiency(clean, cfg["period"], int(cfg["min_n_per_period"]),
                                 float(cfg["min_share_sufficient"]))
        all_suff = group_sufficiency(clean.assign(age_group="all"), cfg["period"],
                                     int(cfg["min_n_per_period"]),
                                     float(cfg["min_share_sufficient"]))
        groups["sufficiency"] = all_suff + sorted(
            suff, key=lambda r: GROUP_ORDER.index(r["group"]) if r["group"] in GROUP_ORDER else 99)
        for r in groups["sufficiency"]:
            en, ar = GROUP_LABELS.get(r["group"], ("All ages", "جميع الأعمار"))
            r.update({"label_en": en, "label_ar": ar})
        groups["available"] = [r["group"] for r in groups["sufficiency"]
                               if r["group"] != "unknown"]
        if mapping.get("age_col"):
            groups["who_reference"] = reference_summary(
                clean["age_group"], clean["sex"], clean["pregnancy"], clean["value_g_l"],
                cfg["pregnancy_policy"])
        total = len(clean)
        groups["distribution"] = [
            {"group": g, "label_en": GROUP_LABELS.get(g, (g, g))[0],
             "label_ar": GROUP_LABELS.get(g, (g, g))[1], "n": int(c), "share": c / total}
            for g, c in clean["age_group"].value_counts().reindex(
                [g for g in GROUP_ORDER + ["all"] if g in set(clean["age_group"])]).items()]
    return clean, quality, groups


def overview_series(clean: pd.DataFrame, period: str) -> list[dict]:
    """All-ages period means (Hb trend over time), before any selection."""
    ps = period_start(clean["date"], period)
    g = clean.assign(ps=ps).groupby("ps")["value"].agg(["mean", "size"])
    freq = "W-MON" if period == "W" else "MS"
    g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq=freq))
    from .aggregation import period_label
    return [{"period": period_label(i, period), "mean": r["mean"], "n": r["size"]}
            for i, r in g.iterrows()]


def run_analysis(raw: pd.DataFrame, mapping: dict, user_config: dict | None = None,
                 source: dict | None = None) -> dict:
    cfg = resolve_config(user_config)
    clean, quality, groups = prepare(raw, mapping, cfg)
    if not quality["ok"]:
        raise AnalysisError("; ".join(quality["blocking_errors"]), quality)
    kind = mapping.get("data_kind", "records")
    group = cfg["group"] or "all"
    if kind == "aggregated" and group != "all":
        raise AnalysisError("Aggregated input has no ages; choose 'all ages'.", quality)
    if kind == "records":
        suff = {r["group"]: r for r in groups["sufficiency"]}
        if group not in suff:
            raise AnalysisError(f"Age group '{group}' has no data.", quality)
        if not suff[group]["sufficient"]:
            r = suff[group]
            raise AnalysisError(
                f"Not enough data for a separate baseline in this age group: only "
                f"{r['share_periods_ok']:.0%} of periods have at least {cfg['min_n_per_period']} "
                f"tests (needed: {cfg['min_share_sufficient']:.0%}). Choose all ages, monthly "
                "periods, or a larger dataset.", quality)
    sub = select_group(clean, group)
    try:
        series = aggregate(sub, kind, cfg["period"], int(cfg["min_n_per_period"]),
                           cfg["small_periods"])
        base = establish(series, cfg["baseline"])     # on untouched data
    except ValueError as err:
        raise AnalysisError(str(err), quality) from err

    calib, monitor = base["calibration_mask"], base["monitoring_mask"]
    original = series["value"].to_numpy(float)
    values = original.copy()
    warnings: list[str] = list(quality.get("warnings", []))
    if base["stability"]["flags"]:
        warnings.append("Calibration window may not be stable (" +
                        ", ".join(base["stability"]["flags"]) + "). Consider another window.")

    truth, truth_source = None, None
    if series["label"].notna().any():
        truth = np.where(monitor, series["label"].to_numpy(float), np.nan)
        truth_source = "label_column"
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
        truth = np.where(monitor, t_inj.astype(float), np.nan)
        truth_source = "injection"
        cfg["injection"] = {**inj, "shift_abs": shift_abs}
        warnings.append(f"Synthetic step of {inj['shift_sd']} baseline SD added from "
                        f"{inj['onset']} (after the baseline was estimated).")

    mu, sd = base["mean"], base["sd"]
    z = standardize(values, mu, sd)
    z_cal = z[calib]
    direction, reset = cfg["direction"], bool(cfg["reset_after_alarm"])
    lam, k = float(cfg["ewma"]["lambda"]), float(cfg["cusum"]["k"])
    exact = bool(cfg["ewma"]["exact_limits"])

    cal_cfg = cfg["calibration"]
    if cal_cfg["enabled"]:
        cal, cal_ms = _timed(calibrate, z_cal, float(cal_cfg["target_arl"]), lam, k, direction,
                             exact, cal_cfg["source"], int(cal_cfg["runs"]), int(cal_cfg["seed"]))
        cal["runtime_ms"] = cal_ms
        L, h = cal["ewma"]["L"], cal["cusum"]["h"]
        LH, hH = cal["hybrid_or"]["L"], cal["hybrid_or"]["h"]
    else:
        cal = None
        L, h = float(cfg["ewma"]["L"]), float(cfg["cusum"]["h"])
        LH, hH = L, h
        warnings.append("Calibration is off: the three methods do NOT have the same false-alarm "
                        "rate, so their comparison is not fair.")

    mon_idx = np.flatnonzero(monitor)
    zm = z[mon_idx]
    e_res, e_ms = _timed(ewma, zm, lam, L, exact, direction, reset)
    c_res, c_ms = _timed(cusum, zm, k, h, direction, reset)
    h_res = h_ms = None
    if cfg["hybrid"]["enabled"]:
        h_res, h_ms = _timed(hybrid_or_rule, zm, lam, LH, k, hH, direction, exact, reset)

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
        m["missing_share_monitoring"] = float(1 - observed_m.mean()) if observed_m.size else None
        return m

    detectors = {
        "ewma": {"label_en": "EWMA", "label_ar": "EWMA",
                 "params": {"lambda": lam, "L": L, "exact_limits": exact, "reset": reset},
                 "metrics": _metrics(e_res["alarm"], e_ms)},
        "cusum": {"label_en": "CUSUM", "label_ar": "CUSUM",
                  "params": {"k": k, "h": h, "reset": reset},
                  "metrics": _metrics(c_res["alarm"], c_ms)},
    }
    if h_res is not None:
        detectors["hybrid"] = {
            "label_en": "Hybrid (EWMA OR CUSUM)", "label_ar": "الطريقة الهجينة (EWMA أو CUSUM)",
            "params": {"rule": "signal if EWMA(λ, L_H) OR CUSUM(k, h_H) crosses its limit; "
                               "both restart after a signal",
                       "lambda": lam, "L_H": LH, "k": k, "h_H": hH, "reset": reset},
            "metrics": _metrics(h_res["alarm"], h_ms)}

    T = len(series)

    def full(arr, fill=np.nan):
        arr = np.asarray(arr)
        out = np.full(T, fill, dtype=bool if arr.dtype == bool else object if arr.dtype == object
                      else float)
        out[mon_idx] = arr
        return out

    e_stat, e_lim = full(e_res["stat"]), full(e_res["limit"])
    cp, cm = full(c_res["c_plus"]), full(c_res["c_minus"])
    e_al, c_al = full(e_res["alarm"], False), full(c_res["alarm"], False)
    if h_res is not None:
        h_er, h_cr = full(h_res["ewma_ratio"]), full(h_res["cusum_ratio"])
        h_al, h_src = full(h_res["alarm"], False), full(h_res["source"], "")
        h_dir = full(h_res["direction"], 0)
    phase = np.where(calib, "calibration", np.where(monitor, "monitoring", "excluded"))
    rows = []
    for t in range(T):
        rows.append({
            "period": series["period_label"].iat[t], "period_start": series["period_start"].iat[t],
            "phase": phase[t], "value": values[t], "original_value": original[t],
            "raw_value": series["raw_value"].iat[t], "n": series["n"].iat[t],
            "within_sd": series["within_sd"].iat[t], "missing": bool(series["missing"].iat[t]),
            "low_n": bool(series["low_n"].iat[t]), "has_outlier": bool(series["has_outlier"].iat[t]),
            "truth": truth[t] if truth is not None else None, "z": z[t],
            "baseline_mean": mu, "usual_low": mu - 2 * sd, "usual_high": mu + 2 * sd,
            "ewma": mu + sd * e_stat[t], "ewma_z": e_stat[t], "ewma_limit_z": e_lim[t],
            "ewma_ucl": mu + sd * e_lim[t] if direction != "down" else None,
            "ewma_lcl": mu - sd * e_lim[t] if direction != "up" else None,
            "ewma_alarm": bool(e_al[t]),
            "cusum_plus": cp[t], "cusum_minus": cm[t], "cusum_h": h if monitor[t] else None,
            "cusum_alarm": bool(c_al[t]),
            "hybrid_ewma_ratio": h_er[t] if h_res is not None else None,
            "hybrid_cusum_ratio": h_cr[t] if h_res is not None else None,
            "hybrid_alarm": bool(h_al[t]) if h_res is not None else False,
            "hybrid_source": (h_src[t] or None) if h_res is not None else None,
            "hybrid_direction": int(h_dir[t]) if h_res is not None else 0,
        })

    comparison = [{"detector": key, "label_en": d["label_en"], "label_ar": d["label_ar"],
                   **d["metrics"]} for key, d in detectors.items()]
    en, ar = GROUP_LABELS.get(group, ("All ages", "جميع الأعمار"))
    result = {
        "engine_version": ENGINE_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": source or {}, "mapping": mapping, "config": cfg,
        "provisional_notes": PROVISIONAL_NOTES,
        "indicator": "Hb", "unit": cfg["analysis_unit"],
        "group": {"key": group, "label_en": en, "label_ar": ar},
        "quality": quality, "groups": groups, "who_source": WHO_SOURCE,
        "overview": overview_series(clean, cfg["period"]),
        "baseline": base, "calibration": cal,
        "descriptive": describe_series(series, calib, monitor),
        "truth_source": truth_source, "detectors": detectors, "comparison": comparison,
        "series": rows, "warnings": warnings, "disclaimers": DISCLAIMERS,
    }
    result = _clean(result)
    result["interpretation"] = interpret(result) if h_res is not None else None
    return result
