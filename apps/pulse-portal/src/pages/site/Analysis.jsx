// Page 2: load a file (or ready data) -> cleaned automatically -> weekly points and usual level -> one clear result.
// Everything is calculated by the Python engine (research/pulse_engine/white_file.py); nothing is calculated here.
import React, { useEffect, useRef, useState } from "react";
import { engine, IN_BROWSER } from "../workspace/api.js";
import { arMessage } from "../workspace/text.js";
import story from "../story/white_story.json";
import { Badge, LEVELS, LTR, METHODS, count, day, month, per1000, weekNo, weekText, weeksCount } from "./bits.jsx";

/* ---------------------------------------------------------------- the curve */

function Curve({ result, at, setAt, shifted }) {
  const all = result.series;
  const long = all.length > 110;
  const [whole, setWhole] = useState(false);
  const from = long && !whole ? all.findIndex((r) => r.phase === "watch") : 0;
  const rows = all.slice(from);
  const box = useRef(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, []);

  const H = 300, L = 42, up = 30, down = H - 36;
  const usual = result.usual * 10;
  const vals = rows.filter((r) => r.high !== null).map((r) => r.high * 10);
  const top = Math.max(...vals, usual) * 1.12;
  const step = [5, 10, 20, 25, 50, 100, 200, 250].find((s) => s >= top / 4) || 250;
  const gap = (w - L - 16) / Math.max(1, rows.length - 1);
  const x = (i) => L + 6 + i * gap, y = (v) => down - (v / top) * (down - up);
  const learned = rows.map((r, i) => (r.phase === "usual" ? i : -1)).filter((i) => i >= 0);
  let pen = "M";
  const line = rows.map((r, i) => {
    if (r.high === null) { pen = "M"; return ""; }
    const d = `${pen}${x(i).toFixed(1)} ${y(r.high * 10).toFixed(1)}`; pen = "L"; return d;
  }).join("");
  // Month names, or years in a long view, only where there is room.
  const cut = rows.length > 110 ? 4 : 7;
  let last = -1e9;
  const no = (d) => weekNo(d, all[0].week);
  const ticks = rows.map((r, i) => [r.week, i]).filter(([d], i) => i > 0 && (shifted ? no(d) % (cut === 4 ? 20 : 5) === 0 : d.slice(0, cut) !== rows[i - 1].week.slice(0, cut)))
    .filter(([, i]) => (x(i) - last > 84 && x(i) < w - 36 ? ((last = x(i)), true) : false));
  const pick = (e) => {
    const i = Math.round((e.clientX - e.currentTarget.getBoundingClientRect().left - L - 6) / gap);
    if (rows[i]?.level) setAt(from + i);
  };
  const sel = at - from;
  return (
    <div className="curve">
      <div className="key">
        <span><i className="dot" />كل نقطة أسبوع</span><span><i className="dash" />خط الأساس (المعتاد)</span>
        <span><Badge level="watch" />مراقبة</span><span><Badge level="alert" />تنبيه</span>
        {learned.length > 0 && <span><i className="learn" />أسابيع تعلّم المعتاد</span>}
      </div>
      <div ref={box} style={{ minHeight: H }}>
        {w > 0 && (
          <svg width={w} height={H} direction="ltr" role="img" aria-label="النتائج المرتفعة من كل 1000 في كل أسبوع. الجدول أسفل الصفحة يعرض الأرقام نفسها." onPointerMove={(e) => e.pointerType === "mouse" && pick(e)} onClick={pick}>
            {learned.length > 0 && <rect className="learn" x={x(learned[0]) - 4} y={up} width={(learned.at(-1) - learned[0]) * gap + 8} height={down - up} />}
            {Array.from({ length: Math.floor(top / step) + 1 }, (_, k) => k * step).map((v) => (
              <g key={v}><path className="grid" d={`M${L} ${y(v)}H${w}`} /><text x={L - 7} y={y(v) + 5} textAnchor="end">{v}</text></g>
            ))}
            {ticks.map(([d, i]) => <text key={d} x={x(i)} y={H - 10} textAnchor="middle">{shifted ? `أسبوع ${no(d)}` : cut === 4 ? d.slice(0, 4) : month(d)}</text>)}
            <path className="base" d={`M${L} ${y(usual)}H${w}`} />
            <path className="line" d={line} />
            <text className="usual" x={w - 16} y={y(usual) + 18} textAnchor="end">المعتاد {Math.round(usual)}</text>
            {sel >= 0 && <path className="here" d={`M${x(sel)} ${up}V${down}`} />}
            {gap > 5 && rows.map((r, i) => r.high !== null && <circle key={r.week} className="cell" cx={x(i)} cy={y(r.high * 10)} r={Math.min(4, gap / 2)} />)}
            {rows.map((r, i) => (r.level === "alert" || r.level === "watch") && (
              <g key={r.week} className={`flag ${r.level}`} transform={`translate(${x(i)} ${y(r.high * 10)})`}>
                <circle r={(r.level === "alert" ? 9 : 7) - (gap < 9 ? 1.5 : 0)} /><text y={r.level === "alert" ? 5 : 4} textAnchor="middle">{LEVELS[r.level].sign}</text>
              </g>
            ))}
          </svg>
        )}
      </div>
      {long && <button type="button" className="link" onClick={() => setWhole(!whole)}>{whole ? "اعرض فترة المراقبة فقط" : "اعرض كل السنوات"}</button>}
    </div>
  );
}

