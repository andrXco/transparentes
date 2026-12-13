const CACHE='transparentes-demo-v1'
const SHELL=['/','/index.html','/style.css','/main.js','/ui.js','/intake.js','/cases.js','/ledger.js','/territory.js','/impact.js',
  '/manifest.webmanifest','/assets/mark.svg','/assets/icons.svg','/assets/manrope.woff2',
  '/assets/76001.svg','/assets/66001.svg','/assets/17001.svg']
const PUBLIC=['/api/v1/catalog','/api/v1/summary','/api/v1/recovery','/api/v1/deliveries']
self.addEventListener('install',event=>event.waitUntil((async()=>{
  const cache=await caches.open(CACHE)
  await cache.addAll([...SHELL,'/api/v1/catalog','/api/v1/summary'])
  await self.skipWaiting()
})()))
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  const keys=await caches.keys()
  await Promise.all(keys.filter(k=>k.startsWith('transparentes-demo-')&&k!==CACHE).map(k=>caches.delete(k)))
  await self.clients.claim()
})()))
self.addEventListener('fetch',event=>{
  const req=event.request
  const url=new URL(req.url)
  if(req.method!=='GET'||url.origin!==self.location.origin||req.headers.has('Authorization'))return
  const data=PUBLIC.includes(url.pathname)
  if(!data&&!SHELL.includes(url.pathname))return
  event.respondWith((async()=>{
    const c=await caches.open(CACHE)
    const key=data?req:url.pathname
    const cached=await c.match(key)
    if(!data&&cached)return cached
    try {
      const r=await fetch(req)
      if(r.ok)await c.put(key,r.clone())
      else if(r.status>=500&&cached)throw Error('unavailable')
      return r
    } catch(e) {
      if(!cached)throw e
      if(!data)return cached
      const headers=new Headers(cached.headers)
      headers.set('X-Offline','1')
      headers.delete('Content-Encoding')
      headers.delete('Content-Length')
      return new Response(cached.body,{headers})
    }
  })())
})
