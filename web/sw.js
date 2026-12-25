// PIPEMEMORY service worker: caches this app's own files so it opens offline.
// API results are deliberately NOT cached, so an old result can never look fresh.
const CACHE = "pipememory-shell-v1";
const OFFLINE_FILE_MESSAGE = "This file could not be read offline.";

self.addEventListener("install", (event) => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

function mayCache(pathname) {
  // Never cache computed results; only the app shell and its static files.
  if (pathname.startsWith("/api/")) return pathname === "/api/meta";
  return true;
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  let url;
  try { url = new URL(req.url); } catch (e) { return; }
  if (url.origin !== self.location.origin) return;
  if (!mayCache(url.pathname)) return;

  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((res) => {
        if (res && res.status === 200) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      }).catch(() => {
        if (req.mode === "navigate" || req.destination === "document") {
          return new Response(
            "<!doctype html><meta charset=utf-8><title>Offline</title><p>This page could not be read offline.</p>",
            { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } }
          );
        }
        return new Response(OFFLINE_FILE_MESSAGE, {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      });
    })
  );
});