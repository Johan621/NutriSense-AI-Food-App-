/**
 * sw.js — Service Worker for NutriSense PWA.
 * Cache strategies:
 *   - Static assets: cache-first
 *   - /meals/today: network-first, fallback to cache
 *   - /suggest: network-only (stale recommendations are useless)
 */

const CACHE_NAME = 'nutrisense-v1';
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/style.css',
  '/app.js',
  '/api.js',
  '/ui.js',
  '/charts.js',
  '/offline.js',
  '/manifest.json',
];

// ── Install ────────────────────────────────────────────────────────────────────
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

// ── Activate ───────────────────────────────────────────────────────────────────
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    )
  );
  self.clients.claim();
});

// ── Fetch ──────────────────────────────────────────────────────────────────────
self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Skip non-GET, cross-origin (except CDN fonts/scripts we want to pass through)
  if (request.method !== 'GET') return;

  // Network-only: AI suggestions (always fresh)
  if (url.pathname.includes('/suggest')) {
    event.respondWith(fetch(request));
    return;
  }

  // Network-first with cache fallback: today's meals API
  if (url.pathname.includes('/meals/today') || url.pathname.includes('/meals/history')) {
    event.respondWith(networkFirstWithCache(request));
    return;
  }

  // Cache-first: static assets
  if (url.origin === self.location.origin) {
    event.respondWith(cacheFirstWithNetwork(request));
    return;
  }
});

async function cacheFirstWithNetwork(request) {
  const cached = await caches.match(request);
  if (cached) return cached;
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(CACHE_NAME);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    return new Response('Offline', { status: 503 });
  }
}

async function networkFirstWithCache(request) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(CACHE_NAME);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    const cached = await caches.match(request);
    return cached || new Response(JSON.stringify({ meals: [], summary: null, goals: null }), {
      headers: { 'Content-Type': 'application/json' },
    });
  }
}
