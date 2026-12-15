const CACHE_NAME = 'horimetro-pro-v18';
const ASSETS = [
  './',
  './index.html',
  './privacidade.html',
  './manifest.json',
  './icon-192.png',
  './icon-512.png',
  './maquinas/caminhao_articulado.png',
  './maquinas/caminhao_basculante.png',
  './maquinas/caminhao_comboio.png',
  './maquinas/caminhao_fora_estrada.png',
  './maquinas/caminhao_munck.png',
  './maquinas/caminhao_pipa.png',
  './maquinas/caminhao_prancha.png',
  './maquinas/empilhadeira.png',
  './maquinas/escavadeira.png',
  './maquinas/escavadeira_pneus.png',
  './maquinas/fresadora.png',
  './maquinas/guindaste.png',
  './maquinas/harvester_florestal.png',
  './maquinas/minicarregadeira.png',
  './maquinas/miniescavadeira.png',
  './maquinas/pa_carregadeira.png',
  './maquinas/patrol.png',
  './maquinas/perfuratriz.png',
  './maquinas/plataforma_elevatoria.png',
  './maquinas/retroescavadeira.png',
  './maquinas/rolo_compactador.png',
  './maquinas/telehandler.png',
  './maquinas/trator_agricola.png',
  './maquinas/trator_esteira.png',
  './maquinas/vibroacabadora.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.pathname.endsWith('/noticias.json') || url.hostname.includes('supabase.co') || url.hostname.includes('github.com') || url.search.includes('code=')) {
    return;
  }
  if (event.request.mode === 'navigate' || url.pathname.endsWith('/index.html') || url.pathname.endsWith('/')) {
    event.respondWith(
      fetch(event.request)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
          return res;
        })
        .catch(() => caches.match('./index.html'))
    );
    return;
  }
  event.respondWith(
    caches.match(event.request).then((cached) => {
      return cached || fetch(event.request).catch(() => caches.match('./index.html'));
    })
  );
});
