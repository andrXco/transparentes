// Dependency-free build for the synthetic Cloudflare Worker. The Python application
// uses the original web/ files and has no Node requirement at runtime.
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync, mkdirSync, readdirSync, copyFileSync } from 'node:fs'
import { extname } from 'node:path'
const files={}
const types={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8',
  '.js':'text/javascript; charset=utf-8','.woff2':'font/woff2','.webmanifest':'application/manifest+json',
  '.svg':'image/svg+xml','.txt':'text/plain; charset=utf-8'}
const hash=createHash('sha256')
for(const name of readdirSync('web',{recursive:true}).sort()){
  const ext=extname(name)
  if(!Object.hasOwn(types,ext))continue
  const binary=ext==='.woff2'
  const content=readFileSync('web/'+name,binary?'base64':'utf8')
  hash.update(name).update(content)
  files['/'+name.replaceAll('\\','/')]=[types[ext],content,binary]
}
const seed=readFileSync('seed.json','utf8')
const worker=readFileSync('worker.mjs','utf8')
hash.update(seed).update(worker)
files['/sw.js'][1]=files['/sw.js'][1].replace('transparentes-demo-v1','transparentes-demo-'+hash.digest('hex').slice(0,16))
const source='const DATA='+seed+'\nconst ASSETS='+JSON.stringify(files)+'\n'+worker
mkdirSync('dist/server',{recursive:true})
mkdirSync('dist/.openai',{recursive:true})
copyFileSync('.openai/hosting.json','dist/.openai/hosting.json')
writeFileSync('dist/server/index.js',source)
console.log('Worker and offline assets built. '+Buffer.byteLength(source)+' bytes.')
