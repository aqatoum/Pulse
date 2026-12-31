// The main story of PULSE X: early warning from white blood cells, five screens.
// Nothing is calculated here. Every number comes from white_story.json, made by
// research/scripts/make_white_story.py from real public data (research/docs/PROTOCOL_WHITE_CELLS.md).
import React, { useState } from "react";
import { SUPERVISOR, TEAM } from "../workspace/text.js";
import Deck from "./Deck.jsx";
import { C, Draw, T } from "./draw.jsx";
import data from "./white_story.json";

const MONTHS = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"];
const day = (iso) => `${+iso.slice(8)} ${MONTHS[+iso.slice(5, 7) - 1]}`;
const weeks = (n) => (n === 1 ? "أسبوع" : n === 2 ? "أسبوعين" : n <= 10 ? `${n} أسابيع` : `${n} أسبوعًا`);
const LEAD = (Date.parse(data.official_start) - Date.parse(data.alert)) / 6048e5;
const HIGH = "#6a4ce2";

/* ------------------------------------------------------------- 1. problem */

function Steps() {
  const steps = ["عدوى تنتشر", "أشخاص يفحصون دمهم", "الطبيب يشخّص", "الحالة تُسجَّل رسميًا"];
  return (
    <ol className="wsSteps">
      {steps.map((s, i) => (
        <li key={s} className={i === 1 ? "us" : i === 3 ? "them" : ""}>
          <i>{i + 1}</i><b>{s}</b>
          {i === 1 && <span>هنا ينظر PULSE X</span>}
          {i === 3 && <span>هنا تبدأ الأرقام الرسمية</span>}
        </li>
      ))}
    </ol>
  );
}

/* ---------------------------------------------------------------- 2. idea */

function Hundred() {
  const [wave, setWave] = useState(false);
  const n = Math.round(wave ? data.wave : data.usual);
  // Fixed places, spread over the picture; the first ones stay when more are added.
  const places = [13, 58, 86, 31, 74, 47, 5, 92, 29, 66, 39, 80];
  return (
    <div className="wsHundred">
      <div className="stPick">
        <button type="button" aria-pressed={!wave} onClick={() => setWave(false)}>أسبوع معتاد</button>
        <button type="button" aria-pressed={wave} onClick={() => setWave(true)}>وقت موجة العدوى</button>
      </div>
      <svg viewBox="0 0 400 168" role="img" aria-label={`${n} نتائج مرتفعة من كل 100`}>
        {Array.from({ length: 100 }, (_, i) => {
          const on = places.slice(0, n).includes(i);
          const x = 10 + (i % 20) * 20, y = 18 + Math.floor(i / 20) * 33;
          return (
            <g key={i} transform={`translate(${x},${y})`} fill={on ? HIGH : "#cbd5e1"}>
              <circle cy="-6" r="5" /><path d="M-7,12 C-7,2 7,2 7,12 Z" />
              {on && <path d="M0,-17 l4,5 h-8 Z" />}
            </g>
          );
        })}
      </svg>
      <p className="wsCount" role="status"><b>{n}</b> نتائج مرتفعة تقريبًا من كل 100</p>
    </div>
  );
}

/* -------------------------------------------------------------- 3. method */

const LEVEL = {
  normal: { name: "طبيعي", say: "لا طريقة تجاوزت حدها", color: C.usual, sign: "✓" },
  watch: { name: "نراقب", say: "طريقة واحدة تجاوزت حدها", color: "#b45309", sign: "؟" },
  alert: { name: "تنبيه", say: "الطريقتان تجاوزتا الحد", color: C.stop, sign: "!" },
};

function Guards() {
  const rows = data.guards;
  const [i, setI] = useState(0);
  const r = rows[i], L = LEVEL[r.level];
  const guard = (name, hint, v, color) => (
    <div className="stGuard">
      <b>{name}</b><small>{hint}</small>
      <div className="stTube"><i style={{ height: `${Math.min(100, v * 100)}%`, background: color }} /></div>
      <span>{v > 1 ? "تجاوز الحد" : `${Math.floor(v * 100)}% من الحد`}</span>
    </div>
  );
  return (
    <div>
      <div className="stGuards">
        {guard("EWMA", "مثل معدّل العلامات", r.ewma, C.ewma)}
        <div className="wsLevel" role="status" style={{ "--c": L.color }}><i>{L.sign}</i><b>{L.name}</b><span>{L.say}</span></div>
        {guard("CUSUM", "مثل الحصّالة", r.cusum, C.cusum)}
      </div>
      <label className="stSlide" htmlFor="ws-week">
        <span>أسبوع {day(r.week)} 2024</span>
        <input id="ws-week" type="range" dir="ltr" min="0" max={rows.length - 1} value={i} onChange={(e) => setI(+e.target.value)} />
        <small>حرّك المؤشر لترى الأسابيع واحدًا بعد الآخر</small>
      </label>
    </div>
  );
}

