"""Plain Arabic interpretation of ONE finished analysis. Nothing here changes a signal.

Step 1, ``classify``: sort the hybrid signals of the monitoring period into a pattern.
Step 2, ``interpret``: say it in words, with the numbers and the cautions that apply.

Pattern rules (PROVISIONAL team decisions, written before the scenario runs were seen):
    episode   signals in the same direction, each at most GAP periods after the previous one
    main      the episode with most signals (the later one when equal)
    recent    mean of the last RECENT observed values minus the baseline; "still away" when
              its 95 % interval, 1.96·σ₀·√(1/m + 1/n_ref), excludes 0 on the episode's side
    none        no signal
    mixed       at least 2 signals upward AND at least 2 downward
    persistent  still away, and the last signal is in the main episode
    new         one signal, among the last RECENT observed periods, not (yet) still away
    ended       main episode has 2 or more signals but the recent mean is back
    isolated    anything else: a single signal that did not continue
Start of the change: the period after the CUSUM of the main episode's first signal was last
zero (the usual CUSUM change-point estimate, Montgomery). It is approximate.
"""
from __future__ import annotations

import math

import numpy as np

GAP, RECENT = 13, 8
# Share of 500 stable synthetic files with at least one false hybrid alarm in 52 weeks:
# experiments/scenarios/results.json (checked by tests/test_scenarios.py).
FALSE_IN_A_YEAR = 0.54
MONTHS = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول",
          "تشرين الأول", "تشرين الثاني", "كانون الأول"]


def classify(z, direction, n_ref: int, k: float = 0.5) -> dict:
    """z: standardised monitoring values (NaN = missing). direction: −1/0/+1 per period."""
    z, d = np.asarray(z, float), np.asarray(direction, int)
    obs = np.flatnonzero(np.isfinite(z))
    sig = np.flatnonzero(d)
    out = {"pattern": "none", "direction": 0, "n_signals": int(sig.size), "first": None,
           "start": None, "end": None, "size_sd": None, "recent_sd": None}
    if not obs.size:
        return out
    last = obs[-RECENT:]
    recent = float(z[last].mean())
    half = 1.96 * math.sqrt(1 / last.size + 1 / max(n_ref, 1))
    out["recent_sd"] = recent
    if not sig.size:
        return out
    episodes = []
    for t in sig:
        if episodes and d[t] == d[episodes[-1][-1]] and t - episodes[-1][-1] <= GAP:
            episodes[-1].append(int(t))
        else:
            episodes.append([int(t)])
    main = max(reversed(episodes), key=len)
    side = int(d[main[0]])
    away = recent * side > half
    if (d == 1).sum() >= 2 and (d == -1).sum() >= 2:
        pattern = "mixed"
    elif away and main is episodes[-1]:
        pattern = "persistent"
    elif sig.size == 1 and sig[0] >= last[0]:
        pattern = "new"
    elif len(main) >= 2:
        pattern = "ended"
    else:
        pattern = "isolated"
    c, start = 0.0, 0
    for t in range(main[0] + 1):
        if np.isfinite(z[t]):
            c = max(0.0, c + side * z[t] - k)
        if c == 0:
            start = t + 1
    start = min(start, main[0])
    end = int(obs[-1]) if pattern == "persistent" else main[-1]
    seg = z[start:end + 1]
    out.update({"pattern": pattern, "direction": side, "first": main[0], "start": int(start),
                "end": end, "size_sd": float(np.nanmean(seg))})
    return out


def _count(n: int, one: str, two: str, few: str, many: str) -> str:
    return one if n == 1 else two if n == 2 else f"{n} {few}" if 3 <= n % 100 <= 10 else f"{n} {many}"


def signals_ar(n: int) -> str:
    return _count(n, "تنبيه واحد", "تنبيهان", "تنبيهات", "تنبيهًا")


