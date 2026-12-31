import React from "react";

// Which test is in the file? White cells are the main subject, hemoglobin the second example.
export function TryKind({ now }) {
  return (
    <nav className="tyTabs tyKind" aria-label="نوع الفحص">
      {[["white", "#try", "الكريات البيضاء"], ["hb", "#try-hb", "الهيموغلوبين"]].map(([k, href, name]) => (
        <a key={k} href={href} aria-current={now === k ? "page" : undefined}>{name}</a>
      ))}
    </nav>
  );
}
