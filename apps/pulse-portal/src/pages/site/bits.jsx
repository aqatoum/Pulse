// Small shared pieces of the three pages.
import React from "react";

export const LTR = ({ children }) => <bdi dir="ltr">{children}</bdi>;
export const count = (n) => n.toLocaleString("en");
export const per1000 = (pct) => Math.round(pct * 10);
export const LEVELS = {
  normal: { name: "طبيعي", sign: "✓", votes: "0", say: "لا طريقة رأت تغيّرًا", act: "نستمر في المتابعة" },
  watch: { name: "مراقبة", sign: "؟", votes: "1", say: "طريقة واحدة رأت تغيّرًا", act: "ننتظر الأسبوع القادم" },
  alert: { name: "تنبيه", sign: "!", votes: "2 أو 3", say: "طريقتان أو أكثر رأت تغيّرًا", act: "تتحقق الجهة الصحية" },
};
export const METHODS = [
  { key: "ewma", name: "EWMA", ask: "هل الأسابيع الأخيرة أعلى من المعتاد؟", like: "مثل معدّل العلامات، وآخر امتحان له وزن أكبر." },
  { key: "cusum", name: "CUSUM", ask: "هل تتجمّع زيادات صغيرة؟", like: "مثل الحصّالة، تجمع القليل حتى يصبح كثيرًا." },
  { key: "farrington", name: "Farrington", ask: "هل هذا الأسبوع أعلى من مثله في السنوات السابقة؟", like: "مثل مقارنة شتاء هذا العام بشتاء الأعوام الماضية." },
];

const MONTHS = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"];
export const month = (iso) => MONTHS[+iso.slice(5, 7) - 1];
export const day = (iso) => `${+iso.slice(8)} ${month(iso)} ${iso.slice(0, 4)}`;

export const Badge = ({ level }) => <i className={`sig ${level}`} aria-hidden="true">{LEVELS[level].sign}</i>;

export function Rule() {
  return (
    <ol className="rule">
      {Object.entries(LEVELS).map(([k, l]) => (
        <li key={k} className={k}><Badge level={k} /><b>{l.name}</b><span>{l.say}</span><small>{l.act}</small></li>
      ))}
    </ol>
  );
}
