// The simple version of PULSE X for students and non-specialist judges:
// seven screens, one idea and one drawing each. Nothing is calculated here.
// Every number comes from story_data.json, made by research/scripts/make_story.py.
import React, { useEffect, useRef, useState } from "react";
import { TEAM } from "../workspace/text.js";
import data from "./story_data.json";
import "./story.css";

const { demo, results } = data;
const C = { ink: "#0f172a", soft: "#64748b", usual: "#0f766e", band: "#d5ebe7", stop: "#dc2626",
  ewma: "#257de0", cusum: "#f47230", hybrid: "#6a4ce2", dot: "#94a3b8" };
const LAST = demo.first_signal_week.hybrid;   // drawings stop at the first signal
const ZOOM = demo.weeks.filter((w) => w.week > LAST - 13 && w.week <= LAST);
const one = (v) => v.toFixed(1);

/* ---------------------------------------------------------------- drawing */

// Draws at the real pixel width, so labels stay readable on a phone.
function Draw({ height, label, children }) {
  const ref = useRef(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return (
    <div className="stDraw" ref={ref} style={{ minHeight: height }}>
      {w > 0 && <svg width={w} height={height} role="img" aria-label={label} direction="ltr">{children(w)}</svg>}
    </div>
  );
}

const T = ({ x, y, children, color = C.ink, size = 16, bold, anchor = "middle" }) => (
  <text x={x} y={y} textAnchor={anchor} style={{ fill: color, fontSize: size, fontWeight: bold ? 700 : 400 }}>{children}</text>
);

function Bell({ x, y }) {
  return (
    <g transform={`translate(${x},${y})`}>
      <circle r="19" fill={C.stop} />
      <path d="M-8,5 C-5,2 -6,-8 0,-8 C6,-8 5,2 8,5 Z M-2.5,8 a2.5,2.5 0 0 0 5,0 Z" fill="#fff" />
    </g>
  );
}

// Same vertical scale for every drawing of weekly means.
const LOW = 12.6, HIGH = 13.35;
const yOf = (v, top, bottom) => bottom - ((v - LOW) / (HIGH - LOW)) * (bottom - top);

function Usual({ w, top, bottom, band = true }) {
  const y = yOf(demo.baseline, top, bottom);
  const hi = yOf(demo.usual_high, top, bottom);
  return (
    <>
      {band && <rect x="0" y={hi} width={w} height={yOf(demo.usual_low, top, bottom) - hi} rx="10" fill={C.band} />}
      <line x1="0" x2={w} y1={y} y2={y} stroke={C.usual} strokeWidth="3" />
    </>
  );
}

function IdeaPicture() {
  const house = (x, y, c) => (
    <g key={x} transform={`translate(${x},${y})`}>
      <path d="M0,22 L22,2 L44,22 Z" fill={c} />
      <rect x="5" y="22" width="34" height="30" fill="#fff" stroke={c} strokeWidth="2" />
      <rect x="17" y="34" width="10" height="18" fill={c} />
    </g>
  );
  const drop = (x, y, s = 1) => (
    <path key={`${x}${y}`} transform={`translate(${x},${y}) scale(${s})`} d="M0,-14 C7,-4 10,1 10,6 A10,10 0 0 1 -10,6 C-10,1 -7,-4 0,-14 Z" fill={C.stop} />
  );
  const steps = [
    { text: "أهل البلدة", art: <>{house(22, 58, C.usual)}{house(78, 40, "#1e3a8a")}{house(134, 58, C.usual)}</> },
    { text: "نتائج الهيموغلوبين", art: <>{[[55, 50], [100, 40], [145, 50], [78, 88], [122, 88]].map(([x, y]) => drop(x, y))}</> },
    { text: "رقم واحد كل أسبوع", art: (
      <>
        <circle cx="100" cy="66" r="48" fill="#fff" stroke={C.usual} strokeWidth="5" />
        <text x="100" y="80" textAnchor="middle" style={{ fill: C.ink, fontSize: 38, fontWeight: 700 }}>{one(demo.baseline)}</text>
      </>
    ) },
  ];
  return (
    <ol className="stChain">
      {steps.map((s) => (
        <li key={s.text}><svg viewBox="0 0 200 125" aria-hidden="true">{s.art}</svg><b>{s.text}</b></li>
      ))}
    </ol>
  );
}

function UsualPicture() {
  return (
    <Draw height={300} label="كل نقطة أسبوع واحد، ومعظم النقاط قريبة من الخط المعتاد">
      {(w) => {
        const top = 34, bottom = 262, n = demo.baseline_weeks.length;
        return (
          <>
            <Usual w={w} top={top} bottom={bottom} />
            {demo.baseline_weeks.map((v, i) => (
              <circle key={i} cx={10 + (i / (n - 1)) * (w - 20)} cy={yOf(v, top, bottom)} r="5" fill={C.ink}>
                <title>{`الأسبوع ${i + 1}: ${v.toFixed(2)}`}</title>
              </circle>
            ))}
            <T x={w / 2} y={24} color={C.usual} bold>المنطقة الخضراء = المدى المعتاد</T>
            <T x={w / 2} y={292} color={C.soft}>سنة كاملة: 52 أسبوعًا</T>
          </>
        );
      }}
    </Draw>
  );
}

function ChangePicture({ shown }) {
  const rows = demo.weeks.filter((w) => w.week >= 15 && w.week <= 40);
  return (
    <Draw height={300} label="متوسطات أسبوعية انخفضت قليلًا في منتصف الفترة">
      {(w) => {
        const top = 34, bottom = 262;
        const x = (k) => 12 + ((k - 15) / 25) * (w - 24);
        const y = (v) => yOf(v, top, bottom);
        const start = x(demo.onset_week - 0.5);
        return (
          <>
            {shown && <rect x={start} y={top - 4} width={w - start} height={bottom - top + 16} rx="10" fill="#fde8e8" />}
            <Usual w={w} top={top} bottom={bottom} band={!shown} />
            {rows.map((r) => (
              <circle key={r.week} cx={x(r.week)} cy={y(r.mean)} r="7"
                fill={shown && r.week >= demo.onset_week ? C.stop : C.ink}>
                <title>{`الأسبوع ${r.week}: ${r.mean.toFixed(2)}`}</title>
              </circle>
            ))}
            {shown && <T x={(start + w) / 2} y={22} color="#b91c1c" bold>بدأ من الأسبوع {demo.onset_week}</T>}
            <T x={12} y={294} color={C.soft} anchor="start">الأسبوع 15</T>
            <T x={w - 12} y={294} color={C.soft} anchor="end">الأسبوع 40</T>
          </>
        );
      }}
    </Draw>
  );
}

const zx = (w) => (i) => 24 + (i / (ZOOM.length - 1)) * (w - 56);

function WeekEnds({ w, y }) {
  return (
    <>
      <T x={8} y={y} color={C.soft} anchor="start">الأسبوع {ZOOM[0].week}</T>
      <T x={w - 4} y={y} color={C.stop} anchor="end" bold>الأسبوع {LAST}: تنبيه</T>
    </>
  );
}

function EwmaPicture() {
  // Zoomed in: the smooth line moves less than the weekly dots, so weeks are not drawn.
  const lo = 12.84, hi = 13.06;
  return (
    <Draw height={300} label="الخط الأزرق ينزل حتى يعبر حد التنبيه في الأسبوع 29">
      {(w) => {
        const x = zx(w);
        const y = (v) => 250 - ((v - lo) / (hi - lo)) * 220;
        const limit = ZOOM[ZOOM.length - 1].ewma_limit;
        const end = ZOOM[ZOOM.length - 1];
        return (
          <>
            <rect x="0" y={y(limit)} width={w} height={264 - y(limit)} fill="#fde8e8" />
            <line x1="0" x2={w} y1={y(demo.baseline)} y2={y(demo.baseline)} stroke={C.usual} strokeWidth="3" />
            <line x1="0" x2={w} y1={y(limit)} y2={y(limit)} stroke={C.stop} strokeWidth="3" strokeDasharray="9 7" />
            <T x={10} y={y(demo.baseline) - 12} color={C.usual} anchor="start" bold>المعتاد</T>
            <T x={10} y={y(limit) + 24} color="#b91c1c" anchor="start" bold>حد التنبيه</T>
            <polyline fill="none" stroke={C.ewma} strokeWidth="6" strokeLinejoin="round" strokeLinecap="round"
              points={ZOOM.map((r, i) => `${x(i)},${y(r.ewma)}`).join(" ")} />
            <Bell x={x(ZOOM.length - 1)} y={y(end.ewma)} />
            <WeekEnds w={w} y={294} />
          </>
        );
      }}
    </Draw>
  );
}

function CusumPicture() {
  return (
    <Draw height={300} label="الأعمدة تكبر حتى تتجاوز حد التنبيه في الأسبوع 29">
      {(w) => {
        const x = zx(w), bottom = 262;
        const y = (v) => bottom - (v / 4.9) * 225;
        const bar = Math.min(38, ((w - 56) / 12) * 0.72);
        return (
          <>
            {ZOOM.map((r, i) => {
              const h = Math.max(3, bottom - y(r.cusum));
              return (
                <rect key={r.week} x={x(i) - bar / 2} y={bottom - h} width={bar} height={h} rx="4" fill={C.cusum}>
                  <title>{`الأسبوع ${r.week}: ${r.cusum.toFixed(2)} من ${demo.cusum_limit.toFixed(2)}`}</title>
                </rect>
              );
            })}
            <line x1="0" x2={w} y1={y(demo.cusum_limit)} y2={y(demo.cusum_limit)} stroke={C.stop} strokeWidth="3" strokeDasharray="9 7" />
            <T x={10} y={y(demo.cusum_limit) - 10} color="#b91c1c" anchor="start" bold>حد التنبيه</T>
            <line x1="0" x2={w} y1={bottom} y2={bottom} stroke="#cbd5e1" strokeWidth="2" />
            <Bell x={x(ZOOM.length - 1)} y={y(ZOOM[ZOOM.length - 1].cusum) - 4} />
            <WeekEnds w={w} y={294} />
          </>
        );
      }}
    </Draw>
  );
}

function HybridPicture() {
  const [i, setI] = useState(ZOOM.length - 2); // one step before the signal
  const r = ZOOM[i];
  const on = r.signal.hybrid;
  const guard = (name, v, color) => (
    <div className="stGuard">
      <b>{name}</b>
      <div className="stTube"><i style={{ height: `${Math.min(100, v * 100)}%`, background: color }} /></div>
      <span>{v >= 1 ? "تجاوز الحد" : `${Math.floor(v * 100)}% من الحد`}</span>
    </div>
  );
  return (
    <div>
      <div className="stGuards">
        {guard("EWMA", r.hybrid_ewma, C.ewma)}
        <div className={`stLamp${on ? " on" : ""}`} role="status">
          <svg viewBox="-24 -24 48 48" aria-hidden="true"><circle r="22" fill={on ? C.stop : "#cbd5e1"} /><path d="M-9,6 C-6,2 -7,-9 0,-9 C7,-9 6,2 9,6 Z M-3,9 a3,3 0 0 0 6,0 Z" fill="#fff" /></svg>
          <b>{on ? "تنبيه" : "لا تنبيه"}</b>
        </div>
        {guard("CUSUM", r.hybrid_cusum, C.cusum)}
      </div>
      <label className="stSlide" htmlFor="story-week">
        <span>الأسبوع {r.week}</span>
        <input id="story-week" type="range" dir="ltr" min="0" max={ZOOM.length - 1} value={i} onChange={(e) => setI(+e.target.value)} />
        <small>حرّك المؤشر لترى الأسابيع واحدًا بعد الآخر</small>
      </label>
    </div>
  );
}

function Bars({ rows, max }) {
  return (
    <div className="stBars">
      {rows.map((r) => (
        <div key={r.name}>
          <span>{r.name}</span>
          <div><i style={{ width: `${(r.v / max) * 100}%`, background: r.color }} /></div>
          <b>{one(r.v)}</b>
        </div>
      ))}
    </div>
  );
}

function ResultPicture() {
  const ref = results.reference, hard = results.hybrid_harder;
  return (
    <div className="stTwo">
      <section>
        <h2>الطرق الثلاث متقاربة جدًا</h2>
        <p>كم أسبوعًا مرّ من بداية الانخفاض حتى التنبيه؟</p>
        <Bars max={7} rows={[
          { name: "EWMA", v: ref.ewma.mean_delay, color: C.ewma },
          { name: "CUSUM", v: ref.cusum.mean_delay, color: C.cusum },
          { name: "الطريقتان معًا", v: ref.hybrid.mean_delay, color: C.hybrid },
        ]} />
      </section>
      <section>
        <h2>تأثير البيانات أكبر من تأثير الطريقة</h2>
        <p>الطريقتان معًا، لكن بظروف أصعب (بالأسابيع)</p>
        <Bars max={7} rows={[
          { name: "بيانات جيدة", v: ref.hybrid.mean_delay, color: C.hybrid },
          { name: "خُمس الأسابيع مفقود", v: hard.missing_20, color: C.hybrid },
          { name: "نتائج أكثر تذبذبًا", v: hard.noisier, color: C.hybrid },
          { name: "فحوص أقل (30 بدل 100)", v: hard.tests_30, color: C.hybrid },
        ]} />
      </section>
    </div>
  );
}

/* ---------------------------------------------------------------- screens */

function ChangeScreen() {
  const [pick, setPick] = useState(null);
  const done = pick !== null;
  return (
    <>
      <h1>انخفض المتوسط قليلًا. متى بدأ ذلك؟</h1>
      <p className="stSay">
        {done
          ? <>{pick === demo.onset_week ? "إجابة صحيحة." : "ليس سهلًا بالعين!"} بدأ الانخفاض في الأسبوع {demo.onset_week}، وكان صغيرًا: من 13.0 إلى 12.8 تقريبًا. لذلك نحتاج إلى طريقة حسابية تساعدنا.</>
          : <>انظر إلى النقاط واختر الأسبوع الذي تظن أن الانخفاض بدأ فيه.</>}
      </p>
      <ChangePicture shown={done} />
      <div className="stPick">
        {[20, 27, 34].map((k) => (
          <button key={k} type="button" aria-pressed={pick === k}
            className={done && k === demo.onset_week ? "right" : ""} onClick={() => setPick(k)}>الأسبوع {k}</button>
        ))}
      </div>
    </>
  );
}

const SCREENS = [
  { key: "idea", name: "الفكرة", body: () => (
    <>
      <h1>هل نستطيع ملاحظة تغيّر صغير في المجتمع مبكرًا؟</h1>
      <p className="stSay">
        الهيموغلوبين بروتين في الدم ينقل الأكسجين. يجمع <b>PULSE X</b> نتائج فحوصه في رقم واحد كل أسبوع،
        هو متوسط المجتمع، وينبّهنا إذا ابتعد هذا الرقم عن المعتاد.
      </p>
      <IdeaPicture />
      <p className="stTeam">فريق المشروع: {TEAM.join("، ")}، بإشراف مشرف تربوي.
        <br />استُخدمت أدوات الذكاء الاصطناعي في بناء البرمجيات وكتابة نصوص العرض، والاستخدام موثّق في سجل المشروع.</p>
    </>
  ) },
  { key: "usual", name: "المعتاد", term: ["خط الأساس", "المتوسط المعتاد، ونحسبه من فترة سابقة مستقرة."], body: () => (
    <>
      <h1>أولًا نتعرّف إلى الرقم المعتاد</h1>
      <p className="stSay">كل نقطة هي متوسط أسبوع واحد. يتغير الرقم قليلًا كل أسبوع، وهذا طبيعي، لكنه يبقى قريبًا من <b>{one(demo.baseline)}</b>.</p>
      <UsualPicture />
    </>
  ) },
  { key: "change", name: "التغيّر", body: ChangeScreen },
  { key: "ewma", name: "طريقة EWMA", term: ["زمن الاكتشاف", "المدة من بداية التغيّر حتى أول تنبيه. هنا: أسبوعان."], body: () => (
    <>
      <h1>الطريقة الأولى تشبه معدّل العلامات</h1>
      <p className="stSay">لا تحكم من أسبوع واحد، بل تحسب معدّلًا للأسابيع، والأحدث له وزن أكبر. إذا نزل المعدّل تحت الحد، يظهر تنبيه.</p>
      <EwmaPicture />
    </>
  ) },
  { key: "cusum", name: "طريقة CUSUM", term: ["التنبيه", "إشارة إلى أن المتوسط ابتعد عن المعتاد، وليس تأكيدًا لوجود مرض."], body: () => (
    <>
      <h1>الطريقة الثانية تشبه الحصّالة</h1>
      <p className="stSay">كل أسبوع منخفض بوضوح يضيف إلى الحصّالة، والأسبوع المعتاد يُنقص منها. إذا تجاوزت الحد، يظهر تنبيه.</p>
      <CusumPicture />
    </>
  ) },
  { key: "both", name: "الطريقتان معًا", term: ["الطريقة الهجينة", "تعمل الطريقتان معًا، ويكفي أن تتجاوز إحداهما حدها."], body: () => (
    <>
      <h1>ماذا لو عملت الطريقتان معًا؟</h1>
      <p className="stSay">مثل حارسين يراقبان المكان نفسه: إذا نبّه أحدهما، ظهر التنبيه.</p>
      <HybridPicture />
    </>
  ) },
  { key: "result", name: "النتيجة", term: ["الإنذار الكاذب", "تنبيه يظهر مع أنه لم يحدث تغيّر. ضُبطت الطرق الثلاث على المعدل المستهدف نفسه لتكون المقارنة عادلة."], body: () => (
    <>
      <h1>هل الطريقتان معًا أفضل؟ لم يثبت ذلك</h1>
      <p className="stSay">
        اختُبرت الطرق الثلاث على {results.replicates} بلدة افتراضية في كل حالة. في <b>{results.comparisons - results.clear.length} من {results.comparisons}</b> مقارنة لم يظهر فرق واضح.
        وفي {results.clear.length} مقارنات سبقت الطريقتان معًا طريقة EWMA بنحو يوم واحد، وقد يكون ذلك مصادفة.
      </p>
      <ResultPicture />
      <ul className="stLimits">
        <li>هذه بيانات اصطناعية من الحاسوب، وليست نتائج مجتمع حقيقي.</li>
        <li>يراقب البرنامج متوسط المجموعة، ولا يشخّص أي شخص ولا يوصي بعلاج.</li>
      </ul>
    </>
  ) },
];

export default function StoryPage({ onLab }) {
  const [i, setI] = useState(() => Math.max(0, SCREENS.findIndex((s) => `#${s.key}` === window.location.hash)));
  const box = useRef(null);
  const s = SCREENS[i];
  const Body = s.body;

  function go(k) {
    if (k < 0 || k >= SCREENS.length || k === i) return;
    setI(k);
    try { window.history.replaceState(null, "", `#${SCREENS[k].key}`); } catch { /* not allowed in some frames */ }
    window.scrollTo(0, 0);
    box.current?.focus({ preventScroll: true });
  }

  useEffect(() => {
    const onKey = (e) => {
      if (e.target.closest?.("input, button.stLab")) return;
      if (e.key === "ArrowLeft") go(i + 1);   // the interface reads right to left
      if (e.key === "ArrowRight") go(i - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <div className="st">
      <nav className="stNav" aria-label="شاشات العرض">
        {SCREENS.map((x, k) => (
          <button key={x.key} type="button" className={k === i ? "on" : k < i ? "done" : ""}
            aria-current={k === i ? "step" : undefined} onClick={() => go(k)}><i /><span>{x.name}</span></button>
        ))}
      </nav>
      <article className="stCard" key={s.key} ref={box} tabIndex={-1} aria-label={s.name}>
        <Body />
        {s.term && <p className="stTerm"><b>{s.term[0]}:</b> {s.term[1]}</p>}
        {i > 0 && i < SCREENS.length - 1 && <p className="stSynth">مثال على بلدة افتراضية ببيانات اصطناعية</p>}
      </article>
      <div className="stMove">
        <button type="button" className="ghost" disabled={i === 0} onClick={() => go(i - 1)}>السابق</button>
        <span>{i + 1} من {SCREENS.length}</span>
        {i < SCREENS.length - 1
          ? <button type="button" onClick={() => go(i + 1)}>التالي</button>
          : <button type="button" onClick={() => go(0)}>من البداية</button>}
      </div>
      {onLab && <button type="button" className="stLab" onClick={onLab}>للمختصين: التحليل الكامل ورفع البيانات</button>}
    </div>
  );
}
