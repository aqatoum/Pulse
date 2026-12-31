import { IN_BROWSER } from "./browserEngine.js";

// PULSE X interface text. The whole interface is Arabic only (decision 2026-12-20).
// Engine messages arrive in English; arMessage() translates the known ones.

export const TEAM = ["أسامة قطوم", "زيد جبور", "علي سعيد"];
export const SUPERVISOR = "أحمد قطوم";

export const PAGES = [
  { key: "overview", label: "نظرة عامة" },
  { key: "upload", label: "رفع البيانات" },
  { key: "quality", label: "التحقق من البيانات" },
  { key: "settings", label: "الفئات العمرية والإعدادات" },
  { key: "analysis", label: "التحليل الإحصائي" },
  { key: "results", label: "النتائج والمقارنة" },
  { key: "export", label: "التصدير" },
];

export const METHOD = {
  ewma: { name: "EWMA", short: "EWMA", color: "#257de0" },
  cusum: { name: "CUSUM", short: "CUSUM", color: "#f47230" },
  hybrid: { name: "الطريقة الهجينة", short: "الهجينة", color: "#6a4ce2" },
};

export const COLORS = {
  value: "#1e293b",
  baseline: "#0f766e",
  band: "rgba(15,118,110,0.12)",
  reference: "rgba(100,116,139,0.07)",
  signal: "#dc2626",
  limit: "#64748b",
  ewma: "#257de0",
  cusumPlus: "#257de0",
  cusumMinus: "#f47230",
  hybridE: "#257de0",
  hybridC: "#f47230",
};

export const SEVERITY = { ok: "سليم", info: "معلومة", warning: "تنبيه", error: "خطأ" };

const ROLE_AR = {
  date_col: "التاريخ",
  value_col: "قيمة Hb",
  unit_col: "الوحدة",
  age_col: "العمر",
  sex_col: "الجنس",
  sample_size_col: "حجم العينة",
  test_col: "اسم الفحص",
  pregnancy_col: "حالة الحمل",
  label_col: "التغيّر المعروف",
};

const REASON_AR = {
  "not a hemoglobin test": "ليس فحص هيموغلوبين",
  "missing or invalid date": "تاريخ مفقود أو غير صالح",
  "missing, non-numeric or non-positive Hb": "قيمة Hb مفقودة أو غير رقمية أو غير موجبة",
  "missing or unsupported unit": "وحدة مفقودة أو غير مدعومة",
  "value size does not match unit": "حجم القيمة لا يناسب الوحدة المكتوبة",
  "exact duplicate (setting)": "صف مكرر تمامًا (حسب الإعداد)",
  "repeated date (kept first row)": "تاريخ مكرر (أُبقي الصف الأول)",
};
export const reasonAr = (r) => REASON_AR[r] || r;

const WHO_REASON_AR = {
  "pregnancy status not recorded": "حالة الحمل غير مسجلة",
  "sex not recorded": "الجنس غير مسجل",
  "pregnant, trimester not recorded": "حامل والثلث غير مسجل",
  "no WHO cutoff for this age group": "لا يوجد حد من منظمة الصحة العالمية لهذه الفئة",
};
export const whoReasonAr = (r) => WHO_REASON_AR[r] || r;

