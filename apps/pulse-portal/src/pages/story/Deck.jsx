// Shows a story one screen at a time: progress bar, next / previous, arrow keys, address (#key) per screen.
import React, { useEffect, useRef, useState } from "react";
import "./story.css";

export default function Deck({ screens: SCREENS, note, children }) {
  const [i, setI] = useState(() => Math.max(0, SCREENS.findIndex((s) => `#${s.key}` === window.location.hash)));
  const box = useRef(null);
  const s = SCREENS[i];
  const Body = s.body;

  function go(k) {
    if (k < 0 || k >= SCREENS.length || k === i) return;
    setI(k);
    try { window.history.replaceState(null, "", `#${SCREENS[k].key}`); } catch { /* not allowed in some frames */ }
    window.scrollTo(0, 0);
    box.current?.focus({ preventScroll: true });
  }

  useEffect(() => {
    const onKey = (e) => {
      if (e.target.closest?.("input, .stTry")) return;
      if (e.key === "ArrowLeft") go(i + 1);   // the interface reads right to left
      if (e.key === "ArrowRight") go(i - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <div className="st">
      <nav className="stNav" aria-label="شاشات العرض" style={{ gridTemplateColumns: `repeat(${SCREENS.length}, minmax(0, 1fr))` }}>
        {SCREENS.map((x, k) => (
          <button key={x.key} type="button" className={k === i ? "on" : k < i ? "done" : ""}
            aria-current={k === i ? "step" : undefined} onClick={() => go(k)}><i /><span>{x.name}</span></button>
        ))}
      </nav>
      <article className="stCard" key={s.key} ref={box} tabIndex={-1} aria-label={s.name}>
        <Body />
        {s.term && <p className="stTerm"><b>{s.term[0]}:</b> {s.term[1]}</p>}
        {i > 0 && i < SCREENS.length - 1 && <p className="stSynth">{s.note || note}</p>}
      </article>
      <div className="stMove">
        <button type="button" className="ghost" disabled={i === 0} onClick={() => go(i - 1)}>السابق</button>
        <span>{i + 1} من {SCREENS.length}</span>
        {i < SCREENS.length - 1
          ? <button type="button" onClick={() => go(i + 1)}>التالي</button>
          : <button type="button" onClick={() => go(0)}>من البداية</button>}
      </div>
      {children}
    </div>
  );
}
