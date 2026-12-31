// PULSE X – the student-facing app (Arabic only). Seven pages:
// overview, upload, data validation, age groups & settings, statistical analysis,
// results & comparison, export. All calculations happen in the Python engine
// (research/pulse_engine) through the local API; this page only displays them.
import React, { useEffect, useMemo, useRef, useState } from "react";
import { engine, IN_BROWSER } from "./api.js";
import {
  AgeBars, AlarmTimeline, BaselineChart, CusumChart, EwmaChart, HybridChart, TrendChart,
} from "./charts.jsx";
import {
  COLORS, METHOD, PAGES, SEVERITY, SUPERVISOR, TEAM, arMessage, num, pct, periodWord, periodsWord, reasonAr, whoReasonAr,
} from "./text.js";
import "./workspace.css";

const DEFAULT_SETTINGS = {
  group: "all",
  period: "W",
  analysis_unit: "g/dL",
  min_n_per_period: 10,
  pregnancy_policy: "do_not_classify",
  duplicate_policy: "error",
  baseline_n: "",
  target_arl: "",
  lambda: 0.2,
  k: 0.5,
};

function toConfig(s) {
  return {
    group: s.group,
    period: s.period,
    analysis_unit: s.analysis_unit,
    min_n_per_period: Number(s.min_n_per_period) || 10,
    pregnancy_policy: s.pregnancy_policy,
    duplicate_policy: s.duplicate_policy,
    baseline: { n_periods: s.baseline_n ? Number(s.baseline_n) : null },
    calibration: { target_arl: s.target_arl ? Number(s.target_arl) : null },
    ewma: { lambda: Number(s.lambda) },
    cusum: { k: Number(s.k) },
  };
}

