// Service worker: lets the app open fast (and open at all when offline) once it has been visited.
//
// Rules:
//  - Pages (navigations): try the network first, so you always get the newest version; if offline,
//    show the saved copy of the app.
//  - Built files in /assets/ and the icons: their names change with every version, so a saved copy
//    is always correct. Serve it from the cache.
//  - Everything else, especially API calls to the backend (another address), is NOT touched.
const CACHE = 'studyroom-v2' // change the number when SHELL changes
const SHELL = ['/', '/manifest.webmanifest', '/theme-init.js', '/icons/icon-192.png', '/icons/icon.svg']
const MAX_ENTRIES = 80 // old versions' files are removed beyond this

self.addEventListener('install', (event) => {
  self.skipWaiting() // a new version takes over without waiting for all tabs to close
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)))
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  )
})

async function keepCacheSmall(cache) {
  const keys = await cache.keys()
  for (const key of keys.slice(0, Math.max(0, keys.length - MAX_ENTRIES))) await cache.delete(key)
}

self.addEventListener('fetch', (event) => {
  const request = event.request
  if (request.method !== 'GET') return
  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return // the API and other sites: leave alone

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone()
            caches.open(CACHE).then((cache) => cache.put('/', copy))
          }
          return response
        })
        .catch(() => caches.match('/')),
    )
    return
  }

  if (url.pathname.startsWith('/assets/') || url.pathname.startsWith('/icons/')) {
    event.respondWith(
      caches.match(request).then(
        (saved) =>
          saved ||
          fetch(request).then((response) => {
            if (response.ok) {
              const copy = response.clone()
              caches.open(CACHE).then(async (cache) => {
                await cache.put(request, copy)
                await keepCacheSmall(cache)
              })
            }
            return response
          }),
      ),
    )
  }
})
