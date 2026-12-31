"""PULSE X exports: processed results (CSV / Excel / JSON) and an Arabic HTML report.

Exporters never recompute anything: they format the dictionary returned by
pipeline.run_analysis, so exported numbers equal the numbers on screen.
"""
from __future__ import annotations

import html
import io
import json

import pandas as pd

TEAM_AR = ["أسامة قطوم", "زيد جبور", "علي سعيد"]
TEAM_EN = ["Osama Qatoum", "Zaid Jbour", "Ali Saeed"]
SUPERVISOR_AR = "أحمد قطوم"

SERIES_COLUMNS = [
    "period", "period_start", "phase", "value", "original_value", "raw_value", "n", "within_sd",
    "missing", "low_n", "has_outlier", "truth", "z", "baseline_mean", "usual_low", "usual_high",
    "ewma", "ewma_ucl", "ewma_lcl", "ewma_z", "ewma_limit_z", "ewma_alarm", "cusum_plus",
    "cusum_minus", "cusum_h", "cusum_alarm", "hybrid_ewma_ratio", "hybrid_cusum_ratio",
    "hybrid_alarm", "hybrid_source", "hybrid_direction",
]
METRIC_COLUMNS = [
    "detector", "n_observed", "n_alarms", "first_alarm_period", "alarm_share", "onset_period",
    "detected", "detection_delay", "false_alarms_before_onset", "sensitivity", "precision",
    "false_alarm_rate", "missing_share_monitoring", "tp", "fp", "fn", "tn", "runtime_ms",
]
METHOD_AR = {"ewma": "EWMA", "cusum": "CUSUM", "hybrid": "الهجينة (EWMA أو CUSUM)"}


def series_frame(result: dict) -> pd.DataFrame:
    return pd.DataFrame(result["series"]).reindex(columns=SERIES_COLUMNS)


def comparison_frame(result: dict) -> pd.DataFrame:
    return pd.DataFrame(result["comparison"]).reindex(columns=METRIC_COLUMNS)


def to_csv(result: dict) -> bytes:
    header = (f"# PULSE X {result['engine_version']} | Hb ({result['unit']}) | group "
              f"{result['group']['key']} | created {result['created_at']} | statistical "
              "signals only, not diagnoses\n")
    return (header + series_frame(result).to_csv(index=False)).encode("utf-8-sig")


def to_json(result: dict) -> bytes:
    return json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8")


def _flatten(d: dict, prefix: str = "") -> list[tuple[str, str]]:
    rows = []
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            rows += _flatten(v, key + ".")
        else:
            rows.append((key, "" if v is None else str(v)))
    return rows


def to_xlsx(result: dict) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        series_frame(result).to_excel(xw, sheet_name="series", index=False)
        comparison_frame(result).to_excel(xw, sheet_name="comparison", index=False)
        pd.DataFrame(result["quality"]["checks"]).to_excel(xw, sheet_name="data_quality",
                                                           index=False)
        g = result.get("groups") or {}
        if g.get("distribution"):
            pd.DataFrame(g["distribution"]).to_excel(xw, sheet_name="age_groups", index=False)
        if g.get("who_reference"):
            pd.DataFrame(g["who_reference"]["groups"]).drop(columns=["reasons"]).to_excel(
                xw, sheet_name="who_cutoff_summary", index=False)
        if result.get("calibration"):
            pd.DataFrame(_flatten(result["calibration"]), columns=["item", "value"]).to_excel(
                xw, sheet_name="calibration", index=False)
        pd.DataFrame(_flatten(result["config"]), columns=["setting", "value"]).to_excel(
            xw, sheet_name="settings", index=False)
        pd.DataFrame({"ar": result["disclaimers"]["ar"], "en": result["disclaimers"]["en"]}) \
            .to_excel(xw, sheet_name="disclaimers", index=False)
    return buf.getvalue()


# ---------------------------------------------------------------- HTML report (Arabic)
def _fmt(v, digits=3):
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "نعم" if v else "لا"
    if isinstance(v, float):
        return f"{v:.{digits}f}".rstrip("0").rstrip(".") if abs(v) < 1e5 else f"{v:.0f}"
    return html.escape(str(v))


def _pct(v):
    return "—" if v is None else f"{100 * v:.1f}%"


