const prefix = 'horology-meridian-';
const cacheName = prefix + 'v1';
const base = new URL(self.registration.scope);
const files = [
  'index.html', 'style.css', 'viewer.js', 'manifest.webmanifest',
  'icons/apple-touch-icon.png', 'icons/icon-192.png', 'icons/icon-512.png',
  'assets/inter.woff2', 'assets/instrument-serif.woff2', 'assets/meridian.glb',
  'assets/studio.hdr', 'assets/linear-brush.ktx2', 'assets/bridge-grain.ktx2',
  'assets/anthracite-sunray.ktx2', 'assets/basis/basis_transcoder.js',
  'assets/basis/basis_transcoder.wasm',
];
const appShell = new URL('index.html', base).href;
const offlineAssets = new Set(files.map((file) => new URL(file, base).href));

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(cacheName).then((cache) =>
    cache.addAll([...offlineAssets].map((url) => new Request(url, {cache:'reload'})))));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(Promise.all([
    caches.keys().then((keys) => Promise.all(keys
      .filter((name) => name.startsWith(prefix) && name !== cacheName)
      .map((name) => caches.delete(name)))),
    self.clients.claim(),
  ]));
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET' || !request.url.startsWith(base.href)) return;
  if (request.mode === 'navigate') {
    event.respondWith(caches.open(cacheName).then(async (cache) =>
      (await cache.match(appShell)) || fetch(request)));
  } else if (offlineAssets.has(request.url)) {
    event.respondWith(caches.open(cacheName).then(async (cache) =>
      (await cache.match(request)) || fetch(request)));
  }
});
