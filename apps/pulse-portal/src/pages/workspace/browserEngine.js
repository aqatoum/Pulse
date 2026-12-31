// "One link" version only: talks to the Python engine running inside the browser
// (web-link/worker.js) instead of a server. Built by web-link/build_web.py.

const RUNTIME = import.meta.env.VITE_ENGINE_RUNTIME || "";
export const IN_BROWSER = RUNTIME !== "";

let worker = null;
let failed = false;
let nextId = 1;
const waiting = new Map();

function fail() {
  failed = true;
  for (const { reject } of waiting.values()) reject(new Error("ENGINE_UNREACHABLE"));
  waiting.clear();
}

// Keeps a full copy of the site on the device (one-link version only).
export function saveOffline() {
  if (IN_BROWSER) navigator.serviceWorker?.register("./sw.js").catch(() => {});
}

function start() {
  worker = new Worker(new URL(`${RUNTIME}/worker.js`, document.baseURI), { type: "module" });
  worker.onerror = fail;
  worker.onmessage = ({ data }) => {
    if (data.failed) {
      console.error("PULSE X engine:", data.failed);
      fail();
    } else if (data.ready) {
      // Save the offline copy only now, so it does not slow down the first start.
      saveOffline();
    } else {
      const w = waiting.get(data.id);
      waiting.delete(data.id);
      if (!w) return;
      if (data.error) {
        console.error("PULSE X engine:", data.error);
        w.reject(new Error("ENGINE_UNREACHABLE"));
      } else {
        w.resolve(data);
      }
    }
  };
}

function send(message) {
  if (failed) return Promise.reject(new Error("ENGINE_UNREACHABLE"));
  if (!worker) start();
  const id = nextId++;
  return new Promise((resolve, reject) => {
    waiting.set(id, { resolve, reject });
    worker.postMessage({ id, ...message });
  });
}

// Same shape as fetch(): the caller reads .ok, .status and .json().
export async function browserFetch(path, { method = "GET", body } = {}) {
  const file = body instanceof FormData ? body.get("file") : null;
  const r = await send({
    method,
    path,
    body: file ? new Uint8Array(await file.arrayBuffer()) : body,
    filename: file?.name,
  });
  return new Response(r.bytes, {
    status: r.status,
    headers: { "Content-Type": r.type, "Content-Disposition": r.disposition },
  });
}
