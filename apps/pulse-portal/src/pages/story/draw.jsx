// Shared by the simple screens: draws at the real pixel width, so labels stay readable on a phone.
import React, { useEffect, useRef, useState } from "react";

export const C = { ink: "#0f172a", soft: "#64748b", usual: "#0f766e", band: "#d5ebe7", stop: "#dc2626",
  ewma: "#257de0", cusum: "#f47230", hybrid: "#6a4ce2", dot: "#94a3b8" };

export function Draw({ height, label, children }) {
  const ref = useRef(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return (
    <div className="stDraw" ref={ref} style={{ minHeight: height }}>
      {w > 0 && <svg width={w} height={height} role="img" aria-label={label} direction="ltr">{children(w)}</svg>}
    </div>
  );
}

export const T = ({ x, y, children, color = C.ink, size = 16, bold, anchor = "middle" }) => (
  <text x={x} y={y} textAnchor={anchor} style={{ fill: color, fontSize: size, fontWeight: bold ? 700 : 400 }}>{children}</text>
);
