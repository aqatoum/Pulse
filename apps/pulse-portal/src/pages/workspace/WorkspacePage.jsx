// PULSE Prototype v0.1 – Analysis workspace.
// Upload -> map columns -> data quality -> settings -> run detectors -> compare -> export.
// All calculations happen in the Python engine (research/); this page only displays results.
import React, { useEffect, useMemo, useRef, useState } from "react";
import { W } from "./i18n.js";
import { engine } from "./api.js";
import { AlarmTimeline, CusumChart, DETECTOR_COLORS, EwmaChart, fmt } from "./charts.jsx";
import "./workspace.css";

const TABS = ["overview", "data", "quality", "config", "results", "compare", "report"];

const EMPTY_MAPPING = {
  data_kind: "aggregated",
  date_col: null,
  indicator_col: null,
  indicator_name: "HB",
  value_col: null,
  value_type: "mean",
  sample_size_col: null,
  label_col: null,
  dayfirst: false,
};

const clone = (o) => JSON.parse(JSON.stringify(o));

function Card({ title, children, actions, wide }) {
  return (
    <section className={`wsCard ${wide ? "wsWide" : ""}`}>
      {(title || actions) && (
        <header className="wsCardHead">
          {title && <h3>{title}</h3>}
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

function Prov({ t }) {
  return <span className="wsProv" title={t.provisional}>{t.provisional}</span>;
}

function Field({ label, children, hint, prov, t }) {
  return (
    <label className="wsField">
      <span className="wsFieldLabel">
        {label} {prov && <Prov t={t} />}
      </span>
      {children}
      {hint && <span className="wsHint">{hint}</span>}
    </label>
  );
}

function ColumnSelect({ value, onChange, columns, allowNone, noneLabel }) {
  return (
    <select value={value ?? ""} onChange={(e) => onChange(e.target.value || null)}>
      {allowNone && <option value="">{noneLabel}</option>}
      {!allowNone && !value && <option value="">—</option>}
      {columns.map((c) => (
        <option key={c} value={c}>{c}</option>
      ))}
    </select>
  );
}

function Disclaimer({ t }) {
  return (
    <div className="wsNotice" role="note">
      <b>{t.disclaimerTitle}</b>
      <ul>
        {t.disclaimer.map((d) => <li key={d}>{d}</li>)}
      </ul>
    </div>
  );
}

function ErrorBox({ error, t }) {
  if (!error) return null;
  const msg = error === "ENGINE_UNREACHABLE" ? t.engineDown : error;
  return <div className="wsError" role="alert">{msg}</div>;
}

export default function WorkspacePage({ lang = "ar" }) {
  const t = W[lang] || W.en;
  const [tab, setTab] = useState("overview");
  const [engineOk, setEngineOk] = useState(null);
  const [defaults, setDefaults] = useState(null);
  const [notes, setNotes] = useState({});
  const [samples, setSamples] = useState([]);
  const [dataset, setDataset] = useState(null);
  const [mapping, setMapping] = useState(EMPTY_MAPPING);
  const [quality, setQuality] = useState(null);
  const [config, setConfig] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        await engine.health();
        const d = await engine.defaults();
        const s = await engine.samples();
        setDefaults(d.config);
        setConfig(clone(d.config));
        setNotes(d.provisional_notes || {});
        setSamples(s.samples || []);
        setEngineOk(true);
      } catch {
        setEngineOk(false);
      }
    })();
  }, []);

  async function guarded(fn) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e.unreachable ? "ENGINE_UNREACHABLE" : e.message);
      if (e.quality) setQuality(e.quality);
    } finally {
      setBusy(false);
    }
  }

  function acceptDataset(d) {
    setDataset(d);
    setMapping({ ...EMPTY_MAPPING, ...d.suggested_mapping });
    setQuality(null);
    setResult(null);
    setTab("data");
  }

  const onUpload = (file) => guarded(async () => acceptDataset(await engine.upload(file)));
  const onSample = (name) => guarded(async () => acceptDataset(await engine.loadSample(name)));

  const qualityConfig = () => ({
    duplicate_policy: config?.duplicate_policy,
    drop_exact_duplicates: config?.drop_exact_duplicates,
    outlier_threshold: config?.outlier_threshold,
  });

  const onValidate = () =>
    guarded(async () => {
      const r = await engine.validate(dataset.dataset_id, mapping, qualityConfig());
      setQuality(r.quality);
      const names = (r.quality.indicators || []).map((i) => i.name);
      if (names.length && !names.includes(config.indicator)) setConfig((c) => ({ ...c, indicator: names[0] }));
      setTab("quality");
    });

  const onRun = () =>
    guarded(async () => {
      const r = await engine.analyse(dataset.dataset_id, mapping, cleanConfig(config));
      setResult(r.result);
      setQuality(r.result.quality);
      setTab("results");
    });

  const setCfg = (path, value) =>
    setConfig((c) => {
      const n = clone(c);
      const keys = path.split(".");
      let o = n;
      keys.slice(0, -1).forEach((k) => (o = o[k]));
      o[keys[keys.length - 1]] = value;
      return n;
    });

  const enabled = {
    overview: true,
    data: !!dataset,
    quality: !!quality,
    config: !!quality?.ok,
    results: !!result,
    compare: !!result,
    report: !!result,
  };

  return (
    <div className="ws">
      <div className="wsHero">
        <div>
          <h1>{t.title}</h1>
          <p>{t.subtitle}</p>
        </div>
        <span className={`wsStatus ${engineOk ? "ok" : engineOk === false ? "bad" : ""}`}>
          {engineOk ? t.engineOk : engineOk === false ? t.engineDown : "…"}
        </span>
      </div>

      <nav className="wsTabs" role="tablist">
        {TABS.map((k) => (
          <button key={k} role="tab" aria-selected={tab === k} disabled={!enabled[k]}
            className={`wsTab ${tab === k ? "on" : ""}`} onClick={() => setTab(k)}>
            {t.tabs[k]}
          </button>
        ))}
      </nav>

      <ErrorBox error={error} t={t} />

      {tab === "overview" && (
        <Overview t={t} samples={samples} onSample={onSample} result={result} busy={busy}
          engineOk={engineOk} goto={setTab} />
      )}
      {tab === "data" && dataset && (
        <DataPanel t={t} dataset={dataset} mapping={mapping} setMapping={setMapping}
          onUpload={onUpload} onSample={onSample} samples={samples} onValidate={onValidate} busy={busy} />
      )}
      {tab === "data" && !dataset && (
        <DataPanel t={t} dataset={null} onUpload={onUpload} onSample={onSample} samples={samples} busy={busy} />
      )}
      {tab === "quality" && quality && config && (
        <QualityPanel t={t} quality={quality} config={config} setCfg={setCfg} onValidate={onValidate}
          busy={busy} next={() => setTab("config")} mapping={mapping} />
      )}
      {tab === "config" && config && (
        <ConfigPanel t={t} lang={lang} config={config} setCfg={setCfg} quality={quality} notes={notes}
          mapping={mapping} onRun={onRun} busy={busy}
          onReset={() => setConfig({ ...clone(defaults), indicator: config.indicator,
            duplicate_policy: config.duplicate_policy, drop_exact_duplicates: config.drop_exact_duplicates })} />
      )}
      {tab === "results" && result && <ResultsPanel t={t} lang={lang} result={result} />}
      {tab === "compare" && result && <ComparePanel t={t} lang={lang} result={result} />}
      {tab === "report" && result && <ReportPanel t={t} result={result} />}
    </div>
  );
}

