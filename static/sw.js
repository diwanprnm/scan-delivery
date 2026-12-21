/* Perspic service worker: cache shell, passthrough API. */
const CACHE = 'perspic-v6'; // v5: new logo + icons
const SHELL = ['/', '/manifest.webmanifest', '/static/icon-192.png', '/static/icon-512.png',
               '/static/icon-maskable.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET') return;          // uploads never cached
  if (url.pathname.startsWith('/api/')) return;    // data always fresh
  if (url.origin !== location.origin) return;      // fonts from CDN: browser cache

  e.respondWith(
    fetch(e.request)
      .then(res => {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(e.request, copy)).catch(() => {});
        return res;
      })
      .catch(() => caches.match(e.request).then(r => r || caches.match('/')))
  );
});