def svg_chart(rows, lines, title, alarm_key=None, alarm_y=None, band=None, hline=None,
              width=900, height=260):
    """Small dependency-free line chart. lines = [(key, colour, dash, width)]."""
    pad_l, pad_r, pad_t, pad_b = 56, (120 if hline else 16), 30, 30
    keys = [k for k, *_ in lines] + (list(band) if band else []) + ([hline[0]] if hline else [])
    vals = [r[k] for r in rows for k in keys if r.get(k) is not None]
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    if hi == lo:
        hi, lo = hi + 1, lo - 1
    span = hi - lo
    lo, hi = lo - 0.06 * span, hi + 0.06 * span
    n = len(rows)
    X = lambda i: pad_l + (width - pad_l - pad_r) * (i / max(n - 1, 1))  # noqa: E731
    Y = lambda v: pad_t + (height - pad_t - pad_b) * (1 - (v - lo) / (hi - lo))  # noqa: E731
    p = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
         f'aria-label="{html.escape(title)}" xmlns="http://www.w3.org/2000/svg" '
         'font-family="IBM Plex Sans Arabic, Segoe UI, Tahoma, Arial" style="direction:ltr">']
    for frac in (0, 0.25, 0.5, 0.75, 1):
        v = lo + frac * (hi - lo)
        p.append(f'<line x1="{pad_l}" x2="{width - pad_r}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" '
                 f'stroke="#eef0f3"/><text x="{pad_l - 6}" y="{Y(v) + 4:.1f}" font-size="10" '
                 f'text-anchor="end" fill="#64748b">{v:.3g}</text>')
    cal = [i for i, r in enumerate(rows) if r["phase"] == "calibration"]
    if cal:
        p.append(f'<rect x="{X(cal[0]):.1f}" y="{pad_t}" width="{X(cal[-1]) - X(cal[0]):.1f}" '
                 f'height="{height - pad_t - pad_b}" fill="#64748b" opacity="0.07"/>'
                 f'<text x="{X(cal[0]) + 4:.1f}" y="{pad_t + 12}" font-size="10" fill="#475569">'
                 'فترة المرجع</text>')
    if band:
        lo_k, hi_k = band
        pts = [(i, r[lo_k], r[hi_k]) for i, r in enumerate(rows)
               if r.get(lo_k) is not None and r.get(hi_k) is not None]
        if pts:
            poly = " ".join(f"{X(i):.1f},{Y(h):.1f}" for i, _, h in pts) + " " + \
                " ".join(f"{X(i):.1f},{Y(l):.1f}" for i, l, _ in reversed(pts))
            p.append(f'<polygon points="{poly}" fill="#0f766e" opacity="0.12"/>')
    if hline:
        key, colour, label = hline
        v = next((r[key] for r in rows if r.get(key) is not None), None)
        if v is not None:
            p.append(f'<line x1="{pad_l}" x2="{width - pad_r}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" '
                     f'stroke="{colour}" stroke-width="2.5"/><text x="{width - 4}" '
                     f'y="{Y(v) + 4:.1f}" font-size="12" font-weight="700" text-anchor="end" '
                     f'fill="{colour}" style="unicode-bidi:plaintext">{html.escape(label)}</text>')
    for k, colour, dash, w in lines:
        seg, segs = [], []
        for i, r in enumerate(rows):
            v = r.get(k)
            if v is None:
                if seg:
                    segs.append(seg)
                seg = []
            else:
                seg.append(f"{X(i):.1f},{Y(v):.1f}")
        if seg:
            segs.append(seg)
        for s in segs:
            if len(s) == 1:
                x, y = s[0].split(",")
                p.append(f'<circle cx="{x}" cy="{y}" r="2" fill="{colour}"/>')
            else:
                p.append(f'<polyline fill="none" stroke="{colour}" stroke-width="{w}" '
                         f'stroke-dasharray="{dash}" points="{" ".join(s)}"/>')
    if alarm_key:
        ay = alarm_y or (lambda r: r.get(lines[0][0]))
        for i, r in enumerate(rows):
            if r.get(alarm_key) and ay(r) is not None:
                p.append(f'<circle cx="{X(i):.1f}" cy="{Y(ay(r)):.1f}" r="4.5" fill="#dc2626" '
                         'stroke="#fff" stroke-width="1.5"/>')
    step = max(1, n // 8)
    for i in range(0, n, step):
        p.append(f'<text x="{X(i):.1f}" y="{height - 10}" font-size="10" text-anchor="middle" '
                 f'fill="#64748b">{html.escape(rows[i]["period"])}</text>')
    p.append("</svg>")
    return "".join(p)


def to_html(result: dict) -> bytes:
    r = result
    rows, base, q, unit = r["series"], r["baseline"], r["quality"], r["unit"]
    e = lambda s: html.escape(str(s))  # noqa: E731

    def table(headers, body):
        th = "".join(f"<th>{x}</th>" for x in headers)
        tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in body)
        return f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"

    ch_main = svg_chart(rows, [("value", "#1e293b", "", 1.6)], "متوسط Hb مقارنة بخط الأساس",
                        alarm_key="hybrid_alarm" if r["detectors"].get("hybrid") else "ewma_alarm",
                        band=("usual_low", "usual_high"),
                        hline=("baseline_mean", "#0f766e", f"خط الأساس {base['mean']:.2f}"))
    mon = [x for x in rows if x["phase"] == "monitoring"]
    ch_ewma = svg_chart(mon, [("ewma", "#2563eb", "", 2), ("ewma_ucl", "#ea580c", "6 4", 1.5),
                               ("ewma_lcl", "#ea580c", "6 4", 1.5)], "EWMA", alarm_key="ewma_alarm",
                        hline=("baseline_mean", "#0f766e", "خط الأساس"))
    ch_cusum = svg_chart(mon, [("cusum_plus", "#2563eb", "", 2), ("cusum_minus", "#ea580c", "", 2),
                                ("cusum_h", "#475569", "6 4", 1.5)], "CUSUM", alarm_key="cusum_alarm",
                         alarm_y=lambda x: max(x.get("cusum_plus") or 0, x.get("cusum_minus") or 0))
    ch_h = ""
    if r["detectors"].get("hybrid"):
        hr = [{**x, "one": 1.0} for x in mon]
        ch_h = svg_chart(hr, [("hybrid_ewma_ratio", "#2563eb", "", 2),
                              ("hybrid_cusum_ratio", "#ea580c", "", 2), ("one", "#dc2626", "6 4", 1.5)],
                         "Hybrid", alarm_key="hybrid_alarm",
                         alarm_y=lambda x: max(x.get("hybrid_ewma_ratio") or 0,
                                               x.get("hybrid_cusum_ratio") or 0))

    quality_rows = [[e(c["label_ar"]), str(c["count"]),
                     {"ok": "سليم", "warning": "تنبيه", "error": "مانع", "info": "معلومة"}[c["severity"]],
                     e(", ".join(map(str, c["example_rows"]))), e(c.get("note_ar") or "")]
                    for c in q["checks"]]
    g = r.get("groups") or {}
    dist_rows = [[e(d["label_ar"]), str(d["n"]), _pct(d["share"])] for d in g.get("distribution", [])]
    who = g.get("who_reference")
    who_rows = [[e(w["label_ar"]), "—" if w["who_cutoff_g_l"] is None else f"{w['who_cutoff_g_l']} g/L",
                 str(w["n"]), str(w["classified"]), _pct(w["share_below"])]
                for w in (who["groups"] if who else [])]
    metric_keys = [("n_alarms", "عدد الإشارات"), ("first_alarm_period", "أول إشارة"),
                   ("detection_delay", "التأخر (فترات)"),
                   ("false_alarms_before_onset", "إنذارات كاذبة قبل التغيّر"),
                   ("sensitivity", "الحساسية"), ("false_alarm_rate", "معدل الإنذار الكاذب"),
                   ("runtime_ms", "زمن الحساب (ms)")]
    comp_rows = [[e(METHOD_AR.get(c["detector"], c["detector"]))] + [_fmt(c.get(k)) for k, _ in metric_keys]
                 for c in r["comparison"]]
    sig_rows = [[e(x["period"]), _fmt(x["value"]), "●" if x["ewma_alarm"] else "",
                 "●" if x["cusum_alarm"] else "", "●" if x["hybrid_alarm"] else ""]
                for x in rows if x["ewma_alarm"] or x["cusum_alarm"] or x["hybrid_alarm"]]
    cal = r.get("calibration")
    cal_html = ""
    if cal:
        cal_html = (f"<p>تمت معايرة الطرق الثلاث لتعطي <b>معدل الإنذار الكاذب نفسه</b>: متوسط "
                    f"{cal['target_arl']:.0f} فترة حتى أول إنذار كاذب عندما لا يحدث أي تغيّر "
                    f"(الطريقة: {'إعادة المعاينة من فترة المرجع' if cal['source'] == 'bootstrap' else 'التوزيع الطبيعي'}، "
                    f"{cal['runs']} محاكاة، البذرة {cal['seed']}).</p>" +
                    table(["الطريقة", "الحد", "المتوسط المحقق"],
                          [["EWMA", f"L = {cal['ewma']['L']:.3f}", f"{cal['ewma']['arl']:.1f}"],
                           ["CUSUM", f"h = {cal['cusum']['h']:.3f}", f"{cal['cusum']['arl']:.1f}"],
                           ["الهجينة", f"L = {cal['hybrid_or']['L']:.3f}، h = {cal['hybrid_or']['h']:.3f}",
                            f"{cal['hybrid_or']['arl']:.1f}"]]))
    it = r.get("interpretation")
    interp_html = ""
    if it:
        interp_html = (f"<h2>الخلاصة والتفسير</h2><p><b>{e(it['headline'])}</b><br>{e(it['summary'])}</p><ul>"
                       + "".join(f"<li><b>{e(p['title'])}:</b> {e(p['text'])}</li>" for p in it["points"])
                       + "</ul><p><b>قبل الاعتماد على هذه النتيجة</b></p><ul>"
                       + "".join(f"<li>{e(x)}</li>" for x in it["cautions"]) + "</ul>")
    st = base.get("stability") or {}
    src = r.get("source") or {}
    truth_note = ""
    if r.get("truth_source"):
        truth_note = ('<p class="note">مصدر الحقيقة المعروفة: ' +
                      ("عمود التسمية في ملف اصطناعي" if r["truth_source"] == "label_column"
                       else "تحول اصطناعي محقون") +
                      '. الأرقام من تشغيل واحد وليست تقديرات إحصائية.</p>')
    doc = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>تقرير PULSE X</title>