// Empty strings from inputs must not be sent as values.
function cleanConfig(c) {
  const n = clone(c);
  ["start", "end", "n_periods"].forEach((k) => {
    if (n.baseline[k] === "" || n.baseline[k] === undefined) n.baseline[k] = null;
  });
  if (n.baseline.n_periods !== null) n.baseline.n_periods = Number(n.baseline.n_periods);
  if (!n.injection.onset) n.injection.onset = null;
  return n;
}

// ---------------------------------------------------------------- Overview
function Overview({ t, samples, onSample, result, busy, engineOk, goto }) {
  const first = samples[0];
  return (
    <div className="wsGrid">
      <Card title={t.workflow} wide>
        <ol className="wsSteps">
          {t.steps.map(([h, d], i) => (
            <li key={h}>
              <span className="wsStepNo">{i + 1}</span>
              <div><b>{h}</b><div className="wsMuted">{d}</div></div>
            </li>
          ))}
        </ol>
        <div className="wsActions">
          <button className="primaryBtn" disabled={!engineOk || busy || !first} onClick={() => onSample(first.name)}>
            {t.start}
          </button>
          <button className="ghostBtn" disabled={!engineOk} onClick={() => goto("data")}>{t.upload}</button>
        </div>
      </Card>
      <Card title={t.lastRun} wide>
        {!result ? (
          <p className="wsMuted">{t.noRun}</p>
        ) : (
          <div className="wsTiles">
            <Tile label={t.indicator} value={result.indicator} />
            <Tile label={t.monWindow} value={`${result.baseline.n_monitoring_periods} ${t.periods}`} />
            {result.comparison.map((c) => (
              <Tile key={c.detector} label={c.label_en} value={`${c.n_alarms}`} sub={t.m.n_alarms}
                color={DETECTOR_COLORS[c.detector]} />
            ))}
          </div>
        )}
      </Card>
      <Card wide><Disclaimer t={t} /></Card>
    </div>
  );
}

