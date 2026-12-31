// "Try it" for white blood cells: upload a file (or open an example), see how it was read and
// converted, then one curve with the three levels and a plain explanation. Everything is calculated
// by the Python engine (research/pulse_engine/white_file.py) with the rule of the five screens.
import React, { useEffect, useRef, useState } from "react";
import { engine, IN_BROWSER } from "../workspace/api.js";
import { arMessage } from "../workspace/text.js";
import { C, Draw, T } from "../story/draw.jsx";
import { TryKind } from "./TryKind.jsx";
import "../story/story.css";
import "./try.css";

const LTR = ({ children }) => <bdi dir="ltr">{children}</bdi>;
const HIGH = "#6a4ce2";
const LEVEL = { normal: ["طبيعي", C.usual, "✓"], watch: ["نراقب", "#b45309", "؟"], alert: ["تنبيه", C.stop, "!"] };
const UNIT = { "10^9/L": "×10⁹/L", "cells/uL": "خلية/ميكرولتر" };
const count = (n) => n.toLocaleString("en");

function Curve({ result }) {
  const rows = result.series, [at, setAt] = useState(null);
  const vals = rows.map((r) => r.high).filter((v) => v !== null);
  const top = Math.max(...vals, result.usual) * 1.12;
  const raw = top / 4, step = [0.5, 1, 2, 5, 10, 20, 25].find((s) => s >= raw) || 25;
  const band = rows.map((r, i) => (r.phase === "usual" ? i : -1)).filter((i) => i >= 0);
  const h = at === null ? null : rows[at];
  return (
    <div>
      <div className="tyLevels">
        {Object.values(LEVEL).slice(1).map(([n, c, s]) => <span key={n}><i style={{ background: c }}>{s}</i>{n}</span>)}
        <span><i style={{ background: "#d5ebe7" }} />أسابيع تعلّم المعتاد</span>
      </div>
      <Draw height={310} label={result.explain.headline}>
        {(w) => {
          const L = 44, up = 16, down = 270, gap = (w - L - 14) / Math.max(1, rows.length - 1);
          const x = (i) => L + 6 + i * gap, y = (v) => down - (v / top) * (down - up);
          let pen = "M";
          const line = rows.map((r, i) => {
            if (r.high === null) { pen = "M"; return ""; }
            const d = `${pen}${x(i).toFixed(1)},${y(r.high).toFixed(1)}`; pen = "L"; return d;
          }).join("");
          return (
            <g onPointerLeave={() => setAt(null)} onPointerMove={(e) => {
              const i = Math.round((e.clientX - e.currentTarget.ownerSVGElement.getBoundingClientRect().left - L - 6) / gap);
              setAt(i >= 0 && i < rows.length ? i : null);
            }}>
              <rect width={w} height="310" fill="transparent" />
              <rect x={x(band[0]) - gap / 2} y={up} width={(band.at(-1) - band[0] + 1) * gap} height={down - up} fill="#d5ebe7" opacity=".6" />
              {Array.from({ length: Math.floor(top / step) + 1 }, (_, k) => k * step).map((v) => (
                <g key={v}><line x1={L} x2={w} y1={y(v)} y2={y(v)} stroke="#e2e8f0" /><T x={L - 6} y={y(v) + 5} size={13} color={C.soft} anchor="end">{v}%</T></g>
              ))}
              <line x1={L} x2={w} y1={y(result.usual)} y2={y(result.usual)} stroke={C.usual} strokeWidth="2" strokeDasharray="7 5" />
              <path d={line} fill="none" stroke={HIGH} strokeWidth="2.5" strokeLinejoin="round" />
              {h && <line x1={x(at)} x2={x(at)} y1={up} y2={down} stroke={C.dot} />}
              {rows.map((r, i) => (r.level === "alert" || r.level === "watch") && (
                <g key={r.week} transform={`translate(${x(i)},${y(r.high)})`}>
                  <circle r={r.level === "alert" ? 8 : 6} fill={LEVEL[r.level][1]} stroke="#fff" strokeWidth="2" />
                  {r.level === "alert" && <text y="4" textAnchor="middle" style={{ fill: "#fff", fontSize: 12, fontWeight: 700 }}>!</text>}
                </g>
              ))}
              <T x={L} y={298} size={13} color={C.soft} anchor="start">{rows[0].week}</T>
              <T x={w - 2} y={298} size={13} color={C.soft} anchor="end">{rows.at(-1).week}</T>
            </g>
          );
        }}
      </Draw>
      <p className="tyRead">
        {!h ? "الخط المتقطع هو المعتاد. مرّر المؤشر أو إصبعك على الرسم لقراءة أي أسبوع."
          : <>أسبوع <LTR>{h.week}</LTR>: {h.high === null ? `عدد النتائج قليل (${count(h.n)})، فلا يُحسب` : <><LTR>{h.high.toFixed(1)}%</LTR> مرتفعة، من {count(h.n)} نتيجة{h.level && `، ${LEVEL[h.level][0]}`}</>}</>}
      </p>
    </div>
  );
}

