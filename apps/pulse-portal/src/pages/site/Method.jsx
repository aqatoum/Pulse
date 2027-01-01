// Page 3: the method, short and complete. Numbers come from white_story.json (made by research/scripts).
import React from "react";
import data from "../story/white_story.json";
import { LTR, METHODS, Rule, day, per1000 } from "./bits.jsx";

const S = data.three;
const pct = (v) => `${Math.round(v * 100)}%`;
const ART = {
  ewma: <>{[66, 74, 62, 58, 46, 38].map((y, i) => <circle key={i} className="cell" cx={25 + i * 30} cy={y} r={3 + i * 1.3} />)}<path className="grow" d="M20 70C80 72 110 62 180 44" /></>,
  cusum: <>{[8, 14, 22, 36, 52, 70].map((h, i) => <rect key={i} className="cell" x={16 + i * 30} y={96 - h} width="20" height={h} rx="4" />)}<path className="base" d="M10 40h180" /></>,
  farrington: <>{[0, 1, 2, 3].map((i) => <g key={i}><path className="base" d={`M${12 + i * 46} 92h38`} /><path className={i === 3 ? "grow" : "thin"} d={`M${12 + i * 46} 88q19 ${i === 3 ? -120 : -58} 38 0`} /></g>)}</>,
};
const when = (n) => (n > 0 ? `قبل الموجة ب${n === 1 ? "أسبوع" : n === 2 ? "أسبوعين" : `${n} أسابيع`}` : n === 0 ? "في أول أسبوع من الموجة" : "بعد بدء الموجة");

