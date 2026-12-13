// Local Cloudflare Workers + D1 emulator. Each run starts a disposable exercise.
import { Miniflare } from 'miniflare'
import { readdirSync, readFileSync } from 'node:fs'
const emu=new Miniflare({host:'127.0.0.1',port:8787,modules:true,compatibilityDate:'2026-05-01',
  script:readFileSync('.local/site/dist/server/index.js','utf8'),d1Databases:['DB']})
const db=await emu.getD1Database('DB')
for(const name of readdirSync('hosting/drizzle').filter(f=>f.endsWith('.sql')).sort()){
  const stmts=readFileSync('hosting/drizzle/'+name,'utf8').split('--> statement-breakpoint')
  await db.batch(stmts.map(s=>db.prepare(s)))
}
console.log('Ready at '+await emu.ready)
for(const signal of ['SIGTERM','SIGINT'])process.on(signal,async()=>{await emu.dispose();process.exit(0)})