/* ---------------------------------------------- how the usual line is made */

function Baseline({ result, real }) {
  const weeks = result.series.filter((r) => r.phase === "usual" && r.high !== null);
  const v = weeks.map((r) => r.high * 10), lo = Math.min(...v), hi = Math.max(...v), one = weeks[0];
  const x = (i) => 14 + (i / (v.length - 1)) * 292, y = (n) => 104 - ((n - lo) / (hi - lo)) * 88;
  return (
    <section>
      <h2>كيف رُسم خط الأساس؟</h2>
      <ol className="how">
        <li><b>نحسب كل أسبوع</b>
          <p className="sum3" dir="ltr">{count(one.n_high)} ÷ {count(one.n)} × 1000 = <strong>{per1000(one.high)}</strong></p>
          <span>في الأسبوع الأول من فترة التعلّم: {count(one.n_high)} نتيجة مرتفعة من {count(one.n)} فحصًا، أي {per1000(one.high)} من كل 1000.</span></li>
        <li><b>نجمع {weeksCount(weeks.length)}</b>
          <svg viewBox="0 0 320 120" direction="ltr" aria-hidden="true">
            {v.map((n, i) => <circle key={weeks[i].week} className="cell" cx={x(i)} cy={y(n)} r={v.length > 60 ? 3 : 5} />)}
            <path className="base" d={`M0 ${y(result.usual * 10)}H320`} />
          </svg>
          <span>أقل أسبوع كان {Math.round(lo)}، وأعلى أسبوع {Math.round(hi)}.</span></li>
        <li><b>نأخذ المتوسط</b>
          <p className="sum3"><strong>{per1000(result.usual)}</strong></p>
          <span>هذا هو خط الأساس. معناه: في الوقت المعتاد نتوقع نحو {per1000(result.usual)} نتيجة مرتفعة من كل 1000 فحص.</span></li>
      </ol>
      {real && <p className="soft">أسابيع التعلّم هنا من أيار إلى أيلول، بعيدًا عن موجة الشتاء. حددناها قبل الاختبار النهائي.</p>}
    </section>
  );
}

/* ------------------------------------------------------ the three methods */

