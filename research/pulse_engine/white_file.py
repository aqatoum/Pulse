"""White-cell files brought by a user: read, convert, apply the rule of early_warning.py, explain.

Two kinds of file:
  records   one row per result: date, white-cell value, optionally a unit and a test name
  weekly    one row per week (or day): date, number of results, number (or %) of results above 10

The marker, methods, limits and three levels are those of docs/PROTOCOL_WHITE_CELLS.md. A new file has no
agreed quiet period, so the first usable weeks are the usual period unless the user picks other weeks. A file
longer than three years uses its first three whole years, so that every season is in the usual level once a year
and Farrington (farrington.py) can vote from the first watched week.
Weeks run from Sunday to Saturday, as in Jordan (asked for by Ahmad Qatoum, 2026-12-31). A file that is already weekly
keeps its own weeks, because days cannot be recovered from weekly totals; the two real hospitals have Monday weeks.
The unit is never guessed silently: it is shown with an example, and asked for when it is unclear.
All messages are in Arabic because they are shown to the user as they are.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from .early_warning import FREQ, HIGH, LEVELS, LIMITS, MIN_TESTS, VALID, analyse, week_start, weekly_share
from .farrington import farrington
from .hb import latin
from .io import refine_mapping
from .validation import parse_dates

REF_WEEKS, REF_MIN = 21, 12      # as in the protocol: 21 reference weeks, never fewer than 12 usable
THREE_YEARS = 156                # weeks; with 4 more to watch, a file learns from three whole years
SUNDAY = 6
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
        out["excluded"]["بلا تاريخ واضح"] = int((~ok).sum())
    if weekly:
        weeks = _weekly(df, m, dates, ok, min_tests, out)
    else:
        weeks = _records(df, m, dates, ok, min_tests, out)
    if weeks is None:
        return None, out
    good = weeks.index[weeks["pct_high"].notna()]
    out["first_day"] = int(weeks.index[0].weekday())
    out.update({"weeks": int(len(weeks)), "usable_weeks": int(len(good)), "min_tests": min_tests,
                "week_list": [str(t.date()) for t in good],
                "median_tests": float(weeks.loc[weeks["n"] > 0, "n"].median())})
    if len(good) <= REF_MIN:
        errors.append(f"في الملف {len(good)} من الأسابيع الصالحة، أي التي فيها {min_tests} نتيجة أو أكثر. "
                      f"يحتاج البرنامج إلى {REF_MIN + 1} أسبوعًا على الأقل: {REF_MIN} ليتعلم المعتاد، ثم أسابيع يراقبها.")
        return None, out
    n = REF_WEEKS if len(good) >= REF_WEEKS + 8 else REF_MIN
    last = good[n - 1]
    first3 = good[good < good[0] + pd.Timedelta(weeks=THREE_YEARS)]
    if len(good) - len(first3) >= 4:
        last = first3[-1]
    out["default_reference"] = [str(good[0].date()), str(last.date())]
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
    blank = df[m["value_col"]].fillna("").astype(str).str.strip() == ""
    for name, bad in (("نتيجة فارغة", blank), ("نتيجة ليست رقمًا", value.isna() & ~blank), ("وحدة غير معروفة", value.notna() & units.isna()),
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
    return _whole_weeks(weekly_share(pd.DataFrame({"date": dates[use], "wbc": x[use]}), min_tests, SUNDAY), out)


def _whole_weeks(g: pd.DataFrame, out: dict) -> pd.DataFrame:
    """The file may start or stop in the middle of a week. The first and the last week are left out when they have
    fewer than half the results of a typical week (the median); dates alone cannot tell, as laboratories close some days."""
    half = g.loc[g["n"] > 0, "n"].median() / 2
    edge = [t for t in {g.index[0], g.index[-1]} if g.at[t, "n"] < half and g["pct_high"].notna()[t]]
    g.loc[edge, "pct_high"] = np.nan
    out["partial_weeks"] = len(edge)
    return g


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
    days = dates[good].dt.weekday.unique()
    first_day = int(days[0]) if len(days) == 1 else SUNDAY       # one weekday: ready weeks, kept; several: daily totals
    start = week_start(dates[good], first_day)
    g = pd.DataFrame({"n": n[good].astype(float), "n_high": high[good].astype(float)}).groupby(start).sum()
    g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq=FREQ[first_day]), fill_value=0.0)
    g.index.name = "week_start"
    g["pct_high"] = np.where(g["n"] >= min_tests, 100 * g["n_high"] / g["n"].clip(lower=1), np.nan)
    out["used"], out["high_total"] = int(g["n"].sum()), int(round(g["n_high"].sum()))
    return g if len(days) == 1 else _whole_weeks(g, out)


MONTHS = ("كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول")


def _d(day: str) -> str:
    """2024-12-09 -> 9 كانون الأول 2024"""
    y, m, d = map(int, day.split("-"))
    return f"{d} {MONTHS[m - 1]} {y}"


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
    if not weeks.loc[a:b, "pct_high"].std() > 0:
        check["errors"].append("النسبة ثابتة تمامًا في فترة المعتاد، فلا يمكن حساب الحدود. راجع الأعداد في الملف.")
        return {"check": check, "result": None}
    start = pd.Timestamp(b) + pd.Timedelta(weeks=1)
    far = farrington(weeks["n_high"].where(weeks["pct_high"].notna()), weeks["n"])
    far = pd.DataFrame(far, index=weeks.index)
    r = analyse(weeks, (a, b), str(start.date()), far["over"])
    mon = r["monitoring"]
    series = []
    for t, w in weeks.iterrows():
        row = {"week": str(t.date()), "n": int(round(w["n"])), "n_high": int(round(w["n_high"])),
               "high": None if np.isnan(w["pct_high"]) else round(float(w["pct_high"]), 2),
               "phase": "usual" if pd.Timestamp(a) <= t <= pd.Timestamp(b) else "watch" if t >= start else "before"}
        if row["phase"] == "watch" and row["high"] is not None:
            x, f = mon.loc[t], far.loc[t]
            row.update({"level": LEVELS[int(x["level"])], "ewma": round(max(0.0, float(x["ewma"] / x["ewma_limit"])), 3),
                        "cusum": round(float(x["cusum"]) / LIMITS["h"], 3),
                        "farrington": round(float(w["n_high"] / f["limit"]), 3) if f["votes"] else None,
                        "over": {"ewma": bool(x["ewma_over"]), "cusum": bool(x["cusum_over"]),
                                 "farrington": bool(f["over"]) if f["votes"] else None}})
        series.append(row)
    return {"check": check, "result": {"usual": round(r["usual"], 2), "sd": round(r["sd"], 2), "reference": [a, b],
                                       "reference_weeks": n_ref, "limits": LIMITS, "series": series, "years": yearly(weeks),
                                       "explain": explain(series, r["usual"], check)}}


def yearly(weeks: pd.DataFrame) -> list[dict]:
    """The level of each calendar year with at least half of its weeks: does the usual level itself move?"""
    good = weeks[weeks["pct_high"].notna()]
    g = good.groupby(good.index.year)
    return [{"year": int(y), "high": round(float(100 * d["n_high"].sum() / d["n"].sum()), 2)} for y, d in g if len(d) >= 26]


def explain(series: list[dict], usual: float, check: dict) -> dict:
    """Fixed short sentences filled with the numbers above. No AI runs here. The headline is the last usable week."""
    seen = [s for s in series if "level" in s]
    last = seen[-1]
    before = [s for s in seen[:-1] if s["level"] == "alert"]
    k = lambda v: f"{10 * v:.0f}"  # noqa: E731  (share as "out of 1000")
    text = f"في آخر أسبوع: {k(last['high'])} نتيجة مرتفعة من كل 1000. المعتاد: {k(usual)}."
    tone, head, meaning, action = {
        "alert": ("bad", "تنبيه", "ارتفعت نتائج المجموعة عن المعتاد. قد يكون السبب التهابًا منتشرًا، وقد يكون سببًا آخر.",
                  "تتحقق الجهة الصحية من السبب، ونتابع الأسبوع القادم."),
        "watch": ("wait", "مراقبة", "طريقة واحدة فقط رأت تغيّرًا. قد يكون صدفة.", "ننتظر نتائج الأسبوع القادم قبل أي قرار."),
        "normal": ("ok", "طبيعي", "نتائج المجموعة قريبة من المعتاد. هذا لا يثبت عدم وجود مشكلة.", "نستمر في المتابعة كل أسبوع."),
    }[last["level"]]
    past = ""
    if before:
        past = f"ظهر تنبيه من قبل في {_weeks_ar(len(before))}. أول تنبيه: أسبوع {_d(before[0]['week'])}."
    cautions = []
    if check["high_total"] > 0.5 * check["used"]:
        cautions.append(f"أكثر من نصف النتائج فوق {HIGH:.0f}. تأكد أن العمود هو الكريات البيضاء وأن الوحدة صحيحة.")
    if check["min_tests"] < MIN_TESTS:
        cautions.append(f"اخترت {check['min_tests']} نتيجة في الأسبوع حدًا أدنى. الأفضل {MIN_TESTS} أو أكثر.")
    return {"tone": tone, "headline": head, "summary": text, "past": past, "meaning": meaning, "action": action, "cautions": cautions,
            "alerts": len(before) + (last["level"] == "alert"), "watched": len(seen)}


# ------------------------------------------------------------------ ready examples

SEED = 20261231
MEDIAN, SPREAD = 6.6, 0.274          # generated results: lognormal, about 6.5 % above 10
YEARS4, PER_WEEK, FIRST = 208, 1000, "2022-01-02"
RISE, RISE_WEEKS = 0.04, (182, 192)  # +4 % on every result for ten summer weeks; about the size of the real wave
WINTER = 0.04                        # season example: +4 % at the top of every winter
REAL = Path(__file__).resolve().parents[1] / "experiments/white_cells"
# "until": the file stops there, as if we were in that week. The weeks were CHOSEN to show each outcome, and the page says so.
# The results themselves are calculated from the data like any other file.
EXAMPLES = {
    "real_calm": {"real": True, "hospital": "1151", "until": "2024-11-18", "name": "أسبوع هادئ",
                  "about": "مستشفى حقيقي في الصين. توقفنا عند أسبوع 18 تشرين الثاني 2024."},
    "real_first": {"real": True, "hospital": "1151", "until": "2024-11-25", "name": "أول تغيّر",
                   "about": "المستشفى نفسه بعد أسبوع واحد."},
    "real_alert": {"real": True, "hospital": "1151", "until": "2024-12-02", "name": "تنبيه",
                   "about": "المستشفى نفسه بعد أسبوع آخر. العدد قريب من الأسبوع السابق، لكن الارتفاع استمر، فرأته طريقتان. بدأت موجة الإنفلونزا في الصين في الأسبوع التالي. جرّبنا الفكرة على هذا المستشفى أولًا، فلا يكفي دليلًا."},
    "real_year": {"real": True, "hospital": "1285", "until": None, "name": "موجة كاملة",
                  "about": "مستشفى الاختبار النهائي في الصين، وبياناته تتوقف في آب 2025. بدأت موجة الإنفلونزا في أسبوع 9 كانون الأول 2024، وظهر أول تنبيه في الأسبوع نفسه، لا قبله."},
    "real_long": {"real": True, "hospital": "lippe", "until": None, "shifted": True, "name": "أكثر من 3 سنوات",
                  "about": "مستشفى حقيقي في ألمانيا، 172 أسبوعًا. هنا تعمل الطرق الثلاث على بيانات حقيقية. غيّر المصدر التواريخ لحماية الخصوصية، لذلك نعرض رقم الأسبوع بدل تاريخه، ولا نربطه بموسم أو موجة. وهؤلاء مرضى مستشفى، لذلك المعتاد عندهم أعلى."},
    "rise": {"real": False, "until": "2025-07-13", "name": "ارتفاع خفيف",
             "about": "بيانات مولّدة بالحاسوب، أكثر من 3 سنوات. رفعنا كل نتيجة 4% فقط في آخر 3 أسابيع. هنا تعمل الطرق الثلاث."},
    "stable": {"real": False, "until": "2025-04-13", "name": "إنذار كاذب",
               "about": "بيانات مولّدة بالحاسوب، لم نغيّر فيها أي شيء.",
               "chosen": "اخترنا أسبوعًا أخطأ فيه البرنامج، لنشرح الإنذار الكاذب."},
    "season": {"real": False, "until": "2025-02-02", "name": "شتاء عادي",
               "about": "بيانات مولّدة بالحاسوب. ترتفع النتائج قليلًا كل شتاء، ولا توجد موجة.",
               "chosen": "اخترنا أسبوعًا أخطأ فيه البرنامج."},
    "messy": {"real": False, "until": None, "name": "ملف غير مرتب",
              "about": "بيانات مولّدة بالحاسوب، كل صف نتيجة واحدة. فيها خانات فارغة ووحدتان مختلفتان، لنرى كيف ينظفها البرنامج. رفعنا النتائج من أسبوع 12 تشرين الأول 2025."},
}
REAL_REFERENCE = ["2024-05-06", "2024-09-23"]

STREAMS = {"rise": 2, "stable": 3, "season": 4, "messy": 5}


def example_csv(key: str, draw: int = 1) -> bytes:
    """draw 1 is the first sample made with the project seed; it was not chosen for its result."""
    until = EXAMPLES[key]["until"] or "9999"
    if EXAMPLES[key]["real"]:
        d = pd.read_csv(REAL / f"weekly_{EXAMPLES[key]['hospital']}.csv")
        return d.loc[d["week_start"] <= until, ["week_start", "n", "n_high"]].to_csv(index=False).encode()
    rng = np.random.default_rng([SEED, STREAMS[key], *([draw] if draw > 1 else [])])
    if key == "messy":
        week = np.repeat(np.arange(60), 300)
        x = MEDIAN * np.exp(SPREAD * rng.standard_normal(week.size) + 0.12 * (week >= 40))
        day = pd.Timestamp("2025-01-05") + pd.to_timedelta(7 * week + rng.integers(0, 7, week.size), unit="D")
        big = rng.random(week.size) < 0.5
        value = pd.Series(np.where(big, np.round(x * 1000).astype(int).astype(str), np.round(x, 1).astype(str)))
        d = pd.DataFrame({"test_date": day.strftime("%Y-%m-%d"), "wbc": value.mask(rng.random(week.size) < 0.02, ""),
                          "unit": np.where(big, "cells/uL", "10^9/L")})
        d.loc[rng.random(week.size) < 0.005, "test_date"] = ""
        return d.sort_values("test_date", kind="stable").to_csv(index=False).encode()
    n_high = generated_high(rng, key)
    d = pd.DataFrame({"week_start": pd.date_range(FIRST, periods=YEARS4, freq="W-SUN").strftime("%Y-%m-%d"),
                      "n": PER_WEEK, "n_high": n_high})
    return d[d["week_start"] <= until].to_csv(index=False).encode()


def generated_high(rng, key: str) -> np.ndarray:
    """Four years, 1000 generated results a week: how many are above 10 in each week."""
    t = np.arange(YEARS4)
    shift = {"stable": 0 * t, "rise": RISE * ((t >= RISE_WEEKS[0]) & (t < RISE_WEEKS[1])),
             "season": WINTER / 2 * (1 + np.cos(2 * np.pi * (t - 2) / 52))}[key]     # highest in mid January
    x = MEDIAN * np.exp(SPREAD * rng.standard_normal((YEARS4, PER_WEEK)) + shift[:, None])
    return (x > HIGH).sum(axis=1)
