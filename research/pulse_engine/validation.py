"""Data validation and preprocessing for PULSE X (hemoglobin only).

Nothing is silently repaired. Every problem is counted and reported with row
examples (row numbers as in a spreadsheet: header = row 1). Rows that cannot be
analysed are excluded and the reason is reported. Statistical outliers are only
reported, never removed. Missing values are never replaced.

Mapping keys:
    data_kind        "records" (one row = one de-identified Hb result; default) or
                     "aggregated" (one row = a period summary, e.g. weekly mean Hb)
    date_col         date or ISO week (2025-W03)
    value_col        hemoglobin value (individual result, or period mean)
    unit_col         optional column holding the unit of each row (g/dL or g/L)
    declared_unit    unit for every row when there is no unit column ("g/dL", "g/L",
                     "mmol/L (Fe)", "mmol/L (Hb4)", or "mmol/L" together with mmol_form)
    mmol_form        what a plain "mmol/L" means: "fe" or "hb4". Without it those rows are excluded
    test_col         optional test-name column; only Hb rows are kept
    age_col          optional age column (records); age_unit "years" or "months"
    sex_col          optional sex column (M/F, male/female, ذكر/أنثى)
    pregnancy_col    optional: 0/no, 1/2/3 (trimester), yes (trimester unknown)
    sample_size_col  aggregated data: number of tests behind each row
    label_col        optional 0/1 known-truth label (synthetic data only)
    date_format, dayfirst   optional date parsing hints
"""
from __future__ import annotations

import re
from datetime import date

import numpy as np
import pandas as pd

from .hb import (MMOL_FE, MMOL_HB4, SUPPORTED_UNITS, UNIT_FACTORS_TO_G_L, classify_age, latin, magnitude_mismatch, normalise_pregnancy,
                 normalise_sex, normalise_unit)

_ISO_WEEK = re.compile(r"^\s*(\d{4})-?W(\d{1,2})(?:-?(\d))?\s*$", re.IGNORECASE)
HB_NAMES = {"hb", "hgb", "hemoglobin", "haemoglobin", "hemoglobin (hb)", "هيموغلوبين",
            "هيموجلوبين", "خضاب الدم", "خضاب"}
MAX_EXAMPLES = 10


def _row_numbers(mask) -> list[int]:
    mask = pd.Series(mask)
    return [int(i) + 2 for i in mask[mask].index[:MAX_EXAMPLES]]


def parse_dates(raw: pd.Series, date_format: str | None = None,
                dayfirst: bool = False) -> pd.Series:
    """Parse dates, ISO week labels and Excel day numbers. Unparseable values become NaT."""
    raw = raw.map(latin)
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
    # Excel saves dates in CSV as day numbers when the cell format is "General": 45292 = 2024-01-01
    serial = ~week & as_text.str.match(r"^[34]\d{4}(\.\d+)?$|^5[0-4]\d{3}(\.\d+)?$")
    if serial.any():
        out.loc[serial[serial].index] = (pd.Timestamp("1899-12-30") + pd.to_timedelta(
            as_text[serial].astype(float).astype(int), unit="D")).astype("datetime64[ns]")
    rest_idx = week[~week & ~serial].index
    if len(rest_idx):
        vals = raw.loc[rest_idx]
        if date_format:
            parsed = pd.to_datetime(vals.astype(str).str.strip(), format=date_format,
                                    errors="coerce")
        else:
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
        raw = raw.astype(object).map(latin).map(lambda v: v.strip().replace(",", ".") if isinstance(v, str)
                                     and v.count(",") == 1 and "." not in v else v)
    return pd.to_numeric(raw, errors="coerce")


def modified_z(values: pd.Series) -> pd.Series:
    """Iglewicz–Hoaglin modified z-score: 0.6745 (x − median) / MAD."""
    med = values.median()
    mad = (values - med).abs().median()
    if not np.isfinite(mad) or mad == 0:
        return pd.Series(0.0, index=values.index)
    return 0.6745 * (values - med) / mad


