"""Result export: CSV, JSON, Excel and a self-contained bilingual HTML report.

All exporters take the dictionary returned by pipeline.run_analysis and never
recompute anything, so exported numbers are identical to the on-screen numbers.
"""
from __future__ import annotations

import html
import io
import json

import pandas as pd

SERIES_COLUMNS = [
    "period", "period_start", "phase", "value", "original_value", "n", "n_rows", "missing",
    "has_outlier", "truth", "z", "baseline_mean", "ewma", "ewma_ucl", "ewma_lcl", "ewma_z",
    "ewma_limit_z", "ewma_alarm", "cusum_plus", "cusum_minus", "cusum_h", "cusum_alarm",
    "hybrid_alarm",
]
METRIC_COLUMNS = [
    "detector", "experimental", "n_observed", "n_alarms", "first_alarm_period", "alarm_share",
    "onset_period", "detected", "detection_delay", "false_alarms_before_onset",
    "sensitivity", "precision", "false_alarm_rate", "tp", "fp", "fn", "tn", "runtime_ms",
]


def series_frame(result: dict) -> pd.DataFrame:
    return pd.DataFrame(result["series"]).reindex(columns=SERIES_COLUMNS)


def comparison_frame(result: dict) -> pd.DataFrame:
    return pd.DataFrame(result["comparison"]).reindex(columns=METRIC_COLUMNS)


def to_csv(result: dict) -> bytes:
    header = (f"# PULSE engine {result['engine_version']} | indicator {result['indicator']} | "
              f"created {result['created_at']} | statistical signals only, not diagnoses\n")
    return (header + series_frame(result).to_csv(index=False)).encode("utf-8-sig")


def to_json(result: dict) -> bytes:
    return json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8")


def to_xlsx(result: dict) -> bytes:
    buf = io.BytesIO()
    cfg_rows = _flatten(result["config"])
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        series_frame(result).to_excel(xw, sheet_name="series", index=False)
        comparison_frame(result).to_excel(xw, sheet_name="comparison", index=False)
        pd.DataFrame(result["quality"]["checks"]).drop(columns=["label_ar"], errors="ignore") \
            .to_excel(xw, sheet_name="data_quality", index=False)
        pd.DataFrame(cfg_rows, columns=["setting", "value"]).to_excel(
            xw, sheet_name="settings", index=False)
        pd.DataFrame({"disclaimer": result["disclaimers"]["en"]}).to_excel(
            xw, sheet_name="disclaimers", index=False)
    return buf.getvalue()


def _flatten(d: dict, prefix: str = "") -> list[tuple[str, str]]:
    rows = []
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            rows += _flatten(v, key + ".")
        else:
            rows.append((key, "" if v is None else str(v)))
    return rows


# ---------------------------------------------------------------- HTML report
def _fmt(v, digits=3):
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "yes / نعم" if v else "no / لا"
    if isinstance(v, float):
        return f"{v:.{digits}g}" if abs(v) < 1e-3 or abs(v) >= 1e5 else f"{v:.{digits}f}"
    return html.escape(str(v))


