"""Data validation and preprocessing.

Nothing is silently repaired. Every problem is counted and reported with row
examples. Rows that cannot be used (unreadable date or value) are excluded
from analysis and the exclusion is reported. Outliers are reported only.

Mapping keys:
    data_kind        "aggregated" (one row = one period summary) or
                     "records" (one row = one de-identified laboratory result)
    date_col         date / period column (dates or ISO weeks such as 2025-W03)
    indicator_col    optional; if absent, indicator_name is used for all rows
    indicator_name   name used when indicator_col is absent
    value_col        aggregated value (mean or count) or individual result
    value_type       aggregated data only: "mean" or "count"
    sample_size_col  optional number of tests behind each aggregated row
    label_col        optional 0/1 ground-truth label (synthetic data only)
    date_format      optional explicit strftime format; default: automatic
    dayfirst         optional, for ambiguous dates such as 03/04/2025
"""
from __future__ import annotations

import re
from datetime import date

import numpy as np
import pandas as pd

_ISO_WEEK = re.compile(r"^\s*(\d{4})-?W(\d{1,2})(?:-?(\d))?\s*$", re.IGNORECASE)
MAX_EXAMPLES = 10


def _row_numbers(mask: pd.Series) -> list[int]:
    # +2: one for the header line, one because people count from 1
    return [int(i) + 2 for i in mask[mask].index[:MAX_EXAMPLES]]


def parse_dates(raw: pd.Series, date_format: str | None = None,
                dayfirst: bool = False) -> pd.Series:
    """Parse dates and ISO week labels. Unparseable values become NaT."""
    out = pd.Series(pd.NaT, index=raw.index, dtype="datetime64[ns]")
    present = raw.notna()
    if not present.any():
        return out
    as_text = raw[present].astype(str).str.strip()
    week = as_text.str.match(_ISO_WEEK)
    if week.any():
        def _week(s: str):
            m = _ISO_WEEK.match(s)
            try:
                return pd.Timestamp(date.fromisocalendar(int(m.group(1)), int(m.group(2)),
                                                         int(m.group(3) or 1)))
            except ValueError:
                return pd.NaT
        out.loc[week[week].index] = as_text[week].map(_week).astype("datetime64[ns]")
    rest_idx = week[~week].index
    if len(rest_idx):
        vals = raw.loc[rest_idx]
        if date_format:
            parsed = pd.to_datetime(vals.astype(str).str.strip(), format=date_format,
                                    errors="coerce")
        else:
            # Excel cells may already be datetimes; text goes through ISO first.
            parsed = pd.to_datetime(vals, errors="coerce", format="ISO8601")
            failed = parsed.isna()
            if failed.any():
                retry = pd.to_datetime(vals[failed].astype(str).str.strip(), errors="coerce",
                                       format="mixed", dayfirst=dayfirst)
                parsed.loc[failed] = retry
        try:
            parsed = parsed.dt.tz_localize(None)
        except (TypeError, AttributeError):
            pass
        out.loc[rest_idx] = parsed.astype("datetime64[ns]")
    return out


def _numeric(raw: pd.Series) -> pd.Series:
    if not pd.api.types.is_numeric_dtype(raw):
        # accept a single decimal comma ("13,1" -> 13.1); anything else stays as is
        raw = raw.astype(object).map(lambda v: v.strip().replace(",", ".") if isinstance(v, str) and
                      v.count(",") == 1 and "." not in v else v)
    return pd.to_numeric(raw, errors="coerce")


def modified_z(values: pd.Series) -> pd.Series:
    """Iglewicz-Hoaglin modified z-score: 0.6745 (x - median) / MAD."""
    med = values.median()
    mad = (values - med).abs().median()
    if not np.isfinite(mad) or mad == 0:
        return pd.Series(0.0, index=values.index)
    return 0.6745 * (values - med) / mad