const PATTERNS = [
  [/Column for '(.+?)' is not mapped/, (m) => `لم يُحدَّد عمود «${ROLE_AR[m[1]] || m[1]}».`],
  [/Mapped column '(.+?)' \((.+?)\) not found/, (m) => `العمود «${m[1]}» (${ROLE_AR[m[2]] || m[2]}) غير موجود في الملف.`],
  [/Choose the Hb unit/, () => "اختر وحدة القياس، لأن الملف لا يذكرها بوضوح."],
  [/Choose the mmol\/L form/, () => "حدّد نوع وحدة mmol/L، لأن لها نوعين يختلفان أربعة أضعاف."],
  [/Identifying columns are not allowed: (.+)/, (m) => `الملف يحتوي أعمدة قد تكشف هوية الأشخاص: ${m[1]}. احذف هذه الأعمدة من الملف ثم ارفعه مرة أخرى.`],
  [/No usable rows after validation/, () => "لم يبقَ أي صف صالح بعد الفحص."],
  [/(\d+) aggregated rows repeat a date/, (m) => `${m[1]} صفًا مجمّعًا يكرر تاريخًا موجودًا. صحّح الملف أو غيّر طريقة التعامل مع التكرار.`],
  [/Aggregated input: age classification is not possible/, () => "البيانات مجمّعة: لا يمكن تصنيف الأعمار، وتُحلَّل السلسلة كما هي."],
  [/No age column mapped/, () => "لم يُحدَّد عمود العمر: يمكن تحليل جميع الأعمار معًا فقط."],
  [/Aggregated input has no ages/, () => "البيانات المجمّعة لا تحتوي أعمارًا. اختر «جميع الأعمار»."],
  [/Age group '(.+?)' has no data/, () => "لا توجد بيانات لهذه الفئة العمرية."],
  [/Not enough data for a separate baseline in this age group: only (\d+)% of periods have at least (\d+) tests \(needed: (\d+)%\)/,
    (m) => `البيانات غير كافية لحساب خط أساس مستقل لهذه الفئة: ${m[1]}% فقط من الفترات فيها ${m[2]} فحصًا على الأقل (المطلوب ${m[3]}%). اختر جميع الأعمار أو الفترات الشهرية أو بيانات أكبر.`],
  [/The calibration window has (\d+) usable periods; at least (\d+)/, (m) => `فترة المرجع فيها ${m[1]} فترة صالحة فقط، والمطلوب ${m[2]} على الأقل. اختر فترة مرجع أطول.`],
  [/no variability \(SD = 0\)/, () => "قيم فترة المرجع لا تتغير (الانحراف المعياري = 0)، فلا يمكن المقارنة بها. اختر فترة أخرى."],
  [/No monitoring periods remain/, () => "لا تبقى فترات للمراقبة بعد فترة المرجع."],
  [/Calibration window may not be stable \((.+?)\)/, (m) => `قد لا تكون فترة المرجع مستقرة (${m[1].replace("trend", "اتجاه").replace("autocorrelation", "ارتباط بين الأسابيع المتتالية")}). جرّب فترة أخرى.`],
  [/Calibration is off/, () => "المعايرة متوقفة: الطرق الثلاث ليست على معدل الإنذار الكاذب نفسه، فالمقارنة غير عادلة."],
  [/Synthetic step of (.+?) baseline SD added from (.+?) \(/, (m) => `أُضيف تغيّر اصطناعي مقداره ${m[1]} انحراف معياري ابتداءً من ${m[2]} (بعد حساب خط الأساس).`],
  [/Bootstrap calibration needs at least 8/, () => "المعايرة تحتاج 8 قيم صالحة على الأقل في فترة المرجع."],
  [/Dataset not found/, () => "لم يُعثر على الملف. ارفعه مرة أخرى."],
  [/Analysis not found/, () => "لم يُعثر على التحليل. شغّله مرة أخرى."],
  [/File is too large|larger than/, () => "الملف كبير جدًا (الحد 20 ميغابايت)."],
  [/Unsupported file type/, () => "نوع الملف غير مدعوم. استخدم CSV أو Excel ‏(xlsx)."],
  [/Could not read CSV/, () => "تعذّرت قراءة ملف CSV."],
  [/The file has no data rows/, () => "الملف لا يحتوي صفوف بيانات."],
  [/No file received/, () => "لم يصل أي ملف."],
  [/ENGINE_UNREACHABLE/, () => IN_BROWSER
    ? "تعذّر تشغيل محرك التحليل في المتصفح. تحقق من الإنترنت وحدّث الصفحة، ثم أعد المحاولة."
    : "محرك التحليل غير متصل. شغّله أولًا (انظر دليل التشغيل)."],
];

export function arMessage(msg) {
  if (!msg) return "";
  const parts = String(msg).split("; ");
  return parts
    .map((p) => {
      for (const [re, fn] of PATTERNS) {
        const m = p.match(re);
        if (m) return fn(m);
      }
      return `رسالة من المحرك: ${p}`;
    })
    .join(" ");
}

// Numbers are shown with Latin digits, as in scientific tables.
export function num(v, digits = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return Number(v).toFixed(digits);
}
export function pct(v, digits = 0) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return `${(Number(v) * 100).toFixed(digits)}%`;
}
export const periodWord = (p) => (p === "M" ? "شهر" : "أسبوع");
export const periodsWord = (p) => (p === "M" ? "أشهر" : "أسابيع");
