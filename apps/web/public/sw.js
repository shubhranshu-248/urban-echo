// Urban Echo service worker. Deliberately small:
// - hashed build assets (/assets/*) are immutable, so cache-first;
// - page navigations are network-first, falling back to the cached app shell offline;
// - API calls and map tiles are never touched here (the app keeps its own data cache).
const SHELL = 'ue-shell-v1'
const ASSETS = 'ue-assets-v1'
const SHELL_FILES = ['/index.html', '/favicon.svg', '/icon.svg', '/manifest.webmanifest']

// asset-manifest.json is written by the build and lists every built file.
const readManifest = () =>
  fetch('/asset-manifest.json', { cache: 'no-cache' })
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null)

// Install caches the shell and every built file, so any page, including the map,
// opens offline after a single visit.
self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      await (await caches.open(SHELL)).addAll(SHELL_FILES)
      const manifest = await readManifest()
      const assets = await caches.open(ASSETS)
      const have = new Set((await assets.keys()).map((r) => new URL(r.url).pathname))
      // One by one, so a single failure doesn't abort the install.
      for (const f of manifest?.files ?? []) if (!have.has(f)) await assets.add(f).catch(() => undefined)
      await self.skipWaiting()
    })(),
  )
})

// Hashed files from older builds pile up otherwise; keep only the current build's.
async function pruneAssets() {
  const manifest = await readManifest()
  if (!manifest) return
  const keep = new Set(manifest.files)
  const assets = await caches.open(ASSETS)
  for (const req of await assets.keys()) if (!keep.has(new URL(req.url).pathname)) await assets.delete(req)
}

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== SHELL && k !== ASSETS).map((k) => caches.delete(k))))
      .then(pruneAssets)
      .then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (event) => {
  const req = event.request
  if (req.method !== 'GET') return
  const url = new URL(req.url)
  if (url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return

  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone()
            void caches.open(SHELL).then((c) => c.put('/index.html', copy))
          }
          return res
        })
        .catch(() => caches.match('/index.html', { ignoreVary: true })),
    )
    return
  }

  if (url.pathname.startsWith('/assets/')) {
    event.respondWith(
      caches.open(ASSETS).then(async (c) => {
        const hit = await c.match(req, { ignoreVary: true })
        if (hit) return hit
        const res = await fetch(req)
        if (res.ok) void c.put(req, res.clone())
        return res
      }),
    )
    return
  }

  if (SHELL_FILES.includes(url.pathname)) {
    event.respondWith(fetch(req).catch(() => caches.match(url.pathname, { ignoreVary: true })))
  }
})
