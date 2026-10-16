/* Auscula service worker — static shell cache, never caches the API. */
const CACHE = "vitalens-v1"
const SHELL = ["/", "/manifest.webmanifest", "/favicon.svg"]

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()))
})

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())
  )
})

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url)
  if (e.request.method !== "GET" || url.pathname.startsWith("/api")) return
  if (url.pathname.startsWith("/assets/")) {
    // cache-first for hashed assets
    e.respondWith(
      caches.match(e.request).then(
        (hit) =>
          hit ||
          fetch(e.request).then((resp) => {
            const copy = resp.clone()
            caches.open(CACHE).then((c) => c.put(e.request, copy))
            return resp
          })
      )
    )
  }
})