def validate(df: pd.DataFrame, mapping: dict, outlier_threshold: float = 3.5,
             duplicate_policy: str = "error", drop_exact_duplicates: bool = False):
    """Validate a raw table against a column mapping.

    Returns (clean, report). ``clean`` has columns
    [row, date, indicator, value, n, label] containing only usable rows.
    ``report`` is a JSON-serialisable data-quality report.
    """
    kind = mapping.get("data_kind", "aggregated")
    report: dict = {"data_kind": kind, "n_rows": int(len(df)), "checks": [],
                    "blocking_errors": [], "warnings": [], "ok": False, "indicators": []}

    def check(key, label_en, label_ar, count, severity, rows=None, note=None):
        report["checks"].append({"key": key, "label_en": label_en, "label_ar": label_ar,
                                 "count": int(count), "severity": severity if count else "ok",
                                 "example_rows": rows or [], "note": note})

    if kind not in ("aggregated", "records"):
        report["blocking_errors"].append("data_kind must be 'aggregated' or 'records'")
        return None, report
    required = ["date_col", "value_col"]
    for role in required:
        if not mapping.get(role):
            report["blocking_errors"].append(f"Column for '{role}' is not mapped")
    for role in ("date_col", "value_col", "indicator_col", "sample_size_col", "label_col"):
        col = mapping.get(role)
        if col and col not in df.columns:
            report["blocking_errors"].append(f"Mapped column '{col}' ({role}) not found")
    if report["blocking_errors"]:
        return None, report

    date_raw = df[mapping["date_col"]]
    value_raw = df[mapping["value_col"]]
    ind_col = mapping.get("indicator_col")
    n_col = mapping.get("sample_size_col") if kind == "aggregated" else None
    lab_col = mapping.get("label_col")

    # --- missing values per mapped column
    for role in ("date_col", "indicator_col", "value_col", "sample_size_col", "label_col"):
        col = mapping.get(role)
        if col and (role != "sample_size_col" or kind == "aggregated"):
            miss = df[col].isna() | (df[col].astype(str).str.strip() == "")
            check(f"missing_{role}", f"Missing values in '{col}'", f"قيم مفقودة في '{col}'",
                  miss.sum(), "warning", _row_numbers(miss))

    # --- dates
    dates = parse_dates(date_raw, mapping.get("date_format"), bool(mapping.get("dayfirst")))
    bad_date = date_raw.notna() & dates.isna()
    check("invalid_dates", "Invalid or unreadable dates", "تواريخ غير صالحة أو غير مقروءة",
          bad_date.sum(), "warning", _row_numbers(bad_date),
          "Rows with invalid dates are excluded from the analysis.")

    # --- values
    values = _numeric(value_raw)
    bad_val = value_raw.notna() & values.isna()
    check("invalid_values", "Non-numeric values", "قيم غير رقمية", bad_val.sum(), "warning",
          _row_numbers(bad_val), "Rows with non-numeric values are excluded from the analysis.")
    if kind == "aggregated" and mapping.get("value_type") == "count":
        neg = values < 0
        check("negative_counts", "Negative counts", "أعداد سالبة", neg.sum(), "warning",
              _row_numbers(neg), "Negative counts are impossible and are excluded.")
        values = values.where(~neg)

    # --- sample sizes
    n = pd.Series(np.nan, index=df.index)
    if n_col:
        n = _numeric(df[n_col])
        bad_n = df[n_col].notna() & (n.isna() | (n <= 0))
        check("invalid_sample_size", "Invalid sample sizes (non-numeric or <= 0)",
              "أحجام عينات غير صالحة (غير رقمية أو أقل من أو تساوي صفرًا)", bad_n.sum(),
              "warning", _row_numbers(bad_n), "Invalid sample sizes are treated as unknown.")
        n = n.where(n > 0)

    indicator = (df[ind_col].astype(str).str.strip() if ind_col
                 else pd.Series(mapping.get("indicator_name") or "INDICATOR", index=df.index))
    if ind_col:
        indicator = indicator.where(df[ind_col].notna())

    label = pd.Series(np.nan, index=df.index)
    if lab_col:
        label = _numeric(df[lab_col])
        bad_lab = df[lab_col].notna() & ~label.isin([0, 1])
        check("invalid_labels", "Labels other than 0/1", "تسميات غير 0/1", bad_lab.sum(),
              "warning", _row_numbers(bad_lab))
        label = label.where(label.isin([0, 1]))

    usable = dates.notna() & values.notna() & indicator.notna()
    clean = pd.DataFrame({"row": df.index + 2, "date": dates, "indicator": indicator,
                          "value": values, "n": n, "label": label})[usable]

    # --- duplicates
    mapped_cols = [mapping[r] for r in ("date_col", "indicator_col", "value_col",
                                        "sample_size_col", "label_col") if mapping.get(r)]
    exact = df.duplicated(subset=mapped_cols, keep="first")
    check("exact_duplicates", "Fully identical rows (mapped columns)",
          "صفوف متطابقة تمامًا (في الأعمدة المختارة)", exact.sum(),
          "warning", _row_numbers(exact),
          ("Removed (setting: drop exact duplicates)." if (kind == "records" and drop_exact_duplicates)
           else "Kept. Identical individual results can be legitimate."
           if kind == "records" else None))
    if kind == "records" and drop_exact_duplicates:
        clean = clean[~exact.loc[clean.index]]
    if kind == "aggregated":
        key = clean.duplicated(subset=["date", "indicator"], keep="first")
        key_rows = clean.loc[key, "row"].tolist()[:MAX_EXAMPLES]
        n_key = int(key.sum())
        if n_key and duplicate_policy == "error":
            report["blocking_errors"].append(
                f"{n_key} aggregated rows repeat a date and indicator already present. "
                "Fix the file, or choose the duplicate policy 'keep first row'.")
        check("period_duplicates", "Repeated date + indicator in aggregated data",
              "تكرار التاريخ والمؤشر في البيانات المجمعة", n_key, "error"
              if duplicate_policy == "error" else "warning", key_rows,
              "Policy 'first': only the first row is kept." if duplicate_policy == "first"
              else "Analysis is blocked until resolved.")
        if duplicate_policy == "first":
            clean = clean[~key]

    # --- outliers (per indicator, statistical only)
    out_mask = pd.Series(False, index=clean.index)
    for _, grp in clean.groupby("indicator"):
        if len(grp) >= 5:
            out_mask.loc[grp.index] = modified_z(grp["value"]).abs() > outlier_threshold
    check("outliers", f"Statistical outliers (|modified z| > {outlier_threshold})",
          f"قيم شاذة إحصائيًا (|z المعدل| > {outlier_threshold})", out_mask.sum(), "info",
          clean.loc[out_mask, "row"].tolist()[:MAX_EXAMPLES],
          "Reported only, not removed. This is a statistical flag, not a clinical judgement.")
    clean = clean.assign(outlier=out_mask.values)

    report["n_usable_rows"] = int(len(clean))
    report["n_excluded_rows"] = int(len(df) - len(clean))
    if clean.empty:
        report["blocking_errors"].append("No usable rows after validation")
    report["indicators"] = [
        {"name": str(k), "rows": int(len(g)), "first_date": g["date"].min().date().isoformat(),
         "last_date": g["date"].max().date().isoformat()}
        for k, g in clean.groupby("indicator")] if not clean.empty else []
    if kind == "aggregated" and not n_col:
        report["warnings"].append("No sample-size column mapped: periods cannot be weighted "
                                  "and the 'rate' statistic is unavailable.")
    if kind == "records":
        report["warnings"].append("Record-level data will be aggregated to one mean per period "
                                  "(n = number of results). Records and pre-aggregated data "
                                  "are treated as different input types.")
    report["ok"] = not report["blocking_errors"]
    return clean.reset_index(drop=True), report
