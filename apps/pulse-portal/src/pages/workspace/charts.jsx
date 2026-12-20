// PULSE X charts: plain SVG (no chart library) so every colour, line and label is
// under our control. Time runs left to right. Each chart has a hover tooltip.
import React, { useMemo, useRef, useState } from "react";
import { COLORS, METHOD, num, periodWord } from "./text.js";

const W = 960;
const PAD = { top: 26, right: 128, bottom: 34, left: 58 };

function niceTicks(lo, hi, count = 5) {
  const span = hi - lo || 1;
  const step0 = span / count;
  const mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0) || step0;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

const finite = (v) => v !== null && v !== undefined && Number.isFinite(v);

/**
 * Generic time chart.
 * layers: band {lo, hi} | line {key, color, width, dash, label} | hline {y, color, label, dash, strong}
 *         dots {key, when(row), color, label} | xrange {from, to, label} | vline {index, label}
 */
export function TimeChart({ rows, layers, height = 300, yLabel, digits = 2, tooltip, period = "W", ariaLabel }) {
  const svgRef = useRef(null);
  const [hover, setHover] = useState(null);
  const H = height;
  const n = rows.length;
  const iw = W - PAD.left - PAD.right;
  const ih = H - PAD.top - PAD.bottom;

  const [y0, y1] = useMemo(() => {
    const vals = [];
    for (const L of layers) {
      if (L.type === "line" || L.type === "dots") rows.forEach((r) => finite(r[L.key]) && vals.push(r[L.key]));
      if (L.type === "band") rows.forEach((r) => {
        const lo = typeof L.lo === "function" ? L.lo(r) : r[L.lo];
        const hi = typeof L.hi === "function" ? L.hi(r) : r[L.hi];
        if (finite(lo)) vals.push(lo);
        if (finite(hi)) vals.push(hi);
      });
      if (L.type === "hline" && finite(L.y)) vals.push(L.y);
    }
    if (!vals.length) return [0, 1];
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = (hi - lo || Math.abs(hi) || 1) * 0.08;
    return [lo - pad, hi + pad];
  }, [rows, layers]);

  const x = (i) => PAD.left + (n <= 1 ? iw / 2 : (i / (n - 1)) * iw);
  const y = (v) => PAD.top + ih - ((v - y0) / (y1 - y0 || 1)) * ih;
  const ticks = niceTicks(y0, y1, 5);
  const step = ticks.length > 1 ? ticks[1] - ticks[0] : 1;
  const tickDigits = Math.min(3, (String(+step.toFixed(6)).split(".")[1] || "").length);
  const xTickEvery = Math.max(1, Math.ceil(n / 9));

  function path(key) {
    let d = "", pen = false;
    rows.forEach((r, i) => {
      const v = r[key];
      if (finite(v)) { d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`; pen = true; }
      else pen = false;
    });
    return d;
  }

  function bandPath(L) {
    const get = (r, k) => (typeof k === "function" ? k(r) : r[k]);
    const segs = [];
    let cur = [];
    rows.forEach((r, i) => {
      const lo = get(r, L.lo), hi = get(r, L.hi);
      if (finite(lo) && finite(hi)) cur.push([i, lo, hi]);
      else if (cur.length) { segs.push(cur); cur = []; }
    });
    if (cur.length) segs.push(cur);
    return segs.map((s) => {
      const top = s.map(([i, , hi]) => `${x(i).toFixed(1)},${y(hi).toFixed(1)}`);
      const bot = s.slice().reverse().map(([i, lo]) => `${x(i).toFixed(1)},${y(lo).toFixed(1)}`);
      return `M${top.join("L")}L${bot.join("L")}Z`;
    }).join("");
  }

  function onMove(e) {
    const svg = svgRef.current;
    if (!svg || !n) return;
    const rect = svg.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    const i = Math.round(((px - PAD.left) / iw) * (n - 1));
    setHover(i >= 0 && i < n ? i : null);
  }

  // Direct labels for horizontal lines sit outside the plot on the right; nudge apart.
  const hlabels = layers.filter((L) => L.type === "hline" && L.label && finite(L.y))
    .map((L) => ({ ...L, ly: y(L.y) })).sort((a, b) => a.ly - b.ly);
  for (let i = 1; i < hlabels.length; i++) {
    if (hlabels[i].ly - hlabels[i - 1].ly < 15) hlabels[i].ly = hlabels[i - 1].ly + 15;
  }

  const tipRow = hover !== null ? rows[hover] : null;
  const tipLeft = hover !== null ? (x(hover) / W) * 100 : 0;

  return (
    <div className="pxChart">
      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={ariaLabel}
        onMouseMove={onMove} onMouseLeave={() => setHover(null)} direction="ltr">
        {/* reference period / ranges */}
        {layers.filter((L) => L.type === "xrange" && L.from !== null && L.from !== undefined).map((L, j) => {
          const xa = x(L.from) - (n > 1 ? iw / (n - 1) / 2 : 0);
          const xb = x(L.to) + (n > 1 ? iw / (n - 1) / 2 : 0);
          const a = Math.max(PAD.left, xa), b = Math.min(PAD.left + iw, xb);
          return (
            <g key={`xr${j}`}>
              <rect x={a} y={PAD.top} width={Math.max(0, b - a)} height={ih} fill={L.color || COLORS.reference} />
              <path d={`M${a + 1},${PAD.top - 2}v-5H${b - 1}v5`} fill="none" stroke="#94a3b8" strokeWidth="1.5" />
              {L.label && <text x={(a + b) / 2} y={PAD.top - 9} textAnchor="middle" className="pxRangeLabel">{L.label}</text>}
            </g>
          );
        })}
        {/* grid */}
        {ticks.map((t) => (
          <g key={`t${t}`}>
            <line x1={PAD.left} x2={PAD.left + iw} y1={y(t)} y2={y(t)} stroke="#e2e8f0" strokeWidth="1" />
            <text x={PAD.left - 8} y={y(t) + 4} textAnchor="end" className="pxTick">{num(t, tickDigits)}</text>
          </g>
        ))}
        {rows.map((r, i) => (i % xTickEvery === 0 ? (
          <text key={`x${i}`} x={x(i)} y={H - 12} textAnchor="middle" className="pxTick">{r.period}</text>
        ) : null))}
        <line x1={PAD.left} x2={PAD.left + iw} y1={PAD.top + ih} y2={PAD.top + ih} stroke="#94a3b8" />
        {yLabel && <text x={14} y={PAD.top + ih / 2} transform={`rotate(-90 14 ${PAD.top + ih / 2})`} textAnchor="middle" className="pxAxisLabel">{yLabel}</text>}

        {layers.filter((L) => L.type === "band").map((L, j) => (
          <path key={`b${j}`} d={bandPath(L)} fill={L.color || COLORS.band} stroke="none" />
        ))}
        {layers.filter((L) => L.type === "hline" && finite(L.y)).map((L, j) => (
          <line key={`h${j}`} x1={PAD.left} x2={PAD.left + iw} y1={y(L.y)} y2={y(L.y)}
            stroke={L.color} strokeWidth={L.strong ? 2.5 : 1.5} strokeDasharray={L.dash || "none"} />
        ))}
        {layers.filter((L) => L.type === "vline" && L.index !== null && L.index !== undefined).map((L, j) => (
          <g key={`v${j}`}>
            <line x1={x(L.index)} x2={x(L.index)} y1={PAD.top} y2={PAD.top + ih} stroke="#475569" strokeWidth="1.5" strokeDasharray="3 3" />
            {L.label && <text x={x(L.index) + 4} y={PAD.top + 12} className="pxVLabel">{L.label}</text>}
          </g>
        ))}
        {layers.filter((L) => L.type === "line").map((L) => (
          <path key={`l${L.key}`} d={path(L.key)} fill="none" stroke={L.color} strokeWidth={L.width || 2}
            strokeDasharray={L.dash || "none"} strokeLinejoin="round" strokeLinecap="round" />
        ))}
        {layers.filter((L) => L.type === "missing").map((L, j) => rows.map((r, i) => (L.when(r) ? (
          <rect key={`m${j}-${i}`} x={x(i) - 3} y={PAD.top + ih - 8} width="6" height="8" fill="#cbd5e1" />
        ) : null)))}
        {layers.filter((L) => L.type === "dots").map((L) => rows.map((r, i) => (L.when(r) && finite(r[L.key]) ? (
          <circle key={`d${L.key}${i}`} cx={x(i)} cy={y(r[L.key])} r="6" fill={L.color} stroke="#fff" strokeWidth="2" />
        ) : null)))}
        {hlabels.map((L, j) => (
          <text key={`hl${j}`} x={PAD.left + iw + 8} y={L.ly + 4} className={`pxHLabel${L.strong ? " strong" : ""}${L.labelColor ? " base" : ""}`}>
            {L.label}
          </text>
        ))}
        {hover !== null && (
          <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + ih} stroke="#94a3b8" strokeWidth="1" />
        )}
        <rect x={PAD.left} y={PAD.top} width={iw} height={ih} fill="transparent" />
      </svg>
      {tipRow && tooltip && (
        <div className="pxTip" style={{ left: `${Math.min(Math.max(tipLeft, 12), 78)}%` }}>
          <div className="pxTipTitle">{periodWord(period)} <span dir="ltr">{tipRow.period}</span></div>
          {tooltip(tipRow).filter(Boolean).map(([label, value, color], k) => (
            <div className="pxTipRow" key={k}>
              {color ? <span className="pxKey" style={{ background: color }} /> : <span className="pxKey none" />}
              <span>{label}</span>
              <b>{value}</b>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function Legend({ items }) {
  return (
    <div className="pxLegend">
      {items.map((it) => (
        <span className="pxLegendItem" key={it.label}>
          {it.kind === "band" && <span className="pxLgBand" style={{ background: it.color }} />}
          {it.kind === "range" && <span className="pxLgBand" style={{ background: it.color, outline: "1px solid #cbd5e1" }} />}
          {it.kind === "dot" && <span className="pxLgDot" style={{ background: it.color }} />}
          {(!it.kind || it.kind === "line") && <span className="pxLgLine" style={{ borderTopColor: it.color, borderTopStyle: it.dash ? "dashed" : "solid", borderTopWidth: it.strong ? 3 : 2 }} />}
          {it.label}
        </span>
      ))}
    </div>
  );
}

const alarmKey = { ewma: "ewma_alarm", cusum: "cusum_alarm", hybrid: "hybrid_alarm" };

function rangeOf(series, phase) {
  let from = null, to = null;
  series.forEach((r, i) => { if (r.phase === phase) { if (from === null) from = i; to = i; } });
  return [from, to];
}

function onsetIndex(result) {
  const c = (result.comparison || []).find((m) => m.onset_index !== null && m.onset_index !== undefined);
  if (!c) return null;
  const firstMon = result.series.findIndex((r) => r.phase === "monitoring");
  return firstMon < 0 ? null : firstMon + c.onset_index;
}

/** The main chart: weekly mean Hb against the baseline and its usual range. */
export function BaselineChart({ result, method = "hybrid" }) {
  const s = result.series;
  const unit = result.unit;
  const period = result.config.period;
  const mu = result.baseline.mean;
  const [rf, rt] = rangeOf(s, "calibration");
  const onset = onsetIndex(result);
  const ak = alarmKey[method];
  const layers = [
    { type: "xrange", from: rf, to: rt, label: "فترة المرجع" },
    { type: "band", lo: "usual_low", hi: "usual_high", color: COLORS.band },
    { type: "hline", y: mu, color: COLORS.baseline, strong: true, label: `خط الأساس ${num(mu, 2)}`, labelColor: COLORS.baseline },
    { type: "line", key: "value", color: COLORS.value, width: 2 },
    { type: "missing", when: (r) => r.missing },
    { type: "dots", key: "value", when: (r) => r[ak], color: COLORS.signal },
  ];
  if (onset !== null) layers.push({ type: "vline", index: onset, label: "بداية التغيّر المعروف" });
  return (
    <>
      <Legend items={[
        { label: `متوسط Hb في كل ${periodWord(period)}`, color: COLORS.value },
        { label: "خط الأساس (المتوسط المعتاد)", color: COLORS.baseline, strong: true },
        { label: "المدى المعتاد", color: COLORS.band, kind: "band" },
        { label: "فترة المرجع", color: COLORS.reference, kind: "range" },
        { label: `إشارة (${METHOD[method].name})`, color: COLORS.signal, kind: "dot" },
      ]} />
      <TimeChart rows={s} layers={layers} height={340} yLabel={`Hb (${unit})`} period={period}
        ariaLabel="متوسط الهيموغلوبين مقارنة بخط الأساس"
        tooltip={(r) => [
          ["المتوسط", r.missing ? "لا توجد بيانات كافية" : `${num(r.value)} ${unit}`, COLORS.value],
          ["خط الأساس", `${num(mu)} ${unit}`, COLORS.baseline],
          !r.missing && ["الفرق عن الأساس", `${r.value - mu >= 0 ? "+" : ""}${num(r.value - mu)} ${unit}`, null],
          r.n !== null && r.n !== undefined && ["عدد الفحوص", num(r.n, 0), null],
          ["الفترة", r.phase === "calibration" ? "فترة المرجع" : "مراقبة", null],
          r[ak] && ["إشارة", METHOD[method].name, COLORS.signal],
        ]} />
    </>
  );
}

/** Overview of the raw weekly means (before any method). */
export function TrendChart({ rows, unit, period }) {
  return (
    <TimeChart rows={rows.map((r) => ({ ...r, value: r.mean }))} height={240} yLabel={`Hb (${unit})`} period={period}
      layers={[{ type: "line", key: "value", color: COLORS.value, width: 2 }, { type: "missing", when: (r) => r.mean === null }]}
      ariaLabel="متوسط الهيموغلوبين عبر الزمن"
      tooltip={(r) => [["المتوسط", r.mean === null ? "لا توجد بيانات" : `${num(r.mean)} ${unit}`, COLORS.value], ["عدد الفحوص", num(r.n, 0), null]]} />
  );
}

function monitoringRows(result) {
  return result.series.filter((r) => r.phase === "monitoring");
}

export function EwmaChart({ result }) {
  const rows = monitoringRows(result);
  const unit = result.unit;
  const mu = result.baseline.mean;
  return (
    <>
      <Legend items={[
        { label: "قيمة EWMA", color: COLORS.ewma },
        { label: "حدود الإنذار", color: COLORS.limit, dash: true },
        { label: "خط الأساس", color: COLORS.baseline },
        { label: "إشارة", color: COLORS.signal, kind: "dot" },
      ]} />
      <TimeChart rows={rows} height={260} yLabel={`Hb (${unit})`} period={result.config.period}
        ariaLabel="مخطط EWMA"
        layers={[
          { type: "hline", y: mu, color: COLORS.baseline, label: "خط الأساس", labelColor: COLORS.baseline },
          { type: "line", key: "ewma_ucl", color: COLORS.limit, width: 1.5, dash: "6 4" },
          { type: "line", key: "ewma_lcl", color: COLORS.limit, width: 1.5, dash: "6 4" },
          { type: "line", key: "ewma", color: COLORS.ewma, width: 2.5 },
          { type: "dots", key: "ewma", when: (r) => r.ewma_alarm, color: COLORS.signal },
        ]}
        tooltip={(r) => [
          ["EWMA", `${num(r.ewma)} ${unit}`, COLORS.ewma],
          ["الحد الأدنى / الأعلى", `${num(r.ewma_lcl)} / ${num(r.ewma_ucl)}`, COLORS.limit],
          r.ewma_alarm && ["إشارة", "نعم", COLORS.signal],
        ]} />
    </>
  );
}

export function CusumChart({ result }) {
  const rows = monitoringRows(result);
  const h = result.detectors.cusum.params.h;
  return (
    <>
      <Legend items={[
        { label: "تراكم الارتفاع C⁺", color: COLORS.cusumPlus },
        { label: "تراكم الانخفاض C⁻", color: COLORS.cusumMinus },
        { label: "حد الإنذار h", color: COLORS.limit, dash: true },
        { label: "إشارة", color: COLORS.signal, kind: "dot" },
      ]} />
      <TimeChart rows={rows.map((r) => ({ ...r, cmax: finite(r.cusum_plus) ? Math.max(r.cusum_plus, r.cusum_minus) : null }))}
        height={260} yLabel="مجموع تراكمي (بوحدات الانحراف المعياري)" period={result.config.period}
        ariaLabel="مخطط CUSUM"
        layers={[
          { type: "hline", y: 0, color: "#cbd5e1" },
          { type: "hline", y: h, color: COLORS.limit, dash: "6 4", label: `h = ${num(h)}` },
          { type: "line", key: "cusum_plus", color: COLORS.cusumPlus, width: 2 },
          { type: "line", key: "cusum_minus", color: COLORS.cusumMinus, width: 2 },
          { type: "dots", key: "cmax", when: (r) => r.cusum_alarm, color: COLORS.signal },
        ]}
        tooltip={(r) => [
          ["C⁺ (ارتفاع)", num(r.cusum_plus), COLORS.cusumPlus],
          ["C⁻ (انخفاض)", num(r.cusum_minus), COLORS.cusumMinus],
          ["الحد h", num(h), COLORS.limit],
          r.cusum_alarm && ["إشارة", "نعم", COLORS.signal],
        ]} />
    </>
  );
}

export function HybridChart({ result }) {
  const rows = monitoringRows(result).map((r) => ({
    ...r,
    rmax: finite(r.hybrid_ewma_ratio) ? Math.max(r.hybrid_ewma_ratio, r.hybrid_cusum_ratio) : null,
  }));
  const src = { ewma: "EWMA", cusum: "CUSUM", both: "كلتاهما" };
  return (
    <>
      <Legend items={[
        { label: "جزء EWMA ÷ حده", color: COLORS.hybridE },
        { label: "جزء CUSUM ÷ حده", color: COLORS.hybridC },
        { label: "الحد = 1", color: COLORS.limit, dash: true },
        { label: "إشارة", color: COLORS.signal, kind: "dot" },
      ]} />
      <TimeChart rows={rows} height={260} yLabel="النسبة إلى الحد" period={result.config.period}
        ariaLabel="مخطط الطريقة الهجينة"
        layers={[
          { type: "hline", y: 1, color: COLORS.limit, dash: "6 4", label: "الحد = 1" },
          { type: "line", key: "hybrid_ewma_ratio", color: COLORS.hybridE, width: 2 },
          { type: "line", key: "hybrid_cusum_ratio", color: COLORS.hybridC, width: 2 },
          { type: "dots", key: "rmax", when: (r) => r.hybrid_alarm, color: COLORS.signal },
        ]}
        tooltip={(r) => [
          ["EWMA ÷ حده", num(r.hybrid_ewma_ratio), COLORS.hybridE],
          ["CUSUM ÷ حده", num(r.hybrid_cusum_ratio), COLORS.hybridC],
          r.hybrid_alarm && ["إشارة من", src[r.hybrid_source] || "—", COLORS.signal],
        ]} />
    </>
  );
}

/** Horizontal bars for the age distribution (one hue: magnitude). */
export function AgeBars({ rows }) {
  const max = Math.max(1, ...rows.map((r) => r.n));
  return (
    <div className="pxBars">
      {rows.map((r) => (
        <div className="pxBarRow" key={r.group} title={`${r.label_ar}: ${r.n}`}>
          <span className="pxBarLabel">{r.label_ar}</span>
          <span className="pxBarTrack"><span className="pxBarFill" style={{ width: `${(r.n / max) * 100}%` }} /></span>
          <span className="pxBarVal">{r.n.toLocaleString("en")} <small>({(r.share * 100).toFixed(1)}%)</small></span>
        </div>
      ))}
    </div>
  );
}

/** One row per method; red cells are signals, hatched cells have no usable data. */
export function AlarmTimeline({ result }) {
  const rows = monitoringRows(result);
  return (
    <div className="pxTimeline">
      {["ewma", "cusum", "hybrid"].map((m) => (
        <div className="pxTlRow" key={m}>
          <span className="pxTlName">{METHOD[m].name}</span>
          <span className="pxTlCells" dir="ltr">
            {rows.map((r) => (
              <span key={r.period} title={`${r.period}${r[alarmKey[m]] ? " — إشارة" : ""}${r.missing ? " — لا توجد بيانات كافية" : ""}`}
                className={`pxTlCell${r[alarmKey[m]] ? " on" : ""}${r.missing ? " miss" : ""}${r.truth === 1 ? " truth" : ""}`} />
            ))}
          </span>
        </div>
      ))}
    </div>
  );
}
