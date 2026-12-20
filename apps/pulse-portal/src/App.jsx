import React, { useEffect, useMemo, useState } from "react";
import SurveillanceDashboard from "./pages/SurveillanceDashboard.jsx";
import MethodologyPage from "./pages/MethodologyPage.jsx";
import WorkspacePage from "./pages/workspace/WorkspacePage.jsx";

const TXT = {
  ar: {
    portal: "بوابة PULSE",
    sub: "Population Laboratory Surveillance Engine",
    workspace: "مساحة التحليل (v0.1)",
    dashboard: "لوحة المراقبة",
    methodology: "المنهجية",
    lang: "English",
    mvp: "MVP",
    footer: "تحليلات داعمة للقرار (وليست تشخيصًا فرديًا)",
  },
  en: {
    portal: "PULSE Portal",
    sub: "Population Laboratory Surveillance Engine",
    workspace: "Analysis workspace (v0.1)",
    dashboard: "Dashboard",
    methodology: "Methodology",
    lang: "العربية",
    mvp: "MVP",
    footer: "Decision-support analytics (not individual diagnosis)",
  },
};

const LANG_STORAGE_KEY = "pulse_lang";

export default function App() {
  // ✅ Production base URL (from .env.production build)
  const API_BASE_URL =
    (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");

  // ✅ Fail-fast (better than silent localhost fallbacks)
  if (!API_BASE_URL) {
    console.error(
      "❌ VITE_API_BASE_URL is missing. Add it to apps/pulse-portal/.env.production then rebuild & redeploy."
    );
  }

  // اللغة
  const [lang, setLang] = useState(() => {
    const saved = localStorage.getItem(LANG_STORAGE_KEY);
    return saved === "en" || saved === "ar" ? saved : "ar";
  });

  const isRTL = lang === "ar";
  const t = useMemo(() => TXT[lang] || TXT.en, [lang]);

  // Prototype v0.1: the analysis workspace (Python engine) is the default page.
  // The legacy dashboard (Node API + MongoDB) is unchanged and still available.
  const [page, setPage] = useState("workspace"); // workspace | dashboard | methodology

  function toggleLang() {
    setLang((p) => (p === "ar" ? "en" : "ar"));
  }

  // ضبط الاتجاه واللغة على مستوى الصفحة
  useEffect(() => {
    localStorage.setItem(LANG_STORAGE_KEY, lang);
    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("dir", isRTL ? "rtl" : "ltr");
  }, [lang, isRTL]);

  return (
    <div className="app" dir={isRTL ? "rtl" : "ltr"}>
      {/* ===== Top Bar ===== */}
      <header className="topbar">
        <div className="brand">
          <div className="logo">P</div>
          <div>
            <div className="brandTitle">{t.portal}</div>
            <div className="brandSub">{t.sub}</div>
          </div>
        </div>

        <div className="topbarRight">
          <button
            className={`chipBtn ${page === "workspace" ? "chipBtnOn" : ""}`}
            onClick={() => setPage("workspace")}
          >
            {t.workspace}
          </button>

          <button
            className={`chipBtn ${page === "dashboard" ? "chipBtnOn" : ""}`}
            onClick={() => setPage("dashboard")}
          >
            {t.dashboard}
          </button>

          <button
            className={`chipBtn ${page === "methodology" ? "chipBtnOn" : ""}`}
            onClick={() => setPage("methodology")}
          >
            {t.methodology}
          </button>

          {/* زر اللغة */}
          <button
            className="primaryBtn"
            onClick={toggleLang}
            aria-label="Global language toggle"
          >
            {t.lang}
          </button>

          <span className="badge">{t.mvp}</span>
        </div>
      </header>

      {/* ===== Main ===== */}
      <main className="container">
        {page === "workspace" ? (
          <WorkspacePage lang={lang} />
        ) : page === "dashboard" ? (
          // ✅ pass base URL string (correct)
          <SurveillanceDashboard lang={lang} apiBase={API_BASE_URL} />
        ) : (
          <MethodologyPage lang={lang} />
        )}
      </main>

      {/* ===== Footer ===== */}
      <footer className="footer">
        <span>© {new Date().getFullYear()} PULSE</span>
        <span className="dot">•</span>
        <span>{t.footer}</span>
      </footer>
    </div>
  );
}
