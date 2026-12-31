import React, { Suspense, lazy, useEffect, useState } from "react";
import "@fontsource/ibm-plex-sans-arabic/arabic-400.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-600.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-700.css";
import "@fontsource/ibm-plex-sans-arabic/latin-400.css";
import "@fontsource/ibm-plex-sans-arabic/latin-600.css";
import "@fontsource/ibm-plex-sans-arabic/latin-700.css";
import "./pages/workspace/workspace.css";
import StoryPage from "./pages/story/StoryPage.jsx";
import { saveOffline } from "./pages/workspace/browserEngine.js";

// The detailed analysis pages and the Python engine load only when someone opens them.
const WorkspacePage = lazy(() => import("./pages/workspace/WorkspacePage.jsx"));

// PULSE X (JISETF 2027): the whole interface is Arabic only, with no language switch
// (team decision, 2026-12-20). The legacy dashboard and methodology pages
// (pages/SurveillanceDashboard.jsx, pages/MethodologyPage.jsx, Node API) are kept in
// the repository unchanged but are no longer shown, because they are not part of the
// Hb-only PULSE X scope.
//
// The app opens on seven simple screens for students and non-specialist judges
// (pages/story). The detailed pages (pages/workspace) are at #lab.
export default function App() {
  const [lab, setLab] = useState(window.location.hash === "#lab");

  useEffect(() => {
    const onHash = () => setLab(window.location.hash === "#lab");
    window.addEventListener("hashchange", onHash);
    const t = setTimeout(saveOffline, 4000);
    return () => { window.removeEventListener("hashchange", onHash); clearTimeout(t); };
  }, []);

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
        {lab
          ? <a className="pxTopBadge" href="#idea">العودة إلى العرض المبسّط</a>
          : <span className="pxTopBadge">JISETF 2027 · نموذج بحثي تعليمي</span>}
      </header>

      <main className="pxMain">
        {lab
          ? <Suspense fallback={<p>جارٍ فتح التحليل الكامل…</p>}><WorkspacePage /></Suspense>
          : <StoryPage onLab={import.meta.env.VITE_STORY_ONLY ? null : () => { window.location.hash = "lab"; }} />}
      </main>

      <footer className="pxFoot">
        <span>PULSE X © {new Date().getFullYear()}</span>
        <span>•</span>
        <span>يرصد متوسطات المجموعات فقط، ولا يشخّص الأفراد ولا يوصي بعلاج</span>
      </footer>
    </div>
  );
}
