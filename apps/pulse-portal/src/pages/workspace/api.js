// Client for the PULSE Python engine API (research/pulse_api/app.py).
// Contract: research/docs/API.md. In development Vite proxies /engine to http://127.0.0.1:8000.

import { IN_BROWSER, browserFetch } from "./browserEngine.js";

export { IN_BROWSER };
export const ENGINE_BASE = (import.meta.env.VITE_ENGINE_URL || "/engine").trim().replace(/\/+$/, "");

// Arabic labels such as "6–23 شهرًا" are shown inside right-to-left text, where the
// number range would be reversed ("23–6"). Isolate each range as left-to-right text.
const RANGE = /(\d+(?:\.\d+)?\s*[–-]\s*\d+(?:\.\d+)?)/g;
function isolateRanges(obj) {
  if (Array.isArray(obj)) return obj.map(isolateRanges);
  if (obj && typeof obj === "object") {
    const out = {};
    for (const [k, v] of Object.entries(obj)) {
      out[k] = k.endsWith("_ar") && typeof v === "string" ? v.replace(RANGE, "\u2066$1\u2069") : isolateRanges(v);
    }
    return out;
  }
  return obj;
}

async function call(path, options = {}) {
  let res;
  try {
    res = await (IN_BROWSER ? browserFetch(path, options) : fetch(`${ENGINE_BASE}${path}`, options));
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
  return isolateRanges(body);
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
  scenarios: () => call("/scenarios"),
  loadScenario: (key, draw) => call(`/scenarios/${key}?draw=${draw}`, { method: "POST" }),
  reference: () => call("/reference"),
  experiments: () => call("/experiments"),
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
  whiteExamples: () => call("/white"),
  whiteExample: (key, draw) => call(`/white/examples/${key}?draw=${draw}`, { method: "POST" }),
  whiteUpload: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return call("/white/files", { method: "POST", body: fd });
  },
  whiteRun: (id, options) => call(`/white/files/${id}`, json(options)),
  exportFile: (analysisId, fmt) => engine.file(`/analyses/${analysisId}/export/${fmt}`),
  // One-link version: there is no server address to link to, so make the file here.
  file: async (path) => {
    const res = await (IN_BROWSER ? browserFetch(path) : fetch(`${ENGINE_BASE}${path}`));
    if (!res.ok) throw new Error((await res.json()).error);
    const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition"))?.[1] || "pulse";
    return { url: URL.createObjectURL(await res.blob()), name };
  },
  exportUrl: (analysisId, fmt, inline = false) =>
    `${ENGINE_BASE}/analyses/${analysisId}/export/${fmt}${inline ? "?inline=1" : ""}`,
};