function Format() {
  const table = (head, rows) => (
    <div className="tyScroll"><table dir="ltr"><thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.map((r) => <tr key={r[0]}>{r.map((v) => <td key={v}>{v}</td>)}</tr>)}</tbody></table></div>
  );
  return (
    <details className="tyFormat">
      <summary>كيف يجب أن يكون الملف؟</summary>
      <p><b>إما نتائج فردية:</b> كل صف نتيجة فحص واحدة.</p>
      {table(["test_date", "wbc", "unit"], [["2025-01-06", "7.2", "10^9/L"], ["2025-01-07", "11400", "cells/uL"]])}
      <p><b>أو أعداد أسبوعية جاهزة:</b> عدد الفحوص، وعدد النتائج فوق 10.</p>
      {table(["week_start", "n", "n_high"], [["2025-01-06", "1650", "112"], ["2025-01-13", "1702", "121"]])}
      <ul>
        <li><b>الوحدات:</b> <LTR>×10⁹/L</LTR> و<LTR>10³/µL</LTR> و<LTR>K/µL</LTR> متساوية. أما <LTR>cells/µL</LTR> و<LTR>/mm³</LTR> فيقسمها البرنامج على 1000 وحده، ويعرض لك مثالًا.</li>
        <li><b>العدد:</b> 200 نتيجة أو أكثر كل أسبوع.</li>
        <li><b>المدة:</b> 13 أسبوعًا على الأقل، والأفضل سنة أو أكثر.</li>
        <li><b>بلا أسماء:</b> احذف الاسم والرقم الوطني ورقم المريض والهاتف قبل الرفع.</li>
      </ul>
    </details>
  );
}

