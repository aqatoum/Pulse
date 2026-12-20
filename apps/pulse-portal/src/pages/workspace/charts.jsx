// Charts for the analysis workspace (Recharts, already a portal dependency).
// One y-axis per chart: EWMA is on the data scale, CUSUM on the standardised scale (separate chart).
import React, { useMemo } from "react";
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Scatter,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceArea,
  ReferenceLine,
} from "recharts";

export const COLORS = {
  observed: "#334155",
  baseline: "#94a3b8",
  ewma: "#257de0",
  limits: "#f47230",
  alarm: "#ec4647",
  cplus: "#257de0",
  cminus: "#f47230",
  h: "#475569",
  hybrid: "#00b894",
  truth: "#64748b",
};
export const DETECTOR_COLORS = { ewma: COLORS.ewma, cusum: COLORS.limits, hybrid_or: COLORS.hybrid };

export const fmt = (v, d = 3) => {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  if (typeof v === "boolean") return v ? "✓" : "✗";
  if (typeof v !== "number") return String(v);
  if (Math.abs(v) >= 1000) return v.toFixed(0);
  return Number(v.toFixed(d)).toString();
};

const ALARM_KEY = { ewma: "ewma_alarm", cusum: "cusum_alarm", hybrid_or: "hybrid_alarm" };

function calibrationRange(series) {
  const cal = series.filter((r) => r.phase === "calibration");
  return cal.length ? [cal[0].period, cal[cal.length - 1].period] : null;
}

function onsetPeriod(series) {
  const first = series.find((r) => r.truth === 1);
  return first ? first.period : null;
}

const tick = { fontSize: 11, fill: "#475569" };

// HTML legend (theme.css overrides Recharts legend icons, so draw our own).
function SeriesLegend({ items }) {
  return (
    <div className="wsLegend">
      {items.map((it) => (
        <span key={it.label} className="wsLegendItem">
          {it.kind === "dot" ? (
            <span className="wsLegendDot" style={{ background: it.color }} />
          ) : (
            <svg width="22" height="8" aria-hidden="true">
              <line x1="0" y1="4" x2="22" y2="4" stroke={it.color} strokeWidth="2" strokeDasharray={it.dash || ""} />
            </svg>
          )}
          {it.label}
        </span>
      ))}
    </div>
  );
}

function TooltipBox({ active, payload, label, t }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <div className="wsTooltip">
      <div className="wsTooltipTitle">{label}</div>
      {row.missing && <div className="wsMuted">{t.missing}</div>}
      {payload
        .filter((p) => p.value !== null && p.value !== undefined && !["alarmY", "period"].includes(p.dataKey))
        .map((p) => (
          <div key={p.dataKey} className="wsTooltipRow">
            <span className="wsSwatch" style={{ background: p.color }} />
            <span>{p.name}</span>
            <b>{fmt(p.value, 4)}</b>
          </div>
        ))}
      {row.alarmY !== null && row.alarmY !== undefined && (
        <div className="wsTooltipRow wsAlarmText">● {t.sAlarm}</div>
      )}
      {row.n !== null && row.n !== undefined && <div className="wsMuted">n = {fmt(row.n, 0)}</div>}
    </div>
  );
}

export function EwmaChart({ result, t, detector = "ewma" }) {
  const series = result.series;
  const alarmKey = ALARM_KEY[detector] || "ewma_alarm";
  const data = useMemo(
    () => series.map((r) => ({ ...r, alarmY: r[alarmKey] && r.value !== null ? r.value : null })),
    [series, alarmKey]
  );
  const cal = calibrationRange(series);
  const onset = onsetPeriod(series);
  return (
    <div className="wsChart" dir="ltr">
      <ResponsiveContainer width="100%" height={340}>
        <ComposedChart data={data} margin={{ top: 10, right: 16, bottom: 4, left: 4 }}>
          <CartesianGrid stroke="rgba(15,23,42,0.08)" vertical={false} />
          <XAxis dataKey="period" tick={tick} minTickGap={24} />
          <YAxis tick={tick} domain={["auto", "auto"]} width={56} tickFormatter={(v) => fmt(v, 2)} />
          {cal && <ReferenceArea x1={cal[0]} x2={cal[1]} fill="#2563eb" fillOpacity={0.06} />}
          {onset && (
            <ReferenceLine x={onset} stroke={COLORS.truth} strokeDasharray="2 3"
              label={{ value: t.sTruth, position: "insideTopRight", fontSize: 11, fill: "#475569" }} />
          )}
          <Tooltip content={<TooltipBox t={t} />} />
          <Line className="wsL-obs" dataKey="value" name={t.sObserved} stroke={COLORS.observed} strokeWidth={1.5}
            dot={{ r: 2 }} connectNulls={false} isAnimationActive={false} />
          <Line className="wsL-base" dataKey="baseline_mean" name={t.sBaseline} stroke={COLORS.baseline} strokeWidth={1.5}
            strokeDasharray="5 4" dot={false} isAnimationActive={false} />
          <Line className="wsL-ewma" dataKey="ewma" name={t.sEwma} stroke={COLORS.ewma} strokeWidth={2} dot={false}
            connectNulls={false} isAnimationActive={false} />
          <Line className="wsL-lim" dataKey="ewma_ucl" name={t.sLimits} stroke={COLORS.limits} strokeWidth={1.5}
            strokeDasharray="6 4" dot={false} connectNulls={false} isAnimationActive={false} />
          <Line className="wsL-lim" dataKey="ewma_lcl" name={t.sLimits} legendType="none" stroke={COLORS.limits}
            strokeWidth={1.5} strokeDasharray="6 4" dot={false} connectNulls={false}
            isAnimationActive={false} />
          <Scatter dataKey="alarmY" name={`${t.sAlarm} (${detector.replace("_or", " OR").toUpperCase()})`}
            fill={COLORS.alarm} shape="circle" isAnimationActive={false} />
        </ComposedChart>
      </ResponsiveContainer>
      <SeriesLegend items={[
        { label: t.sObserved, color: COLORS.observed },
        { label: t.sBaseline, color: COLORS.baseline, dash: "5 4" },
        { label: t.sEwma, color: COLORS.ewma },
        { label: t.sLimits, color: COLORS.limits, dash: "6 4" },
        { label: `${t.sAlarm} (${detector === "hybrid_or" ? "Hybrid OR" : detector.toUpperCase()})`, color: COLORS.alarm, kind: "dot" },
        ...(onset ? [{ label: t.sTruth, color: COLORS.truth, dash: "2 3" }] : []),
      ]} />
      <div className="wsMuted wsSmall">{t.calShade}</div>
    </div>
  );
}

