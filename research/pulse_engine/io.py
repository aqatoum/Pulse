"""Reading uploaded CSV / Excel files and suggesting a column mapping."""
from __future__ import annotations

import hashlib
import io
import re

import pandas as pd

SUPPORTED_EXTENSIONS = (".csv", ".txt", ".xlsx", ".xlsm")
MAX_BYTES = 20 * 1024 * 1024


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_table(data: bytes, filename: str) -> pd.DataFrame:
    """Read a CSV or Excel file into a DataFrame without changing any values.

    All cells are kept as text (or as the Excel cell type) so that validation,
    not the reader, decides what is a valid date or number. Empty cells become NaN.
    """
    if len(data) > MAX_BYTES:
        raise ValueError(f"File is larger than {MAX_BYTES // (1024 * 1024)} MB")
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")):
        df = pd.read_excel(io.BytesIO(data), sheet_name=0, dtype=object)
    elif name.endswith((".csv", ".txt")):
        df = None
        last_err = None
        for enc in ("utf-8-sig", "cp1256", "latin-1"):
            try:
                df = pd.read_csv(io.BytesIO(data), dtype=str, encoding=enc,
                                 sep=None, engine="python", skipinitialspace=True)
                break
            except (UnicodeDecodeError, pd.errors.ParserError) as err:
                last_err = err
        if df is None:
            raise ValueError(f"Could not read CSV: {last_err}")
    else:
        raise ValueError("Unsupported file type. Use .csv or .xlsx")
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all")  # fully empty lines carry no information
    if df.empty:
        raise ValueError("The file has no data rows")
    return df.reset_index(drop=True)


_PATTERNS = {
    "label_col": r"(label|truth|true_shift|is_shift|signal_true)",
    "pregnancy_col": r"(pregnan|trimester|حمل)",
    "sample_size_col": r"(^n$|^n_|_n$|sample|size|n_tests|num_tests|tests$|denominator|عدد|حجم)",
    "unit_col": r"(^unit|units$|_unit$|وحدة)",
    "sex_col": r"(^sex|gender|جنس)",
    "age_col": r"(^age|_age|age_|عمر)",
    "date_col": r"(date|week|period|time|collected|day|month|تاريخ|أسبوع|اسبوع)",
    "test_col": r"(test|analyte|indicator|parameter|code|فحص|مؤشر)",
    "value_col": r"(hb|hgb|hemoglobin|haemoglobin|value|mean|result|level|قيمة|هيموغلوبين)",
}


def suggest_mapping(columns: list[str]) -> dict:
    """Guess which column plays which role. The user always confirms the mapping."""
    used: set[str] = set()
    mapping: dict[str, str | None] = {}
    for role, pattern in _PATTERNS.items():
        mapping[role] = None
        for col in columns:
            if col in used:
                continue
            if re.search(pattern, col.strip().lower()):
                mapping[role] = col
                used.add(col)
                break
    mapping["data_kind"] = "aggregated" if mapping["sample_size_col"] else "records"
    mapping["age_unit"] = "months" if mapping["age_col"] and "month" in mapping["age_col"].lower() \
        else "years"
    mapping["declared_unit"] = None if mapping["unit_col"] else "g/dL"
    return mapping


def preview(df: pd.DataFrame, n: int = 20) -> list[dict]:
    head = df.head(n).astype(object).where(df.head(n).notna(), None)
    return [{k: (None if v is None else str(v)) for k, v in row.items()}
            for row in head.to_dict(orient="records")]