function Check({ data, change, busy }) {
  const { mapping: m, check: q, columns } = data;
  const set = (patch) => change({ ...data, mapping: { ...m, ...patch } });
  const pick = (key, name) => (
    <label><b>{name}</b>
      <select value={m[key] || ""} onChange={(e) => set({ [key]: e.target.value || null })}>
        <option value="">اختر العمود</option>{columns.map((c) => <option key={c}>{c}</option>)}
      </select>
      {key === "date_col" && q.date_example && <small>مثال: <LTR>{q.date_example[0]}</LTR> قُرئ <LTR>{q.date_example[1]}</LTR> (سنة-شهر-يوم)</small>}
    </label>
  );
  const ref = q.reference || q.default_reference;
  return (
    <section className="stCard">
      <h1>هكذا قرأ البرنامج الملف</h1>
      {q.used !== undefined && <p className="tyP">
        قرأ {count(q.used)} نتيجة{q.usable_weeks !== undefined && <>، في {count(q.usable_weeks)} أسبوعًا صالحًا</>}.
        {Object.keys(q.excluded).length > 0 && <> واستبعد من الصفوف: {Object.entries(q.excluded).map(([k, n]) => `${k} (${count(n)})`).join("، ")}.</>}
        {" "}لا يغيّر البرنامج أي نتيجة ولا يملأ أي أسبوع ناقص.
      </p>}
      {q.conversions.map((c) => (
        <p className="tyConvert" key={c.from}><b>تحويل الوحدة:</b> {count(c.rows)} نتيجة قُسمت على 1000. مثال: <LTR>{count(c.from)} cells/µL = {c.to} ×10⁹/L</LTR></p>
      ))}
      {q.errors.map((e) => <p className="tyBad" role="alert" key={e}>{e}</p>)}
      <details className="tyFormat" open={q.errors.length > 0 || m.unit_guess === "size" || m.date_guess === "assumed_day_first"}>
        <summary>راجع القراءة أو غيّرها</summary>
        <div className="tyForm" aria-busy={busy}>
          <label><b>نوع الملف</b>
            <select value={m.kind} onChange={(e) => set({ kind: e.target.value })}>
              <option value="records">كل صف نتيجة واحدة</option><option value="weekly">كل صف أسبوع كامل</option>
            </select></label>
          {pick("date_col", "عمود التاريخ")}
          {m.date_guess && <label><b>ترتيب التاريخ</b>
            <select value={m.dayfirst ? "d" : "m"} onChange={(e) => set({ dayfirst: e.target.value === "d" })}>
              <option value="d">اليوم ثم الشهر</option><option value="m">الشهر ثم اليوم</option>
            </select>
            {m.date_guess === "assumed_day_first" && <small>لا يظهر من الملف أيهما أولًا. تأكد من الاختيار.</small>}</label>}
          {m.kind === "weekly" ? <>{pick("n_col", "عمود عدد الفحوص")}{pick("high_col", "عمود عدد النتائج فوق 10")}{!m.high_col && pick("pct_col", "أو عمود نسبتها")}</> : <>
            {pick("value_col", "عمود نتيجة الكريات البيضاء")}
            <label><b>وحدة القياس في الملف</b>
              <select value={m.unit_col ? "col" : m.unit || ""} onChange={(e) => set({ unit_col: null, unit: e.target.value || null, unit_guess: null })}>
                <option value="">اختر الوحدة</option>
                {m.unit_col && <option value="col">مكتوبة في العمود {m.unit_col}</option>}
                <option value="10^9/L">{UNIT["10^9/L"]} أو K/µL، مثل 7.2</option><option value="cells/uL">{UNIT["cells/uL"]}، مثل 7200</option>
              </select>
              {m.unit_guess === "size" && <small>لا يذكر الملف الوحدة، واستنتجناها من حجم الأرقام. تأكد منها.</small>}</label></>}
          <label><b>أقل عدد نتائج في الأسبوع</b>
            <select value={data.min_tests} onChange={(e) => change({ ...data, min_tests: +e.target.value })}>
              <option value="200">200 (المعتمد في المشروع)</option><option value="100">100</option><option value="50">50</option>
            </select></label>
          {ref && [["من", 0], ["إلى", 1]].map(([name, k]) => (
            <label key={k}><b>أسابيع المعتاد: {name}</b>
              <select dir="ltr" value={ref[k]} onChange={(e) => change({ ...data, reference: ref.map((v, j) => (j === k ? e.target.value : v)) })}>
                {q.week_list.map((d) => <option key={d}>{d}</option>)}
              </select>
              {k === 0 && <small>اختر أشهرًا هادئة لا موجة فيها. يبدأ البرنامج المراقبة بعدها.</small>}</label>
          ))}
        </div>
      </details>
    </section>
  );
}

function Result({ data, example, onAgain, busy }) {
  const r = data.result, e = r.explain;
  const [level, setLevel] = useState(null);
  const seen = r.series.filter((s) => s.level);
  const alerts = seen.filter((s) => s.level === "alert");
  return (
    <section className="stCard">
      {example && <p className="tyAbout"><b>{example.name}:</b> {example.about}
        {example.key === "stable" && (alerts.length ? " ظهر هنا إنذار كاذب، وتركناه كما خرج. في محاكاتنا يحدث ذلك في 27% من السنوات التي لا يتغير فيها شيء." : " لم يظهر تنبيه، وهذا هو المطلوب.")}</p>}
      <div className={`tyVerdict ${e.tone}`} role="status">
        <span aria-hidden="true">{{ ok: "✓", wait: "؟", bad: "!" }[e.tone]}</span>
        <div><h1>{e.headline}</h1><p>{e.summary}</p></div>
      </div>
      <h2>كم نتيجة مرتفعة من كل 100 في كل أسبوع؟</h2>
      <Curve result={r} />
      <h2>ماذا تعني النتيجة؟</h2>
      <dl className="tyWhy">{e.points.map((p) => <div key={p.title}><dt>{p.title}</dt><dd>{p.text}</dd></div>)}</dl>
      <h2>قبل الاعتماد على هذه النتيجة</h2>
      <ul className="stLimits">{e.cautions.map((x) => <li key={x}>{x}</li>)}</ul>
      <div className="tyActions">
        {example && !example.key.startsWith("real") && <button type="button" disabled={busy} onClick={onAgain}>عينة جديدة من الحالة نفسها</button>}
        {example && <button type="button" onClick={() => example.save()}>نزّل ملف هذا المثال</button>}
        <button type="button" aria-expanded={Boolean(level)} onClick={() => setLevel(!level)}>{level ? "أخفِ جدول الأسابيع" : "اعرض جدول الأسابيع"}</button>
      </div>
      {level && <div className="tyScroll"><table>
        <thead><tr><th>الأسبوع</th><th>النتائج</th><th>المرتفعة</th><th>EWMA من الحد</th><th>CUSUM من الحد</th><th>المستوى</th></tr></thead>
        <tbody>{seen.map((s) => <tr key={s.week}><th><LTR>{s.week}</LTR></th><td>{count(s.n)}</td><td>{s.high.toFixed(1)}%</td>
          <td>{Math.floor(s.ewma * 100)}%</td><td>{Math.floor(s.cusum * 100)}%</td><td>{LEVEL[s.level][0]}</td></tr>)}</tbody>
      </table></div>}
    </section>
  );
}

