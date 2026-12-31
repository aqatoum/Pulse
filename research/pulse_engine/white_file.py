"""White-cell files brought by a user: read, convert, apply the rule of early_warning.py, explain.

Two kinds of file:
  records   one row per result: date, white-cell value, optionally a unit and a test name
  weekly    one row per week (or day): date, number of results, number (or %) of results above 10

The marker, methods, limits and three levels are those of docs/PROTOCOL_WHITE_CELLS.md. A new file has no
agreed quiet period, so the first usable weeks are the usual period unless the user picks other weeks.
The unit is never guessed silently: it is shown with an example, and asked for when it is unclear.
All messages are in Arabic because they are shown to the user as they are.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from .early_warning import HIGH, LEVELS, LIMITS, MIN_TESTS, VALID, analyse, weekly_share
from .hb import latin
from .io import refine_mapping
from .validation import parse_dates

REF_WEEKS, REF_MIN = 21, 12      # as in the protocol: 21 reference weeks, never fewer than 12 usable
UNITS = {"10^9/L": 1.0, "cells/uL": 0.001}
_WHITE = re.compile(r"wbc|white|leu[ck]o|كريات|كرية|بيضاء|البيض")
_OTHER = re.compile(r"hb|hgb|h(a)?emoglobin|هيمو|خضاب|rbc|red|حمراء|platelet|plt|صفائح|crp")


def unit_name(raw) -> str | None:
    """'10^3/µL', 'K/uL', 'G/L', '×10⁹/L' -> 10^9/L;  '/mm3', 'cells/µL' -> cells/uL;  else None."""
    if raw is None or (isinstance(raw, float) and np.isnan(raw)):
        return None
    k = str(latin(str(raw))).lower().translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹µμ×х", "0123456789uuxx"))
    k = re.sub(r"[\s^*().,_]", "", k).replace("cmm", "ul").replace("mm3", "ul").replace("mcl", "ul")
    if re.fullmatch(r"(x?109/l|(x?10e9)/l|g/l|giga/l|(x?103|x?10e3|k|1000|thou|x1000)(cells)?/ul|k)", k):
        return "10^9/L"
    if re.fullmatch(r"(cells?|cell|c)?/?ul", k):
        return "cells/uL"
    return None


def _number(s: pd.Series) -> pd.Series:
    text = s.map(latin).astype(str).str.strip().str.replace("%", "", regex=False)
    text = text.str.replace(r"(?<=\d),(?=\d{3}$)", "", regex=True).str.replace(",", ".", regex=False)
    return pd.to_numeric(text, errors="coerce")


def _find(cols, pattern, used, skip=None):
    for c in cols:
        k = c.strip().lower()
        if c not in used and re.search(pattern, k) and not (skip and re.search(skip, k)):
            used.add(c)
            return c
    return None


def suggest(df: pd.DataFrame) -> dict:
    """Guess the role of each column. The page shows the guess and the user can change it."""
    cols, used = list(df.columns), set()
    m = {"date_col": _find(cols, r"date|week|time|collected|day|تاريخ|أسبوع|اسبوع|الوقت", used)}
    m["unit_col"] = _find(cols, r"unit|وحدة", used)
    m["pct_col"] = _find(cols, r"pct|percent|%|share|نسبة", used)
    m["high_col"] = _find(cols, r"high|above|over|مرتفع|فوق|أعلى|اعلى", used)
    m["n_col"] = _find(cols, r"^n$|^n_|_n$|total|count|tests$|عدد|مجموع", used, _WHITE.pattern + "|unit")
    m["kind"] = "weekly" if m["n_col"] and (m["high_col"] or m["pct_col"]) else "records"
    m["value_col"] = _find(cols, _WHITE.pattern, used) or _find(
        cols, r"value|result|قيمة|نتيجة", used, _OTHER.pattern)
    m["test_col"] = _find(cols, r"test|analyte|parameter|فحص", used)
    if not m["value_col"] and m["test_col"] and _number(df[m["test_col"]]).notna().mean() > 0.5:
        m["value_col"], m["test_col"] = m["test_col"], None
    dates = refine_mapping(df, {"date_col": m["date_col"], "value_col": None, "unit_col": None, "test_col": None})
    m["dayfirst"], m["date_guess"] = dates["dayfirst"], dates["date_guess"]
    m["unit"], m["unit_guess"] = None, "column" if m["unit_col"] else None
    if m["kind"] == "records" and m["value_col"] and not m["unit_col"]:
        title = re.search(r"[(\[](.+)[)\]]", m["value_col"])
        m["unit"] = unit_name(title[1]) if title else None
        m["unit_guess"] = "title" if m["unit"] else None
        if not m["unit"]:
            mid = _number(_white_rows(df, m)[m["value_col"]]).median()
            m["unit"] = "10^9/L" if 3 <= mid <= 30 else "cells/uL" if 3000 <= mid <= 30000 else None
            m["unit_guess"] = "size" if m["unit"] else None
    return m


def _white_rows(df, m):
    """A laboratory export may list many tests. Keep only the white-cell rows."""
    if not m.get("test_col"):
        return df
    return df[df[m["test_col"]].astype(str).str.lower().str.contains(_WHITE)]


def read(df: pd.DataFrame, m: dict, min_tests: int = MIN_TESTS) -> tuple[pd.DataFrame | None, dict]:
    """Returns (weeks as in early_warning.weekly_share, what was read). weeks is None if there are errors."""
    errors: list[str] = []
    out = {"rows": int(len(df)), "excluded": {}, "conversions": [], "errors": errors}
    weekly = m.get("kind") == "weekly"
    need = {"date_col": "التاريخ"} | ({"n_col": "عدد الفحوص"} if weekly else {"value_col": "نتيجة الكريات البيضاء"})
    for k, name in need.items():
        if m.get(k) not in df.columns:
            errors.append(f"اختر عمود {name}.")
    if weekly and not any(m.get(k) in df.columns for k in ("high_col", "pct_col")):
        errors.append("اختر عمود عدد النتائج المرتفعة أو نسبتها.")
    if errors:
        return None, out
    if not weekly:
        kept = _white_rows(df, m)
        if len(kept) < len(df):
            out["excluded"]["صفوف لفحوص أخرى"] = int(len(df) - len(kept))
        if kept.empty:
            errors.append("لم نجد في الملف أي صف للكريات البيضاء (WBC).")
            return None, out
        title = m["value_col"].lower()
        if _OTHER.search(title) and not _WHITE.search(title):
            errors.append(f"العمود {m['value_col']} يبدو لفحص آخر. اختر عمود الكريات البيضاء.")
            return None, out
        df = kept
    dates = parse_dates(df[m["date_col"]].map(latin), None, bool(m.get("dayfirst")))
    ok = dates.notna()
    if ok.any():
        i = ok.idxmax()
        out["date_example"] = [str(df[m["date_col"]][i]), str(dates[i].date())]
    if (~ok).any():
        out["excluded"]["تاريخ غير مقروء"] = int((~ok).sum())
    if weekly:
        weeks = _weekly(df, m, dates, ok, min_tests, out)
    else:
        weeks = _records(df, m, dates, ok, min_tests, out)
    if weeks is None:
        return None, out
    good = weeks.index[weeks["pct_high"].notna()]
    out.update({"weeks": int(len(weeks)), "usable_weeks": int(len(good)), "min_tests": min_tests,
                "week_list": [str(t.date()) for t in good],
                "median_tests": float(weeks.loc[weeks["n"] > 0, "n"].median())})
    if len(good) <= REF_MIN:
        errors.append(f"في الملف {len(good)} من الأسابيع الصالحة، أي التي فيها {min_tests} نتيجة أو أكثر. "
                      f"يحتاج البرنامج إلى {REF_MIN + 1} أسبوعًا على الأقل: {REF_MIN} ليتعلم المعتاد، ثم أسابيع يراقبها.")
        return None, out
    n = REF_WEEKS if len(good) >= REF_WEEKS + 8 else REF_MIN
    out["default_reference"] = [str(good[0].date()), str(good[n - 1].date())]
    return weeks, out


def _records(df, m, dates, ok, min_tests, out):
    value = _number(df[m["value_col"]])
    units = df[m["unit_col"]].map(unit_name) if m.get("unit_col") in df.columns else \
        pd.Series(m.get("unit") if m.get("unit") in UNITS else None, index=df.index, dtype=object)
    if units.isna().all():
        out["errors"].append("وحدة القياس غير واضحة. اخترها من القائمة، فالبرنامج لا يخمّنها.")
        return None
    x = value * units.map(UNITS).astype(float)
    inside = (x > VALID[0]) & (x < VALID[1])
    for name, bad in (("نتيجة ليست رقمًا", value.isna()), ("وحدة غير معروفة", value.notna() & units.isna()),
                      ("قيمة غير ممكنة", x.notna() & ~inside)):
        if (bad & ok).any():
            out["excluded"][name] = int((bad & ok).sum())
    use = ok & inside
    if not use.any():
        out["errors"].append("لا توجد نتائج صالحة بعد القراءة. راجع عمود النتيجة والوحدة.")
        return None
    conv = use & (units == "cells/uL")
    if conv.any():
        i = conv.idxmax()
        out["conversions"].append({"rows": int(conv.sum()), "from": float(value[i]), "to": round(float(x[i]), 2)})
    out["used"], out["high_total"] = int(use.sum()), int((x[use] > HIGH).sum())
    return weekly_share(pd.DataFrame({"date": dates[use], "wbc": x[use]}), min_tests)


def _weekly(df, m, dates, ok, min_tests, out):
    n = _number(df[m["n_col"]])
    if m.get("high_col") in df.columns:
        high = _number(df[m["high_col"]])
    else:
        p = _number(df[m["pct_col"]])
        # 0.07 and 7 can both mean 7 %. A whole column that never passes 1 is a fraction.
        high = n * p / (1 if p.max() <= 1 else 100)
    good = ok & n.notna() & high.notna() & (n >= 0) & (high >= 0) & (high <= n)
    if (ok & ~good).any():
        out["excluded"]["عدد ناقص أو غير ممكن"] = int((ok & ~good).sum())
    if not good.any():
        out["errors"].append("لا توجد أسابيع صالحة. راجع عمود عدد الفحوص وعمود النتائج المرتفعة.")
        return None
    d = dates[good].dt.normalize()
    monday = d - pd.to_timedelta(d.dt.day_of_week, unit="D")
    g = pd.DataFrame({"n": n[good].astype(float), "n_high": high[good].astype(float)}).groupby(monday).sum()
    g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="W-MON"), fill_value=0.0)
    g.index.name = "week_start"
    g["pct_high"] = np.where(g["n"] >= min_tests, 100 * g["n_high"] / g["n"].clip(lower=1), np.nan)
    out["used"], out["high_total"] = int(g["n"].sum()), int(round(g["n_high"].sum()))
    return g


def _d(day: str) -> str:
    """Keeps 2024-12-09 in reading order inside Arabic text."""
    return f"\u2066{day}\u2069"


def _weeks_ar(n: int) -> str:
    return "أسبوع واحد" if n == 1 else "أسبوعين" if n == 2 else f"{n} أسابيع" if n <= 10 else f"{n} أسبوعًا"


def run(df: pd.DataFrame, m: dict, reference: list[str] | None = None, min_tests: int = MIN_TESTS) -> dict:
    """The whole path. {'check': …, 'result': … or None}"""
    weeks, check = read(df, m, min_tests)
    if weeks is None:
        return {"check": check, "result": None}
    a, b = reference or check["default_reference"]
    if a not in check["week_list"] or b not in check["week_list"]:
        a, b = check["default_reference"]
    check["reference"] = [a, b]
    n_ref = int(weeks.loc[a:b, "pct_high"].notna().sum())
    after = weeks.loc[weeks.index > pd.Timestamp(b), "pct_high"].notna().sum()
    if n_ref < REF_MIN or not after:
        check["errors"].append(f"فترة المعتاد تحتاج إلى {REF_MIN} أسبوعًا صالحًا على الأقل، وبعدها أسبوع واحد للمراقبة على الأقل.")
        return {"check": check, "result": None}
    start = pd.Timestamp(b) + pd.Timedelta(weeks=1)
    r = analyse(weeks, (a, b), str(start.date()))
    if not r["sd"] > 0:
        check["errors"].append("النسبة ثابتة تمامًا في فترة المعتاد، فلا يمكن حساب الحدود. راجع الأعداد في الملف.")
        return {"check": check, "result": None}
    mon = r["monitoring"]
    series = []
    for t, w in weeks.iterrows():
        row = {"week": str(t.date()), "n": int(round(w["n"])), "high": None if np.isnan(w["pct_high"]) else round(float(w["pct_high"]), 2),
               "phase": "usual" if pd.Timestamp(a) <= t <= pd.Timestamp(b) else "watch" if t >= start else "before"}
        if row["phase"] == "watch" and row["high"] is not None:
            x = mon.loc[t]
            row.update({"level": LEVELS[int(x["level"])], "ewma": round(max(0.0, float(x["ewma"] / x["ewma_limit"])), 3),
                        "cusum": round(float(x["cusum"]) / LIMITS["h"], 3)})
        series.append(row)
    return {"check": check, "result": {"usual": round(r["usual"], 2), "sd": round(r["sd"], 2), "reference": [a, b],
                                       "reference_weeks": n_ref, "limits": LIMITS, "series": series,
                                       "explain": explain(series, r["usual"], check, n_ref)}}


def explain(series: list[dict], usual: float, check: dict, n_ref: int) -> dict:
    """Fixed sentences filled with the numbers above. No AI runs here."""
    seen = [s for s in series if "level" in s]
    alerts, watch = ([s for s in seen if s["level"] == k] for k in ("alert", "watch"))
    last, top = seen[-1], max(seen, key=lambda s: s["high"])
    if alerts:
        tone, head = "bad", "ظهر تنبيه: ارتفعت النسبة عن المعتاد"
        text = f"أول تنبيه في أسبوع {_d(alerts[0]['week'])}. ظهر التنبيه في {_weeks_ar(len(alerts))} من أصل {len(seen)} في فترة المراقبة."
    elif watch:
        tone, head = "wait", "نراقب وننتظر: طريقة واحدة فقط تجاوزت حدها"
        text = f"حدث ذلك في {_weeks_ar(len(watch))} من أصل {len(seen)}. لم تتفق الطريقتان، فلا يوجد تنبيه."
    else:
        tone, head = "ok", "طبيعي: لم تتجاوز أي طريقة حدها"
        text = f"بقيت النسبة قريبة من المعتاد في كل أسابيع المراقبة، وعددها {len(seen)}."
    now = {"normal": "طبيعي", "watch": "نراقب", "alert": "تنبيه"}[last["level"]]
    points = [
        {"title": "المعتاد", "text": f"تعلّم البرنامج المعتاد من {n_ref} أسبوعًا: {usual:.1f} نتيجة مرتفعة من كل 100."},
        {"title": "أعلى أسبوع", "text": f"أسبوع {_d(top['week'])}، وفيه {top['high']:.1f} نتيجة مرتفعة من كل 100."},
        {"title": "آخر أسبوع", "text": f"أسبوع {_d(last['week'])}: {last['high']:.1f} من كل 100، والمستوى: {now}."},
        {"title": "ماذا يعني التنبيه؟", "text": "زادت النتائج المرتفعة بين من فُحصوا أكثر من المعتاد. هذا سبب للتحقق، ولا يحدد مرضًا ولا يشخّص أحدًا."
         + (" بعد كل تنبيه يبدأ العدّ من جديد، فقد يتكرر التنبيه ما دام الارتفاع مستمرًا." if alerts else "")},
    ]
    cautions = ["الكريات البيضاء ترتفع قليلًا في الشتاء عادة. إذا كانت فترة المعتاد في الصيف، فقد يظهر تنبيه بسبب الشتاء وحده.",
                "إذا تغيّر نوع من يُفحصون، مثل زيادة الأطفال أو المرضى المنوّمين، فقد تتغير النسبة دون عدوى."]
    if len(alerts) == 0:
        cautions.append("غياب التنبيه لا يثبت عدم وجود مشكلة.")
    if check["min_tests"] < MIN_TESTS:
        cautions.append(f"خفّضت الحد الأدنى إلى {check['min_tests']} نتيجة في الأسبوع. النتائج أقل ثباتًا من الحد المعتمد في المشروع، وهو {MIN_TESTS}.")
    if check["high_total"] > 0.5 * check["used"]:
        cautions.insert(0, "أكثر من نصف النتائج فوق 10. تأكد أن العمود هو الكريات البيضاء وأن الوحدة صحيحة.")
    return {"tone": tone, "headline": head, "summary": text, "points": points, "cautions": cautions}


# ------------------------------------------------------------------ ready examples

WEEKS, PER_WEEK, SEED, ONSET = 60, 300, 20261231, 40
REAL = Path(__file__).resolve().parents[1] / "experiments/white_cells"
EXAMPLES = {
    "real_1285": ("مستشفى حقيقي (1285)", "أعداد أسبوعية حقيقية من مستشفى في الصين، من بحث منشور. بدأت موجة الإنفلونزا في أسبوع \u20662024-12-09\u2069."),
    "real_1151": ("مستشفى حقيقي (1151)", "أعداد أسبوعية حقيقية من مستشفى ثانٍ في الصين. بدأت موجة الإنفلونزا في أسبوع \u20662024-12-09\u2069."),
    "stable": ("لا يتغير شيء", "بيانات اصطناعية لم نضف إليها أي تغيّر. أي تنبيه هنا كاذب."),
    "rise": ("ارتفاع مستمر", "بيانات اصطناعية بوحدة خلية/ميكرولتر. رفعنا النتائج قليلًا ابتداءً من أسبوع \u20662025-10-13\u2069، والمطلوب أن يظهر تنبيه بعده."),
    "season": ("شتاء عادي بلا موجة", "بيانات اصطناعية ترتفع قليلًا كل شتاء، ولا توجد فيها موجة. أي تنبيه هنا سببه الشتاء، وهذه نقطة ضعف في الطريقة."),
}
REAL_REFERENCE = ["2024-05-06", "2024-09-23"]


def example_csv(key: str, draw: int = 1) -> bytes:
    """draw 1 is the first sample made with the project seed; it was not chosen for its result."""
    if key.startswith("real_"):
        d = pd.read_csv(REAL / f"weekly_{key[5:]}.csv")
        return d[["week_start", "n", "n_high"]].to_csv(index=False).encode()
    rng = np.random.default_rng([SEED, list(EXAMPLES).index(key), *([draw] if draw > 1 else [])])
    week = np.repeat(np.arange(WEEKS), PER_WEEK)
    shift = {"stable": np.zeros(week.size), "rise": 0.12 * (week >= ONSET),
             # lowest in the middle of the usual weeks (summer), highest half a year later
             "season": 0.05 * (1 - np.cos(2 * np.pi * (week - 10) / 52))}[key]
    x = np.exp(np.log(6.6) + 0.274 * rng.standard_normal(week.size) + shift)
    first = "2025-01-06" if key != "season" else "2025-05-05"
    day = pd.Timestamp(first) + pd.to_timedelta(7 * week + rng.integers(0, 7, week.size), unit="D")
    d = pd.DataFrame({"test_date": day.strftime("%Y-%m-%d"),
                      "wbc": np.round(x * 1000).astype(int) if key == "rise" else np.round(x, 1),
                      "unit": "cells/uL" if key == "rise" else "10^9/L"})
    return d.sort_values("test_date", kind="stable").to_csv(index=False).encode()
