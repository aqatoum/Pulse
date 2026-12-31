"""Reading uploaded CSV / Excel files and suggesting a column mapping."""
from __future__ import annotations

import hashlib
import io
import re

import pandas as pd

from .hb import MMOL_HB4, latin, normalise_unit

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
    "value_col": r"(hb|hgb|hemoglobin|haemoglobin|value|mean|result|level|قيمة|نتيجة|هيموغلوبين|هيموجلوبين|خضاب)",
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
    mapping["declared_unit"] = None
    mapping["mmol_form"] = None
    return mapping


# Columns that can identify a person. PULSE X refuses such files (project rule).
_IDENTIFIERS = re.compile(
    r"^(name|names|id_number|ssn|mrn|email|e-mail|address)$|(patient|person|full|first|last|family|student)"
    r"[ _-]?(name|id|no|number)|national[ _-]?(id|no|number)|phone|mobile|^(الاسم|اسم|العنوان)$|"
    r"اسم (المريض|الشخص|الطالب|العائلة)|الاسم (الكامل|الأول)|(الرقم الوطني|رقم وطني|رقم المريض|هاتف|موبايل|رقم الهوية|البريد)")


def identifier_columns(columns: list[str]) -> list[str]:
    return [c for c in columns if _IDENTIFIERS.search(c.strip().lower())]


_SLASH_DATE = re.compile(r"^\s*(\d{1,2})[/.-](\d{1,2})[/.-]\d{4}")


def refine_mapping(df: pd.DataFrame, mapping: dict) -> dict:
    """Use the values, not only the column names. The user sees and can change the result."""
    def median(col, rows=slice(None)):
        text = df.loc[rows, col].map(latin).astype(str).str.strip().str.replace(",", ".", regex=False)
        num = pd.to_numeric(text, errors="coerce")
        return num.median() if num.notna().mean() > 0.5 else None

    m = dict(mapping)
    # "test_result" looks like a test name but holds the numbers
    if not m["value_col"] and m["test_col"] and median(m["test_col"]) is not None:
        m["value_col"], m["test_col"] = m["test_col"], None
    # Unit: column first, then the column title, then the size of the values. The size
    # decides only when a single unit is possible for the average of a group; between about
    # 5 and 11.5 both g/dL and mmol/L (Fe) are possible, so the user is asked (None).
    m["unit_guess"] = "column" if m["unit_col"] else None
    if m["value_col"]:
        mid = median(m["value_col"])
        if not m["unit_col"]:
            title = re.search(r"(g|gm|mmol)\s*(/|_|per)\s*(dl|l|100ml)\b", m["value_col"].lower())
            unit = normalise_unit(f"{title[1]}/{title[3]}") if title else None
            if unit:
                m["declared_unit"], m["unit_guess"] = unit, "title"
            elif mid is not None:
                m["declared_unit"] = ("g/L" if 50 <= mid <= 250 else "g/dL" if 11.5 < mid <= 20 else
                                      MMOL_HB4 if 1.2 <= mid <= 3.5 else None)
                m["unit_guess"] = "size" if m["declared_unit"] else None
        # A plain "mmol/L": the two forms differ fourfold, so the group's size shows which one.
        if m["unit_col"]:
            plain = df[m["unit_col"]].map(normalise_unit) == "mmol/L"
            mid = median(m["value_col"], plain) if plain.any() else None
        elif m["declared_unit"] != "mmol/L":
            mid = None
        if mid is not None:
            m["mmol_form"] = "fe" if 4 <= mid <= 12.5 else "hb4" if 1.2 <= mid <= 3.5 else None
    # 03/04/2025: day first unless a second number above 12 shows month first
    m["dayfirst"], m["date_guess"] = False, None
    if m["date_col"]:
        parts = df[m["date_col"]].map(latin).astype(str).str.extract(_SLASH_DATE).dropna().astype(int)
        if len(parts):
            month_first = (parts[1] > 12).any() and not (parts[0] > 12).any()
            m["dayfirst"] = not month_first
            sure = (parts > 12).any().any()
            m["date_guess"] = ("month_first" if month_first else "day_first") if sure else "assumed_day_first"
    return m


def preview(df: pd.DataFrame, n: int = 20) -> list[dict]:
    head = df.head(n).astype(object).where(df.head(n).notna(), None)
    return [{k: (None if v is None else str(v)) for k, v in row.items()}
            for row in head.to_dict(orient="records")]