/* ------------------------------------------------------------ 4. evidence */

function Panel({ field, max, ticks, title, mark, text, usual }) {
  const rows = data.line, k = rows.findIndex((r) => r.week === mark);
  return (
    <section className="wsPanel">
      <h2>{title}</h2>
      <Draw height={190} label={`${title}. ${text}`}>
        {(w) => {
          const L = 44, top = 14, bottom = 156;
          const x = (i) => L + (i / (rows.length - 1)) * (w - L - 12);
          const y = (v) => bottom - (v / max) * (bottom - top);
          const months = rows.map((r, i) => [r.week, i]).filter(([d], i) => i > 0 && d.slice(5, 7) !== rows[i - 1].week.slice(5, 7));
          const shown = w < 560 ? months.filter((_, i) => i % 2) : months;
          return (
            <>
              {ticks.map((t) => <g key={t}><line x1={L} x2={w} y1={y(t)} y2={y(t)} stroke="#e2e8f0" /><T x={L - 8} y={y(t) + 5} size={13} color={C.soft} anchor="end">{t}%</T></g>)}
              {usual && <line x1={L} x2={w} y1={y(usual)} y2={y(usual)} stroke={C.usual} strokeWidth="2" strokeDasharray="7 5" />}
              <line x1={x(k)} x2={x(k)} y1={top} y2={bottom} stroke={C.ink} strokeDasharray="3 4" />
              <polyline fill="none" stroke={HIGH} strokeWidth="3" strokeLinejoin="round" points={rows.map((r, i) => `${x(i)},${y(r[field])}`).join(" ")} />
              <circle cx={x(k)} cy={y(rows[k][field])} r="8" fill={C.ink} stroke="#fff" strokeWidth="2" />
              {shown.map(([d, i]) => <T key={d} x={x(i)} y={180} size={13} color={C.soft}>{MONTHS[+d.slice(5, 7) - 1]}</T>)}
              {rows.map((r, i) => <rect key={r.week} x={x(i) - 8} y={top} width="16" height={bottom - top} fill="transparent"><title>{`أسبوع ${day(r.week)}: ${r[field].toFixed(1)}%`}</title></rect>)}
            </>
          );
        }}
      </Draw>
      <p>{text}</p>
    </section>
  );
}

/* -------------------------------------------------------------- 5. result */

const when = (n) => (n === null ? "لم يظهر" : n > 0 ? `قبل البداية ب${weeks(n)}` : n === 0 ? "في أسبوع البداية نفسه" : `بعد البداية ب${weeks(-n)}`);

