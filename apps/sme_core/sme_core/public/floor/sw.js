// Service worker for the floor app: makes it installable and lets the screens
// open on a weak Wi-Fi signal. Data calls always go to the server.
const CACHE = "sme-floor-v2";
const SHELL = [
  "/floor",
  "/assets/sme_core/floor/floor.css",
  "/assets/sme_core/floor/app.js",
  "/assets/sme_core/floor/icons.svg",
  "/assets/sme_core/floor/i18n/en.json",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/")) return; // live data only
  // Our own floor files and every module's floor files (/assets/<app>/floor/...).
  const isFloorAsset = url.pathname === "/floor" || /^\/assets\/[a-z0-9_]+\/floor\//.test(url.pathname);
  if (!isFloorAsset) return;
  // Network first, so updates arrive at once; the cache is the fallback when Wi-Fi drops.
  e.respondWith(
    fetch(e.request)
      .then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy));
        }
        return res;
      })
      .catch(() => caches.match(e.request, { ignoreSearch: true }))
  );
});