function Votes({ result, at, setAt, shifted }) {
  const seen = result.series.map((r, i) => i).filter((i) => result.series[i].level);
  const r = result.series[at], n = seen.indexOf(at);
  const votes = Object.values(r.over).filter(Boolean).length;
  return (
    <section>
      <h2>ماذا رأت الطرق الثلاث؟</h2>
      <div className="week">
        <button type="button" disabled={n === 0} onClick={() => setAt(seen[n - 1])}>السابق</button>
        <p><b>{shifted ? `الأسبوع ${weekNo(r.week, result.series[0].week)}` : weekText(r.week)}</b>{per1000(r.high)} نتيجة مرتفعة من كل 1000</p>
        <button type="button" disabled={n === seen.length - 1} onClick={() => setAt(seen[n + 1])}>التالي</button>
      </div>
      <ul className="votes">
        {METHODS.map((m) => {
          const o = r.over[m.key], v = r[m.key];
          return (
            <li key={m.key} className={o === null ? "off" : o ? "yes" : "no"}>
              <b>{m.nick} <LTR className="en">{m.name}</LTR></b><span>{m.ask}</span>
              <div className="bar" aria-hidden="true"><i style={{ width: `${Math.min(100, (v || 0) * 70)}%` }} /><em /></div>
              <strong>{o === null ? "لا تشارك: تحتاج 3 سنوات سابقة" : o ? "نعم، تجاوز الحد" : "لا"}</strong>
            </li>
          );
        })}
      </ul>
      <p className={`sum ${r.level}`} role="status"><Badge level={r.level} />{votes === 0 ? "لم تر أي طريقة تغيّرًا" : votes === 1 ? "طريقة واحدة رأت تغيّرًا" : votes === 2 ? "طريقتان رأتا تغيّرًا" : "الطرق الثلاث رأت تغيّرًا"}: <b>{LEVELS[r.level].name}</b></p>
    </section>
  );
}

/* ------------------------------------------------------------- the result */

// Why an alert can appear in the generated files where nothing is wrong.
const WHY = {
  stable: "الأرقام تعلو وتنخفض كل أسبوع بالصدفة، وأحيانًا تعلو كثيرًا فيظهر تنبيه مع أن شيئًا لم يتغير.",
  season: "الشتاء رفع النتائج قليلًا كعادته، فظهر تنبيه مع أنه لا توجد موجة.",
};

function Result({ data, example }) {
  const r = data.result, e = r.explain;
  const [at, setAt] = useState(r.series.findLastIndex((s) => s.level));
  const [table, setTable] = useState(false);
  const shifted = Boolean(example?.shifted);
  const tone = { ok: "normal", wait: "watch", bad: "alert" }[e.tone];
  return (
    <>
      {example && WHY[example.key] && tone === "alert" &&
        <p className="note"><b>هذا إنذار كاذب.</b> {WHY[example.key]} يحدث ذلك في نحو {Math.round(100 * story.three[example.key].three.years_with_a_signal)} من كل 100 سنة كهذه، لذلك نتحقق بعد كل تنبيه.</p>}
      <section className={`verdict ${tone}`} role="status">
        <Badge level={tone} />
        <div><h1>{e.headline}</h1><p>{e.summary}</p>{e.past && <p>{e.past}</p>}</div>
        <dl><div><dt>ماذا يعني؟</dt><dd>{e.meaning}</dd></div><div><dt>ماذا نفعل؟</dt><dd>{e.action}</dd></div></dl>
      </section>
      {e.cautions.map((c) => <p className="note" key={c}>{c}</p>)}
      <section>
        <h2>النتائج المرتفعة من كل 1000 فحص</h2>
        <Curve {...{ result: r, at, setAt, shifted }} />
        <p className="soft">نعدّ نتيجة الكريات البيضاء مرتفعة إذا زادت على 10 آلاف خلية في الميكرولتر.</p>
      </section>
      <Baseline result={r} real={example?.real && !shifted} />
      <Votes {...{ result: r, at, setAt, shifted }} />
      {r.years.length >= 3 && !shifted && (
        <section>
          <h2>المعتاد سنة بعد سنة</h2>
          <ul className="years">{r.years.map((s) => <li key={s.year}><span>{s.year}</span><i style={{ width: `${(65 * s.high) / Math.max(...r.years.map((q) => q.high))}%` }} /><b>{per1000(s.high)}</b></li>)}</ul>
          <p className="soft">عدد النتائج المرتفعة من كل 1000 في كل سنة. كلما طالت المتابعة، عرفنا هل يتحرك خط الأساس نفسه.</p>
        </section>
      )}
      <button type="button" className="link" aria-expanded={table} onClick={() => setTable(!table)}>{table ? "أخفِ جدول الأسابيع" : "اعرض جدول الأسابيع"}</button>
      {table && <div className="scroll"><table>
        <thead><tr><th>الأسبوع</th><th>الفحوص</th><th>المرتفع من 1000</th>{METHODS.map((m) => <th key={m.key}><LTR>{m.name}</LTR></th>)}<th>القرار</th></tr></thead>
        <tbody>{r.series.filter((s) => s.level).map((s) => <tr key={s.week}><th>{shifted ? weekNo(s.week, r.series[0].week) : <LTR>{s.week}</LTR>}</th><td>{count(s.n)}</td><td>{per1000(s.high)}</td>
          {METHODS.map((m) => <td key={m.key}>{s.over[m.key] === null ? "لا تشارك" : s.over[m.key] ? "نعم" : "لا"}</td>)}<td>{LEVELS[s.level].name}</td></tr>)}</tbody>
      </table></div>}
    </>
  );
}

