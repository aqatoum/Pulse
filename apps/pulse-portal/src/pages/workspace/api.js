// Client for the PULSE Python engine API (research/pulse_api/app.py).
// Contract: research/docs/API.md. In development Vite proxies /engine to http://127.0.0.1:8000.

export const ENGINE_BASE = (import.meta.env.VITE_ENGINE_URL || "/engine").trim().replace(/\/+$/, "");

async function call(path, options = {}) {
  let res;
  try {
    res = await fetch(`${ENGINE_BASE}${path}`, options);
  } catch {
    throw Object.assign(new Error("ENGINE_UNREACHABLE"), { unreachable: true });
  }
  let body = null;
  try {
    body = await res.json();
  } catch {
    if (!res.ok) throw Object.assign(new Error("ENGINE_UNREACHABLE"), { unreachable: true });
  }
  if (!res.ok || !body?.ok) {
    const err = new Error(body?.error || `HTTP ${res.status}`);
    err.quality = body?.quality || null;
    throw err;
  }
  return body;
}

const json = (data) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data),
});

export const engine = {
  health: () => call("/health"),
  defaults: () => call("/defaults"),
  samples: () => call("/samples"),
  loadSample: (name) => call(`/samples/${encodeURIComponent(name)}`, { method: "POST" }),
  upload: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return call("/datasets", { method: "POST", body: fd });
  },
  validate: (datasetId, mapping, config) =>
    call(`/datasets/${datasetId}/validate`, json({ mapping, config })),
  analyse: (datasetId, mapping, config) =>
    call("/analyses", json({ dataset_id: datasetId, mapping, config })),
  exportUrl: (analysisId, fmt, inline = false) =>
    `${ENGINE_BASE}/analyses/${analysisId}/export/${fmt}${inline ? "?inline=1" : ""}`,
};
