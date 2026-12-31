// Page 1: the idea, in drawings. The two numbers in the crowd are real (hospital 1285, white_story.json).
import React, { useState } from "react";
import data from "../story/white_story.json";
import { Rule, per1000 } from "./bits.jsx";

const H = data.hospitals.find((h) => h.hospital === "1285");
const USUAL = per1000(H.usual), WAVE = per1000(H.winter);
// Fixed, spread-out places for the high results; the first ones stay when more are added.
const PLACE = new Map();
for (let k = 0, s = 7; k < 1000;) { s = (s * 16807) % 2147483647; if (!PLACE.has(s % 1000)) PLACE.set(s % 1000, k++); }

function Crowd({ n }) {
  return (
    <svg className="crowd" viewBox="0 0 400 250" role="img" aria-label={`1000 نتيجة، منها ${n} مرتفعة`}>
      {Array.from({ length: 1000 }, (_, i) => (
        <circle key={i} cx={5 + (i % 40) * 10} cy={5 + Math.floor(i / 40) * 10} r={PLACE.get(i) < n ? 4.4 : 2.7}
          className={PLACE.get(i) < n ? "hi" : ""} />
      ))}
    </svg>
  );
}

const Person = () => (
  <svg className="person" viewBox="0 0 120 130" aria-hidden="true">
    <circle cx="60" cy="36" r="25" /><path d="M10 130c0-36 20-58 50-58s50 22 50 58z" />
  </svg>
);

const STEPS = [
  ["نجمع الفحوص", "نتائج الكريات البيضاء، بلا أسماء.", (
    <>{[0, 1, 2].map((i) => <g key={i} transform={`translate(${38 + i * 45} 18)`}><rect className="glass" width="26" height="74" rx="13" /><path className="cell" d={`M0 ${34 + i * 6}h26v${27 - i * 6}a13 13 0 0 1-26 0z`} /><rect className="ink" x="-4" y="-6" width="34" height="9" rx="4" /></g>)}</>
  )],
  ["كل أسبوع نقطة", "كم نتيجة مرتفعة من كل 1000؟", (
    <>{[70, 62, 73, 60, 68, 64].map((y, i) => <circle key={i} className="cell" cx={25 + i * 30} cy={y} r="7" />)}</>
  )],
  ["نرسم خط الأساس", "هو مستوى المجموعة في الأسابيع المعتادة.", (
    <>{[70, 62, 73, 60, 68, 64].map((y, i) => <circle key={i} className="pale" cx={25 + i * 30} cy={y} r="6" />)}<path className="base" d="M10 66h180" /></>
  )],
  ["نبحث عن تغيّر", "ثلاث طرق حسابية تراقب كل نقطة جديدة.", (
    <><path className="base" d="M10 78h180" />{[80, 73, 79, 56, 40, 26].map((y, i) => <circle key={i} className={i > 3 ? "stop" : "cell"} cx={25 + i * 30} cy={y} r="7" />)}</>
  )],
];

const FUTURE = {
  up: ["يرتفع", "صار المعتاد أعلى من قبل. نسأل: ما الذي تغيّر في صحة الناس؟", -5],
  same: ["يبقى ثابتًا", "المعتاد لم يتغير. نستمر في المتابعة.", 0],
  down: ["ينخفض", "صار المعتاد أقل من قبل. نسأل: هل تحسّن شيء؟", 5],
};

function TenYears() {
  const [k, setK] = useState("up");
  const [, say, slope] = FUTURE[k];
  const y = (i) => 85 + slope * i;
  return (
    <div className="ten">
      <div className="pick" role="group" aria-label="ماذا قد يحدث لخط الأساس؟">
        {Object.entries(FUTURE).map(([key, [name]]) => <button key={key} type="button" aria-pressed={k === key} onClick={() => setK(key)}>{name}</button>)}
      </div>
      <svg viewBox="0 0 400 175" role="img" aria-label={`رسم توضيحي: خط الأساس ${FUTURE[k][0]} خلال 10 سنوات`} direction="ltr">
        <path className="base" d="M30 85H380" />
        <path className="grow" d={`M35 ${y(0)}L368 ${y(9)}`} />
        {Array.from({ length: 10 }, (_, i) => <circle key={i} className="cell" cx={35 + i * 37} cy={y(i)} r="7" />)}
        <text x="35" y="165" textAnchor="middle">الآن</text><text x="355" y="165" textAnchor="middle">بعد 10 سنوات</text>
      </svg>
      <p role="status">{say}</p>
      <small>رسم توضيحي للفكرة، وليس نتيجة.</small>
    </div>
  );
}

