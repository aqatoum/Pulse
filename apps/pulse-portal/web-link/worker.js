// Runs the unchanged Python engine and API (research/) inside the browser.
// The page sends the same requests it would send to the local server.
import { loadPyodide } from "./pyodide.mjs";

const here = new URL("./", import.meta.url).href;

async function start() {
  const py = await loadPyodide({ indexURL: here, packageBaseUrl: here });
  const get = async (name) => {
    const r = await fetch(here + name);
    if (!r.ok) throw new Error(`${name}: HTTP ${r.status}`);
    return r;
  };
  const [extra, zip] = await Promise.all([
    get("extra.json").then((r) => r.json()),
    get("engine.zip").then((r) => r.arrayBuffer()),
    py.loadPackage(["numpy", "pandas", "jinja2", "markupsafe", "click"]),
  ]);
  await py.loadPackage(extra.map((f) => `${here}extra/${f}`));
  py.unpackArchive(zip, "zip", { extractDir: "/home/pyodide/research" });
  return py.runPython(`
import io, sys
sys.path.insert(0, "/home/pyodide/research")
from pulse_api.app import app
_client = app.test_client()

def handle(method, path, body, filename):
    if filename is not None:
        kw = {"data": {"file": (io.BytesIO(body.to_bytes()), filename)}, "content_type": "multipart/form-data"}
    elif body is not None:
        kw = {"data": body, "content_type": "application/json"}
    else:
        kw = {}
    r = _client.open("/engine" + path, method=method, **kw)
    return r.status_code, r.headers.get("Content-Type", ""), r.headers.get("Content-Disposition", ""), r.data
handle
`);
}

const ready = start();
ready.then(
  () => self.postMessage({ ready: true }),
  (e) => self.postMessage({ failed: String(e) }),
);

self.onmessage = async ({ data: { id, method, path, body, filename } }) => {
  try {
    const handle = await ready;
    const out = handle(method, path, body, filename);
    const [status, type, disposition, bytes] = out.toJs();
    out.destroy();
    self.postMessage({ id, status, type, disposition, bytes });
  } catch (e) {
    self.postMessage({ id, error: String(e) });
  }
};