def interpret(result: dict) -> dict:
    """Arabic explanation built only from the numbers in ``result``."""
    monthly = result["config"]["period"] == "M"
    unit, base = result["unit"], result["baseline"]
    mu, sd = base["mean"], base["sd"]
    mon = [r for r in result["series"] if r["phase"] == "monitoring"]
    z = [np.nan if r["z"] is None else r["z"] for r in mon]
    c = classify(z, [r["hybrid_direction"] or 0 for r in mon], base["n_observed"],
                 float(result["config"]["cusum"]["k"]))
    observed = int(np.isfinite(np.asarray(z, float)).sum())

    def periods(n):
        return (_count(n, "شهر واحد", "شهرين", "أشهر", "شهرًا") if monthly
                else _count(n, "أسبوع واحد", "أسبوعين", "أسابيع", "أسبوعًا"))

    def when(i):
        d = str(mon[i]["period_start"])
        text = f"{MONTHS[int(d[5:7]) - 1]} {d[:4]}"
        return f"شهر {text}" if monthly else f"أسبوع {int(d[8:10])} {text}"

    pat, down = c["pattern"], c["direction"] < 0
    noun, verb = ("انخفاض", "انخفض") if down else ("ارتفاع", "ارتفع")
    head = {
        "none": ("لم يظهر تغيّر غير معتاد",
                 "بقي متوسط المجموعة قريبًا من مستواه المعتاد خلال فترة المراقبة، ولم يظهر أي تنبيه."),
        "isolated": ("تنبيه لم يستمر",
                     "ظهر تنبيه، ثم عاد المتوسط قريبًا من المعتاد. قد يكون إنذارًا كاذبًا أو تغيّرًا قصيرًا."),
        "new": ("تنبيه جديد يحتاج إلى متابعة",
                "ظهر التنبيه في نهاية البيانات، ولا تكفي الفترة بعده لمعرفة هل سيستمر التغيّر."),
        "persistent": (f"{noun} مستمر في متوسط المجموعة",
                       f"{verb} المتوسط عن مستواه المعتاد، وما زال بعيدًا عنه في آخر الفترات."),
        "ended": (f"{noun} مؤقت ثم عودة إلى المعتاد",
                  f"{verb} المتوسط مدة من الزمن، ثم عاد قريبًا من مستواه المعتاد."),
        "mixed": ("تقلّب في الاتجاهين",
                  "ظهرت تنبيهات ارتفاع وتنبيهات انخفاض. هذا يشبه التغيّر الموسمي أو عدم ثبات البيانات أكثر من حدث واحد."),
    }[pat]
    if c["n_signals"]:
        head = (head[0], head[1] + " هذا تغيّر إحصائي وليس حدثًا صحيًا مؤكدًا، وقد يكون طبيعيًا، كاختلاف فصول السنة.")

    points = [{"title": "المستوى المعتاد", "text":
               f"حُسب من فترة المرجع ({periods(base['n_observed'])} فيها بيانات): {mu:.2f} {unit}. "
               f"ومن الطبيعي أن يتغيّر المتوسط بين فترة وأخرى بنحو {sd:.2f} {unit}."}]
    if pat not in ("none", "mixed"):
        size = abs(c["size_sd"])
        points.append({"title": "حجم التغيّر", "text":
                       f"{verb} المتوسط بنحو {size * sd:.2f} {unit}، من {mu:.2f} إلى "
                       f"{mu + c['size_sd'] * sd:.2f}. وهذا يساوي {size:.1f} ضعف التغيّر المعتاد بين الفترات."})
        points.append({"title": "متى بدأ؟", "text":
                       f"ظهر أول تنبيه لهذا التغيّر في {when(c['first'])}. ويُقدَّر أن التغيّر بدأ في "
                       f"{when(c['start'])}، وهذا تقدير تقريبي."})
    cal = result.get("calibration")
    if cal:
        target = cal["target_arl"]
        chance = 1 - (1 - 1 / target) ** observed
        text = (f"حتى لو لم يتغيّر شيء، يُتوقع تنبيه كاذب واحد كل {periods(round(target))} في المتوسط. لذلك يبلغ "
                f"احتمال ظهور تنبيه كاذب واحد على الأقل خلال {periods(observed)} من المراقبة نحو {chance:.0%}، "
                "وقد يكون أعلى لأن المستوى المعتاد نفسه مُقدَّر. ")
        if not monthly:
            text += (f"وعندما جرّبنا 500 ملف اصطناعي مستقر، ظهر إنذار كاذب خلال سنة في نحو "
                     f"{FALSE_IN_A_YEAR:.0%} منها. ")
        text += ("لم يظهر أي تنبيه هنا." if not c["n_signals"] else f"ظهر هنا {signals_ar(c['n_signals'])}.")
        points.append({"title": "هل يمكن أن يكون مصادفة؟", "text": text})
    first = {key: next((i for i, r in enumerate(mon) if r[f"{key}_alarm"]), None)
             for key in ("ewma", "cusum", "hybrid")}
    names = {"ewma": "EWMA", "cusum": "CUSUM", "hybrid": "الطريقتان معًا"}
    if c["n_signals"] or first["ewma"] is not None or first["cusum"] is not None:
        said = "، ".join(f"{names[key]}: " + ("لم تنبّه" if i is None else f"أول تنبيه في {when(i)}")
                        for key, i in first.items())
        points.append({"title": "ماذا قالت كل طريقة؟",
                       "text": said + ". ملف واحد لا يكفي للحكم أي طريقة أفضل."})
    who = [g for g in ((result["groups"].get("who_reference") or {}).get("groups") or [])
           if result["group"]["key"] in ("all", g["group"])]
    classified, below = sum(g["classified"] for g in who), sum(g["below_cutoff"] for g in who)
    text = "تبحث الطرق عن التغيّر فقط. فإذا كان المتوسط منخفضًا منذ البداية ولم يتغيّر، فلن يظهر تنبيه. "
    if classified:
        text += (f"للوصف فقط: {below / classified:.0%} من النتائج التي أمكن تصنيفها حسب العمر تقع تحت حد "
                 "منظمة الصحة العالمية (2024). نتائج المختبر لا تمثّل المجتمع كله بالضرورة.")
    else:
        text += "لا يحتوي الملف أعمارًا كافية لمقارنة المستوى بحدود منظمة الصحة العالمية."
    points.append({"title": "المستوى شيء والتغيّر شيء آخر", "text": text})

    cautions = []
    flags = (base.get("stability") or {}).get("flags") or []
    if "trend" in flags:
        cautions.append("كان المتوسط يرتفع أو ينخفض خلال فترة المرجع نفسها، لذلك قد لا يكون المستوى المعتاد دقيقًا.")
    if "autocorrelation" in flags:
        cautions.append("الأسابيع المتتالية في فترة المرجع متشابهة، وقد يدل هذا على تغيّر موسمي. عندها تظهر "
                        "تنبيهات كاذبة أكثر من المتوقع. قارن بالفصل نفسه من السنة السابقة.")
    if base["n_observed"] < 20:
        cautions.append(f"فترة المرجع قصيرة ({periods(base['n_observed'])}). تنصح مراجع ضبط الجودة بعشرين فترة على الأقل.")
    missing = 1 - observed / len(mon)
    if missing > 0.1:
        cautions.append(f"{missing:.0%} من فترات المراقبة بلا بيانات كافية، وقد يتأخر اكتشاف التغيّر.")
    q = result["quality"]
    if q["n_excluded_rows"] > 0.05 * q["n_rows"]:
        cautions.append(f"استُبعد {q['n_excluded_rows'] / q['n_rows']:.0%} من صفوف الملف لأنها غير صالحة.")
    cautions.append("التنبيه لا يفسّر السبب. يتغيّر الهيموغلوبين طبيعيًا مع الفصول، والبرنامج لا يحسب أثرها بعد، "
                    "لذلك قد تكثر التنبيهات في البيانات الحقيقية. راجع أيضًا: هل تغيّر جهاز الفحص أو وحدة القياس أو فئة الأشخاص المفحوصين؟")
    cautions.append("النتيجة عن متوسط مجموعة، وليست تشخيصًا لأي شخص ولا توصية بعلاج.")
    return {**c, "headline": head[0], "summary": head[1], "points": points, "cautions": cautions}