<style>
body{{font-family:"Noto Kufi Arabic","Segoe UI",Tahoma,Arial,sans-serif;color:#0f172a;max-width:960px;
margin:28px auto;padding:0 18px;line-height:1.7}}
h1{{font-size:24px;margin:0}} h2{{font-size:17px;margin-top:30px;border-bottom:2px solid #e2e8f0;padding-bottom:4px}}
.sub{{color:#475569;margin:2px 0 14px}}
table{{border-collapse:collapse;width:100%;font-size:13px;margin:8px 0}}
th,td{{border:1px solid #e2e8f0;padding:5px 8px;text-align:right;vertical-align:top}} th{{background:#f1f5f9}}
.box{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:10px 14px}}
.warn{{background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:10px 14px}}
.note{{color:#475569;font-size:13px}} .chart{{direction:ltr;margin:6px 0 2px}}
.legend{{font-size:12.5px;color:#334155}} .sw{{display:inline-block;width:14px;height:4px;vertical-align:middle;margin:0 4px}}
@media print{{h2{{break-after:avoid}} .chart{{break-inside:avoid}}}}
</style></head><body>
<h1>PULSE X — تقرير تحليل الهيموغلوبين</h1>
<div class="sub">نموذج بحثي وتعليمي · المعرض الأردني الدولي للعلوم والهندسة والتكنولوجيا JISETF 2027</div>
<div class="box">الفريق: {"، ".join(TEAM_AR)} · المشرف: {SUPERVISOR_AR}<br>
الملف: {e(src.get('filename', '—'))} · بصمة الملف (SHA-256): <code>{e(str(src.get('sha256', '—'))[:16])}…</code><br>
الفئة المحللة: <b>{e(r['group']['label_ar'])}</b> · الوحدة: {e(unit)} ·
الفترة: {'أسبوعية' if r['config']['period'] == 'W' else 'شهرية'} · تاريخ الإنشاء: {e(r['created_at'])} · إصدار المحرك {e(r['engine_version'])}</div>
<div class="warn"><b>تنبيه مهم</b><ul>{''.join(f'<li>{e(x)}</li>' for x in r['disclaimers']['ar'])}</ul></div>

{interp_html}
<h2>1. جودة البيانات</h2>
<p>عدد الصفوف: {q['n_rows']} · الصالحة: {q['n_usable_rows']} · المستبعدة: {q['n_excluded_rows']}</p>
{table(['الفحص', 'العدد', 'الحالة', 'أمثلة صفوف', 'ملاحظة'], quality_rows)}

<h2>2. الفئات العمرية</h2>
{table(['الفئة', 'عدد النتائج', 'النسبة'], dist_rows) if dist_rows else '<p>لا توجد أعمار في هذه البيانات.</p>'}
{('<p class="note">النسبة تحت حد منظمة الصحة العالمية 2024 (وصف للبيانات فقط، لا تشخيص، ولا تستخدمها طرق الرصد). المصدر: WHO, Guideline on haemoglobin cutoffs to define anaemia in individuals and populations, 2024, ISBN 978-92-4-008854-2. لم تُطبق تعديلات الارتفاع عن سطح البحر أو التدخين.</p>' + table(['الفئة', 'الحد', 'العدد', 'أمكن تصنيفه', 'تحت الحد'], who_rows)) if who_rows else ''}

<h2>3. خط الأساس</h2>
<p><b>خط الأساس = متوسط الهيموغلوبين في فترة مرجعية مستقرة</b> ({e(base['calibration_start'])} إلى {e(base['calibration_end'])}، {base['n_observed']} فترة).
قيمته <b>{base['mean']:.2f} {e(unit)}</b>، والتذبذب المعتاد بين الفترات (الانحراف المعياري) <b>{base['sd']:.3f}</b>.
فترة المراقبة: {e(base['monitoring_start'])} إلى {e(base['monitoring_end'])}. خط الأساس لا يُحسب من فترة المراقبة.</p>
<p class="note">فحص الاستقرار: الميل لكل فترة {_fmt(st.get('slope_per_period'), 4)}، الترابط الذاتي {_fmt(st.get('lag1_autocorrelation'), 2)}.
{'تنبيه: قد لا تكون فترة المرجع مستقرة.' if st.get('flags') else 'لا توجد مؤشرات على عدم الاستقرار.'}</p>
<div class="chart">{ch_main}</div>
<div class="legend"><span class="sw" style="background:#1e293b"></span>متوسط الهيموغلوبين لكل فترة
<span class="sw" style="background:#0f766e"></span>خط الأساس
<span class="sw" style="background:#cce5e2;height:10px"></span>المدى المعتاد (خط الأساس ± ضعفي التذبذب)
<span class="sw" style="background:#dc2626;height:8px;border-radius:50%;width:8px"></span>إشارة
· المنطقة الرمادية = فترة المرجع</div>

<h2>4. المعايرة العادلة</h2>
{cal_html or '<p>المعايرة غير مفعلة: المقارنة بين الطرق غير عادلة.</p>'}

<h2>5. نتائج الطرق</h2>
<p><b>EWMA</b>: متوسط يعطي وزنًا أكبر للأسابيع الأحدث (λ = {r['detectors']['ewma']['params']['lambda']}).</p>
<div class="chart">{ch_ewma}</div>
<p><b>CUSUM</b>: يجمع الانحرافات الصغيرة المتكررة حتى تتجاوز الحد h (k = {r['detectors']['cusum']['params']['k']}).</p>
<div class="chart">{ch_cusum}</div>
{('<p><b>الطريقة الهجينة</b>: تعمل EWMA وCUSUM معًا، وتُطلق إشارة عندما تتجاوز أيٌّ منهما حدها. الرسم يعرض كل طريقة كنسبة من حدها: فوق الخط الأحمر (1) = إشارة.</p><div class="chart">' + ch_h + '</div>') if ch_h else ''}

<h2>6. المقارنة</h2>
{truth_note}
{table(['الطريقة'] + [lbl for _, lbl in metric_keys], comp_rows)}
<h2>7. الإشارات المرصودة</h2>
{table(['الفترة', 'القيمة', 'EWMA', 'CUSUM', 'الهجينة'], sig_rows) if sig_rows else '<p>لا توجد إشارات.</p>'}

<h2>8. الإعدادات المستخدمة</h2>
{table(['الإعداد', 'القيمة'], [[e(k), e(v)] for k, v in _flatten(r['config'])])}
<h2>9. حدود هذا التحليل</h2>
<ul class="note"><li>الإشارة تغيّر إحصائي في المتوسط وليست تشخيصًا.</li>
<li>الحدود معايَرة على فترة المرجع فقط؛ إذا تغيّر نمط البيانات (مثل الموسمية) قد يتغيّر معدل الإنذار الكاذب.</li>
<li>لم تُطبق تعديلات منظمة الصحة العالمية للارتفاع والتدخين.</li>
<li>تمت كتابة البرنامج بمساعدة الذكاء الاصطناعي، وكل ذلك موثق في سجل استخدام الذكاء الاصطناعي.</li></ul>
</body></html>"""
    return doc.encode("utf-8")


EXPORTERS = {
    "csv": (to_csv, "text/csv; charset=utf-8", "csv"),
    "json": (to_json, "application/json", "json"),
    "xlsx": (to_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    "html": (to_html, "text/html; charset=utf-8", "html"),
}