function Hospitals() {
  return (
    <div className="wsTable">
      <table>
        <thead><tr><th>المستشفى</th><th>النتائج المرتفعة</th><th>متى ظهر التنبيه؟</th></tr></thead>
        <tbody>
          {data.hospitals.filter((h) => h.eligible).map((h) => (
            <tr key={h.hospital} className={h.role === "test" ? "main" : ""}>
              <th>{h.hospital}<i>{h.role === "test" ? "الاختبار النهائي" : "تجربة أولى"}</i></th>
              <td>{h.usual.toFixed(1)}% في المعتاد<br />{h.winter.toFixed(1)}% وقت الموجة</td>
              <td>{when(h.lead_weeks)}{h.role === "test" && <i className={h.early_ok ? "ok" : "no"}>{h.early_ok ? "✓ تحقق الهدف" : "✗ لم يتحقق الهدف"}</i>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const SCREENS = [
  { key: "problem", name: "المشكلة", body: () => (
    <>
      <h1>الأرقام الرسمية تصل متأخرة. هل يخبرنا الدم أبكر؟</h1>
      <p className="stSay">
        لا تُسجَّل الحالة رسميًا إلا بعد أن يصل المريض إلى الطبيب ويُشخَّص. لكن المختبرات تفحص دم كثير من الناس كل يوم،
        لأسباب مختلفة. يبحث <b>PULSE X</b> في هذه الفحوص عن إشارة مبكرة.
      </p>
      <Steps />
      <p className="stTeam">فريق المشروع: {TEAM.join("، ")}. المشرف: {SUPERVISOR}.
        <br />استُخدمت أدوات الذكاء الاصطناعي في بناء البرمجيات وكتابة نصوص العرض، والاستخدام موثّق في سجل المشروع.</p>
    </>
  ) },
  { key: "white-cells", name: "الفكرة", note: `أعداد مقرّبة من مستشفى حقيقي في الصين: ${data.usual.toFixed(1)}% في المعتاد و${data.wave.toFixed(1)}% وقت الموجة`,
    term: ["الكريات البيضاء", "خلايا في الدم تدافع عن الجسم. نعدّ النتيجة مرتفعة إذا زادت عن 10 آلاف خلية في الميكرولتر."], body: () => (
      <>
        <h1>نتيجة واحدة لا تكفي. مئة نتيجة تحكي قصة</h1>
        <p className="stSay">الكريات البيضاء هي جنود الجسم، وقد تزيد عند العدوى أو الالتهاب. لا ننظر إلى شخص واحد، بل نسأل كل أسبوع: كم نتيجة مرتفعة من كل 100؟</p>
        <Hundred />
      </>
    ) },
  { key: "guards", name: "الطريقة", note: "أسابيع حقيقية من المستشفى نفسه في خريف 2024",
    term: ["المعتاد", `نسبة النتائج المرتفعة في أشهر هادئة سابقة. هنا ${data.usual.toFixed(1)}%.`], body: () => (
      <>
        <h1>حارسان يراقبان، ولا ننبّه إلا إذا اتفقا</h1>
        <p className="stSay">الفرق صغير ولا تلاحظه العين، لذلك نستخدم طريقتين حسابيتين. إذا تجاوزت واحدة حدها نراقب وننتظر، وإذا تجاوزت الاثنتان نصدر تنبيهًا.</p>
        <Guards />
      </>
    ) },
  { key: "evidence", name: "المثال", note: "بيانات حقيقية. الفحوص من Zenodo 21876478 (CC BY 4.0)، والإنفلونزا من منظمة الصحة العالمية (FluNet)، الصين",
    term: ["بداية الموجة", "أول أسبوع تصل فيه فحوص الإنفلونزا الإيجابية في الصين إلى 10%. هذا حد اخترناه نحن، وليس إعلانًا رسميًا."], body: () => (
      <>
        <h1>في هذا المستشفى سبق التنبيه الموجة ب{weeks(LEAD)}</h1>
        <p className="stSay">الرسم الأول من فحوص الدم، والثاني من الأرقام الرسمية. قارن مكان النقطتين. هذا مستشفى جرّبنا عليه الفكرة أولًا، والنتيجة الكاملة في الشاشة التالية.</p>
        <Panel field="high" max={12} ticks={[0, 4, 8, 12]} usual={data.usual} title="نسبة نتائج الكريات البيضاء المرتفعة"
          mark={data.alert} text={`تنبيه PULSE X: أسبوع ${day(data.alert)}. الخط المتقطع الأخضر هو المعتاد.`} />
        <Panel field="flu" max={30} ticks={[0, 10, 20, 30]} title="نسبة فحوص الإنفلونزا الإيجابية في الصين"
          mark={data.official_start} text={`بداية الموجة في الأرقام الرسمية: أسبوع ${day(data.official_start)}.`} />
      </>
    ) },
  { key: "truth", name: "النتيجة", body: () => (
    <>
      <h1>رأينا الموجة في الدم، ولم نثبت بعد أننا نسبقها</h1>
      <p className="stSay">كتبنا الهدف أولًا: أن يسبق التنبيه بداية الموجة بأسبوع على الأقل. ثم فتحنا بيانات خمسة مستشفيات جديدة.
        واحد منها فقط فيه بيانات من خريف 2024، وجاء تنبيهه مع بداية الموجة، لا قبلها.</p>
      <Hospitals />
      <ul className="stLimits">
        <li>موجة واحدة في شتاء واحد. الكريات البيضاء ترتفع قليلًا في الشتاء عادة، فقد لا تكون الموجة هي السبب.</li>
        <li>نقول «قبل التسجيل الرسمي»، ولا نقول «قبل الأعراض»، فبعض من فُحصوا كانوا مرضى أصلًا.</li>
        <li>التنبيه يدعو الجهة الصحية إلى التحقق. لا يحدد المرض، ولا يشخّص أحدًا.</li>
        <li><b>الخطوة التالية في الأردن:</b> أعداد أسبوعية بلا أسماء من مختبر أردني، ومقارنتها بأرقام الإنفلونزا الأردنية المنشورة منذ 2010.</li>
      </ul>
    </>
  ) },
];

export default function WhiteStory({ children }) {
  return <Deck screens={SCREENS}>{children}</Deck>;
}