export default function Method() {
  return (
    <div className="wrap method">
      <h1>المنهجية</h1>
      <p className="lead">ماذا نقيس، وكيف نقرر، وماذا وجدنا.</p>

      <h2>ماذا نقيس؟</h2>
      <dl>
        <div><dt>المؤشر</dt><dd>نسبة نتائج الكريات البيضاء الأعلى من 10 (<LTR>×10⁹/L</LTR>) في كل أسبوع.</dd></div>
        <div><dt>النقطة</dt><dd>أسبوع كامل من الأحد إلى السبت، وفيه 200 نتيجة أو أكثر. لا نحسب الأسبوع الأقل من ذلك، ولا الأسبوع غير الكامل في أول الملف أو آخره.</dd></div>
        <div><dt>خط الأساس</dt><dd>متوسط الأسابيع الأولى في الملف: أول ثلاث سنوات إذا كان الملف أطول من ذلك، وإلا أول 12 أو 21 أسبوعًا. ويمكنك تغييرها.</dd></div>
        <div><dt>التنظيف</dt><dd>تُستبعد النتيجة الناقصة أو غير الممكنة، وتُوحّد الوحدة. نعرض العدد والسبب دائمًا، ولا نملأ أي نتيجة ناقصة بالتخمين.</dd></div>
      </dl>

      <h2>الطرق الثلاث</h2>
      <ul className="ways">
        {METHODS.map((m) => <li key={m.key}><svg viewBox="0 0 200 110" aria-hidden="true" direction="ltr">{ART[m.key]}</svg><b>{m.nick} <LTR className="en">{m.name}</LTR></b><span>{m.ask}</span><small>{m.like}</small></li>)}
      </ul>
      <p>تحتاج طريقة <LTR>Farrington</LTR> إلى ثلاث سنوات سابقة. إذا كان الملف أقصر، لا تشارك في القرار، ونقول ذلك بوضوح.</p>
      <h2>القرار</h2>
      <p>النتيجة الكبيرة في صفحة التحليل هي قرار آخر أسبوع في الملف.</p>
      <Rule />

      <h2>ماذا وجدنا في البيانات الحقيقية؟</h2>
      <p>كتبنا الهدف قبل فتح بيانات الاختبار: أن يظهر التنبيه قبل الموجة بأسبوع على الأقل. <b>لم يتحقق الهدف.</b> المستشفى الوحيد الذي أمكن اختباره ظهر تنبيهه مع بداية الموجة. بدأت الموجة في أسبوع {day(data.official_start)}.</p>
      <div className="scroll"><table>
        <thead><tr><th>المستشفى</th><th>المعتاد من كل 1000</th><th>وقت الموجة</th><th>أول تنبيه</th><th>تنبيهات في أشهر هادئة</th></tr></thead>
        <tbody>{data.hospitals.filter((h) => h.eligible).map((h) => (
          <tr key={h.hospital}><th>{h.hospital}<small>{h.role === "test" ? "الاختبار النهائي" : "تجربة أولى"}</small></th><td>{per1000(h.usual)}</td><td>{per1000(h.winter)}</td><td>{when(h.lead_weeks)}</td><td>{h.quiet_alerts}</td></tr>
        ))}</tbody>
      </table></div>
      <p>الأشهر الهادئة هي أيار إلى أيلول 2025، وكانت الإنفلونزا فيها قليلة. أردنا تنبيهًا واحدًا فيها على الأكثر. نجح في ذلك مستشفى الاختبار، وبياناته تتوقف في آب، ولم ينجح المستشفيان الآخران. لذلك قد يظهر تنبيه بلا موجة، ولا نعرف سببه من هذه البيانات.</p>
      <details><summary>تفاصيل أكثر عن البيانات</summary>
      <p className="soft">هذه البيانات أقل من سنتين، لذلك عملت عليها طريقتان فقط. وأسابيعها من الاثنين إلى الأحد، لأننا جمعناها هكذا قبل الاختبار.</p>
      <p>عندنا أيضًا بيانات مستشفى في ألمانيا لأكثر من 3 سنوات، فعملت عليها الطرق الثلاث، وكانت الأسابيع الـ16 الأخيرة كلها طبيعية. تواريخها معدّلة من المصدر، لذلك لا نستطيع مقارنتها بأي موجة.</p>
      </details>

      <h2>كم مرة يخطئ البرنامج؟</h2>
      <p>جرّبنا الطرق الثلاث على {S.runs} عينة مولّدة بالحاسوب، في كل واحدة 1000 فحص أسبوعيًا لأربع سنوات.</p>
      <ul className="marks">
        <li><b>{pct(S.stable.three.years_with_a_signal)}</b><span>من السنوات التي لا يتغير فيها شيء ظهر فيها تنبيه كاذب.</span></li>
        <li><b>{pct(S.season.three.years_with_a_signal)}</b><span>من السنوات ظهر فيها تنبيه كاذب بسبب شتاء عادي ترتفع فيه النتائج 4%.</span></li>
        <li><b>{pct(S.rise.three.detected)}</b><span>من حالات الارتفاع الخفيف (4%) اكتُشفت، وغالبًا خلال أسبوعين.</span></li>
      </ul>

      <h2>حدود المشروع</h2>
      <ul>
        <li>التنبيه لا يخبرنا بالسبب، ولا يشخّص أحدًا. هو دعوة إلى التحقق.</li>
        <li>الشتاء يرفع النتائج عادة، وهذه أكبر نقطة ضعف الآن.</li>
        <li>لا نقول «قبل الأعراض»، فبعض من فُحصوا كانوا مرضى أصلًا.</li>
        <li>لا توجد بيانات أردنية بعد. نحتاج إلى أعداد أسبوعية بلا أسماء لثلاث سنوات أو أكثر.</li>
      </ul>

      <h2>المصادر</h2>
      <ul className="src">
        <li>فحوص الدم: <a href="https://doi.org/10.5281/zenodo.21876478"><LTR>Zenodo 21876478</LTR></a>، برخصة <LTR>CC BY 4.0</LTR>. نحفظ المجاميع الأسبوعية فقط.</li>
        <li>فحوص ألمانيا: مستشفى <LTR>Klinikum Lippe</LTR>، <a href="https://doi.org/10.5281/zenodo.15674541"><LTR>Zenodo 15674541</LTR></a>، برخصة <LTR>CC BY 4.0</LTR>. جمعناها في أسابيع، واستنتجنا يوم الأحد من أيام العطلة الهادئة.</li>
        <li>موجة الإنفلونزا: منظمة الصحة العالمية، <LTR>FluNet</LTR>، الصين.</li>
        <li>الطرق: <LTR>Roberts 1959</LTR> و<LTR>Page 1954</LTR> و<LTR>Farrington et al. 1996</LTR>. طابقنا حساب <LTR>Farrington</LTR> مع حزمة <LTR>surveillance</LTR> في برنامج <LTR>R</LTR>.</li>
      </ul>
    </div>
  );
}
