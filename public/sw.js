/* MemBreaker offline support: the whole game is cached on first visit, then works with no connection. */
var VER = 'membreaker-b56';
var SHELL = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './icon-maskable-512.png', './apple-touch-icon.png'];

self.addEventListener('install', function(e){
  e.waitUntil(caches.open(VER).then(function(c){ return c.addAll(SHELL); }).then(function(){ return self.skipWaiting(); }));
});

self.addEventListener('activate', function(e){
  e.waitUntil(
    caches.keys().then(function(keys){
      return Promise.all(keys.filter(function(k){ return k !== VER; }).map(function(k){ return caches.delete(k); }));
    }).then(function(){ return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function(e){
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  var same = url.origin === self.location.origin;
  if (same && (req.mode === 'navigate' || /\/(index\.html)?$/.test(url.pathname))){
    // the game page: get the newest copy when online, so an update shows on the next open; cached copy when offline
    e.respondWith(
      fetch(req).then(function(res){
        if (res && res.ok){ var copy = res.clone(); caches.open(VER).then(function(c){ c.put('./index.html', copy); }); }
        return res;
      }).catch(function(){ return caches.match('./index.html'); })
    );
    return;
  }
  if (same){
    // icons and the rest: show the cached copy instantly, refresh it quietly in the background
    e.respondWith(
      caches.match(req, {ignoreSearch: true}).then(function(hit){
        var net = fetch(req).then(function(res){
          if (res && res.ok){ var copy = res.clone(); caches.open(VER).then(function(c){ c.put(req, copy); }); }
          return res;
        }).catch(function(){ return hit || caches.match('./index.html'); });
        return hit || net;
      })
    );
    return;
  }
  // fonts, Telegram script and so on: use the network when it is there, remember it for offline
  if (/fonts\.(googleapis|gstatic)\.com|telegram\.org|cdnjs\.cloudflare\.com|unpkg\.com/.test(url.host)){
    e.respondWith(
      fetch(req).then(function(res){
        if (res && (res.ok || res.type === 'opaque')){ var copy = res.clone(); caches.open(VER).then(function(c){ c.put(req, copy); }); }
        return res;
      }).catch(function(){ return caches.match(req); })
    );
  }
});
