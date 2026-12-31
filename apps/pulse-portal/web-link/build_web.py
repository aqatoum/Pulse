"""Build the "one link" version of PULSE X: a static site with no server.

The unchanged Python engine and API (research/) run inside the visitor's browser
through Pyodide (Python compiled to WebAssembly). Uploaded files never leave the device.

    python apps/pulse-portal/web-link/build_web.py      (after `npm ci` in apps/pulse-portal)

Output: apps/pulse-portal/dist-web. Preview it with
    python -m http.server 8080 --directory apps/pulse-portal/dist-web
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORTAL = HERE.parent
REPO = PORTAL.parents[1]
CACHE = PORTAL / "node_modules" / ".cache" / "pulse-web"
OUT = PORTAL / "dist-web"

PYODIDE_VERSION = "314.0.8"
PYODIDE_SHA256 = "ce4ac9b450c22b1cee278ddda7c12ee5b83acb1f967d0675fff189be6739e574"
PYODIDE_URL = (f"https://github.com/pyodide/pyodide/releases/download/{PYODIDE_VERSION}/"
               f"pyodide-{PYODIDE_VERSION}.tar.bz2")
CORE = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"]
PACKAGES = ["numpy", "pandas", "jinja2", "markupsafe", "click"]


def file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pyodide_archive() -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"pyodide-{PYODIDE_VERSION}.tar.bz2"
    if not path.exists():
        part = path.with_suffix(".part")
        with urllib.request.urlopen(PYODIDE_URL) as r, part.open("wb") as f:
            shutil.copyfileobj(r, f)
        part.rename(path)
    if file_sha256(path) != PYODIDE_SHA256:
        path.unlink()
        sys.exit("Pyodide download does not match the pinned checksum. Run the build again.")
    return path


def pyodide_files() -> Path:
    """Unpack only the files the engine needs from the pinned release."""
    dest = CACHE / f"pyodide-{PYODIDE_VERSION}"
    if (dest / ".done").exists():
        return dest
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    with tarfile.open(pyodide_archive()) as tar:
        members = {Path(m.name).name: m for m in tar.getmembers() if m.isfile()}
        for name in CORE:
            (dest / name).write_bytes(tar.extractfile(members[name]).read())
        locked = json.loads((dest / "pyodide-lock.json").read_text())["packages"]
        todo, seen = list(PACKAGES), set()
        while todo:
            name = todo.pop()
            if name in seen:
                continue
            seen.add(name)
            todo += locked[name]["depends"]
            wheel = locked[name]["file_name"]
            (dest / wheel).write_bytes(tar.extractfile(members[wheel]).read())
    (dest / ".done").touch()
    return dest


def engine_zip(target: Path) -> None:
    research = REPO / "research"
    files = [*research.glob("pulse_engine/*.py"), *research.glob("pulse_api/*.py"),
             *research.glob("samples/*"), *research.glob("experiments/main/*"),
             research / "experiments" / "scenarios" / "results.json",
             *(research / "experiments" / "white_cells" / f"weekly_{h}.csv" for h in ("1151", "1285", "lippe"))]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files):
            # Fixed date: the same engine always gives the same file and runtime folder name.
            info = zipfile.ZipInfo(f.relative_to(research).as_posix(), (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())


def build_runtime() -> str:
    tmp = CACHE / "runtime"
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(pyodide_files(), tmp, ignore=shutil.ignore_patterns(".done"))
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--require-hashes",
                    "--only-binary", ":all:", "-d", str(tmp / "extra"),
                    "-r", str(HERE / "requirements-web.txt")], check=True)
    engine_zip(tmp / "engine.zip")
    shutil.copy(HERE / "worker.js", tmp / "worker.js")
    (tmp / "extra.json").write_text(json.dumps(sorted(p.name for p in (tmp / "extra").iterdir())))
    digest = hashlib.sha256()
    for f in sorted(p for p in tmp.rglob("*") if p.is_file()):
        digest.update(f.relative_to(tmp).as_posix().encode() + file_sha256(f).encode())
    return f"runtime-{digest.hexdigest()[:12]}"


def main() -> None:
    runtime = build_runtime()
    npx = shutil.which("npx") or sys.exit("Node.js is not installed.")
    subprocess.run([npx, "vite", "build", "--base", "./", "--outDir", str(OUT), "--emptyOutDir"],
                   cwd=PORTAL, check=True, env={**os.environ, "VITE_ENGINE_RUNTIME": runtime})
    shutil.copytree(CACHE / "runtime", OUT / runtime)
    files = sorted(p.relative_to(OUT).as_posix() for p in OUT.rglob("*") if p.is_file())
    version = hashlib.sha256("".join(files).encode() + (OUT / "index.html").read_bytes()).hexdigest()[:12]
    sw = (HERE / "sw.js").read_text(encoding="utf-8")
    sw = sw.replace("__VERSION__", version).replace("__FILES__", json.dumps(files))
    (OUT / "sw.js").write_text(sw, encoding="utf-8")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) / 1e6
    print(f"Built {OUT} ({size:.1f} MB)")


if __name__ == "__main__":
    main()
