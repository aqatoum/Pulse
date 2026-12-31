import React, { Suspense, lazy, useEffect, useState } from "react";
import "@fontsource/ibm-plex-sans-arabic/arabic-400.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-600.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-700.css";
import "@fontsource/ibm-plex-sans-arabic/latin-400.css";
import "@fontsource/ibm-plex-sans-arabic/latin-600.css";
import "@fontsource/ibm-plex-sans-arabic/latin-700.css";
import "./pages/workspace/workspace.css";
import WhiteStory from "./pages/story/WhiteStory.jsx";
import { saveOffline } from "./pages/workspace/browserEngine.js";

// The detailed analysis pages and the Python engine load only when someone opens them.
const WorkspacePage = lazy(() => import("./pages/workspace/WorkspacePage.jsx"));
const HbStory = lazy(() => import("./pages/story/HbStory.jsx"));
const TryWhite = lazy(() => import("./pages/try/TryWhite.jsx"));
const TryPage = lazy(() => import("./pages/try/TryPage.jsx"));

const STORY_ONLY = Boolean(import.meta.env.VITE_STORY_ONLY);
const VIEWS = [["story", "الشرح"], ["try", "جرّب الفحوصات"], ["lab", "للمختصين"]];
const viewNow = () => ({ "#try": "try", "#try-hb": "tryHb", "#lab": "lab" }[window.location.hash] || (window.location.hash.startsWith("#hb") ? "hb" : "story"));

// PULSE X (JISETF 2027): the whole interface is Arabic only, with no language switch
// (team decision, 2026-12-20). The legacy dashboard and methodology pages
// (pages/SurveillanceDashboard.jsx, pages/MethodologyPage.jsx, Node API) are kept in
// the repository unchanged but are no longer shown, because they are not part of the
// Hb-only PULSE X scope.
//
// Since 2026-12-31 the main subject is early warning from white blood cells. The app opens on
// five simple screens about it (pages/story/WhiteStory.jsx). Hemoglobin is the second example:
// #hb is its older seven-screen story. #try reads white-cell files (pages/try/TryWhite.jsx) and
// #try-hb reads hemoglobin files (pages/try/TryPage.jsx).
// The detailed pages (pages/workspace) are at #lab.
export default function App() {
  const [view, setView] = useState(viewNow);

  useEffect(() => {
    const onHash = () => { setView(viewNow()); window.scrollTo(0, 0); };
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
            <div className="pxBrandSub">إنذار مبكر من فحوص الدم على مستوى المجتمع</div>
          </div>
        </div>
        {STORY_ONLY
          ? <span className="pxTopBadge">JISETF 2027 · نموذج بحثي تعليمي</span>
          : (
            <nav className="pxViews" aria-label="أقسام الموقع">
              {VIEWS.map(([key, name]) => (
                <a key={key} href={key === "story" ? "#problem" : `#${key}`} aria-current={view === key ? "page" : undefined}>{name}</a>
              ))}
            </nav>
          )}
      </header>

      <main className="pxMain">
        <Suspense fallback={<p>جارٍ فتح الصفحة…</p>}>
          {view === "lab" && <WorkspacePage />}
          {view === "try" && <TryWhite />}
          {view === "tryHb" && <TryPage />}
          {view === "hb" && <HbStory>{!STORY_ONLY && <div className="stLinks"><a className="stTry" href="#try-hb">جرّب بنفسك: ارفع فحوص هيموغلوبين</a></div>}</HbStory>}
          {view === "story" && <WhiteStory><div className="stLinks">{!STORY_ONLY && <a className="stTry" href="#try">جرّب بنفسك: ارفع فحوصك</a>}<a className="stTry" href="#hb-idea">مثال ثانٍ: الهيموغلوبين</a></div></WhiteStory>}
        </Suspense>
      </main>

      <footer className="pxFoot">
        <span>PULSE X © {new Date().getFullYear()} · JISETF 2027 · نموذج بحثي تعليمي</span>
        <span>•</span>
        <span>يرصد المجموعات فقط، ولا يشخّص الأفراد ولا يوصي بعلاج</span>
      </footer>
    </div>
  );
}
