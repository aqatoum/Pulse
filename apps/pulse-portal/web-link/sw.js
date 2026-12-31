// Keeps a full copy of the site on the device, so the link still opens without
// internet after the first complete visit. Filled in by build_web.py.
const CACHE = "pulse-x-__VERSION__";
const FILES = __FILES__;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(["./", ...FILES])));
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) {
      if (k.startsWith("pulse-x-") && k !== CACHE) await caches.delete(k);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (e) => {
  const { request } = e;
  if (request.method !== "GET" || new URL(request.url).origin !== self.location.origin) return;
  if (request.mode === "navigate") {
    // Newest page when online, saved page when offline.
    e.respondWith(fetch(request).catch(async () => (await caches.match("./")) || Response.error()));
  } else {
    // Every other file has its content hash in its path, so the saved copy is always right.
    e.respondWith(caches.match(request).then((hit) => hit || fetch(request)));
  }
});