/* --------------------------------------------- what was done to the file */

function Cleaning({ data, change, busy, shifted }) {
  const { mapping: m, check: q, columns } = data;
  const set = (patch) => change({ ...data, mapping: { ...m, ...patch }, reference: undefined });
  const pick = (key, name) => (
    <label><b>{name}</b>
      <select value={m[key] || ""} onChange={(e) => set({ [key]: e.target.value || null })}>
        <option value="">اختر العمود</option>{columns.map((c) => <option key={c}>{c}</option>)}
      </select>
      {key === "date_col" && q.date_example && !shifted && <small>مثال: <LTR>{q.date_example[0]}</LTR> قرأناه {day(q.date_example[1])}</small>}
    </label>
  );
  const ref = q.reference || q.default_reference;
  const out = Object.entries(q.excluded);
  const few = q.weeks - q.usable_weeks;
  const ask = q.errors.length > 0 || m.unit_guess === "size" || m.date_guess === "assumed_day_first";
  return (
    <section>
      <h2>تنظيف الملف تلقائيًا</h2>
      {q.used !== undefined && (
        <ol className="clean">
          <li><b>قرأ</b><strong>{count(q.used)}</strong><span>نتيجة صالحة</span></li>
          <li><b>استبعد</b><strong>{count(out.reduce((a, [, n]) => a + n, 0))}</strong><span>{out.length ? out.map(([k, n]) => `${k}: ${count(n)}`).join("، ") : "لا توجد صفوف ناقصة"}{few > 0 && `. وترك ${weeksCount(few)}: فحوصها أقل من ${q.min_tests}${q.partial_weeks ? "، أو أسبوع غير كامل في أول الملف أو آخره" : ""}`}</span></li>
          <li><b>وحّد الوحدة</b><strong>{q.conversions.length ? count(q.conversions.reduce((a, c) => a + c.rows, 0)) : "✓"}</strong><span>{q.conversions.length ? <>مثال: <LTR>{count(q.conversions[0].from)} → {q.conversions[0].to}</LTR></> : m.kind === "weekly" ? "لا حاجة: الملف أعداد أسبوعية جاهزة" : "الوحدة صحيحة أصلًا"}</span></li>
          {data.result && <li><b>رسم خط الأساس</b><strong>{per1000(data.result.usual)}</strong><span>من كل 1000، من {data.result.reference_weeks} أسبوعًا</span></li>}
        </ol>
      )}
      {q.first_day === 0 && <p className="soft">أسابيع هذا الملف من الاثنين إلى الأحد كما وصلتنا. الملف الذي فيه تواريخ الفحوص نجمعه من الأحد إلى السبت.</p>}
      {q.errors.map((e) => <p className="bad" role="alert" key={e}>{e}</p>)}
      <details open={ask}>
        <summary>راجع القراءة أو غيّرها</summary>
        <div className="form" aria-busy={busy}>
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
            <label><b>وحدة القياس</b>
              <select value={m.unit_col ? "col" : m.unit || ""} onChange={(e) => set({ unit_col: null, unit: e.target.value || null, unit_guess: null })}>
                <option value="">اختر الوحدة</option>
                {m.unit_col && <option value="col">مكتوبة في العمود {m.unit_col}</option>}
                <option value="10^9/L">×10⁹/L أو K/µL، مثل 7.2</option><option value="cells/uL">خلية/ميكرولتر، مثل 7200</option>
              </select>
              {m.unit_guess === "size" && <small>لا يذكر الملف الوحدة، واستنتجناها من حجم الأرقام. تأكد منها.</small>}</label></>}
          <label><b>أقل عدد فحوص في الأسبوع</b>
            <select value={data.min_tests} onChange={(e) => change({ ...data, min_tests: +e.target.value })}>
              <option value="200">200 (المعتمد)</option><option value="100">100</option><option value="50">50</option>
            </select></label>
          {ref && [["من", 0], ["إلى", 1]].map(([name, k]) => (
            <label key={k}><b>أسابيع المعتاد: {name}</b>
              <select dir="ltr" value={ref[k]} onChange={(e) => change({ ...data, reference: ref.map((v, j) => (j === k ? e.target.value : v)) })}>
                {q.week_list.map((d) => <option key={d} value={d}>{shifted ? weekNo(d, q.week_list[0]) : d}</option>)}
              </select>
              {k === 0 && <small>اختر فترة هادئة لا موجة فيها.</small>}</label>
          ))}
        </div>
      </details>
    </section>
  );
}

