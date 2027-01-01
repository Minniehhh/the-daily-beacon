/* Beacon app shell. Never intercept editor credentials, API requests or submissions. */
const CACHE = 'daily-beacon-shell-v1';
const scope = self.registration.scope;
const local = name => new URL(name, scope).href;
const shell = ['index.html','icons/default-192.png','icons/icon-192.png','icons/apple-touch-icon.png'];
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(shell.map(name => new Request(local(name), {cache:'reload'})))).then(()=>self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('daily-beacon-shell-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const req=event.request, url=new URL(req.url);
  if(req.method!=='GET'||url.origin!==self.location.origin||!url.href.startsWith(scope))return;
  if(req.mode==='navigate'&&(url.pathname===new URL(scope).pathname||url.pathname===new URL(local('index.html')).pathname)){
    event.respondWith((async()=>{
      const cache=await caches.open(CACHE);
      try{const res=await fetch(req);if(res.ok){await cache.put(local('index.html'),res.clone());return res;}}catch(e){}
      return (await cache.match(local('index.html')))||Response.error();
    })());
  }else if(url.pathname===new URL(local('icons/default-192.png')).pathname){
    event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(local('icons/default-192.png')))||fetch(req)));
  }
  // Manifest and published icons remain network-served so browsers can see updates.
});