export default function Home() {
  const [wave, setWave] = useState(true);
  const n = wave ? WAVE : USUAL;
  return (
    <>
      <section className="intro">
        <div className="wrap">
          <h1>مريض واحد لا يكفي. ألف فحص قد يكشف إشارة.</h1>
          <p className="goal">هدفنا: أن ننبّه الجهة الصحية عندما ترتفع نتائج المجموعة عن المعتاد، حتى تتحقق من السبب.</p>
          <div className="two">
            <figure className="one">
              <figcaption>الطبيب يرى مريضًا واحدًا</figcaption>
              <Person />
              <p><b>نتيجته طبيعية</b>لا شيء يلفت النظر.</p>
            </figure>
            <figure className="many">
              <figcaption>نحن ننظر إلى 1000 فحص معًا</figcaption>
              <Crowd n={n} />
              <div className="read">
                <p role="status"><b>{n}</b> نتيجة مرتفعة من كل 1000</p>
                <div className="pick" role="group" aria-label="اختر الوقت">
                  <button type="button" aria-pressed={!wave} onClick={() => setWave(false)}>وقت معتاد</button>
                  <button type="button" aria-pressed={wave} onClick={() => setWave(true)}>وقت موجة عدوى</button>
                </div>
              </div>
            </figure>
          </div>
          <div className="go"><a className="btn" href="#analysis">حمّل الفحوص وشاهد النتيجة</a><small>العددان حقيقيان، من مستشفى في الصين نُشرت بياناته.</small></div>
        </div>
      </section>

      <section className="wrap">
        <h2>لماذا الكريات البيضاء؟</h2>
        <p className="lead">الكريات البيضاء تدافع عن الجسم، وقد ترتفع عند الالتهاب. إذا ارتفعت عند كثير من الناس في الوقت نفسه، فهذه إشارة تستحق أن ننتبه لها.</p>
        <h2>كيف يعمل PULSE X؟</h2>
        <ol className="steps">
          {STEPS.map(([name, say, art]) => <li key={name}><svg viewBox="0 0 200 110" aria-hidden="true" direction="ltr">{art}</svg><b>{name}</b><span>{say}</span></li>)}
        </ol>
        <h2>متى نصدر تنبيهًا؟</h2>
        <Rule />
        <h2>ما الفائدة التي نأملها؟</h2>
        <ul className="gain">
          <li><b>نستفيد من فحوص موجودة</b><span>المختبرات تفحص الناس كل يوم. نحن ننظر إلى النتائج نفسها مرة ثانية، كمجموعة.</span></li>
          <li><b>نعرف متى نسأل</b><span>الإشارة تقول للجهة الصحية: هذا الأسبوع مختلف، تحققوا.</span></li>
          <li><b>نتابع مع السنين</b><span>كل أسبوع جديد يجعلنا نعرف المعتاد أكثر.</span></li>
        </ul>
      </section>

      <section className="future">
        <div className="wrap two">
          <div>
            <h2>وماذا بعد 10 سنوات؟</h2>
            <p>خط الأساس قد يتغير مع السنين. لذلك لا يكفي أن نفحص مرة واحدة، بل نحتاج إلى متابعة مستمرة.</p>
            <p>ومع كثرة الفحوص والسنوات قد تتكوّن قاعدة بيانات يدرسها الباحثون، وتساعد على تحسين صحة الناس والاستجابة العلاجية.</p>
            <p className="soft">هذه رؤيتنا للمستقبل. قاعدة كهذه تحتاج إلى موافقات رسمية وحماية للخصوصية، والموقع الآن لا يحفظ أي ملف.</p>
          </div>
          <TenYears />
        </div>
      </section>

      <section className="wrap truth">
        <h2>أين وصلنا؟</h2>
        <p className="lead">نأمل أن نرى الإشارة قبل تسجيل الحالات رسميًا، ولم نثبت ذلك بعد. في اختبارنا على مستشفى حقيقي ظهر التنبيه في أول أسبوع من الموجة، لا قبلها. وليست لدينا بيانات من الأردن حتى الآن.</p>
        <a className="more" href="#method">اقرأ المنهجية</a>
      </section>
    </>
  );
}
