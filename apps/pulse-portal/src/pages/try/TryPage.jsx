// "Try it": upload Hb results (or open one of ten synthetic test cases), see how the file
// was read and converted, then one curve and a plain explanation. All numbers and the
// explanation come from the Python engine (interpret.py, scenarios.py); nothing is computed here.
import React, { useEffect, useRef, useState } from "react";
import { engine, IN_BROWSER } from "../workspace/api.js";
import { arMessage, reasonAr } from "../workspace/text.js";
import { C, Draw, T } from "../story/draw.jsx";
import "../story/story.css";
import { TryKind } from "./TryKind.jsx";
import "./try.css";

const LTR = ({ children }) => <bdi dir="ltr">{children}</bdi>;
const pct = (v) => `${v < 1 && v > 0.99 ? (v * 100).toFixed(1) : Math.round(v * 100)}%`;   // 99.6% is not 100%
const weeks = (n) => (n === 1 ? "أسبوع واحد" : n === 2 ? "أسبوعين" : n <= 10 ? `${n} أسابيع` : `${n} أسبوعًا`);
const alarms = (n) => (n === 1 ? "تنبيه واحد" : n === 2 ? "تنبيهان" : n <= 10 ? `${n} تنبيهات` : `${n} تنبيهًا`);
const UNITS = [["g/dL", "g/dL (غرام لكل ديسيلتر)، مثل 13.5"], ["g/L", "g/L (غرام لكل لتر)، مثل 135"],
  ["mmol/L (Fe)", "mmol/L (Fe)، مثل 8.4"], ["mmol/L (Hb4)", "mmol/L (Hb4)، مثل 2.1"]];