function Format() {
  const table = (head, rows) => (
    <div className="scroll"><table dir="ltr"><thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.map((r) => <tr key={r[0]}>{r.map((v) => <td key={v}>{v}</td>)}</tr>)}</tbody></table></div>
  );
  return (
    <details>
      <summary>كيف يكون شكل الملف؟</summary>
      <p><b>إما كل صف نتيجة واحدة:</b></p>
      {table(["test_date", "wbc", "unit"], [["2025-01-06", "7.2", "10^9/L"], ["2025-01-07", "11400", "cells/uL"]])}
      <p><b>أو كل صف أسبوع كامل:</b> عدد الفحوص، وعدد النتائج فوق 10.</p>
      {table(["week_start", "n", "n_high"], [["2025-01-05", "1650", "112"], ["2025-01-12", "1702", "121"]])}
      <p>نحتاج إلى 200 نتيجة في الأسبوع، و13 أسبوعًا على الأقل. مع أكثر من 3 سنوات تعمل الطرق الثلاث كلها.</p>
    </details>
  );
}

/* --------------------------------------------------------------- the page */

// The order in which the students show the page. The weeks were chosen to show each outcome (see white_file.py).
const TOUR = ["real_calm", "real_first", "real_alert", "stable"];
const needsAnswer = ({ check: q, mapping: m, result }) => !result || q.errors.length > 0 || m.unit_guess === "size" || m.date_guess === "assumed_day_first";