def _blank(s: pd.Series) -> pd.Series:
    return s.isna() | (s.astype(str).str.strip() == "")


def validate(df: pd.DataFrame, mapping: dict, outlier_threshold: float = 3.5,
             duplicate_policy: str = "error", drop_exact_duplicates: bool = False,
             analysis_unit: str = "g/dL"):
    """Validate a raw table. Returns (clean, report).

    clean columns: row, date, value (analysis unit), value_g_l, n, label,
    age_group, sex, pregnancy, outlier.
    """
    kind = mapping.get("data_kind", "records")
    report: dict = {"data_kind": kind, "n_rows": int(len(df)), "checks": [],
                    "blocking_errors": [], "warnings": [], "ok": False,
                    "analysis_unit": analysis_unit}

    def check(key, en, ar, count, severity, rows=None, note_en=None, note_ar=None):
        report["checks"].append({"key": key, "label_en": en, "label_ar": ar, "count": int(count),
                                 "severity": severity if count else "ok",
                                 "example_rows": rows or [], "note_en": note_en,
                                 "note_ar": note_ar})

    if kind not in ("records", "aggregated"):
        report["blocking_errors"].append("data_kind must be 'records' or 'aggregated'")
        return None, report
    for role in ("date_col", "value_col"):
        if not mapping.get(role):
            report["blocking_errors"].append(f"Column for '{role}' is not mapped")
    for role in ("date_col", "value_col", "unit_col", "test_col", "age_col", "sex_col",
                 "pregnancy_col", "sample_size_col", "label_col"):
        col = mapping.get(role)
        if col and col not in df.columns:
            report["blocking_errors"].append(f"Mapped column '{col}' ({role}) not found")
    declared = normalise_unit(mapping.get("declared_unit"))
    if not mapping.get("unit_col") and not declared:
        report["blocking_errors"].append("Choose the Hb unit: there is no unit column")
    if declared == "mmol/L" and mapping.get("mmol_form") not in ("fe", "hb4"):
        report["blocking_errors"].append("Choose the mmol/L form: Hb(Fe) or Hb4")
    if analysis_unit not in ("g/dL", "g/L"):
        report["blocking_errors"].append("analysis_unit must be g/dL or g/L")
    if report["blocking_errors"]:
        return None, report

    n_rows = len(df)
    excluded = pd.Series(False, index=df.index)
    reason = pd.Series("", index=df.index, dtype=object)

    def exclude(mask, why):
        new = pd.Series(mask, index=df.index).fillna(False).astype(bool) & ~excluded
        reason.loc[new] = why
        excluded.loc[new] = True

    # --- missing values in mapped columns
    for role, en, ar in (("date_col", "date", "التاريخ"), ("value_col", "Hb value", "قيمة Hb"),
                         ("unit_col", "unit", "الوحدة"), ("age_col", "age", "العمر"),
                         ("sex_col", "sex", "الجنس"), ("sample_size_col", "sample size", "حجم العينة")):
        col = mapping.get(role)
        if col:
            miss = _blank(df[col])
            check(f"missing_{role}", f"Missing {en} ('{col}')", f"{ar} مفقود ('{col}')",
                  miss.sum(), "warning", _row_numbers(miss))

    # --- other tests
    if mapping.get("test_col"):
        names = df[mapping["test_col"]].astype(str).str.strip().str.lower()
        other = ~names.isin(HB_NAMES)
        exclude(other, "not a hemoglobin test")
        check("other_tests", "Rows that are not hemoglobin tests (excluded)",
              "صفوف ليست فحص هيموغلوبين (مستبعدة)", other.sum(), "warning", _row_numbers(other),
              "PULSE X analyses hemoglobin only.", "يحلل PULSE X الهيموغلوبين فقط.")

    # --- dates
    date_raw = df[mapping["date_col"]]
    dates = parse_dates(date_raw, mapping.get("date_format"), bool(mapping.get("dayfirst")))
    bad_date = ~_blank(date_raw) & dates.isna()
    check("invalid_dates", "Invalid or unreadable dates (excluded)",
          "تواريخ غير صالحة أو غير مقروءة (مستبعدة)", bad_date.sum(), "warning",
          _row_numbers(bad_date))
    exclude(dates.isna(), "missing or invalid date")

    # --- Hb values
    value_raw = df[mapping["value_col"]]
    values = _numeric(value_raw)
    bad_val = ~_blank(value_raw) & values.isna()
    check("invalid_values", "Non-numeric Hb values (excluded)", "قيم Hb غير رقمية (مستبعدة)",
          bad_val.sum(), "warning", _row_numbers(bad_val))
    nonpos = values <= 0
    check("non_positive", "Hb values that are zero or negative (excluded)",
          "قيم Hb صفرية أو سالبة (مستبعدة)", nonpos.sum(), "warning", _row_numbers(nonpos))
    exclude(values.isna() | nonpos, "missing, non-numeric or non-positive Hb")

    # --- units
    form = {"fe": MMOL_FE, "hb4": MMOL_HB4}.get(mapping.get("mmol_form"), "mmol/L")

    def plain(u):
        return form if u == "mmol/L" else u

    declared = plain(declared)
    if mapping.get("unit_col"):
        raw_units = df[mapping["unit_col"]]
        units = raw_units.map(normalise_unit).astype(object)
        if declared:  # declared unit fills only blank unit cells
            units = units.where(~_blank(raw_units), declared)
        units = units.map(plain)
        report["plain_mmol_rows"] = int((raw_units.map(normalise_unit) == "mmol/L").sum())
        unsupported = units.isna() | (units == "mmol/L")
        check("unsupported_units", "Missing or unsupported units (excluded)",
              "وحدات مفقودة أو غير مدعومة (مستبعدة)", unsupported.sum(), "warning",
              _row_numbers(unsupported), "Supported: g/dL, g/L and mmol/L (when its form is chosen).",
              "المدعوم: g/dL و g/L و mmol/L (بعد تحديد نوعها).")
        exclude(unsupported, "missing or unsupported unit")
    else:
        units = pd.Series(declared, index=df.index, dtype=object)
    counts = units[~excluded].value_counts().to_dict()
    report["units_found"] = {str(k): int(v) for k, v in counts.items()}
    if len(counts) > 1 or (counts and analysis_unit not in counts):
        check("unit_conversion", "Rows converted to the analysis unit",
              "صفوف حُوِّلت إلى وحدة التحليل",
              sum(v for k, v in counts.items() if k != analysis_unit), "info", [],
              f"Converted to {analysis_unit}.", f"حُوِّلت إلى {analysis_unit}.")
    factor = units.map(lambda u: UNIT_FACTORS_TO_G_L.get(str(u).lower(), np.nan) if u else np.nan)
    value_g_l = values * factor.astype(float)
    mism = pd.Series(False, index=df.index)
    for u in SUPPORTED_UNITS:
        sel = (units == u) & value_g_l.notna()
        mism.loc[sel] = magnitude_mismatch(value_g_l[sel].to_numpy(), u)
    check("unit_magnitude", "Values whose size does not match their unit (excluded)",
          "قيم لا يتوافق حجمها مع وحدتها (مستبعدة)", mism.sum(), "warning", _row_numbers(mism),
          "e.g. 135 labelled g/dL or 13.5 labelled g/L. Fix the unit in the file.",
          "مثل 135 بوحدة g/dL أو 13.5 بوحدة g/L. صحّح الوحدة في الملف.")
    exclude(mism, "value size does not match unit")
    # Every conversion is listed with a real example from the file, to be shown before analysis.
    to = UNIT_FACTORS_TO_G_L[analysis_unit.lower()]
    report["conversions"] = []
    for u in SUPPORTED_UNITS:
        rows = values[(units == u) & ~excluded]
        if len(rows) and u != analysis_unit:
            f = UNIT_FACTORS_TO_G_L[u.lower()] / to
            report["conversions"].append({"from": u, "to": analysis_unit, "rows": int(len(rows)),
                                          "factor": round(f, 5), "example_from": float(rows.iloc[0]),
                                          "example_to": round(float(rows.iloc[0]) * f, 2)})
    raw_dates = date_raw[~excluded]
    if len(raw_dates):
        report["date_example"] = [str(raw_dates.iloc[0]), dates[raw_dates.index[0]].date().isoformat()]

    # --- sample size (aggregated)
    n = pd.Series(np.nan, index=df.index)
    if kind == "aggregated" and mapping.get("sample_size_col"):
        n = _numeric(df[mapping["sample_size_col"]])
        bad_n = ~_blank(df[mapping["sample_size_col"]]) & (n.isna() | (n <= 0))
        check("invalid_sample_size", "Invalid sample sizes (treated as unknown)",
              "أحجام عينات غير صالحة (اعتُبرت غير معروفة)", bad_n.sum(), "warning",
              _row_numbers(bad_n))
        n = n.where(n > 0)

    # --- age, sex, pregnancy (records)
    sex = pd.Series([None] * n_rows, index=df.index, dtype=object)
    if mapping.get("sex_col"):
        raw = df[mapping["sex_col"]]
        sex = pd.Series([normalise_sex(v) for v in raw], index=df.index, dtype=object)
        bad = ~_blank(raw) & sex.isna()
        check("invalid_sex", "Unrecognised sex values (treated as not recorded)",
              "قيم جنس غير معروفة (اعتُبرت غير مسجلة)", bad.sum(), "warning", _row_numbers(bad))
    preg = pd.Series([None] * n_rows, index=df.index, dtype=object)
    if mapping.get("pregnancy_col"):
        raw = df[mapping["pregnancy_col"]]
        preg = pd.Series([normalise_pregnancy(v) for v in raw], index=df.index, dtype=object)
        bad = ~_blank(raw) & preg.isna()
        check("invalid_pregnancy", "Unrecognised pregnancy values (treated as not recorded)",
              "قيم حمل غير معروفة (اعتُبرت غير مسجلة)", bad.sum(), "warning", _row_numbers(bad))
        recorded = pd.Series([p is not None and p != 0 for p in preg], index=df.index)
        male_preg = (sex == "M") & recorded
        check("pregnancy_male", "Pregnancy recorded for males (ignored)",
              "حمل مسجل لذكور (تم تجاهله)", male_preg.sum(), "warning", _row_numbers(male_preg))
        preg = pd.Series([None if mp else p for p, mp in zip(preg, male_preg)], index=df.index,
                         dtype=object)
    if kind == "records" and mapping.get("age_col"):
        unit = mapping.get("age_unit", "years")
        groups = pd.Series(classify_age(df[mapping["age_col"]], sex.tolist(), unit),
                           index=df.index)
        bad_age = ~_blank(df[mapping["age_col"]]) & (groups == "unknown")
        check("unusable_age", "Ages that cannot be placed in a WHO age group",
              "أعمار لا يمكن وضعها في فئة عمرية", bad_age.sum(), "warning",
              _row_numbers(bad_age),
              "Kept for the all-ages analysis. Age 0 in whole years cannot separate under-6 and "
              "6–11 months; negative or >130 years is invalid.",
              "تبقى في تحليل جميع الأعمار. العمر 0 بالسنوات لا يميّز بين أقل من 6 أشهر و6–11 شهرًا؛ "
              "والعمر السالب أو الأكبر من 130 غير صالح.")
    else:
        groups = pd.Series("all", index=df.index, dtype=object)

    label = pd.Series(np.nan, index=df.index)
    if mapping.get("label_col"):
        label = _numeric(df[mapping["label_col"]])
        bad_lab = ~_blank(df[mapping["label_col"]]) & ~label.isin([0, 1])
        check("invalid_labels", "Truth labels other than 0/1", "تسميات حقيقة غير 0/1",
              bad_lab.sum(), "warning", _row_numbers(bad_lab))
        label = label.where(label.isin([0, 1]))

    factor_out = UNIT_FACTORS_TO_G_L[analysis_unit.lower()]
    clean = pd.DataFrame({"row": df.index + 2, "date": dates, "value": value_g_l / factor_out,
                          "value_g_l": value_g_l, "n": n, "label": label, "age_group": groups,
                          "sex": sex, "pregnancy": preg})

    # --- duplicates
    mapped_cols = [mapping[r] for r in ("date_col", "value_col", "unit_col", "test_col", "age_col",
                                        "sex_col", "pregnancy_col", "sample_size_col")
                   if mapping.get(r)]
    exact = df.duplicated(subset=mapped_cols, keep="first") & ~excluded
    check("exact_duplicates", "Fully identical rows", "صفوف متطابقة تمامًا", exact.sum(),
          "warning", _row_numbers(exact),
          ("Removed (setting)." if drop_exact_duplicates else
           "Kept: identical results can be genuine when there is no record ID.")
          if kind == "records" else None,
          ("حُذفت (حسب الإعداد)." if drop_exact_duplicates else
           "أُبقيت: قد تكون النتائج المتطابقة حقيقية عند غياب رقم السجل.") if kind == "records" else None)
    if kind == "records" and drop_exact_duplicates:
        exclude(exact, "exact duplicate (setting)")
    if kind == "aggregated":
        key = clean["date"].notna() & ~excluded & clean.duplicated(subset=["date"], keep="first")
        key = key & ~excluded
        n_key = int(key.sum())
        if n_key and duplicate_policy == "error":
            report["blocking_errors"].append(
                f"{n_key} aggregated rows repeat a date already present. Fix the file, or "
                "choose the duplicate policy 'keep first row'.")
        check("period_duplicates", "Repeated dates in aggregated data",
              "تواريخ مكررة في البيانات المجمعة", n_key,
              "error" if duplicate_policy == "error" else "warning", _row_numbers(key))
        if duplicate_policy == "first":
            exclude(key, "repeated date (kept first row)")

    clean = clean[~excluded.values]

    # --- statistical outliers (per age group), report only
    out_mask = pd.Series(False, index=clean.index)
    for _, grp in clean.groupby("age_group"):
        if len(grp) >= 5:
            out_mask.loc[grp.index] = modified_z(grp["value"]).abs() > outlier_threshold
    check("outliers", f"Statistical outliers within age group (|modified z| > {outlier_threshold})",
          f"قيم شاذة إحصائيًا داخل الفئة العمرية (|z المعدل| > {outlier_threshold})",
          out_mask.sum(), "info", clean.loc[out_mask, "row"].tolist()[:MAX_EXAMPLES],
          "Reported only, not removed. A statistical flag, not a clinical judgement.",
          "للإبلاغ فقط ولا تُحذف. علامة إحصائية وليست حكمًا سريريًا.")
    clean = clean.assign(outlier=out_mask.values)

    report["n_usable_rows"] = int(len(clean))
    report["n_excluded_rows"] = int(n_rows - len(clean))
    report["exclusion_reasons"] = {str(k): int(v) for k, v in reason[excluded].value_counts().items()}
    if clean.empty:
        report["blocking_errors"].append("No usable rows after validation")
    else:
        report["date_range"] = [clean["date"].min().date().isoformat(),
                                clean["date"].max().date().isoformat()]
    if kind == "aggregated":
        report["warnings"].append("Aggregated input: age classification is not possible; the "
                                  "series is analysed as provided.")
    elif not mapping.get("age_col"):
        report["warnings"].append("No age column mapped: only an all-ages analysis is possible.")
    report["ok"] = not report["blocking_errors"]
    return clean.reset_index(drop=True), report