function Tile({ label, value, sub, color }) {
  return (
    <div className="wsTile">
      <div className="wsTileLabel">
        {color && <span className="wsSwatch" style={{ background: color }} />}
        {label}
      </div>
      <div className="wsTileValue">{value}</div>
      {sub && <div className="wsMuted wsSmall">{sub}</div>}
    </div>
  );
}

// ---------------------------------------------------------------- Data & mapping
function DataPanel({ t, dataset, mapping, setMapping, onUpload, onSample, samples, onValidate, busy }) {
  const inputRef = useRef(null);
  const [drag, setDrag] = useState(false);
  const set = (k, v) => setMapping((m) => ({ ...m, [k]: v }));
  const cols = dataset?.columns || [];
  const canValidate = mapping?.date_col && mapping?.value_col;
  return (
    <div className="wsGrid">
      <Card title={t.upload}>
        <div className={`wsDrop ${drag ? "drag" : ""}`} onClick={() => inputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files?.[0]; if (f) onUpload(f); }}
          role="button" tabIndex={0}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && inputRef.current?.click()}>
          {t.uploadHint}
          <input ref={inputRef} type="file" accept=".csv,.txt,.xlsx,.xlsm" hidden
            onChange={(e) => { const f = e.target.files?.[0]; if (f) onUpload(f); e.target.value = ""; }} />
        </div>
        {dataset && (
          <p className="wsSmall">
            {t.file}: <b>{dataset.filename}</b> · {dataset.n_rows} {t.rows}
            {dataset.synthetic_sample && <span className="wsSynth">{t.syntheticTag}</span>}
          </p>
        )}
      </Card>
      <Card title={t.samples}>
        <ul className="wsSampleList">
          {samples.map((s) => (
            <li key={s.name}>
              <button className="linkBtn" disabled={busy} onClick={() => onSample(s.name)}>{s.name}</button>
              <span className="wsSynth">{t.syntheticTag}</span>
              <div className="wsMuted wsSmall">{t === W.ar ? s.label_ar : s.label_en}</div>
            </li>
          ))}
        </ul>
      </Card>

      {dataset && (
        <>
          <Card title={t.preview} wide>
            <div className="wsTableWrap">
              <table className="wsTable">
                <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                <tbody>
                  {dataset.preview.map((row, i) => (
                    <tr key={i}>{cols.map((c) => <td key={c} className={row[c] === null ? "wsNull" : ""}>{row[c] ?? "∅"}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          <Card title={t.mapping} wide>
            <div className="wsFormGrid">
              <Field label={t.dataKind} t={t}>
                <select value={mapping.data_kind} onChange={(e) => set("data_kind", e.target.value)}>
                  <option value="aggregated">{t.kindAggregated}</option>
                  <option value="records">{t.kindRecords}</option>
                </select>
              </Field>
              <Field label={t.dateCol} t={t}>
                <ColumnSelect value={mapping.date_col} onChange={(v) => set("date_col", v)} columns={cols} />
              </Field>
              <Field label={t.indicatorCol} t={t}>
                <ColumnSelect value={mapping.indicator_col} onChange={(v) => set("indicator_col", v)}
                  columns={cols} allowNone noneLabel={t.indicatorNone} />
              </Field>
              {!mapping.indicator_col && (
                <Field label={t.indicatorName} t={t}>
                  <input value={mapping.indicator_name || ""} onChange={(e) => set("indicator_name", e.target.value)} />
                </Field>
              )}
              <Field label={t.valueCol} t={t}>
                <ColumnSelect value={mapping.value_col} onChange={(v) => set("value_col", v)} columns={cols} />
              </Field>
              {mapping.data_kind === "aggregated" && (
                <>
                  <Field label={t.valueType} t={t}>
                    <select value={mapping.value_type} onChange={(e) => set("value_type", e.target.value)}>
                      <option value="mean">{t.vtMean}</option>
                      <option value="count">{t.vtCount}</option>
                    </select>
                  </Field>
                  <Field label={t.sampleCol} t={t}>
                    <ColumnSelect value={mapping.sample_size_col} onChange={(v) => set("sample_size_col", v)}
                      columns={cols} allowNone noneLabel={t.none} />
                  </Field>
                </>
              )}
              <Field label={t.labelCol} t={t}>
                <ColumnSelect value={mapping.label_col} onChange={(v) => set("label_col", v)} columns={cols}
                  allowNone noneLabel={t.none} />
              </Field>
              <label className="wsCheck">
                <input type="checkbox" checked={!!mapping.dayfirst} onChange={(e) => set("dayfirst", e.target.checked)} />
                {t.dayfirst}
              </label>
            </div>
            <p className="wsMuted wsSmall">{t.kindNote}</p>
            <div className="wsActions">
              <button className="primaryBtn" disabled={!canValidate || busy} onClick={onValidate}>{t.validate}</button>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Quality
function QualityPanel({ t, quality, config, setCfg, onValidate, busy, next, mapping }) {
  const lang = t === W.ar ? "ar" : "en";
  return (
    <div className="wsGrid">
      <Card title={t.qualityTitle} wide>
        <div className="wsTiles">
          <Tile label={t.totalRows} value={quality.n_rows} />
          <Tile label={t.usableRows} value={quality.n_usable_rows ?? "—"} />
          <Tile label={t.excludedRows} value={quality.n_excluded_rows ?? "—"} />
        </div>
        {quality.blocking_errors?.length > 0 && (
          <div className="wsError" role="alert">
            <b>{t.blocking}</b>
            <ul>{quality.blocking_errors.map((e) => <li key={e}>{e}</li>)}</ul>
          </div>
        )}
        <div className="wsTableWrap">
          <table className="wsTable">
            <thead><tr><th>{t.check}</th><th>{t.count}</th><th>{t.severity}</th><th>{t.examples}</th><th>{t.note}</th></tr></thead>
            <tbody>
              {quality.checks.map((c) => (
                <tr key={c.key}>
                  <td>{lang === "ar" ? c.label_ar : c.label_en}</td>
                  <td className="wsNum">{c.count}</td>
                  <td><span className={`wsBadge ${c.severity}`}>{t.sev[c.severity] || c.severity}</span></td>
                  <td className="wsSmall">{c.example_rows.join(", ")}</td>
                  <td className="wsSmall">{c.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {quality.warnings?.length > 0 && (
          <ul className="wsWarnList">{quality.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        )}
      </Card>
      <Card title={t.indicatorsFound}>
        <table className="wsTable">
          <tbody>
            {(quality.indicators || []).map((i) => (
              <tr key={i.name}><td><b>{i.name}</b></td><td>{i.rows} {t.rows}</td><td className="wsSmall">{i.first_date} → {i.last_date}</td></tr>
            ))}
          </tbody>
        </table>
      </Card>
      <Card title={t.revalidate}>
        {mapping.data_kind === "aggregated" ? (
          <Field label={t.dupPolicy} t={t}>
            <select value={config.duplicate_policy} onChange={(e) => setCfg("duplicate_policy", e.target.value)}>
              <option value="error">{t.dupError}</option>
              <option value="first">{t.dupFirst}</option>
            </select>
          </Field>
        ) : (
          <label className="wsCheck">
            <input type="checkbox" checked={config.drop_exact_duplicates}
              onChange={(e) => setCfg("drop_exact_duplicates", e.target.checked)} />
            {t.dropExact}
          </label>
        )}
        <Field label={t.outlierThr} t={t} prov>
          <input type="number" step="0.1" min="1" value={config.outlier_threshold}
            onChange={(e) => setCfg("outlier_threshold", Number(e.target.value))} />
        </Field>
        <div className="wsActions">
          <button className="ghostBtn" disabled={busy} onClick={onValidate}>{t.revalidate}</button>
          <button className="primaryBtn" disabled={!quality.ok} onClick={next}>{t.toConfig}</button>
        </div>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Config
function Num({ value, onChange, step = "0.1", min }) {
  return <input type="number" step={step} min={min} value={value ?? ""}
    onChange={(e) => onChange(e.target.value === "" ? "" : Number(e.target.value))} />;
}

function ConfigPanel({ t, config, setCfg, quality, notes, mapping, onRun, onReset, busy }) {
  const names = (quality?.indicators || []).map((i) => i.name);
  const note = (k) => notes[k];
  const canRate = mapping.data_kind === "aggregated" && mapping.sample_size_col;
  return (
    <div className="wsGrid">
      <Card title={t.general}>
        <Field label={t.indicator} t={t}>
          <select value={config.indicator || ""} onChange={(e) => setCfg("indicator", e.target.value)}>
            {names.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </Field>
        <Field label={t.period} t={t} prov hint={note("period")}>
          <select value={config.period} onChange={(e) => setCfg("period", e.target.value)}>
            <option value="W">{t.weekly}</option>
            <option value="M">{t.monthly}</option>
          </select>
        </Field>
        <Field label={t.statistic} t={t}>
          <select value={config.statistic} onChange={(e) => setCfg("statistic", e.target.value)}>
            <option value="value">{t.statValue}</option>
            {canRate && <option value="rate">{t.statRate}</option>}
          </select>
        </Field>
        <Field label={t.direction} t={t} prov>
          <select value={config.direction} onChange={(e) => setCfg("direction", e.target.value)}>
            <option value="both">{t.dirBoth}</option>
            <option value="up">{t.dirUp}</option>
            <option value="down">{t.dirDown}</option>
          </select>
        </Field>
        <p className="wsMuted wsSmall">{t.missingPolicy}</p>
      </Card>

      <Card title={t.baseline}>
        <p className="wsMuted wsSmall">{t.baselineNote}</p>
        <div className="wsFormGrid two">
          <Field label={t.bStart} t={t}>
            <input type="date" value={config.baseline.start || ""} onChange={(e) => setCfg("baseline.start", e.target.value)} />
          </Field>
          <Field label={t.bEnd} t={t}>
            <input type="date" value={config.baseline.end || ""} onChange={(e) => setCfg("baseline.end", e.target.value)} />
          </Field>
          <Field label={t.bN} t={t} prov hint={t.bNHint}>
            <Num step="1" min="2" value={config.baseline.n_periods} onChange={(v) => setCfg("baseline.n_periods", v)} />
          </Field>
          <Field label={t.bMethod} t={t} prov hint={note("baseline.method")}>
            <select value={config.baseline.method} onChange={(e) => setCfg("baseline.method", e.target.value)}>
              <option value="sd">{t.bSd}</option>
              <option value="mad">{t.bMad}</option>
            </select>
          </Field>
          <Field label={t.bMin} t={t} prov>
            <Num step="1" min="2" value={config.baseline.min_observed} onChange={(v) => setCfg("baseline.min_observed", v)} />
          </Field>
        </div>
      </Card>

      <Card title={t.ewma}>
        <div className="wsFormGrid two">
          <Field label={t.lambda} t={t} prov hint={note("ewma.lambda")}>
            <Num step="0.05" min="0.01" value={config.ewma.lambda} onChange={(v) => setCfg("ewma.lambda", v)} />
          </Field>
          <Field label={t.L} t={t} prov hint={note("ewma.L")}>
            <Num step="0.1" min="0.1" value={config.ewma.L} onChange={(v) => setCfg("ewma.L", v)} />
          </Field>
        </div>
        <label className="wsCheck"><input type="checkbox" checked={config.ewma.exact_limits}
          onChange={(e) => setCfg("ewma.exact_limits", e.target.checked)} />{t.exact}</label>
        <label className="wsCheck"><input type="checkbox" checked={config.ewma.reset_after_alarm}
          onChange={(e) => setCfg("ewma.reset_after_alarm", e.target.checked)} />{t.reset} <Prov t={t} /></label>
      </Card>

      <Card title={t.cusum}>
        <div className="wsFormGrid two">
          <Field label={t.k} t={t} prov hint={note("cusum.k")}>
            <Num step="0.1" min="0" value={config.cusum.k} onChange={(v) => setCfg("cusum.k", v)} />
          </Field>
          <Field label={t.h} t={t} prov hint={note("cusum.h")}>
            <Num step="0.1" min="0.1" value={config.cusum.h} onChange={(v) => setCfg("cusum.h", v)} />
          </Field>
        </div>
        <label className="wsCheck"><input type="checkbox" checked={config.cusum.reset_after_alarm}
          onChange={(e) => setCfg("cusum.reset_after_alarm", e.target.checked)} />{t.reset} <Prov t={t} /></label>
      </Card>

      <Card title={t.hybrid}>
        <label className="wsCheck"><input type="checkbox" checked={config.hybrid_or.enabled}
          onChange={(e) => setCfg("hybrid_or.enabled", e.target.checked)} />{t.hybridOn}</label>
        <p className="wsExperimental">{t.hybridNote}</p>
      </Card>

      <Card title={t.injection}>
        <label className="wsCheck"><input type="checkbox" checked={config.injection.enabled}
          onChange={(e) => setCfg("injection.enabled", e.target.checked)} />{t.injOn}</label>
        {config.injection.enabled && (
          <div className="wsFormGrid two">
            <Field label={t.injSize} t={t}>
              <Num step="0.25" value={config.injection.shift_sd} onChange={(v) => setCfg("injection.shift_sd", v)} />
            </Field>
            <Field label={t.injOnset} t={t}>
              <input type="date" value={config.injection.onset || ""} onChange={(e) => setCfg("injection.onset", e.target.value)} />
            </Field>
          </div>
        )}
        <p className="wsMuted wsSmall">{t.injNote}</p>
      </Card>

      <Card wide>
        <div className="wsActions">
          <button className="ghostBtn" onClick={onReset}>{t.resetDefaults}</button>
          <button className="primaryBtn" disabled={busy || !config.indicator} onClick={onRun}>
            {busy ? t.running : t.run}
          </button>
        </div>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Results
function ResultsPanel({ t, lang, result }) {
  const [detector, setDetector] = useState("ewma");
  const [asTable, setAsTable] = useState(false);
  const b = result.baseline;
  const d = result.descriptive;
  const stats = ["n_periods", "n_observed", "n_missing", "mean", "sd", "min", "median", "max", "total_sample_size"];
  return (
    <div className="wsGrid">
      <Card title={t.baselineSummary} wide>
        <div className="wsTiles">
          <Tile label={t.calWindow} value={`${b.calibration_start} → ${b.calibration_end}`}
            sub={`${b.n_periods} ${t.periods} · ${b.n_observed} ${t.observed} · ${b.n_missing} ${t.missing}`} />
          <Tile label={t.monWindow} value={`${b.monitoring_start} → ${b.monitoring_end}`}
            sub={`${b.n_monitoring_periods} ${t.periods}`} />
          <Tile label={t.bMean} value={fmt(b.mean, 4)} sub={result.indicator} />
          <Tile label={t.bSD} value={fmt(b.sd, 4)} sub={b.method === "mad" ? t.bMad : t.bSd} />
        </div>
      </Card>
      <Card title={t.chartEwma} wide actions={
        <div className="wsInline">
          <span className="wsSmall">{t.showAlarms}</span>
          <select value={detector} onChange={(e) => setDetector(e.target.value)}>
            {Object.keys(result.detectors).map((k) => <option key={k} value={k}>{result.detectors[k].label_en}</option>)}
          </select>
          <button className="ghostBtn" onClick={() => setAsTable((v) => !v)}>{asTable ? t.chartView : t.tableView}</button>
        </div>
      }>
        {asTable ? <SeriesTable t={t} result={result} /> : (
          <>
            <EwmaChart result={result} t={t} detector={detector} />
            <h4 className="wsSubhead">{t.chartCusum}</h4>
            <CusumChart result={result} t={t} />
          </>
        )}
      </Card>
      <Card title={t.descriptive}>
        <table className="wsTable">
          <thead><tr><th></th><th>{t.overall}</th><th>{t.calibration}</th><th>{t.monitoring}</th></tr></thead>
          <tbody>
            {stats.map((k) => (
              <tr key={k}><td>{k}</td>{["overall", "calibration", "monitoring"].map((p) => <td key={p} className="wsNum">{fmt(d[p][k], 4)}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </Card>
      <Card title={t.warnings}>
        <ul className="wsWarnList">{result.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        <Disclaimer t={t} />
      </Card>
    </div>
  );
}

function SeriesTable({ t, result }) {
  return (
    <div className="wsTableWrap tall">
      <table className="wsTable">
        <thead>
          <tr><th>period</th><th>phase</th><th>value</th><th>n</th><th>EWMA</th><th>LCL</th><th>UCL</th>
            <th>C+</th><th>C−</th><th>EWMA</th><th>CUSUM</th><th>Hybrid</th><th>{t.sTruth}</th></tr>
        </thead>
        <tbody>
          {result.series.map((r) => (
            <tr key={r.period} className={r.missing ? "wsNull" : ""}>
              <td>{r.period}</td><td>{r.phase}</td><td className="wsNum">{fmt(r.value, 4)}</td>
              <td className="wsNum">{fmt(r.n, 0)}</td><td className="wsNum">{fmt(r.ewma, 4)}</td>
              <td className="wsNum">{fmt(r.ewma_lcl, 4)}</td><td className="wsNum">{fmt(r.ewma_ucl, 4)}</td>
              <td className="wsNum">{fmt(r.cusum_plus)}</td><td className="wsNum">{fmt(r.cusum_minus)}</td>
              <td>{r.ewma_alarm ? "●" : ""}</td><td>{r.cusum_alarm ? "●" : ""}</td><td>{r.hybrid_alarm ? "●" : ""}</td>
              <td>{r.truth === 1 ? "1" : r.truth === 0 ? "0" : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------------------------------------------------------------- Compare
function ComparePanel({ t, result }) {
  const hasTruth = !!result.truth_source;
  const keys = hasTruth
    ? ["n_alarms", "first_alarm_period", "onset_period", "detected", "detection_delay",
       "false_alarms_before_onset", "sensitivity", "precision", "false_alarm_rate", "runtime_ms"]
    : ["n_alarms", "first_alarm_period", "alarm_share", "runtime_ms"];
  const show = (k, v) => (k === "detected" && v !== null && v !== undefined ? (v ? t.yes : t.no) : fmt(v, 3));
  return (
    <div className="wsGrid">
      <Card title={t.compareTitle} wide>
        <div className="wsTableWrap">
          <table className="wsTable wsCompare">
            <thead>
              <tr><th>{t.metric}</th>
                {result.comparison.map((c) => (
                  <th key={c.detector}>
                    <span className="wsSwatch" style={{ background: DETECTOR_COLORS[c.detector] }} />
                    {c.label_en}{c.experimental && <span className="wsProv">exp.</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {keys.map((k) => (
                <tr key={k}><td>{t.m[k]}</td>{result.comparison.map((c) => <td key={c.detector} className="wsNum">{show(k, c[k])}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="wsMuted wsSmall">{hasTruth ? t.truthNote : t.noTruth}</p>
      </Card>
      <Card title={t.timeline} wide>
        <AlarmTimeline result={result} t={t} />
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Export
function ReportPanel({ t, result }) {
  const id = result.analysis_id;
  const items = [["html", t.exHtml], ["xlsx", t.exXlsx], ["csv", t.exCsv], ["json", t.exJson]];
  const flat = useMemo(() => flatten(result.config), [result]);
  return (
    <div className="wsGrid">
      <Card title={t.exportTitle}>
        <ul className="wsExportList">
          {items.map(([fmtKey, label]) => (
            <li key={fmtKey}><a className="primaryBtn wsDl" href={engine.exportUrl(id, fmtKey)} download>{label}</a></li>
          ))}
        </ul>
        <a className="linkBtn" href={engine.exportUrl(id, "html", true)} target="_blank" rel="noreferrer">{t.openReport}</a>
        <p className="wsMuted wsSmall">{t.exportNote}</p>
      </Card>
      <Card title={t.settingsUsed}>
        <div className="wsTableWrap tall">
          <table className="wsTable"><tbody>
            {flat.map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>)}
          </tbody></table>
        </div>
      </Card>
    </div>
  );
}

function flatten(o, p = "") {
  return Object.entries(o).flatMap(([k, v]) =>
    v && typeof v === "object" ? flatten(v, `${p}${k}.`) : [[`${p}${k}`, v === null ? "—" : String(v)]]
  );
}
