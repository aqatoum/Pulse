// The earlier versions of the site, kept for reference at their old addresses.
import React, { Suspense, lazy, useEffect, useState } from "react";
import "../../styles/app.css";
import "../workspace/workspace.css";

const VIEWS = {
  lab: lazy(() => import("../workspace/WorkspacePage.jsx")),
  tryHb: lazy(() => import("../try/TryPage.jsx")),
  hb: lazy(() => import("../story/HbStory.jsx")),
  story: lazy(() => import("../story/WhiteStory.jsx")),
};
const viewNow = () => {
  const h = window.location.hash;
  return h === "#lab" ? "lab" : h === "#try-hb" ? "tryHb" : h.startsWith("#hb") ? "hb" : "story";
};

export default function Old() {
  const [view, setView] = useState(viewNow);
  useEffect(() => {
    const f = () => setView(viewNow());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  const View = VIEWS[view];
  return (
    <div className="pxShell" dir="rtl">
      <header className="pxTop"><b>صفحة من نسخة سابقة</b><nav className="pxViews"><a href="#home">العودة إلى الموقع</a></nav></header>
      <main className="pxMain"><Suspense fallback={<p>جارٍ فتح الصفحة…</p>}><View /></Suspense></main>
    </div>
  );
}
