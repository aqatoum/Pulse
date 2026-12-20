import React, { useEffect } from "react";
import "@fontsource/ibm-plex-sans-arabic/arabic-400.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-600.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-700.css";
import "@fontsource/ibm-plex-sans-arabic/latin-400.css";
import "@fontsource/ibm-plex-sans-arabic/latin-600.css";
import "@fontsource/ibm-plex-sans-arabic/latin-700.css";
import WorkspacePage from "./pages/workspace/WorkspacePage.jsx";

// PULSE X (JISETF 2027): the whole interface is Arabic only, with no language switch
// (team decision, 2026-12-20). The legacy dashboard and methodology pages
// (pages/SurveillanceDashboard.jsx, pages/MethodologyPage.jsx, Node API) are kept in
// the repository unchanged but are no longer shown, because they are not part of the
// Hb-only PULSE X scope.
export default function App() {
  useEffect(() => {
    document.documentElement.setAttribute("lang", "ar");
    document.documentElement.setAttribute("dir", "rtl");
  }, []);

  return (
    <div className="pxShell" dir="rtl">
      <header className="pxTop">
        <div className="pxBrand">
          <div className="pxLogo">X</div>
          <div>
            <div className="pxBrandName">PULSE X</div>
            <div className="pxBrandSub">إنذار مبكر إحصائي لمتوسطات الهيموغلوبين في المجتمع</div>
          </div>
        </div>
        <span className="pxTopBadge">JISETF 2027 · نموذج بحثي تعليمي</span>
      </header>

      <main className="pxMain">
        <WorkspacePage />
      </main>

      <footer className="pxFoot">
        <span>PULSE X © {new Date().getFullYear()}</span>
        <span>•</span>
        <span>يرصد متوسطات المجموعات فقط، ولا يشخّص الأفراد ولا يوصي بعلاج</span>
      </footer>
    </div>
  );
}
