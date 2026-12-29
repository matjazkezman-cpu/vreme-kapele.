// Vreme Kapele brez povezave: lupina aplikacije in pisava. Podatke hrani stran sama, skupaj s časom.
const C='kapele-1',KOREN=new URL('./',self.registration.scope),LUPINA=['./','manifest.json','ikona.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(LUPINA.map(u=>new Request(u,{cache:'reload'})))).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('kapele-')&&x!=C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
const shrani=async(q,r)=>{if(r&&(r.ok||r.type=='opaque'))await(await caches.open(C)).put(q,r.clone());return r};
self.addEventListener('fetch',e=>{const q=e.request,u=new URL(q.url);if(q.method!='GET')return;
 // Stran: najprej splet, da je vedno zadnja različica; po štirih sekundah ali brez signala shranjena
 if(q.mode=='navigate'&&(u.pathname==KOREN.pathname||u.pathname==KOREN.pathname+'index.html')){const n=fetch(q).then(r=>r.ok?shrani('./',r):Promise.reject());n.catch(()=>{});
  e.respondWith(Promise.race([n,new Promise((_,r)=>setTimeout(r,4000))]).catch(async()=>await caches.match('./',{cacheName:C})||n));e.waitUntil(n.catch(()=>{}));return}
 if(/^fonts\.g(oogleapis|static)\.com$/.test(u.host)||['manifest.json','ikona.png'].some(f=>u.pathname==KOREN.pathname+f))e.respondWith(caches.match(q,{cacheName:C}).then(r=>r||fetch(q).then(r=>shrani(q,r))))});