export default function TryWhite() {
  const [examples, setExamples] = useState(null);
  const [data, setData] = useState(null);
  const [example, setExample] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState(false);
  const file = useRef(null), out = useRef(null), turn = useRef(0);

  useEffect(() => { engine.whiteExamples().then((r) => setExamples(r.examples), (e) => setError(arMessage(e.message))); }, []);
  // Only the newest request may change the page.
  async function run(work, fresh) {
    const me = ++turn.current;
    setBusy(true); setError("");
    if (fresh) setData(null);
    try {
      const r = await work();
      if (me === turn.current) {
        setData(r);
        if (fresh) setTimeout(() => out.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
      }
    } catch (e) { if (me === turn.current) setError(arMessage(e.message)); }
    if (me === turn.current) setBusy(false);
  }
  const upload = (f) => { if (f) { setExample(null); run(() => engine.whiteUpload(f), true); } };
  const open = (x, draw = 1) => {
    setExample({ ...x, draw, save: async () => {
      const { url, name } = await engine.file(`/white/examples/${x.key}?draw=${draw}`);
      Object.assign(document.createElement("a"), { href: url, download: name }).click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    } });
    run(() => engine.whiteExample(x.key, draw), true);
  };
  const change = (next) => {
    setData(next);
    run(async () => ({ ...next, ...(await engine.whiteRun(next.dataset_id, { mapping: next.mapping, min_tests: next.min_tests, reference: next.reference })) }));
  };

  return (
    <div className="st ty">
      <section className="stCard">
        <TryKind now="white" />
        <h1>جرّب فحوص الكريات البيضاء</h1>
        <p className="stSay">ارفع ملفًا أو اختر مثالًا. يحسب البرنامج نسبة النتائج المرتفعة كل أسبوع، ثم يخبرك: طبيعي، أو نراقب، أو تنبيه.</p>
        {!examples && !error && <p className="tyWait" role="status">{IN_BROWSER ? "يُجهَّز البرنامج… قد يستغرق ذلك دقيقة في أول مرة." : "يُجهَّز البرنامج…"}</p>}
        <div className="tyTwo">
          <div>
            <h2>ملفك</h2>
            <button type="button" className={`tyDrop${drag ? " drag" : ""}`} disabled={!examples} onClick={() => file.current.click()}
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
              onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files[0]); }}>
              <b>اختر ملفًا أو اسحبه إلى هنا</b><span>CSV أو Excel، بلا أسماء</span>
            </button>
            <input ref={file} type="file" accept=".csv,.xlsx" hidden onChange={(e) => { upload(e.target.files[0]); e.target.value = ""; }} />
            {IN_BROWSER && <p className="tyP">يبقى الملف على جهازك ولا يُرسَل إلى الإنترنت.</p>}
            <Format />
          </div>
          <div>
            <h2>أمثلة جاهزة</h2>
            <div className="tyCases">
              {examples?.map((x) => <button key={x.key} type="button" aria-pressed={example?.key === x.key} onClick={() => open(x)}>{x.name}</button>)}
            </div>
            <p className="tyP">المستشفيان حقيقيان. الأمثلة الثلاثة الأخرى بيانات اصطناعية نعرف مسبقًا ما حدث فيها.</p>
          </div>
        </div>
      </section>
      <div ref={out} className="tyOut">
        {error && <p className="tyBad stCard" role="alert">{error}</p>}
        {busy && !data && <p className="stCard tyWait" role="status">جارٍ التحليل… بضع ثوانٍ</p>}
        {data && !example && <Check {...{ data, change, busy }} />}
        {data?.result && <Result {...{ data, example, busy }} onAgain={() => open(example, example.draw + 1)} />}
        {data && example && <Check {...{ data, change, busy }} />}
      </div>
    </div>
  );
}