async function save(path) {
  const { url, name } = await engine.file(path);
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

/* ------------------------------------------------------------------ curves */

const VIEWS = {
  mean: { name: "المتوسط", say: "كل نقطة هي متوسط فترة واحدة. المنطقة الخضراء هي المدى المعتاد، والنقطة الحمراء تنبيه." },
  ewma: { name: "EWMA", say: "الخط الأزرق معدّل يعطي الفترات الأحدث وزنًا أكبر. يظهر تنبيه إذا عبر أحد الحدّين المتقطعين." },
  cusum: { name: "CUSUM", say: "كل خط يجمع الابتعاد المتكرر في اتجاه واحد. يظهر تنبيه إذا تجاوز الحد المتقطع." },
  both: { name: "الطريقتان معًا", say: "يبيّن كل خط كم اقتربت الطريقة من حدها. يكفي أن تصل إحداهما إلى الحد ليظهر تنبيه." },
};

function Curve({ result, view }) {
  const [hover, setHover] = useState(null);
  const all = result.series, it = result.interpretation, unit = result.unit;
  const firstMon = all.findIndex((r) => r.phase === "monitoring");
  const rows = view === "mean" ? all : all.slice(firstMon);
  const offset = view === "mean" ? firstMon : 0;
  const ok = (v) => v !== null && v !== undefined;
  const lines = {
    mean: [],
    ewma: [["ewma", C.ewma, "EWMA"]],
    cusum: [["cusum_minus", C.cusum, "تجمّع الانخفاض"], ["cusum_plus", C.ewma, "تجمّع الارتفاع"]],
    both: [["hybrid_ewma_ratio", C.ewma, "EWMA"], ["hybrid_cusum_ratio", C.cusum, "CUSUM"]],
  }[view];
  const limits = { mean: [], ewma: ["ewma_ucl", "ewma_lcl"], cusum: ["cusum_h"], both: [] }[view];
  const flag = { mean: "hybrid_alarm", ewma: "ewma_alarm", cusum: "cusum_alarm", both: "hybrid_alarm" }[view];
  const mainKey = (r) => (view === "mean" ? r.value : view === "ewma" ? r.ewma
    : view === "cusum" ? Math.max(r.cusum_plus, r.cusum_minus) : Math.max(r.hybrid_ewma_ratio, r.hybrid_cusum_ratio));
  const keys = [...lines.map((l) => l[0]), ...limits, ...(view === "mean" ? ["value", "usual_low", "usual_high"] : [])];
  const vals = rows.flatMap((r) => keys.map((k) => r[k]).filter(ok));
  if (view === "both") vals.push(0, 1.05);
  if (view === "cusum") vals.push(0);
  if (view === "ewma") vals.push(result.baseline.mean);
  const lo = Math.min(...vals), hi = Math.max(...vals);
  const digits = view === "mean" || view === "ewma" ? 1 : 0;
  const shade = view === "mean" && ["persistent", "ended"].includes(it.pattern);
  const legend = [...lines.map(([, c, n]) => [c, n]), ...(view === "mean" ? [[C.ink, "متوسط الفترة"], [C.usual, "المستوى المعتاد"]] : []),
    ...(shade ? [["#f7b4b4", "فترة التغيّر المقدّرة"]] : []), [C.stop, "تنبيه"]];
  const h = hover !== null ? rows[hover] : null;

  return (
    <div>
      <div className="tyLegend">{legend.map(([c, n]) => <span key={n}><i style={{ background: c }} />{n}</span>)}</div>
      <Draw height={320} label={`${VIEWS[view].name}: ${it.headline}`}>
        {(w) => {
          const L = 46, top = 30, bottom = 284;
          const x = (i) => L + 8 + (i / Math.max(1, rows.length - 1)) * (w - L - 18);
          const y = (v) => bottom - ((v - lo) / (hi - lo || 1)) * (bottom - top);
          const step = (hi - lo) / 3;
          const half = (w - L - 18) / Math.max(1, rows.length - 1) / 2;
          const path = (k) => rows.reduce((d, r, i) => (ok(r[k]) ? `${d}${d ? "L" : "M"}${x(i).toFixed(1)},${y(r[k]).toFixed(1)}` : d), "");
          return (
            <g onPointerLeave={() => setHover(null)} onPointerMove={(e) => {
              const px = e.clientX - e.currentTarget.ownerSVGElement.getBoundingClientRect().left;
              const i = Math.round(((px - L - 8) / (w - L - 18)) * (rows.length - 1));
              setHover(i >= 0 && i < rows.length ? i : null);
            }}>
              <rect x="0" y="0" width={w} height="320" fill="transparent" />
              {view === "mean" && <>
                <rect x={L} y={top - 24} width={x(firstMon) - half - L} height={bottom - top + 30} rx="8" fill="#f1f5f9" />
                {shade && <rect x={x(offset + it.start) - half} y={top - 24} width={x(offset + it.end) - x(offset + it.start) + 2 * half} height={bottom - top + 30} rx="8" fill="#fde8e8" />}
                <rect x={L} y={y(rows[0].usual_high)} width={w - L} height={y(rows[0].usual_low) - y(rows[0].usual_high)} fill={C.band} opacity=".8" />
                <line x1={L} x2={w} y1={y(result.baseline.mean)} y2={y(result.baseline.mean)} stroke={C.usual} strokeWidth="3" />
                <T x={(L + x(firstMon)) / 2} y={top - 8} size={14} color={C.soft}>فترة المرجع</T>
                <T x={(x(firstMon) + w) / 2} y={top - 8} size={14} color={C.soft}>فترة المراقبة</T>
              </>}
              {[0, 1, 2, 3].map((k) => <T key={k} x={L - 6} y={y(lo + k * step) + 5} size={13} color={C.soft} anchor="end">{(lo + k * step).toFixed(view === "both" ? 1 : digits)}</T>)}
              {view === "ewma" && <line x1={L} x2={w} y1={y(result.baseline.mean)} y2={y(result.baseline.mean)} stroke={C.usual} strokeWidth="2" />}
              {limits.map((k) => <path key={k} d={path(k)} fill="none" stroke={C.stop} strokeWidth="2" strokeDasharray="7 5" />)}
              {view === "both" && <line x1={L} x2={w} y1={y(1)} y2={y(1)} stroke={C.stop} strokeWidth="2" strokeDasharray="7 5" />}
              {lines.map(([k, c]) => <path key={k} d={path(k)} fill="none" stroke={c} strokeWidth="2.5" strokeLinejoin="round" />)}
              {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={top} y2={bottom} stroke={C.dot} />}
              {rows.map((r, i) => {
                const v = mainKey(r), red = r[flag];
                if (!ok(r.value) || (view !== "mean" && !red)) return null;
                return <circle key={r.period} cx={x(i)} cy={y(v)} r={red ? 6 : w < 500 ? 2.5 : 3.5} fill={red ? C.stop : C.ink} stroke="#fff" strokeWidth={red ? 2 : 0} />;
              })}
              <T x={L} y={312} size={13} color={C.soft} anchor="start">{rows[0].period_start}</T>
              <T x={w - 2} y={312} size={13} color={C.soft} anchor="end">{rows[rows.length - 1].period_start}</T>
            </g>
          );
        }}
      </Draw>
      <p className="tyRead" aria-live="off">
        {h ? <><LTR>{h.period_start}</LTR>{": "}{ok(h.value)
          ? <>المتوسط <LTR>{h.value.toFixed(2)} {unit}</LTR>{ok(h.n) && <>، من {h.n} نتيجة</>}{h[flag] && "، تنبيه"}</>
          : "لا توجد بيانات كافية"}</> : "مرّر المؤشر أو إصبعك على الرسم لقراءة أي فترة."}
      </p>
    </div>
  );
}

/* ------------------------------------------------------------ scenario truth */

function Truth({ sc, info, result }) {
  const mon = result.series.filter((r) => r.phase === "monitoring");
  const sig = mon.map((r, i) => [i, r.hybrid_direction]).filter(([, d]) => d);
  const rep = info.repeated?.scenarios[sc.key].hybrid;
  let got;
  if (!sc.real_change) {
    got = sig.length ? `ظهر ${alarms(sig.length)} مع أننا لم نضف أي حدث. ${sig.length === 1 ? "هذا إنذار كاذب." : "هذه إنذارات كاذبة."}` : "لم يظهر أي تنبيه، وهذا هو المطلوب.";
  } else {
    const start = mon.findIndex((r) => r.period_start === info.onset_date);
    const hit = sig.find(([i, d]) => i >= start && i < start + sc.window && d === sc.direction);
    const early = sig.filter(([i]) => i < start).length;
    got = !hit ? "لم يظهر التنبيه المطلوب في هذه العينة." : hit[0] === start
      ? "ظهر التنبيه الصحيح في أسبوع بداية التغيّر نفسه." : `ظهر التنبيه الصحيح بعد ${weeks(hit[0] - start)} من بداية التغيّر.`;
    if (early) got += ` وقبل التغيّر ظهر ${alarms(early)} كاذب${early > 1 ? "ة" : ""}.`;
  }
  return (
    <section className="tyTruth">
      <h2>ماذا أضفنا نحن؟ وهل نجح البرنامج؟</h2>
      <p>{sc.added} والمطلوب {sc.expected}.</p>
      <p><b>في هذه العينة:</b> {got}</p>
      {rep && <p><b>عند تكرار الحالة {info.repeated.replicates} مرة بعينات مختلفة:</b> {sc.real_change
        ? `ظهر التنبيه الصحيح في ${pct(rep.correct)} من المرات${sc.window > 1 ? `، بعد ${rep.delay_mean.toFixed(1)} أسبوع في المتوسط` : ""}.`
        : `ظهر إنذار كاذب واحد على الأقل خلال سنة في ${pct(rep.false_any)} من المرات.`}</p>}
    </section>
  );
}

function AllCases({ info }) {
  const rep = info.repeated;
  if (!rep) return null;
  const M = [["ewma", "EWMA"], ["cusum", "CUSUM"], ["hybrid", "الطريقتان معًا"]];
  const table = (rows, cell, caption) => (
    <div className="tyScroll"><table>
      <caption>{caption}</caption>
      <thead><tr><th>الحالة</th>{M.map(([k, n]) => <th key={k}>{n}</th>)}</tr></thead>
      <tbody>{rows.map((s) => <tr key={s.key}><th>{s.name}</th>{M.map(([k]) => <td key={k}>{cell(rep.scenarios[s.key][k])}</td>)}</tr>)}</tbody>
    </table></div>
  );
  return (
    <section className="stCard">
      <h2>هل ينجح البرنامج في كل مرة؟</h2>
      <p className="tyP">كرّرنا كل حالة {rep.replicates} مرة ببيانات اصطناعية جديدة، وهذه النتائج كما خرجت دون أي تعديل.</p>
      {table(info.scenarios.filter((s) => s.real_change), (r) => <>{pct(r.correct)}<small>{r.delay_mean >= 0.05 ? `بعد ${r.delay_mean.toFixed(1)} أسبوع` : "في الأسبوع نفسه"}</small></>,
        "حدث تغيّر حقيقي: كم مرة ظهر التنبيه الصحيح؟ (الأعلى أفضل)")}
      {table(info.scenarios.filter((s) => !s.real_change), (r) => pct(r.false_any),
        "لم يحدث تغيّر: كم مرة ظهر إنذار كاذب خلال سنة؟ (الأقل أفضل)")}
      <p className="tyP">فكرة الاختبار مأخوذة من دراسات منشورة تقيّم طرق الإنذار بالطريقة نفسها: نضيف تغيّرًا معروفًا ثم نقيس الاكتشاف والتأخر والإنذارات الكاذبة.
        منها <a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC1821319/" target="_blank" rel="noreferrer">Jackson 2007</a>،
        و<a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC5513450/" target="_blank" rel="noreferrer">Bédubourg 2017</a>،
        و<a href="https://doi.org/10.1515/cclm-2019-1024" target="_blank" rel="noreferrer">توصيات IFCC للمختبرات 2020</a>. أحجام التغيّر هنا من اختيارنا.</p>
    </section>
  );
}

/* -------------------------------------------------------------------- page */

function Format() {
  return (
    <details className="tyFormat">
      <summary>كيف يجب أن يكون الملف؟</summary>
      <p>ملف CSV أو Excel، وكل صف فيه نتيجة فحص واحدة. يكفي عمودان: <b>التاريخ</b> و<b>قيمة الهيموغلوبين</b>. ويفيد أيضًا عمود الوحدة والعمر والجنس.</p>
      <div className="tyScroll"><table dir="ltr">
        <thead><tr><th>test_date</th><th>hb_value</th><th>unit</th><th>age_years</th><th>sex</th></tr></thead>
        <tbody><tr><td>2025-01-06</td><td>12.9</td><td>g/dL</td><td>8</td><td>F</td></tr><tr><td>2025-01-07</td><td>131</td><td>g/L</td><td>10</td><td>M</td></tr></tbody>
      </table></div>
      <ul>
        <li><b>الوحدات:</b> <LTR>g/dL</LTR> و<LTR>g/L</LTR> و<LTR>mmol/L</LTR>. يحوّلها البرنامج وحده إلى <LTR>g/dL</LTR>، ويعرض لك التحويل قبل التحليل. وإذا لم تكن الوحدة واضحة يسألك ولا يخمّن.</li>
        <li><b>التواريخ:</b> مثل <LTR>2025-01-06</LTR> أو <LTR>06/01/2025</LTR>، والأرقام العربية مقبولة.</li>
        <li><b>المدة:</b> الأفضل سنتان من النتائج، و10 نتائج أو أكثر كل أسبوع. إذا كانت أقل، فاختر التجميع الشهري.</li>
        <li><b>بلا أسماء:</b> احذف الاسم والرقم الوطني ورقم المريض والهاتف قبل الرفع.</li>
        <li>يُقبل أيضًا ملف متوسطات جاهزة: التاريخ والمتوسط وعدد الفحوص لكل أسبوع.</li>
      </ul>
    </details>
  );
}

function Check({ data, mapping, setMapping, check, opts, setOpts, onRun, busy }) {
  const q = check?.quality;
  const cols = data.columns;
  const set = (patch) => setMapping({ ...mapping, ...patch });
  const pick = (key) => (
    <select value={mapping[key] || ""} onChange={(e) => set({ [key]: e.target.value || null })}>
      <option value="">اختر العمود</option>
      {cols.map((c) => <option key={c}>{c}</option>)}
    </select>
  );
  const groups = (check?.groups?.sufficiency || []).filter((g) => g.group !== "unknown" && (g.sufficient || g.group === "all"))
    .filter((g, i, a) => a.findIndex((x) => x.group === g.group) === i);
  return (
    <section className="stCard">
      <h1>هكذا قرأ البرنامج ملفك</h1>
      <p className="tyP">راجع هذه السطور وصحّح ما يلزم، ثم ارسم المنحنى.</p>
      <div className="tyForm">
        <label><b>عمود التاريخ</b>{pick("date_col")}
          {q?.date_example && <small>مثال من ملفك: <LTR>{q.date_example[0]}</LTR> قُرئ <LTR>{q.date_example[1]}</LTR> (سنة-شهر-يوم)</small>}</label>
        {mapping.date_guess && <label><b>ترتيب التاريخ</b>
          <select value={mapping.dayfirst ? "d" : "m"} onChange={(e) => set({ dayfirst: e.target.value === "d" })}>
            <option value="d">اليوم ثم الشهر</option><option value="m">الشهر ثم اليوم</option>
          </select>
          {mapping.date_guess === "assumed_day_first" && <small>لا يظهر من الملف أيهما أولًا. تأكد من الاختيار.</small>}</label>}
        <label><b>عمود قيمة الهيموغلوبين</b>{pick("value_col")}</label>
        <label><b>وحدة القياس في ملفك</b>
          <select value={mapping.unit_col ? `col:${mapping.unit_col}` : mapping.declared_unit || ""} onChange={(e) => {
            const v = e.target.value;
            set(v.startsWith("col:") ? { unit_col: v.slice(4), declared_unit: null } : { unit_col: null, declared_unit: v || null });
          }}>
            <option value="">اختر الوحدة</option>
            {mapping.unit_col && <option value={`col:${mapping.unit_col}`}>مكتوبة في العمود {mapping.unit_col}</option>}
            {mapping.declared_unit === "mmol/L" && <option value="mmol/L">mmol/L</option>}
            {UNITS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}
          </select>
          {mapping.unit_guess === "size" && <small>لا يذكر الملف الوحدة، واستنتجناها من حجم الأرقام. تأكد منها.</small>}
          {!mapping.unit_col && !mapping.declared_unit && <small className="tyBad">الوحدة غير واضحة في الملف. اخترها، فالتخمين الخاطئ يفسد النتيجة.</small>}</label>
        {(q?.plain_mmol_rows > 0 || mapping.declared_unit === "mmol/L") && <label><b>نوع وحدة mmol/L</b>
          <select value={mapping.mmol_form || ""} onChange={(e) => set({ mmol_form: e.target.value || null })}>
            <option value="">اختر النوع</option>
            <option value="fe">Hb(Fe): القيم المعتادة بين 7 و12 تقريبًا</option>
            <option value="hb4">Hb4: القيم المعتادة بين 2 و3 تقريبًا</option>
          </select>
          <small>لهذه الوحدة نوعان يختلفان أربعة أضعاف.</small></label>}
        <label><b>التجميع</b>
          <select value={opts.period} onChange={(e) => setOpts({ ...opts, period: e.target.value })}>
            <option value="W">متوسط كل أسبوع</option><option value="M">متوسط كل شهر</option>
          </select></label>
        {groups.length > 1 && <label><b>الفئة العمرية</b>
          <select value={opts.group} onChange={(e) => setOpts({ ...opts, group: e.target.value })}>
            {groups.map((g) => <option key={g.group} value={g.group}>{g.label_ar}</option>)}
          </select></label>}
      </div>
      {q?.conversions?.map((c) => (
        <p className="tyConvert" key={c.from}>
          <b>تحويل الوحدة:</b> {c.rows.toLocaleString("en")} نتيجة من <LTR>{c.from}</LTR> إلى <LTR>{c.to}</LTR>.
          مثال: <LTR>{c.example_from} {c.from} × {c.factor} = {c.example_to} {c.to}</LTR>
        </p>
      ))}
      {q && !q.blocking_errors.length && <p className="tyP">
        سيُستخدم {q.n_usable_rows.toLocaleString("en")} من {q.n_rows.toLocaleString("en")} صف
        {q.n_excluded_rows > 0 && <>، واستُبعد {q.n_excluded_rows.toLocaleString("en")}: {Object.entries(q.exclusion_reasons).map(([r, n]) => `${reasonAr(r)} (${n})`).join("، ")}</>}.
        لا يغيّر البرنامج أي نتيجة ولا يملأ أي قيمة ناقصة.
      </p>}
      {q?.blocking_errors.map((e) => <p className="tyBad" key={e}>{arMessage(e)}</p>)}
      <div className="stMove"><button type="button" disabled={busy || !q?.ok} onClick={onRun}>{busy ? "لحظة…" : "ارسم المنحنى"}</button></div>
    </section>
  );
}

function Result({ result, sc, info, busy, onAgain, onError }) {
  const [view, setView] = useState("mean");
  const it = result.interpretation;
  const tone = { none: "ok", isolated: "wait", new: "wait", mixed: "wait" }[it.pattern] || "bad";
  const down = (path) => save(path).catch(onError);
  return (
    <section className="stCard">
      {sc && <p className="stSynth">حالة اختبار «{sc.name}»، بيانات اصطناعية أنشأها الحاسوب</p>}
      <div className={`tyVerdict ${tone}`} role="status">
        <span aria-hidden="true">{{ ok: "✓", wait: "؟", bad: "!" }[tone]}</span>
        <div><h1>{it.headline}</h1><p>{it.summary}</p></div>
      </div>
      <div className="tyTabs" role="group" aria-label="اختر المنحنى">
        {Object.entries(VIEWS).map(([k, v]) => <button key={k} type="button" aria-pressed={view === k} onClick={() => setView(k)}>{v.name}</button>)}
      </div>
      <p className="tyP">{VIEWS[view].say}</p>
      <Curve result={result} view={view} />
      {sc && <Truth sc={sc} info={info} result={result} />}
      <h2>ماذا تعني النتيجة؟</h2>
      <dl className="tyWhy">{it.points.map((p) => <div key={p.title}><dt>{p.title}</dt><dd>{p.text}</dd></div>)}</dl>
      <h2>قبل الاعتماد على هذه النتيجة</h2>
      <ul className="stLimits">{it.cautions.map((x) => <li key={x}>{x}</li>)}</ul>
      <div className="tyActions">
        {sc && <button type="button" disabled={busy} onClick={onAgain}>عينة جديدة من الحالة نفسها</button>}
        {sc && <button type="button" onClick={() => down(`/scenarios/${sc.key}/file?draw=${sc.draw}`)}>نزّل ملف هذه الحالة</button>}
        <button type="button" onClick={() => down(`/analyses/${result.analysis_id}/export/html`)}>نزّل التقرير</button>
      </div>
    </section>
  );
}

export default function TryPage() {
  const [info, setInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState(null);
  const [mapping, setMap] = useState(null);
  const [check, setCheck] = useState(null);
  const [opts, setOpt] = useState({ period: "W", group: "all" });
  const [result, setResult] = useState(null);
  const [sc, setSc] = useState(null);
  const [drag, setDrag] = useState(false);
  const file = useRef(null), out = useRef(null), turn = useRef(0);

  const fail = (e) => setError(arMessage(e.message));
  useEffect(() => { engine.scenarios().then(setInfo, fail); }, []);
  useEffect(() => { if (data || result) out.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }, [data, result]);

  // Only the newest request may change the page.
  async function run(fn) {
    const me = ++turn.current;
    setBusy(true);
    setError("");
    try { await fn(() => me === turn.current); } catch (e) { if (me === turn.current) fail(e); }
    if (me === turn.current) setBusy(false);
  }
  const review = (ds, m, o) => run(async (live) => {
    setCheck(null);
    setResult(null);
    const v = await engine.validate(ds.dataset_id, m, { period: o.period });
    if (live()) setCheck(v);
  });
  function setMapping(m) { setMap(m); review(data, m, opts); }
  function setOpts(o) { setOpt(o); review(data, mapping, o); }
  const upload = (f) => f && run(async (live) => {
    setSc(null); setData(null); setResult(null); setCheck(null);
    const ds = await engine.upload(f);
    if (!live()) return;
    const m = { ...ds.suggested_mapping, label_col: null };
    const o = { period: "W", group: "all" };
    setData(ds); setMap(m); setOpt(o);
    review(ds, m, o);
  });
  const analyse = () => run(async (live) => {
    const { result: r } = await engine.analyse(data.dataset_id, mapping, opts);
    if (live()) setResult(r);
  });
  const open = (s, draw = 1) => run(async (live) => {
    setData(null); setCheck(null); setSc({ ...s, draw });
    if (s.key !== sc?.key) setResult(null);
    const ds = await engine.loadScenario(s.key, draw);
    const { result: r } = await engine.analyse(ds.dataset_id, ds.suggested_mapping, {});
    if (live()) setResult(r);
  });

  return (
    <div className="st ty">
      <section className="stCard">
        <TryKind now="hb" />
        <h1>جرّب فحوص الهيموغلوبين</h1>
        <p className="stSay">اختر ملف فحوصات أو حالة جاهزة، وسيرسم البرنامج المنحنى ويشرح النتيجة.</p>
        {!info && !error && <p className="tyWait" role="status">{IN_BROWSER ? "يُجهَّز البرنامج… قد يستغرق ذلك دقيقة في أول مرة." : "يُجهَّز البرنامج…"}</p>}
        <div className="tyTwo">
          <div>
            <h2>ملف فحوصات</h2>
            <button type="button" className={`tyDrop${drag ? " drag" : ""}`} disabled={!info} onClick={() => file.current.click()}
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
              onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files[0]); }}>
              <b>اختر ملفًا أو اسحبه إلى هنا</b><span>CSV أو Excel، بلا أسماء</span>
            </button>
            <input ref={file} type="file" accept=".csv,.xlsx" hidden onChange={(e) => { upload(e.target.files[0]); e.target.value = ""; }} />
            {IN_BROWSER && <p className="tyP">يبقى الملف على جهازك ولا يُرسَل إلى الإنترنت.</p>}
            <Format />
          </div>
          <div>
            <h2>حالات اختبار جاهزة</h2>
            <div className="tyCases">
              {info?.scenarios.map((s) => <button key={s.key} type="button" aria-pressed={sc?.key === s.key} onClick={() => open(s)}>{s.name}</button>)}
            </div>
            <p className="tyP">بيانات اصطناعية نعرف مسبقًا ما حدث فيها، لنختبر هل ينتبه البرنامج.</p>
          </div>
        </div>
      </section>
      <div ref={out} className="tyOut">
        {error && <p className="tyBad stCard" role="alert">{error}</p>}
        {busy && !result && !data && <p className="stCard tyWait" role="status">جارٍ التحليل… بضع ثوانٍ</p>}
        {data && <Check {...{ data, mapping, setMapping, check, opts, setOpts, busy }} onRun={analyse} />}
        {result && <Result key={result.analysis_id} {...{ result, sc, info, busy }} onAgain={() => open(sc, sc.draw + 1)} onError={fail} />}
      </div>
      {info && <AllCases info={info} />}
    </div>
  );
}
