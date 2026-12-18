/* Puma's Band · guarda la app en el móvil para poder abrirla sin internet.
   Los datos NO pasan por aquí: la app guarda su propia copia. */
const V='pumas-v3';
const BASE=['/','/favicon.png','/logo.png','/logo-doc.jpg','/monument.woff2','/manifest.webmanifest','/apple-touch-icon.png','/icon-192.png','/fonts/atkinson-400-normal.woff2','/fonts/atkinson-700-normal.woff2','/fonts/atkinson-400-italic.woff2',
 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.49.4/dist/umd/supabase.min.js'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>Promise.all(BASE.map(u=>c.add(u).catch(()=>{})))).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
const conTiempo=(p,ms)=>Promise.race([p,new Promise((_,r)=>setTimeout(()=>r(new Error('lento')),ms))]);
self.addEventListener('fetch',e=>{
 const r=e.request,u=new URL(r.url);
 if(r.method!=='GET'||u.hostname.endsWith('supabase.co'))return;      // datos y firmas: siempre en directo
 if(r.mode==='navigate'){                                               // la página: primero internet, si no hay, la guardada
  e.respondWith(conTiempo(fetch(r),6000).then(res=>{const cp=res.clone();caches.open(V).then(c=>c.put('/',cp));return res})
   .catch(()=>caches.match('/').then(m=>m||Response.error())));return}
 const propio=u.origin===location.origin,cdn=/(jsdelivr\.net|fonts\.googleapis\.com|fonts\.gstatic\.com)$/.test(u.hostname);
 if(!propio&&!cdn)return;
 e.respondWith(caches.match(r).then(m=>{                                // logos, letras y librerías: lo guardado, y se refresca por detrás
  const red=fetch(r).then(res=>{if(res&&(res.ok||res.type==='opaque')){const cp=res.clone();caches.open(V).then(c=>c.put(r,cp))}return res}).catch(()=>m);
  return m||red}))});
