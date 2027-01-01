// Keeps the page usable without a connection: the files of one version, replaced when a new version is up.
'use strict';
const NAME = 'upgrade-7605022f655e';
addEventListener('install', e => e.waitUntil((async () => {
  const { files } = await (await fetch('version.json', { cache: 'no-store' })).json(), c = await caches.open(NAME);
  for (const f of files) await c.add(new Request(f, { cache: 'reload' }));
  await c.add('./'); await skipWaiting();
})()));
addEventListener('activate', e => e.waitUntil((async () => { for (const k of await caches.keys()) if (k.startsWith(NAME.split('-')[0] + '-') && k !== NAME) await caches.delete(k); await clients.claim(); })()));
addEventListener('fetch', e => {
  if (new URL(e.request.url).origin !== location.origin || e.request.method !== 'GET') return;
  e.respondWith((async () => (await (await caches.open(NAME)).match(e.request, { ignoreSearch: true })) || fetch(e.request))());
});
