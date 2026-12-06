/* YGOMath service worker: makes the home-screen app open fast.
   - The look (css, js, icons) comes from the phone's copy at once and is refreshed in the background.
   - Card art (/art/...) is kept once fetched: a picture's name never changes its content.
   - The API (/api/...) and the page itself always go to the PC: live numbers are never stored on the phone. */
'use strict';
var SHELL = 'ygomath-shell-v10';
var ART = 'ygomath-art-v1';
var SHELL_FILES = ['/app.css', '/theme.css', '/app.js', '/icon.svg', '/icon-180.png', '/icon-192.png', '/manifest.webmanifest'];

self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(SHELL).then(function (c) {
    // straight from the PC, never the browser's own copy: a new version must start with the new files
    return c.addAll(SHELL_FILES.map(function (f) { return new Request(f, { cache: 'reload' }); }));
  }).catch(function () { /* next start tries again */ })
    .then(function () { return self.skipWaiting(); }));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k !== SHELL && k !== ART; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

var OFFLINE = '<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">' +
  '<title>YGOMath</title><body style="margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;' +
  'background:#07060e;color:#f4f4f6;font:17px/1.5 system-ui,-apple-system,sans-serif;text-align:center;padding:24px">' +
  '<div><img src="/icon-180.png" width=96 height=96 alt="" style="border-radius:22px"><h1 style="font-size:22px">Can\'t reach YGOMath</h1>' +
  '<p style="color:#b9b4cc">Check that YGOMath is running on the PC and that Tailscale is on, on both devices.</p>' +
  '<p><a href="/" style="display:inline-block;padding:14px 26px;border-radius:12px;background:#e8ba4a;color:#1a1204;' +
  'font-weight:700;text-decoration:none">Try again</a></p></div>';

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (url.origin !== self.location.origin || url.pathname.indexOf('/api/') === 0) return;

  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).catch(function () {
      return new Response(OFFLINE, { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
    }));
    return;
  }
  if (url.pathname.indexOf('/art/') === 0) {
    e.respondWith(caches.open(ART).then(function (c) {
      return c.match(req).then(function (hit) {
        return hit || fetch(req).then(function (res) { if (res.ok) c.put(req, res.clone()); return res; });
      });
    }));
    return;
  }
  if (SHELL_FILES.indexOf(url.pathname) >= 0) {
    e.respondWith(caches.open(SHELL).then(function (c) {
      return c.match(req).then(function (hit) {
        var fresh = fetch(req).then(function (res) { if (res.ok) c.put(req, res.clone()); return res; });
        if (hit) { e.waitUntil(fresh.catch(function () {})); return hit; }
        return fresh;
      });
    }));
  }
});
