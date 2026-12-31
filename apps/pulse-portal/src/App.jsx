import React, { Suspense, lazy, useEffect, useState } from "react";
import "@fontsource/ibm-plex-sans-arabic/arabic-400.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-600.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-700.css";
import "@fontsource/ibm-plex-sans-arabic/latin-400.css";
import "@fontsource/ibm-plex-sans-arabic/latin-600.css";
import "@fontsource/ibm-plex-sans-arabic/latin-700.css";
import "./pages/site/site.css";
import Home from "./pages/site/Home.jsx";
import Analysis from "./pages/site/Analysis.jsx";
import Method from "./pages/site/Method.jsx";
import { saveOffline } from "./pages/workspace/browserEngine.js";
import { SUPERVISOR, TEAM } from "./pages/workspace/text.js";

// PULSE X (JISETF 2027), Arabic only. Rebuilt on 2026-12-31 as three simple pages (pages/site):
// the idea in drawings, the analysis, and the method.
// The earlier screens (white-cell story, hemoglobin story and upload, detailed pages) are kept, are not linked
// from the site, and still open at their old addresses (#problem, #hb, #try-hb, #lab). See pages/old/Old.jsx.
const Old = lazy(() => import("./pages/old/Old.jsx"));

const PAGES = { home: ["الفكرة", Home], analysis: ["التحليل", Analysis], method: ["المنهجية", Method] };
const OLD = /^#(problem|white-cells|guards|evidence|truth|hb.*|try-hb|lab)$/;
const now = () => {
  const h = window.location.hash;
  return OLD.test(h) ? "old" : h === "#try" ? "analysis" : PAGES[h.slice(1)] ? h.slice(1) : "home";
};

export default function App() {
  const [page, setPage] = useState(now);

  useEffect(() => {
    document.documentElement.setAttribute("lang", "ar");
    document.documentElement.setAttribute("dir", "rtl");
    const onHash = () => { setPage(now()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", onHash);
    const t = setTimeout(saveOffline, 4000);
    return () => { window.removeEventListener("hashchange", onHash); clearTimeout(t); };
  }, []);

  if (page === "old") return <Suspense fallback={<p>جارٍ فتح الصفحة…</p>}><Old /></Suspense>;
  const Page = PAGES[page][1];
  return (
    <div className="site" dir="rtl">
      <header className="top">
        <a className="mark" href="#home" dir="ltr">PULSE <b>X</b></a>
        <nav aria-label="صفحات الموقع">
          {Object.entries(PAGES).map(([k, [name]]) => <a key={k} href={`#${k}`} aria-current={page === k ? "page" : undefined}>{name}</a>)}
        </nav>
      </header>
      <main><Page /></main>
      <footer className="foot">
        <p>فريق المشروع: {TEAM.join("، ")}. المشرف: {SUPERVISOR}.</p>
        <p>نموذج بحثي تعليمي لمعرض <bdi>JISETF 2027</bdi>. يراقب المجموعات فقط، ولا يشخّص أحدًا ولا يقترح علاجًا. استُخدم الذكاء الاصطناعي في البرمجة وكتابة النصوص، وهذا موثّق.</p>
      </footer>
    </div>
  );
}