export function CusumChart({ result, t }) {
  const series = result.series;
  const data = useMemo(
    () => series.map((r) => ({ ...r, alarmY: r.cusum_alarm ? Math.max(r.cusum_plus ?? 0, r.cusum_minus ?? 0) : null })),
    [series]
  );
  const cal = calibrationRange(series);
  const onset = onsetPeriod(series);
  return (
    <div className="wsChart" dir="ltr">
      <ResponsiveContainer width="100%" height={280}>
        <ComposedChart data={data} margin={{ top: 10, right: 16, bottom: 4, left: 4 }}>
          <CartesianGrid stroke="rgba(15,23,42,0.08)" vertical={false} />
          <XAxis dataKey="period" tick={tick} minTickGap={24} />
          <YAxis tick={tick} width={56} tickFormatter={(v) => fmt(v, 1)} />
          {cal && <ReferenceArea x1={cal[0]} x2={cal[1]} fill="#2563eb" fillOpacity={0.06} />}
          {onset && <ReferenceLine x={onset} stroke={COLORS.truth} strokeDasharray="2 3" />}
          <Tooltip content={<TooltipBox t={t} />} />
          <Line className="wsL-cplus" dataKey="cusum_plus" name={t.sCplus} stroke={COLORS.cplus} strokeWidth={2} dot={false}
            connectNulls={false} isAnimationActive={false} />
          <Line className="wsL-cminus" dataKey="cusum_minus" name={t.sCminus} stroke={COLORS.cminus} strokeWidth={2}
            dot={false} connectNulls={false} isAnimationActive={false} />
          <Line className="wsL-h" dataKey="cusum_h" name={t.sH} stroke={COLORS.h} strokeWidth={1.5} strokeDasharray="6 4"
            dot={false} isAnimationActive={false} />
          <Scatter dataKey="alarmY" name={`${t.sAlarm} (CUSUM)`} fill={COLORS.alarm}
            isAnimationActive={false} />
        </ComposedChart>
      </ResponsiveContainer>
      <SeriesLegend items={[
        { label: t.sCplus, color: COLORS.cplus },
        { label: t.sCminus, color: COLORS.cminus },
        { label: t.sH, color: COLORS.h, dash: "6 4" },
        { label: `${t.sAlarm} (CUSUM)`, color: COLORS.alarm, kind: "dot" },
      ]} />
    </div>
  );
}

// Alarm timeline: one row per detector, one cell per monitoring period.
export function AlarmTimeline({ result, t }) {
  const rows = result.series.filter((r) => r.phase === "monitoring");
  const lanes = [];
  if (result.truth_source) lanes.push({ key: "truth", label: t.sTruth, color: COLORS.truth, on: (r) => r.truth === 1 });
  lanes.push({ key: "ewma", label: "EWMA", color: DETECTOR_COLORS.ewma, on: (r) => r.ewma_alarm });
  lanes.push({ key: "cusum", label: "CUSUM", color: DETECTOR_COLORS.cusum, on: (r) => r.cusum_alarm });
  if (result.detectors.hybrid_or)
    lanes.push({ key: "hybrid", label: "Hybrid OR", color: DETECTOR_COLORS.hybrid_or, on: (r) => r.hybrid_alarm });
  const labelW = 92, cell = Math.max(6, Math.min(16, Math.floor(820 / Math.max(rows.length, 1)))), laneH = 22;
  const width = labelW + rows.length * cell + 48;
  const height = lanes.length * laneH + 22;
  const step = Math.max(1, Math.ceil(rows.length / 8));
  return (
    <div className="wsTimeline" dir="ltr">
      <svg width={width} height={height} role="img" aria-label={t.timeline}>
        <defs>
          <pattern id="wsHatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="4" stroke="#cbd5e1" strokeWidth="2" />
          </pattern>
        </defs>
        {lanes.map((lane, li) => (
          <g key={lane.key} transform={`translate(0, ${li * laneH})`}>
            <text x={0} y={15} fontSize="11" fill="#0f172a">{lane.label}</text>
            {rows.map((r, i) => (
              <rect key={r.period} x={labelW + i * cell} y={3} width={cell - 2} height={laneH - 6} rx={2}
                fill={r.missing ? "url(#wsHatch)" : lane.on(r) ? lane.color : "#f1f5f9"}>
                <title>{`${r.period}${r.missing ? ` — ${t.missing}` : lane.on(r) ? ` — ${lane.label}` : ""}`}</title>
              </rect>
            ))}
          </g>
        ))}
        {rows.map((r, i) =>
          i % step === 0 ? (
            <text key={r.period} x={labelW + i * cell} y={height - 6} fontSize="10" fill="#475569">{r.period}</text>
          ) : null
        )}
      </svg>
      <div className="wsMuted wsSmall">
        <span className="wsHatchKey" /> {t.missing}
      </div>
    </div>
  );
}
