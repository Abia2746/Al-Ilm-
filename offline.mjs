// Cache only the application files, and only when the user enables offline use.
const cacheName = 'alilm-offline-v1';
const base = new URL('./', self.location);
const files = [
  'index.html',
  'style.css',
  'topics.mjs',
  'workspace.mjs',
  'workspace-data.mjs',
  'research.mjs',
  'computer.mjs',
  'builder.mjs',
  'device.mjs',
  'engine.mjs',
  'academic.mjs',
  'markdown.mjs',
  'analysis-worker.mjs',
];
const paths = new Set(files.map((f) => new URL(f, base).pathname));
self.addEventListener('install', (event) =>
  event.waitUntil(
    (async () => {
      const cache = await caches.open(cacheName);
      try {
        await cache.addAll(files.map((f) => new Request(new URL(f, base), { cache: 'reload' })));
      } catch (error) {
        await caches.delete(cacheName);
        throw error;
      }
      await self.skipWaiting();
    })(),
  ),
);
self.addEventListener('activate', (event) =>
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys())
        if (key.startsWith('alilm-offline-') && key !== cacheName) await caches.delete(key);
      await self.clients.claim();
    })(),
  ),
);
self.addEventListener('fetch', (event) => {
  const req = event.request,
    url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== base.origin) return;
  const entry = url.pathname === base.pathname ? new URL('index.html', base).href : req.url;
  if (
    url.pathname !== base.pathname &&
    !paths.has(url.pathname) &&
    !['device-runtime/wllama.js', 'device-runtime/wllama.wasm', 'device-runtime/compat.wasm'].some(
      (f) => url.pathname === new URL(f, base).pathname,
    )
  )
    return;
  event.respondWith(
    (async () => {
      const cache = await caches.open(cacheName);
      try {
        const res = await fetch(req);
        if (res.ok) await cache.put(entry, res.clone());
        return res;
      } catch (error) {
        const saved = await cache.match(entry);
        if (saved) return saved;
        throw error;
      }
    })(),
  );
});