def _svg_chart(rows: list[dict], series: list[tuple[str, str, str]],
               alarm_key: str | None, title: str, width=900, height=260,
               alarm_y=None) -> str:
    """Minimal line chart. series = [(key, colour, dash)]; gaps where value is None."""
    pad_l, pad_r, pad_t, pad_b = 56, 12, 28, 30
    vals = [r[k] for r in rows for k, _, _ in series if r.get(k) is not None]
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    if hi == lo:
        hi, lo = hi + 1, lo - 1
    span = hi - lo
    lo, hi = lo - 0.05 * span, hi + 0.05 * span
    n = len(rows)
    X = lambda i: pad_l + (width - pad_l - pad_r) * (i / max(n - 1, 1))  # noqa: E731
    Y = lambda v: pad_t + (height - pad_t - pad_b) * (1 - (v - lo) / (hi - lo))  # noqa: E731
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
             f'aria-label="{html.escape(title)}" xmlns="http://www.w3.org/2000/svg">',
             f'<text x="{pad_l}" y="16" font-size="13" fill="#0f172a">{html.escape(title)}</text>']
    for frac in (0, 0.25, 0.5, 0.75, 1):
        v = lo + frac * (hi - lo)
        parts.append(f'<line x1="{pad_l}" x2="{width - pad_r}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" '
                     f'stroke="#e5e7eb"/><text x="{pad_l - 6}" y="{Y(v) + 4:.1f}" font-size="10" '
                     f'text-anchor="end" fill="#475569">{v:.3g}</text>')
    cal = [i for i, r in enumerate(rows) if r["phase"] == "calibration"]
    if cal:  # shaded = calibration window (same convention as the portal)
        parts.append(f'<rect x="{X(cal[0]):.1f}" y="{pad_t}" width="{X(cal[-1]) - X(cal[0]):.1f}" '
                     f'height="{height - pad_t - pad_b}" fill="#2563eb" opacity="0.06"/>')
    for k, colour, dash in series:
        seg, path = [], []
        for i, r in enumerate(rows):
            v = r.get(k)
            if v is None:
                if seg:
                    path.append(seg)
                seg = []
            else:
                seg.append(f"{X(i):.1f},{Y(v):.1f}")
        if seg:
            path.append(seg)
        for s in path:
            if len(s) == 1:
                x, y = s[0].split(",")
                parts.append(f'<circle cx="{x}" cy="{y}" r="2" fill="{colour}"/>')
            else:
                parts.append(f'<polyline fill="none" stroke="{colour}" stroke-width="1.6" '
                             f'stroke-dasharray="{dash}" points="{" ".join(s)}"/>')
    if alarm_key:
        ref = series[0][0]
        alarm_y = alarm_y or (lambda r: r.get(ref))
        for i, r in enumerate(rows):
            if r.get(alarm_key) and alarm_y(r) is not None:
                parts.append(f'<circle cx="{X(i):.1f}" cy="{Y(alarm_y(r)):.1f}" r="4" fill="none" '
                             f'stroke="#b91c1c" stroke-width="2"/>')
    step = max(1, n // 8)
    for i in range(0, n, step):
        parts.append(f'<text x="{X(i):.1f}" y="{height - 10}" font-size="10" text-anchor="middle" '
                     f'fill="#475569">{html.escape(rows[i]["period"])}</text>')
    parts.append("</svg>")
    return "".join(parts)


def to_html(result: dict) -> bytes:
    r = result
    rows = r["series"]
    base, desc, q = r["baseline"], r["descriptive"], r["quality"]
    e = lambda s: html.escape(str(s))  # noqa: E731

    def h2(en, ar):
        return f'<h2>{e(en)} <span class="ar" dir="rtl">{e(ar)}</span></h2>'

    def table(headers, body):
        th = "".join(f"<th>{x}</th>" for x in headers)
        tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in body)
        return f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"

    chart1 = _svg_chart(rows, [("value", "#334155", ""), ("baseline_mean", "#94a3b8", "5 4"),
                               ("ewma", "#257de0", ""), ("ewma_ucl", "#f47230", "6 4"),
                               ("ewma_lcl", "#f47230", "6 4")], "ewma_alarm",
                        "Observed (dark), baseline mean (grey dashed), EWMA (blue), EWMA limits "
                        "(orange dashed); red rings = EWMA alarms; shaded = calibration window")
    chart2 = _svg_chart(rows, [("cusum_plus", "#257de0", ""), ("cusum_minus", "#f47230", ""),
                               ("cusum_h", "#475569", "6 4")], "cusum_alarm",
                        "CUSUM C+ (blue), C- (orange), decision interval h (grey dashed), "
                        "SD units; red rings = CUSUM alarms",
                        alarm_y=lambda x: max(x.get("cusum_plus") or 0, x.get("cusum_minus") or 0))
    alarms_cols = [("ewma_alarm", "EWMA"), ("cusum_alarm", "CUSUM"),
                   ("hybrid_alarm", "Hybrid OR")]
    alarm_rows = [[e(x["period"]), _fmt(x["value"]), _fmt(x["truth"])] +
                  ["●" if x[k] else "" for k, _ in alarms_cols]
                  for x in rows if any(x[k] for k, _ in alarms_cols)]
    metric_keys = [("n_alarms", "Alarms"), ("first_alarm_period", "First alarm"),
                   ("detection_delay", "Delay (periods)"),
                   ("false_alarms_before_onset", "False alarms before onset"),
                   ("sensitivity", "Sensitivity"), ("precision", "Precision"),
                   ("false_alarm_rate", "False alarm rate"), ("runtime_ms", "Runtime (ms)")]
    comp_rows = [[e(c["label_en"])] + [_fmt(c.get(k)) for k, _ in metric_keys]
                 for c in r["comparison"]]
    src = r.get("source") or {}
    synthetic_note = ""
    if r.get("truth_source"):
        synthetic_note = ('<p class="warn">Ground truth source: <b>' + e(r["truth_source"]) +
                          '</b>. Metrics are only meaningful for synthetic data with a known '
                          'shift. They are single-run numbers, not statistical estimates.</p>')
    cfg_rows = [[e(k), e(v)] for k, v in _flatten(r["config"])]
    quality_rows = [[e(c["label_en"]) + f'<br><span class="ar" dir="rtl">{e(c["label_ar"])}</span>',
                     str(c["count"]), e(c["severity"]),
                     e(", ".join(map(str, c["example_rows"]))), e(c.get("note") or "")]
                    for c in q["checks"]]
    d_keys = ["n_periods", "n_observed", "n_missing", "mean", "sd", "min", "median", "max",
              "total_sample_size"]
    desc_rows = [[k] + [_fmt(desc[p].get(k)) for p in ("overall", "calibration", "monitoring")]
                 for k in d_keys]
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>PULSE report – {e(r['indicator'])}</title>
<style>
body{{font-family:system-ui,"Segoe UI","Noto Sans Arabic",Arial,sans-serif;color:#0f172a;
max-width:980px;margin:24px auto;padding:0 16px;line-height:1.45}}
h1{{font-size:22px;margin-bottom:4px}} h2{{font-size:17px;margin-top:28px;border-bottom:1px solid #e5e7eb;
padding-bottom:4px}} .ar{{color:#475569;font-weight:400;margin-inline-start:8px}}
table{{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0}}
th,td{{border:1px solid #e5e7eb;padding:4px 6px;text-align:start;vertical-align:top}}
th{{background:#f3f4f6}} .warn{{background:#fef9c3;border:1px solid #fde68a;padding:8px 10px;border-radius:6px}}
.box{{background:#f8fafc;border:1px solid #e5e7eb;padding:8px 12px;border-radius:6px;font-size:13px}}
@media print{{h2{{break-after:avoid}} svg{{break-inside:avoid}}}}
</style></head><body>
<h1>PULSE Prototype v0.1 — Analysis report <span class="ar" dir="rtl">تقرير التحليل</span></h1>
<div class="box">Indicator / المؤشر: <b>{e(r['indicator'])}</b> &nbsp;·&nbsp; File / الملف:
{e(src.get('filename', '—'))} &nbsp;·&nbsp; SHA-256: <code>{e(str(src.get('sha256', '—'))[:16])}…</code><br>
Engine / المحرك: {e(r['engine_version'])} &nbsp;·&nbsp; Created / تاريخ الإنشاء: {e(r['created_at'])}
&nbsp;·&nbsp; Period / الفترة: {'weekly / أسبوعي' if r['config']['period'] == 'W' else 'monthly / شهري'}</div>
<div class="warn"><b>Important / تنبيه مهم</b><ul>
{''.join(f'<li>{e(a)}<br><span dir="rtl">{e(b)}</span></li>' for a, b in zip(r['disclaimers']['en'], r['disclaimers']['ar']))}
</ul></div>
{h2('1. Data quality', 'جودة البيانات')}
<p>Rows: {q['n_rows']} · usable: {q['n_usable_rows']} · excluded: {q['n_excluded_rows']}</p>
{table(['Check', 'Count', 'Severity', 'Example rows', 'Note'], quality_rows)}
{''.join(f'<p class="warn">{e(w)}</p>' for w in r['warnings'])}
{h2('2. Baseline (calibration window)', 'خط الأساس (فترة المعايرة)')}
<p>Calibration / المعايرة: {e(base['calibration_start'])} → {e(base['calibration_end'])}
({base['n_observed']} observed, {base['n_missing']} missing periods) · Monitoring / المراقبة:
{e(base['monitoring_start'])} → {e(base['monitoring_end'])} ({base['n_monitoring_periods']} periods)<br>
Baseline mean μ₀ = <b>{_fmt(base['mean'], 4)}</b>, baseline SD σ₀ = <b>{_fmt(base['sd'], 4)}</b>
(method: {e(base['method'])}). Detectors run on monitoring periods only.</p>
{h2('3. Descriptive statistics', 'الإحصاءات الوصفية')}
{table(['Statistic', 'Overall', 'Calibration', 'Monitoring'], desc_rows)}
{h2('4. Detector charts', 'رسوم الكواشف')}
{chart1}{chart2}
{h2('5. Detector comparison', 'مقارنة الكواشف')}
{synthetic_note}
{table(['Detector'] + [lbl for _, lbl in metric_keys], comp_rows)}
<p style="font-size:12px;color:#475569">Hybrid OR is experimental: it alarms when EWMA or CUSUM
alarms, using their uncalibrated limits, so its false-alarm rate is expected to be higher than
either detector alone. Equal-false-alarm calibration is part of the research protocol, not v0.1.</p>
{h2('6. Alarm periods', 'فترات الإنذار')}
{table(['Period', 'Value', 'Truth'] + [lbl for _, lbl in alarms_cols], alarm_rows) if alarm_rows else '<p>No alarms / لا توجد إنذارات</p>'}
{h2('7. Settings used (provisional defaults unless changed)', 'الإعدادات المستخدمة (افتراضات مؤقتة ما لم تُغيَّر)')}
{table(['Setting', 'Value'], cfg_rows)}
<p style="font-size:12px;color:#475569">Missing periods are skipped with detector state kept;
nothing is imputed. Delays are counted in calendar periods.</p>
</body></html>"""
    return doc.encode("utf-8")


EXPORTERS = {
    "csv": (to_csv, "text/csv; charset=utf-8", "csv"),
    "json": (to_json, "application/json", "json"),
    "xlsx": (to_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    "html": (to_html, "text/html; charset=utf-8", "html"),
}