export default function Analysis() {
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
        setData({ ...r, turn: me });
        if (fresh) setTimeout(() => out.current?.scrollIntoView({ block: "start" }), 50);
      }
    } catch (e) { if (me === turn.current) setError(arMessage(e.message)); }
    if (me === turn.current) setBusy(false);
  }
  const upload = (f) => { if (f && examples) { setExample(null); run(() => engine.whiteUpload(f), true); } };
  const open = (x, draw = 1) => { setExample({ ...x, draw }); run(() => engine.whiteExample(x.key, draw), true); };
  const save = async () => {
    const { url, name } = await engine.file(`/white/examples/${example.key}?draw=${example.draw}`);
    Object.assign(document.createElement("a"), { href: url, download: name }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  };
  const change = (next) => {
    setData(next);
    run(async () => ({ ...next, ...(await engine.whiteRun(next.dataset_id, { mapping: next.mapping, min_tests: next.min_tests, reference: next.reference })) }));
  };
  const tour = TOUR.map((k) => (examples || []).find((x) => x.key === k)).filter(Boolean);
  const step = example ? TOUR.indexOf(example.key) : -1;
  const steps = (
    <ol className="tour">{tour.map((x, i) => <li key={x.key}><button type="button" disabled={busy} aria-pressed={i === step} onClick={() => open(x)}><i>{i + 1}</i>{x.name}</button></li>)}</ol>
  );
  const cleaning = data && <Cleaning shifted={Boolean(example?.shifted)} {...{ data, change, busy }} />;
  const cleanFirst = data && (needsAnswer(data) || example?.key === "messy");
  const cards = (keep, cls = "") => (
    <div className={`cards ${cls}`}>{(examples || []).filter(keep).map((x) => <button key={x.key} type="button" disabled={busy} aria-pressed={example?.key === x.key} onClick={() => open(x)}>{x.name}</button>)}</div>
  );

  return (
    <div className="analysis">
      <section className="load">
        <div className="wrap">
          <h1>حمّل الفحوص</h1>
          <div className="two">
            <div>
              <button type="button" className={`drop${drag ? " drag" : ""}`} disabled={!examples} onClick={() => file.current.click()}
                onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
                onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files[0]); }}>
                <svg viewBox="0 0 48 48" aria-hidden="true"><path d="M24 32V9m-10 9 10-10 10 10M7 31v8h34v-8" /></svg>
                <b>اختر ملف الكريات البيضاء</b><span>Excel أو CSV، بلا أسماء ولا أرقام مرضى</span>
              </button>
              <input ref={file} type="file" accept=".csv,.xlsx" hidden onChange={(e) => { upload(e.target.files[0]); e.target.value = ""; }} />
              {IN_BROWSER && <p className="soft">يبقى الملف على جهازك، ولا نحفظه.</p>}
              <Format />
            </div>
            <div>
              <h2>أو جرّب بيانات جاهزة</h2>
              {examples ? <>
                {steps}
                <p className="soft">1 و2 و3: ثلاثة أسابيع متتالية من مستشفى حقيقي. 4: بيانات مولّدة بالحاسوب. اخترنا هذه الأسابيع لنعرض كل النتائج، والبرنامج يحسبها من البيانات.</p>
                <details>
                  <summary>أمثلة أخرى</summary>
                  <h3>بيانات حقيقية: مستشفيان آخران</h3>{cards((x) => x.real && !TOUR.includes(x.key))}
                  <h3>بيانات مولّدة بالحاسوب</h3>{cards((x) => !x.real && !TOUR.includes(x.key))}
                </details></>
                : !error && <p role="status">{IN_BROWSER ? "يُجهَّز البرنامج… قد يستغرق ذلك دقيقة في أول مرة." : "يُجهَّز البرنامج…"}</p>}
            </div>
          </div>
        </div>
      </section>
      <div ref={out} className="wrap out">
        {step >= 0 && steps}
        {error && <p className="bad" role="alert">{error}</p>}
        {busy && !data && <p role="status">جارٍ التحليل…</p>}
        {data && example && <p className="about"><b>{example.name}.</b> {example.about}{example.chosen && ` ${example.draw === 1 ? example.chosen : "هذه عينة أخرى لم نخترها، ونعرضها كما خرجت."}`}{" "}
          <button type="button" className="link" onClick={save}>نزّل الملف</button>
          {!example.real && <>{" · "}<button type="button" className="link" disabled={busy} onClick={() => open(example, example.draw + 1)}>جرّب عينة أخرى</button></>}</p>}
        {cleanFirst && cleaning}
        {data?.result && <Result key={data.turn} {...{ data, example }} />}
        {!cleanFirst && cleaning}
      </div>
    </div>
  );
}