function Card({ title, children, wide, actions, className = "" }) {
  return (
    <section className={`pxCard${wide ? " wide" : ""} ${className}`}>
      {(title || actions) && (
        <header className="pxCardHead">
          {title && <h3>{title}</h3>}
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

function Tile({ label, value, sub, tone }) {
  return (
    <div className={`pxTile${tone ? ` ${tone}` : ""}`}>
      <div className="pxTileLabel">{label}</div>
      <div className="pxTileValue">{value}</div>
      {sub && <div className="pxTileSub">{sub}</div>}
    </div>
  );
}

function Field({ label, hint, children }) {
  return (
    <label className="pxField">
      <span className="pxFieldLabel">{label}</span>
      {children}
      {hint && <span className="pxHint">{hint}</span>}
    </label>
  );
}

function ColumnSelect({ value, columns, onChange, optional = true }) {
  return (
    <select value={value || ""} onChange={(e) => onChange(e.target.value || null)}>
      <option value="">{optional ? "— لا يوجد —" : "— اختر —"}</option>
      {columns.map((c) => <option key={c} value={c}>{c}</option>)}
    </select>
  );
}

function Synthetic() {
  return <span className="pxSynth">بيانات اصطناعية</span>;
}

function Provisional() {
  return <span className="pxProv" title="قيمة مبدئية: قرار يتخذه الفريق ويبرّره">مبدئي</span>;
}

/* ------------------------------------------------------------------ pages */

function engineStatus(health, starting) {
  if (health) return { cls: "ok", text: `محرك التحليل ${IN_BROWSER ? "جاهز" : "متصل"} (الإصدار ${health.engine_version})` };
  if (IN_BROWSER && starting) return { cls: "wait", text: "يُجهَّز محرك التحليل… قد يستغرق ذلك دقيقة في أول مرة" };
  return { cls: "bad", text: IN_BROWSER ? "تعذّر تجهيز محرك التحليل. تحقق من الإنترنت وحدّث الصفحة" : "محرك التحليل غير متصل" };
}

function OverviewPage({ go, health, starting }) {
  const status = engineStatus(health, starting);
  return (
    <div className="pxStack">
      <section className="pxHero">
        <div className="pxHeroText">
          <div className="pxEyebrow">المعرض الأردني الدولي للعلوم والهندسة والتكنولوجيا · JISETF 2027</div>
          <h1>PULSE X</h1>
          <p className="pxLead">
            نظام إحصائي للإنذار المبكر يراقب <b>متوسط الهيموغلوبين (Hb)</b> في المجتمع أسبوعًا بعد أسبوع،
            وينبّه عندما يبتعد المتوسط عن مستواه المعتاد.
          </p>
          <div className="pxHeroActions">
            <button className="pxBtn primary" disabled={IN_BROWSER && !health} onClick={() => go("upload")}>ابدأ التحليل</button>
            <span className={`pxStatus ${status.cls}`} role="status">{status.text}</span>
          </div>
          {IN_BROWSER && (
            <p className="pxSmall pxMuted">
              يعمل التحليل كله داخل متصفحك، ولا يُرسَل أي ملف إلى الإنترنت. استخدم بيانات اصطناعية فقط، ولا تستخدم بيانات مرضى.
            </p>
          )}
        </div>
        <div className="pxHeroArt" aria-hidden="true">
          <svg viewBox="0 0 320 180">
            <rect x="0" y="0" width="320" height="180" rx="16" fill="#f8fafc" />
            <rect x="18" y="20" width="120" height="140" fill="rgba(100,116,139,.10)" />
            <rect x="18" y="66" width="284" height="40" fill="rgba(15,118,110,.14)" />
            <line x1="18" x2="302" y1="86" y2="86" stroke="#0f766e" strokeWidth="3" />
            <polyline fill="none" stroke="#1e293b" strokeWidth="2.5" strokeLinejoin="round"
              points="18,84 38,78 58,92 78,82 98,88 118,80 138,90 158,84 178,92 198,98 218,104 238,112 258,116 278,122 302,126" />
            <circle cx="258" cy="116" r="6" fill="#dc2626" stroke="#fff" strokeWidth="2" />
            <circle cx="278" cy="122" r="6" fill="#dc2626" stroke="#fff" strokeWidth="2" />
            <circle cx="302" cy="126" r="6" fill="#dc2626" stroke="#fff" strokeWidth="2" />
          </svg>
        </div>
      </section>

      <div className="pxGrid">
        <Card title="سؤال البحث" wide>
          <p className="pxQuestion">
            هل يؤدي دمج طريقتي <b>EWMA</b> و<b>CUSUM</b> في طريقة هجينة إلى اكتشاف التغيّرات المستمرة
            في متوسطات نتائج المختبر بشكل أفضل من كل طريقة وحدها، عند اختلاف مستوى التذبذب ونسبة البيانات
            المفقودة وحجم العينة؟
          </p>
        </Card>

        <Card title="كيف يعمل" wide>
          <ol className="pxFlow">
            <li><span>1</span><b>البيانات</b><small>نتائج Hb موجودة مسبقًا، بلا أسماء</small></li>
            <li><span>2</span><b>خط الأساس</b><small>المتوسط المعتاد من فترة مرجع مستقرة</small></li>
            <li><span>3</span><b>المراقبة</b><small>EWMA و CUSUM والطريقة الهجينة</small></li>
            <li><span>4</span><b>المقارنة</b><small>بالمعدل نفسه من الإنذارات الكاذبة</small></li>
          </ol>
        </Card>

        <Card title="أربعة مفاهيم">
          <dl className="pxTerms">
            <dt>خط الأساس</dt><dd>المتوسط المعتاد، محسوبًا من فترة سابقة مستقرة.</dd>
            <dt>الإشارة</dt><dd>تنبيه بأن المتوسط ابتعد عن المعتاد بشكل غير عادي.</dd>
            <dt>الإنذار الكاذب</dt><dd>إشارة ظهرت مع أنه لم يحدث تغيّر حقيقي.</dd>
            <dt>زمن الاكتشاف</dt><dd>عدد الأسابيع من بداية التغيّر حتى أول إشارة.</dd>
          </dl>
        </Card>

        <Card title="حدود المشروع">
          <ul className="pxLimits">
            <li>لا يُجري فحوص دم، بل يحلل نتائج موجودة.</li>
            <li>يرصد متوسطات المجموعات فقط، <b>ولا يشخّص أي شخص</b> ولا يوصي بعلاج.</li>
            <li>الإشارة تغيّر إحصائي، وليست حدثًا صحيًا مؤكدًا.</li>
            <li>البيانات التجريبية اصطناعية وموسومة بوضوح.</li>
          </ul>
        </Card>

        <Card title="فريق المشروع" wide>
          <div className="pxTeam">
            {TEAM.map((name) => (
              <div className="pxMember" key={name}>
                <span className="pxAvatar">{name.slice(0, 1)}</span>
                <span>{name}</span>
              </div>
            ))}
            <div className="pxMember supervisor">
              <span className="pxAvatar">{SUPERVISOR.slice(0, 1)}</span>
              <span>المشرف: {SUPERVISOR}</span>
            </div>
          </div>
          <p className="pxSmall pxMuted">
            استُخدمت أدوات الذكاء الاصطناعي في بناء البرمجيات، وكل استخدام موثّق في سجل الإفصاح (AI_CONTRIBUTION_LOG.md).
          </p>
        </Card>
      </div>
    </div>
  );
}

function UploadPage({ samples, dataset, mapping, setMapping, onFile, onSample, onValidate, busy }) {
  const fileRef = useRef(null);
  const [drag, setDrag] = useState(false);
  const cols = dataset?.columns || [];
  const set = (k) => (v) => setMapping((m) => ({ ...m, [k]: v }));
  const kind = mapping?.data_kind || "records";

  return (
    <div className="pxGrid">
      <Card title="ارفع ملف نتائج Hb">
        <div className={`pxDrop${drag ? " drag" : ""}`}
          onClick={() => fileRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); if (e.dataTransfer.files[0]) onFile(e.dataTransfer.files[0]); }}>
          <b>اسحب الملف إلى هنا أو انقر للاختيار</b>
          <span>CSV أو Excel (xlsx)، بحد أقصى 20 ميغابايت</span>
          <input ref={fileRef} type="file" accept=".csv,.xlsx" hidden onChange={(e) => e.target.files[0] && onFile(e.target.files[0])} />
        </div>
        <p className="pxSmall pxMuted">لا ترفع أي بيانات تحتوي أسماء أو أرقامًا تعريفية للأشخاص.</p>
      </Card>

      <Card title="أو جرّب ملفًا جاهزًا">
        <ul className="pxSamples">
          {samples.map((s) => (
            <li key={s.name}>
              <button className="pxBtn ghost" disabled={busy} onClick={() => onSample(s.name)}>{s.label_ar}</button>
              {s.synthetic && <Synthetic />}
            </li>
          ))}
        </ul>
      </Card>

      {dataset && (
        <>
          <Card title="معاينة الملف" wide actions={
            <span className="pxSmall pxMuted" dir="ltr">{dataset.filename} · {dataset.n_rows.toLocaleString("en")} صفًا</span>
          }>
            {dataset.synthetic_sample && <div className="pxNotice">هذا الملف <b>اصطناعي</b>: أُنشئ بالحاسوب لأغراض التجربة، وليس بيانات أشخاص حقيقيين.</div>}
            <div className="pxTableWrap">
              <table className="pxTable" dir="ltr">
                <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                <tbody>
                  {dataset.preview.slice(0, 8).map((r, i) => (
                    <tr key={i}>{cols.map((c) => <td key={c} className={r[c] === null ? "pxNull" : ""}>{r[c] ?? "—"}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="ربط الأعمدة" wide>
            <p className="pxSmall pxMuted">أخبر البرنامج ماذا يعني كل عمود. اقترحنا ربطًا تلقائيًا، راجعه قبل المتابعة.</p>
            <div className="pxForm">
              <Field label="نوع البيانات">
                <select value={kind} onChange={(e) => set("data_kind")(e.target.value)}>
                  <option value="records">نتائج فردية (صف لكل فحص)</option>
                  <option value="aggregated">متوسطات مجمّعة (صف لكل فترة)</option>
                </select>
              </Field>
              <Field label="التاريخ *"><ColumnSelect value={mapping.date_col} columns={cols} onChange={set("date_col")} optional={false} /></Field>
              <Field label={kind === "aggregated" ? "متوسط Hb *" : "قيمة Hb *"}><ColumnSelect value={mapping.value_col} columns={cols} onChange={set("value_col")} optional={false} /></Field>
              <Field label="عمود الوحدة" hint="إن لم يوجد، اختر الوحدة في الحقل التالي">
                <ColumnSelect value={mapping.unit_col} columns={cols} onChange={set("unit_col")} />
              </Field>
              <Field label="وحدة الملف (إن لم يوجد عمود وحدة)">
                <select value={mapping.declared_unit || ""} onChange={(e) => set("declared_unit")(e.target.value || null)} disabled={!!mapping.unit_col}>
                  <option value="">—</option>
                  <option value="g/dL">g/dL</option>
                  <option value="g/L">g/L</option>
                  <option value="mmol/L (Fe)">mmol/L (Fe)</option>
                  <option value="mmol/L (Hb4)">mmol/L (Hb4)</option>
                </select>
              </Field>
              <Field label="اسم الفحص" hint="تُستبعد الصفوف التي ليست Hb">
                <ColumnSelect value={mapping.test_col} columns={cols} onChange={set("test_col")} />
              </Field>
              {kind === "records" ? (
                <>
                  <Field label="العمر"><ColumnSelect value={mapping.age_col} columns={cols} onChange={set("age_col")} /></Field>
                  <Field label="وحدة العمر">
                    <select value={mapping.age_unit || "years"} onChange={(e) => set("age_unit")(e.target.value)}>
                      <option value="years">سنوات</option>
                      <option value="months">أشهر</option>
                    </select>
                  </Field>
                  <Field label="الجنس"><ColumnSelect value={mapping.sex_col} columns={cols} onChange={set("sex_col")} /></Field>
                  <Field label="حالة الحمل" hint="0 = غير حامل، 1–3 = الثلث"><ColumnSelect value={mapping.pregnancy_col} columns={cols} onChange={set("pregnancy_col")} /></Field>
                </>
              ) : (
                <Field label="عدد الفحوص في الفترة"><ColumnSelect value={mapping.sample_size_col} columns={cols} onChange={set("sample_size_col")} /></Field>
              )}
              <Field label="التغيّر المعروف (اختياري)" hint="للبيانات الاصطناعية فقط: 1 بعد بدء التغيّر">
                <ColumnSelect value={mapping.label_col} columns={cols} onChange={set("label_col")} />
              </Field>
            </div>
            <div className="pxActions">
              <button className="pxBtn primary" disabled={busy} onClick={onValidate}>افحص البيانات</button>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

function QualityPage({ validation, go }) {
  const q = validation.quality;
  const checks = q.checks || [];
  const shown = checks.filter((c) => c.severity !== "ok" || c.count > 0);
  const passed = checks.length - shown.length;
  return (
    <div className="pxGrid">
      <Card title="ملخص البيانات الأصلية" wide>
        <div className="pxTiles">
          <Tile label="عدد الصفوف" value={q.n_rows?.toLocaleString("en")} />
          <Tile label="صفوف صالحة للتحليل" value={q.n_usable_rows?.toLocaleString("en")} tone="good" />
          <Tile label="صفوف مستبعدة (مع السبب)" value={q.n_excluded_rows?.toLocaleString("en")} tone={q.n_excluded_rows ? "warn" : ""} />
          <Tile label="الفترة الزمنية" value={q.date_range ? <span dir="ltr">{q.date_range[0]} → {q.date_range[1]}</span> : "—"} />
          <Tile label="الوحدات في الملف" value={<span dir="ltr">{Object.entries(q.units_found || {}).map(([u, n]) => `${u}: ${n}`).join(" · ") || "—"}</span>} sub={`تُحوَّل كلها إلى ${q.analysis_unit} (1 g/dL = 10 g/L)`} />
        </div>
      </Card>

      {q.blocking_errors?.length > 0 && (
        <Card title="أخطاء تمنع التحليل" wide>
          <ul className="pxErrorList">{q.blocking_errors.map((e, i) => <li key={i}>{arMessage(e)}</li>)}</ul>
          <div className="pxActions"><button className="pxBtn" onClick={() => go("upload")}>عُد إلى ربط الأعمدة</button></div>
        </Card>
      )}

      <Card title="نتائج الفحص" wide actions={<span className="pxSmall pxMuted">{passed} فحصًا آخر بلا مشكلات</span>}>
        <div className="pxTableWrap">
          <table className="pxTable">
            <thead><tr><th>الفحص</th><th>الحالة</th><th className="pxNum">العدد</th><th>ملاحظة</th></tr></thead>
            <tbody>
              {shown.map((c) => (
                <tr key={c.key}>
                  <td>{c.label_ar}</td>
                  <td><span className={`pxBadge ${c.severity}`}>{SEVERITY[c.severity] || c.severity}</span></td>
                  <td className="pxNum">{c.count.toLocaleString("en")}</td>
                  <td className="pxMuted">{c.note_ar || ""}</td>
                </tr>
              ))}
              {!shown.length && <tr><td colSpan={4}>لم تُكتشف أي مشكلة.</td></tr>}
            </tbody>
          </table>
        </div>
        {Object.keys(q.exclusion_reasons || {}).length > 0 && (
          <>
            <h4 className="pxSub">أسباب الاستبعاد</h4>
            <ul className="pxPlain">
              {Object.entries(q.exclusion_reasons).map(([r, n]) => <li key={r}>{reasonAr(r)}: <b>{n}</b></li>)}
            </ul>
          </>
        )}
        {q.warnings?.length > 0 && <ul className="pxWarnList">{q.warnings.map((w, i) => <li key={i}>{arMessage(w)}</li>)}</ul>}
        <p className="pxSmall pxMuted">
          لا يملأ البرنامج أي قيمة مفقودة بصفر أو بقيمة «طبيعية»، ولا يحذف أي صف دون تسجيل السبب.
          القيم الشاذة إحصائيًا تُعرض للمراجعة ولا تُحذف.
        </p>
        <div className="pxActions">
          <button className="pxBtn primary" disabled={!q.ok} onClick={() => go("settings")}>التالي: الفئات العمرية والإعدادات</button>
        </div>
      </Card>
    </div>
  );
}

function SettingsPage({ validation, settings, setSettings, onRun, busy, reference, kind }) {
  const g = validation.groups;
  const set = (k) => (e) => setSettings((s) => ({ ...s, [k]: e.target.value }));
  const unit = settings.analysis_unit;
  const toUnit = (gl) => (gl === null || gl === undefined ? null : unit === "g/dL" ? gl / 10 : gl);
  const who = Object.fromEntries((g.who_reference?.groups || []).map((r) => [r.group, r]));
  const suff = g.sufficiency || [];
  const dist = (g.distribution || []).filter((r) => r.n > 0);
  const per = periodWord(settings.period);

  return (
    <div className="pxGrid">
      {kind === "records" && dist.length > 0 && (
        <Card title="توزيع الأعمار">
          <AgeBars rows={dist} />
        </Card>
      )}

      <Card title="هل تكفي البيانات لكل فئة؟">
        <p className="pxSmall pxMuted">
          نحسب خط أساس مستقلًا لفئة فقط إذا كان في {pct(0.8)} على الأقل من الفترات {settings.min_n_per_period} فحوص أو أكثر.
        </p>
        <div className="pxTableWrap">
          <table className="pxTable">
            <thead><tr><th>الفئة</th><th className="pxNum">الفحوص</th><th className="pxNum">الوسيط لكل {per}</th><th className="pxNum">فترات كافية</th><th>الحكم</th></tr></thead>
            <tbody>
              {suff.map((r) => (
                <tr key={r.group}>
                  <td>{r.label_ar}</td>
                  <td className="pxNum">{r.n_records?.toLocaleString("en")}</td>
                  <td className="pxNum">{num(r.median_n_per_period, 0)}</td>
                  <td className="pxNum">{pct(r.share_periods_ok)}</td>
                  <td><span className={`pxBadge ${r.sufficient ? "ok" : "warning"}`}>{r.sufficient ? "كافية" : "غير كافية"}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {kind === "records" && (
        <Card title="حدود فقر الدم من منظمة الصحة العالمية (للوصف فقط)" wide>
          <p className="pxSmall pxMuted">
            هذه حدود سريرية لوصف البيانات. <b>لا تستخدمها طرق الرصد</b>، ولا تحل محل خط الأساس الإحصائي.
          </p>
          <div className="pxTableWrap">
            <table className="pxTable">
              <thead><tr><th>الفئة</th><th className="pxNum">الحد ({unit})</th><th className="pxNum">صُنّفت</th><th className="pxNum">أقل من الحد</th><th>لم تُصنَّف</th></tr></thead>
              <tbody>
                {(reference?.age_groups || []).filter((a) => who[a.key]).map((a) => {
                  const r = who[a.key];
                  return (
                    <tr key={a.key}>
                      <td>{a.label_ar}</td>
                      <td className="pxNum">{a.who_cutoff_g_l ? `< ${num(toUnit(a.who_cutoff_g_l), unit === "g/dL" ? 1 : 0)}` : "لا يوجد"}</td>
                      <td className="pxNum">{r.classified?.toLocaleString("en")}</td>
                      <td className="pxNum">{r.classified ? pct(r.share_below, 1) : "—"}</td>
                      <td className="pxMuted">{r.not_classified ? `${r.not_classified}: ${Object.keys(r.reasons || {}).map(whoReasonAr).join("، ")}` : ""}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="pxSmall pxMuted">
            الحمل: الثلث الأول والثالث &lt; {num(toUnit(110), unit === "g/dL" ? 1 : 0)}، الثاني &lt; {num(toUnit(105), unit === "g/dL" ? 1 : 0)} {unit}.
            لا تعديل للارتفاع عن سطح البحر أو التدخين.
            المصدر: <a href={reference?.who_source?.url} target="_blank" rel="noreferrer">WHO 2024, Guideline on haemoglobin cutoffs to define anaemia (ISBN 978-92-4-008854-2)</a>، الجدول 2.
          </p>
        </Card>
      )}

      <Card title="إعدادات التحليل" wide>
        <div className="pxForm">
          <Field label="الفئة المراد تحليلها">
            <select value={settings.group} onChange={set("group")}>
              {suff.filter((r) => r.group !== "unknown").map((r) => (
                <option key={r.group} value={r.group} disabled={!r.sufficient}>
                  {r.label_ar}{r.sufficient ? "" : " (البيانات غير كافية)"}
                </option>
              ))}
            </select>
          </Field>
          <Field label="تجميع النتائج">
            <select value={settings.period} onChange={set("period")}>
              <option value="W">أسبوعي</option>
              <option value="M">شهري</option>
            </select>
          </Field>
          <Field label="وحدة العرض">
            <select value={settings.analysis_unit} onChange={set("analysis_unit")}>
              <option value="g/dL">g/dL</option>
              <option value="g/L">g/L</option>
            </select>
          </Field>
          <Field label={<>أقل عدد فحوص في الفترة <Provisional /></>} hint="الفترة الأقل تُعامل كفترة مفقودة">
            <input type="number" min="1" value={settings.min_n_per_period} onChange={set("min_n_per_period")} />
          </Field>
          <Field label={<>طول فترة المرجع ({periodsWord(settings.period)}) <Provisional /></>} hint="فارغ = سنة كاملة أو نصف البيانات">
            <input type="number" min="8" placeholder="تلقائي" value={settings.baseline_n} onChange={set("baseline_n")} />
          </Field>
          <Field label={<>متوسط المدة بين إنذارين كاذبين <Provisional /></>} hint={`فارغ = ${settings.period === "M" ? "24 شهرًا" : "104 أسابيع (سنتان)"}`}>
            <input type="number" min="2" placeholder="تلقائي" value={settings.target_arl} onChange={set("target_arl")} />
          </Field>
          <Field label={<>λ لطريقة EWMA <Provisional /></>} hint="كلما صغر زاد وزن الأسابيع السابقة">
            <input type="number" step="0.05" min="0.05" max="1" value={settings.lambda} onChange={set("lambda")} />
          </Field>
          <Field label={<>k لطريقة CUSUM <Provisional /></>} hint="0.5 مناسب لتغيّر بحجم انحراف معياري واحد">
            <input type="number" step="0.1" min="0" value={settings.k} onChange={set("k")} />
          </Field>
          {kind === "records" && (
            <Field label="الإناث 12–65 دون حالة حمل" hint="يؤثر على جدول منظمة الصحة العالمية فقط">
              <select value={settings.pregnancy_policy} onChange={set("pregnancy_policy")}>
                <option value="do_not_classify">لا تُصنَّف</option>
                <option value="assume_not_pregnant">تُعامل كغير حامل</option>
              </select>
            </Field>
          )}
          {kind === "aggregated" && (
            <Field label="التواريخ المكررة">
              <select value={settings.duplicate_policy} onChange={set("duplicate_policy")}>
                <option value="error">أوقف التحليل</option>
                <option value="first">أبقِ الصف الأول</option>
              </select>
            </Field>
          )}
        </div>
        <p className="pxSmall pxMuted">
          الحدود الثلاث تُعايَر تلقائيًا من فترة المرجع فقط حتى يكون للطرق الثلاث معدل الإنذارات الكاذبة نفسه، فتكون المقارنة عادلة.
        </p>
        <div className="pxActions">
          <button className="pxBtn primary" disabled={busy} onClick={onRun}>{busy ? "جارٍ التحليل…" : "شغّل التحليل"}</button>
        </div>
      </Card>
    </div>
  );
}

function AnalysisPage({ result, go }) {
  const [method, setMethod] = useState("hybrid");
  const b = result.baseline;
  const cal = result.calibration;
  const unit = result.unit;
  const per = periodWord(result.config.period);
  const pers = periodsWord(result.config.period);
  const flags = b.stability?.flags || [];
  const [showTable, setShowTable] = useState(false);

  return (
    <div className="pxGrid">
      <Card wide title={`متوسط Hb مقارنة بخط الأساس — ${result.group.label_ar}`}
        actions={
          <div className="pxSeg" role="group" aria-label="طريقة الإشارات">
            {["ewma", "cusum", "hybrid"].map((m) => (
              <button key={m} className={method === m ? "on" : ""} onClick={() => setMethod(m)}>{METHOD[m].name}</button>
            ))}
          </div>
        }>
        {result.source?.synthetic_sample && <div className="pxNotice slim"><Synthetic /> هذه نتائج على بيانات اصطناعية.</div>}
        <BaselineChart result={result} method={method} />
        <p className="pxExplain">
          <b style={{ color: COLORS.baseline }}>خط الأساس</b> هو متوسط Hb المعتاد، حُسب من <b>فترة المرجع</b> وحدها
          ({b.calibration_start} إلى {b.calibration_end}). الشريط حوله هو <b>المدى المعتاد</b> الذي تقع فيه معظم
          المتوسطات حين لا يتغير شيء. <b style={{ color: COLORS.signal }}>النقطة الحمراء</b> إشارة: تغيّر غير عادي يستحق المراجعة.
        </p>
        <p className="pxSmall pxMuted">قد تظهر إشارة داخل المدى المعتاد عندما يتكرر انخفاض صغير عدة {pers} متتالية.</p>
      </Card>

      <Card title="خط الأساس" >
        <div className="pxTiles two">
          <Tile label="المتوسط المعتاد" value={<span dir="ltr">{num(b.mean)} {unit}</span>} />
          <Tile label={`التذبذب المعتاد بين ${pers}`} value={<span dir="ltr">± {num(b.sd)} {unit}</span>} sub="انحراف معياري للمتوسطات" />
          <Tile label="فترة المرجع" value={`${b.n_observed} من ${b.n_periods} ${per}`} sub={b.n_missing ? `${b.n_missing} بلا بيانات كافية` : "كلها فيها بيانات"} />
          <Tile label="ثبات فترة المرجع" value={flags.length ? "يحتاج مراجعة" : "مستقرة"} tone={flags.length ? "warn" : "good"}
            sub={<>الميل <span dir="ltr">{num(b.stability?.slope_per_period, 4)}</span> لكل {per}</>} />
        </div>
        <p className="pxSmall pxMuted">المراقبة تبدأ بعد فترة المرجع ({b.monitoring_start} إلى {b.monitoring_end})، فلا تؤثر بيانات المراقبة على خط الأساس.</p>
      </Card>

      <Card title="الحدود بعد المعايرة العادلة">
        {cal ? (
          <>
            <table className="pxTable compact">
              <thead><tr><th>الطريقة</th><th>المعاملات</th><th className="pxNum">المدة بين إنذارين كاذبين</th></tr></thead>
              <tbody>
                <tr><td>EWMA</td><td dir="ltr">λ = {num(cal.ewma.lambda)}, L = {num(cal.ewma.L)}</td><td className="pxNum">{num(cal.ewma.arl, 1)}</td></tr>
                <tr><td>CUSUM</td><td dir="ltr">k = {num(cal.cusum.k)}, h = {num(cal.cusum.h)}</td><td className="pxNum">{num(cal.cusum.arl, 1)}</td></tr>
                <tr><td>الهجينة</td><td dir="ltr">L_H = {num(cal.hybrid_or.L)}, h_H = {num(cal.hybrid_or.h)}</td><td className="pxNum">{num(cal.hybrid_or.arl, 1)}</td></tr>
              </tbody>
            </table>
            <p className="pxSmall pxMuted">
              الهدف: إنذار كاذب واحد كل {num(cal.target_arl, 0)} {per} في المتوسط، للطرق الثلاث. حُسبت بمحاكاة {cal.runs} سلسلة من قيم فترة المرجع (بذرة ثابتة {cal.seed}).
            </p>
          </>
        ) : <div className="pxNotice">المعايرة متوقفة.</div>}
      </Card>

      <Card title="طريقة EWMA" wide>
        <p className="pxCaption">متوسط متحرك يعطي الأسابيع الأحدث وزنًا أكبر، فيلتقط الانخفاض البطيء المستمر.</p>
        <EwmaChart result={result} />
      </Card>

      <Card title="طريقة CUSUM" wide>
        <p className="pxCaption">يجمع الانحرافات الصغيرة أسبوعًا بعد أسبوع، وينبّه حين يتجاوز المجموع الحد h.</p>
        <CusumChart result={result} />
      </Card>

      <Card title="الطريقة الهجينة (EWMA أو CUSUM)" wide>
        <p className="pxCaption">
          تعمل الطريقتان معًا؛ تظهر إشارة إذا تجاوزت <b>أيٌّ منهما</b> حدها (النسبة أكبر من 1)، ثم تبدأ الطريقتان من جديد.
          حدودها معايَرة معًا حتى لا تزيد إنذاراتها الكاذبة عن الطريقتين الأخريين.
        </p>
        <HybridChart result={result} />
      </Card>

      {result.warnings?.length > 0 && (
        <Card title="تنبيهات" wide>
          <ul className="pxWarnList">{result.warnings.map((w, i) => <li key={i}>{arMessage(w)}</li>)}</ul>
        </Card>
      )}

      <Card title="جدول القيم" wide actions={<button className="pxBtn ghost" onClick={() => setShowTable((v) => !v)}>{showTable ? "إخفاء" : "عرض الجدول"}</button>}>
        {showTable && <SeriesTable result={result} />}
        <div className="pxActions"><button className="pxBtn primary" onClick={() => go("results")}>التالي: النتائج والمقارنة</button></div>
      </Card>
    </div>
  );
}

function SeriesTable({ result }) {
  return (
    <div className="pxTableWrap tall">
      <table className="pxTable" dir="ltr">
        <thead><tr><th>period</th><th>phase</th><th>n</th><th>mean ({result.unit})</th><th>z</th><th>EWMA</th><th>C+</th><th>C−</th><th>EWMA</th><th>CUSUM</th><th>Hybrid</th></tr></thead>
        <tbody>
          {result.series.map((r) => (
            <tr key={r.period} className={r.missing ? "pxNullRow" : ""}>
              <td>{r.period}</td>
              <td>{r.phase === "calibration" ? "مرجع" : "مراقبة"}</td>
              <td>{num(r.n, 0)}</td>
              <td>{num(r.value)}</td>
              <td>{num(r.z)}</td>
              <td>{num(r.ewma)}</td>
              <td>{num(r.cusum_plus)}</td>
              <td>{num(r.cusum_minus)}</td>
              <td>{r.ewma_alarm ? "●" : ""}</td>
              <td>{r.cusum_alarm ? "●" : ""}</td>
              <td>{r.hybrid_alarm ? "●" : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ResultsPage({ result, experiments, go }) {
  const comp = result.comparison;
  const per = periodWord(result.config.period);
  const pers = periodsWord(result.config.period);
  const hasTruth = comp.some((c) => c.has_truth);
  const mu = result.baseline.mean;
  const signals = result.series.filter((r) => r.phase === "monitoring" && (r.ewma_alarm || r.cusum_alarm || r.hybrid_alarm));

  return (
    <div className="pxGrid">
      <Card title="مقارنة الطرق الثلاث على هذه البيانات" wide>
        <div className="pxTableWrap">
          <table className="pxTable">
            <thead>
              <tr>
                <th>الطريقة</th><th>أول إشارة</th>
                {hasTruth && <th className="pxNum">زمن الاكتشاف ({pers})</th>}
                <th className="pxNum">عدد الإشارات</th>
                {hasTruth && <th className="pxNum">إنذارات كاذبة قبل التغيّر</th>}
                {hasTruth && <th className="pxNum">الحساسية</th>}
                {hasTruth && <th className="pxNum">الدقة</th>}
                {hasTruth && <th className="pxNum">معدل الإنذار الكاذب</th>}
                <th className="pxNum">فترات مفقودة</th>
                <th className="pxNum">زمن الحساب (ms)</th>
              </tr>
            </thead>
            <tbody>
              {comp.map((c) => (
                <tr key={c.detector}>
                  <td><span className="pxKey" style={{ background: METHOD[c.detector].color }} /> {METHOD[c.detector].name}</td>
                  <td dir="ltr" style={{ textAlign: "right" }}>{c.first_alarm_period || "لا توجد"}</td>
                  {hasTruth && <td className="pxNum">{c.detected ? c.detection_delay : "لم يُكتشف"}</td>}
                  <td className="pxNum">{c.n_alarms}</td>
                  {hasTruth && <td className="pxNum">{c.false_alarms_before_onset}</td>}
                  {hasTruth && <td className="pxNum">{pct(c.sensitivity)}</td>}
                  {hasTruth && <td className="pxNum">{c.precision === null ? "—" : pct(c.precision)}</td>}
                  {hasTruth && <td className="pxNum">{pct(c.false_alarm_rate, 1)}</td>}
                  <td className="pxNum">{pct(c.missing_share_monitoring)}</td>
                  <td className="pxNum">{num(c.runtime_ms, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {hasTruth ? (
          <p className="pxSmall pxMuted">
            التغيّر المعروف يبدأ في {comp[0].onset_period}. زمن الاكتشاف = عدد {pers} من بداية التغيّر حتى أول إشارة.
            الحساسية هنا = نسبة {pers} التغيّر التي ظهرت فيها إشارة (تبقى منخفضة لأن الطرق تبدأ من جديد بعد كل إشارة).
            ملف واحد لا يكفي للحكم على أي طريقة أفضل؛ انظر تجربة المحاكاة أدناه.
          </p>
        ) : (
          <p className="pxSmall pxMuted">لا يحتوي الملف موعدًا معروفًا للتغيّر، لذلك لا يمكن حساب زمن الاكتشاف أو الحساسية. الإشارات تحتاج مراجعة من مختص.</p>
        )}
      </Card>

      <Card title="الخط الزمني للإشارات" wide>
        <AlarmTimeline result={result} />
        <div className="pxLegend">
          <span className="pxLegendItem"><span className="pxTlCell on" /> إشارة</span>
          <span className="pxLegendItem"><span className="pxTlCell miss" /> لا توجد بيانات كافية</span>
          {hasTruth && <span className="pxLegendItem"><span className="pxTlCell truth" /> فترة التغيّر المعروف</span>}
        </div>
      </Card>

      <Card title={`قائمة الإشارات (${signals.length})`} wide>
        {signals.length ? (
          <div className="pxTableWrap">
            <table className="pxTable">
              <thead><tr><th>{per}</th><th className="pxNum">المتوسط ({result.unit})</th><th className="pxNum">الفرق عن الأساس</th><th>EWMA</th><th>CUSUM</th><th>الهجينة</th></tr></thead>
              <tbody>
                {signals.map((r) => (
                  <tr key={r.period}>
                    <td dir="ltr" style={{ textAlign: "right" }}>{r.period}</td>
                    <td className="pxNum">{num(r.value)}</td>
                    <td className="pxNum" dir="ltr">{r.value - mu >= 0 ? "+" : ""}{num(r.value - mu)}</td>
                    <td>{r.ewma_alarm ? "●" : ""}</td>
                    <td>{r.cusum_alarm ? "●" : ""}</td>
                    <td>{r.hybrid_alarm ? "●" : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p>لم تظهر أي إشارة في فترة المراقبة.</p>}
        <p className="pxSmall pxMuted">الإشارة تغيّر إحصائي في متوسط المجموعة، وليست تشخيصًا لأي شخص.</p>
      </Card>

      <ExperimentCard experiments={experiments} />

      <div className="pxActions wide"><button className="pxBtn primary" onClick={() => go("export")}>التالي: التصدير</button></div>
    </div>
  );
}

function ExperimentCard({ experiments }) {
  const [cond, setCond] = useState({ n: 100, sd: 10, miss: 0 });
  if (!experiments) {
    return (
      <Card title="تجربة المحاكاة" wide>
        <p className="pxMuted">لا توجد نتائج محاكاة محفوظة بعد. شغّل: <code dir="ltr">python scripts/run_experiments.py</code></p>
      </Card>
    );
  }
  const { results, paired_delays: paired = [], manifest } = experiments;
  const grid = manifest.grid;
  const rows = results.filter((r) => r.n_per_week === cond.n && r.sd_individual === cond.sd && r.missing_rate === cond.miss);
  const deltas = grid.delta;
  const cell = (d, m) => rows.find((r) => r.delta_g_l === d && r.method === m);
  const pairs = paired.filter((p) => p.n_per_week === cond.n && p.sd_individual === cond.sd && p.missing_rate === cond.miss);
  const allPairs = paired.filter((p) => p.ci95);
  const clear = allPairs.filter((p) => p.ci95[1] < 0 || p.ci95[0] > 0);
  const maxClear = Math.max(0, ...clear.map((p) => Math.abs(p.mean_delay_difference)));

  return (
    <Card title="تجربة المحاكاة: هل الطريقة الهجينة أفضل؟" wide>
      <div className="pxNotice slim"><Synthetic /> بيانات اصطناعية بالكامل: {manifest.parameters.replicates} تكرار لكل حالة، بذور ثابتة، وحدود معايَرة على بيانات مستقلة.</div>
      <div className="pxInline">
        <Field label="فحوص في الأسبوع">
          <select value={cond.n} onChange={(e) => setCond({ ...cond, n: Number(e.target.value) })}>
            {grid.n_per_week.map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
        </Field>
        <Field label="تذبذب القيم الفردية (g/L)">
          <select value={cond.sd} onChange={(e) => setCond({ ...cond, sd: Number(e.target.value) })}>
            {grid.sd_individual.map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
        </Field>
        <Field label="أسابيع مفقودة">
          <select value={cond.miss} onChange={(e) => setCond({ ...cond, miss: Number(e.target.value) })}>
            {grid.missing_rate.map((v) => <option key={v} value={v}>{pct(v)}</option>)}
          </select>
        </Field>
      </div>
      <div className="pxTableWrap">
        <table className="pxTable">
          <thead>
            <tr><th>حجم التغيّر (g/L)</th>
              {["ewma", "cusum", "hybrid"].map((m) => <th key={m}><span className="pxKey" style={{ background: METHOD[m].color }} /> {METHOD[m].name}</th>)}
            </tr>
          </thead>
          <tbody>
            {deltas.map((d) => (
              <tr key={d}>
                <td className="pxNum">{d === 0 ? "لا تغيّر" : d}</td>
                {["ewma", "cusum", "hybrid"].map((m) => {
                  const c = cell(d, m);
                  return (
                    <td key={m}>
                      {d === 0
                        ? <>إنذار كاذب لكل أسبوع: <b dir="ltr">{num(c?.false_alarm_rate, 4)}</b></>
                        : <>اكتُشف في <b>{pct(c?.detection_probability, 1)}</b> · بعد <b>{num(c?.mean_delay, 1)}</b> أسبوع</>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="pxSmall pxMuted">
        الهدف إنذار كاذب واحد كل 104 أسابيع (≈ 0.0096 لكل أسبوع). الزيادة الصغيرة سببها أن خط الأساس يُقدَّر من 52 أسبوعًا فقط.
        زمن الاكتشاف متوسط على التكرارات التي اكتُشف فيها التغيّر خلال 52 أسبوعًا.
      </p>
      {pairs.length > 0 && (
        <>
          <h4 className="pxSub">فرق زمن الاكتشاف (الهجينة ناقص الأخرى، بالأسابيع، مع فترة ثقة 95%)</h4>
          <div className="pxTableWrap">
            <table className="pxTable compact">
              <thead><tr><th>حجم التغيّر</th><th>المقارنة</th><th className="pxNum">الفرق</th><th className="pxNum">فترة الثقة 95%</th><th>الحكم</th></tr></thead>
              <tbody>
                {pairs.map((p, i) => {
                  const sig = p.ci95 && (p.ci95[1] < 0 || p.ci95[0] > 0);
                  return (
                    <tr key={i}>
                      <td className="pxNum">{p.delta_g_l}</td>
                      <td>{p.comparison === "hybrid - ewma" ? "الهجينة − EWMA" : "الهجينة − CUSUM"}</td>
                      <td className="pxNum" dir="ltr">{num(p.mean_delay_difference)}</td>
                      <td className="pxNum" dir="ltr">{p.ci95 ? `[${num(p.ci95[0])}, ${num(p.ci95[1])}]` : "—"}</td>
                      <td>{sig ? (p.ci95[1] < 0 ? "الهجينة أسرع" : "الهجينة أبطأ") : "لا فرق واضح"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      <div className={`pxVerdict${clear.length ? "" : " neutral"}`}>
        {clear.length === 0
          ? `في كل ${allPairs.length} مقارنة، فترة الثقة تشمل الصفر: لا يوجد دليل في هذه المحاكاة على أن الطريقة الهجينة أسرع أو أبطأ من EWMA أو CUSUM.`
          : `${clear.length} من ${allPairs.length} مقارنة فقط تُظهر فرقًا لا تشمل فترة ثقته الصفر، وأكبرها ${num(maxClear, 2)} أسبوع (≈ ${num(maxClear * 7, 1)} يوم)، وفترات الثقة غير مصحّحة لتعدد المقارنات. لا يكفي هذا للقول إن الطريقة الهجينة أفضل.`}
      </div>
      <p className="pxSmall pxMuted">فترات الثقة هنا غير مصحّحة لتعدد المقارنات. هذه النتائج تصف سلوك الطرق في نموذج محاكاة، ولا تثبت شيئًا عن مجتمعات حقيقية.</p>
    </Card>
  );
}

function ExportPage({ result, run }) {
  const id = result.analysis_id;
  const download = (fmt) => run(async () => {
    const { url, name } = await engine.exportFile(id, fmt);
    const a = Object.assign(document.createElement("a"), { href: url, download: name });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  });
  const openReport = () => {
    const tab = window.open("", "_blank"); // opened during the click, so it is not blocked
    run(async () => {
      try {
        const { url } = await engine.exportFile(id, "html");
        if (tab) tab.location = url;
      } catch (e) {
        tab?.close();
        throw e;
      }
    });
  };
  const items = [
    { fmt: "html", label: "التقرير (HTML بالعربية)", desc: "صفحة تقرير جاهزة للطباعة أو الحفظ PDF، فيها الرسوم والجداول والإفصاح." },
    { fmt: "xlsx", label: "ملف Excel", desc: "السلسلة الزمنية، المقارنة، جودة البيانات، الفئات العمرية، المعايرة، الإعدادات." },
    { fmt: "csv", label: "السلسلة الزمنية (CSV)", desc: "قيم كل فترة مع خط الأساس وقيم الطرق الثلاث والإشارات." },
    { fmt: "json", label: "النتيجة الكاملة (JSON)", desc: "كل الإعدادات والنتائج، لإعادة إنتاج التحليل." },
  ];
  return (
    <div className="pxGrid">
      <Card title="تصدير التقرير والنتائج" wide>
        <ul className="pxExport">
          {items.map((it) => (
            <li key={it.fmt}>
              <div><b>{it.label}</b><span className="pxSmall pxMuted">{it.desc}</span></div>
              {IN_BROWSER
                ? <button className="pxBtn primary" onClick={() => download(it.fmt)}>تنزيل</button>
                : <a className="pxBtn primary" href={engine.exportUrl(id, it.fmt)} download>تنزيل</a>}
            </li>
          ))}
        </ul>
        <div className="pxActions">
          {IN_BROWSER
            ? <button className="pxBtn ghost" onClick={openReport}>افتح التقرير في نافذة جديدة</button>
            : <a className="pxBtn ghost" href={engine.exportUrl(id, "html", true)} target="_blank" rel="noreferrer">افتح التقرير في نافذة جديدة</a>}
        </div>
      </Card>
      <Card title="ما يسجله كل تقرير" wide>
        <ul className="pxPlain">
          <li>اسم الملف وبصمته (SHA-256) وتاريخ التحليل وإصدار المحرك ({result.engine_version}).</li>
          <li>كل الإعدادات المستخدمة، مع التنبيه إلى أن القيم الافتراضية مبدئية.</li>
          <li>فترة المرجع وخط الأساس وحدود المعايرة والبذرة العشوائية.</li>
          <li>إخلاء المسؤولية: لا تشخيص فرديًا، والبيانات الاصطناعية موسومة.</li>
        </ul>
      </Card>
    </div>
  );
}

/* ------------------------------------------------------------------ shell */

export default function WorkspacePage() {
  const [page, setPage] = useState("overview");
  const [health, setHealth] = useState(null);
  const [starting, setStarting] = useState(true);
  const [samples, setSamples] = useState([]);
  const [reference, setReference] = useState(null);
  const [experiments, setExperiments] = useState(null);
  const [dataset, setDataset] = useState(null);
  const [mapping, setMapping] = useState({});
  const [validation, setValidation] = useState(null);
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    engine.health().then(setHealth).catch(() => setHealth(null)).finally(() => setStarting(false));
    engine.samples().then((r) => setSamples(r.samples)).catch(() => {});
    engine.reference().then(setReference).catch(() => {});
    engine.experiments().then(setExperiments).catch(() => setExperiments(null));
  }, []);

  async function run(fn) {
    setBusy(true);
    setError("");
    try { return await fn(); } catch (e) { setError(arMessage(e.message)); return null; } finally { setBusy(false); }
  }

  function loaded(ds) {
    if (!ds) return;
    setDataset(ds);
    setMapping({ data_kind: "records", age_unit: "years", ...ds.suggested_mapping });
    setValidation(null);
    setResult(null);
    setSettings(DEFAULT_SETTINGS);
  }

  const onFile = (file) => run(async () => loaded(await engine.upload(file)));
  const onSample = (name) => run(async () => loaded(await engine.loadSample(name)));

  async function validate(next = settings, goTo = "quality") {
    const r = await run(() => engine.validate(dataset.dataset_id, mapping, toConfig(next)));
    if (r) {
      setValidation(r);
      const ok = r.groups.sufficiency?.find((g) => g.group === next.group);
      if (next.group !== "all" && !ok?.sufficient) setSettings((s) => ({ ...s, group: "all" }));
      if (goTo) setPage(goTo);
    }
  }

  // Group sufficiency and the WHO summary depend on these settings: refresh them.
  const refreshKey = `${settings.period}|${settings.min_n_per_period}|${settings.pregnancy_policy}|${settings.analysis_unit}|${settings.duplicate_policy}`;
  const lastKey = useRef(refreshKey);
  useEffect(() => {
    if (!validation || lastKey.current === refreshKey) return;
    lastKey.current = refreshKey;
    const t = setTimeout(() => validate(settings, null), 350);
    return () => clearTimeout(t);
  }, [refreshKey]); // eslint-disable-line react-hooks/exhaustive-deps

  async function analyse() {
    const r = await run(() => engine.analyse(dataset.dataset_id, mapping, toConfig(settings)));
    if (r) { setResult(r.result); setPage("analysis"); }
  }

  const enabled = {
    overview: true, upload: true, quality: !!validation, settings: !!validation?.quality?.ok,
    analysis: !!result, results: !!result, export: !!result,
  };
  const idx = PAGES.findIndex((p) => p.key === page);
  const kind = mapping.data_kind || "records";

  return (
    <div className="px">
      <nav className="pxSteps" aria-label="مراحل التحليل">
        {PAGES.map((p, i) => (
          <button key={p.key} className={`pxStep${page === p.key ? " on" : ""}${i < idx && enabled[p.key] ? " done" : ""}`}
            disabled={!enabled[p.key]} onClick={() => setPage(p.key)}>
            <span className="pxStepNo">{i + 1}</span>
            <span className="pxStepLabel">{p.label}</span>
          </button>
        ))}
      </nav>

      {error && <div className="pxError" role="alert">{error}</div>}
      {busy && <div className="pxBusy">جارٍ العمل…</div>}

      {page !== "overview" && <h2 className="pxPageTitle">{PAGES[idx].label}</h2>}

      {page === "overview" && <OverviewPage go={setPage} health={health} starting={starting} />}
      {page === "upload" && (
        <UploadPage samples={samples} dataset={dataset} mapping={mapping} setMapping={setMapping}
          onFile={onFile} onSample={onSample} onValidate={() => validate()} busy={busy} />
      )}
      {page === "quality" && validation && <QualityPage validation={validation} go={setPage} />}
      {page === "settings" && validation && (
        <SettingsPage validation={validation} settings={settings} setSettings={setSettings}
          onRun={analyse} busy={busy} reference={reference} kind={kind} />
      )}
      {page === "analysis" && result && <AnalysisPage result={result} go={setPage} />}
      {page === "results" && result && <ResultsPage result={result} experiments={experiments} go={setPage} />}
      {page === "export" && result && <ExportPage result={result} run={run} />}
    </div>
  );
}
