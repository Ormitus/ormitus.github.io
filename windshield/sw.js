// Keeps the app opening without a connection. The network always wins when it answers,
// so a new version shows up on the next load; the cache is only the fallback.
const CACHE = 'windshield-v1';
const SHELL = [
  './', 'index.html', 'css/app.css', 'manifest.webmanifest',
  'js/main.js', 'js/renderer.js', 'js/scene.js', 'js/presets.js', 'js/shader-world.js', 'js/shader-glass.js',
  'js/cluster.js', 'js/icons.js', 'js/ui.js', 'js/weather.js', 'js/sun.js',
  'assets/plate.webp', 'assets/masks.png',
  'fonts/plex-he-400.woff2', 'fonts/plex-he-500.woff2', 'fonts/plex-he-600.woff2',
  'fonts/plex-lat-400.woff2', 'fonts/plex-lat-500.woff2', 'fonts/plex-lat-600.woff2',
  'fonts/barlow-500.woff2', 'fonts/barlow-600.woff2',
  'icons/icon-180.png', 'icons/icon-192.png',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('windshield-') && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;          // weather calls go straight to the network
  if (!url.pathname.startsWith(new URL('./', self.location).pathname)) return;
  e.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }
        return res;
      })
      .catch(() => caches.match(req, { ignoreSearch: true }).then((hit) => hit || caches.match('index.html')))
  );
});
