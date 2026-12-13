/* Demo-only edge adapter. DATA and ASSETS are produced by build.mjs from the
 * isolated export. The operational PostgreSQL API is never reachable here. */
const cat=DATA.catalog
const zones=Object.fromEntries(cat.zones.map(z=>[z.id,z]))
const indicators=Object.keys(cat.weights)
const columns=DATA.columns
const base=new Map(), knownProofs=new Map()
const pattern=Object.fromEntries(Object.entries(DATA.patterns).map(([k,v])=>[k,new RegExp(v)]))
const flow=['pending','eligible','allocated','delivered','verified']
const rules={validate:['pending'],allocate:['eligible'],deliver:['allocated','discrepancy'],reconcile:['delivered'],resolve:['review'],followup:['verified']}
const time=()=>new Date().toISOString().replace(/\.\d+Z$/,'Z')
const toHex=b=>Array.from(new Uint8Array(b),n=>n.toString(16).padStart(2,'0')).join('')
const enc=new TextEncoder()
const canonical=v=>v===null||typeof v!=='object'?JSON.stringify(v):Array.isArray(v)?'['+v.map(canonical).join(',')+']':
  '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}'
const digest=async v=>toHex(await crypto.subtle.digest('SHA-256',enc.encode(canonical(v))))
async function scoped(salt,namespace,value){
  const key=await crypto.subtle.importKey('raw',enc.encode(salt),{name:'HMAC',hash:'SHA-256'},false,['sign'])
  return toHex(await crypto.subtle.sign('HMAC',key,enc.encode(namespace+'\0'+value)))
}
function code(prefix) {
  const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'
  const chars=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>alphabet[n%32]).join('')
  return prefix+'-'+chars.match(/.{4}/g).join('-')
}
function check(value,message='Revisa los datos. Usa únicamente códigos de simulación.',status=422){
  if(!value)throw Object.assign(new Error(message),{status})
}
const select=(v,keys)=>Object.fromEntries(keys.map(k=>[k,v[k]]))
const closed=(v,keys)=>check(v && typeof v==='object' && !Array.isArray(v) && Object.keys(v).every(k=>keys.includes(k)))
const money=x=>Number.isInteger(x)&&x>=10000&&x<=20000000&&x%1000===0
const priority=s=>Math.floor((indicators.reduce((n,k)=>n+s[k]*cat.weights[k],0)+5)/10)/10
const validNeed=s=>check(indicators.every(k=>Number.isInteger(s[k])&&s[k]>=0&&s[k]<=100))
function receiptFields(r,code,month){
  return {code,city:zones[r.zone].city,month,...select(r,['sector','org','loss','amount','channel'])}
}
function makeListRow(r){
  return select(r,[...columns,'risk','related'])
}
for(const arr of DATA.rows) {
  const r={}
  for(let i=0;i<columns.length;i++)r[columns[i]]=arr[i]
  const [inputs,proof,followup]=arr.slice(columns.length)
  r.indicators=Object.fromEntries(indicators.map((k,i)=>[k,inputs[i]]))
  r.risk=0;r.related=null
  r.receipt=proof?{...receiptFields(r,proof[0],proof[1]),digest:proof[2]}:null
  r.followups=followup.map(([day,operating,jobs,revenue,needs,at])=>({day,operating,jobs,revenue,needs,at}))
  if(r.receipt)knownProofs.set(proof[0],r.ref)
  base.set(r.ref,r)
}
const initialPayload=r=>select(r,['zone','sector','loss','amount','channel','org','priority','indicators','evidence','related'])
async function append(r,action,at,payload,actor){
  const e={claim:r.ref,sequence:r.events.length+1,actor,action,reason:DATA.reasons[action],at,payload,
    previous:r.events.at(-1)?.digest||'0'.repeat(64)}
  r.events.push({...e,digest:await digest(e)})
}
async function initialEvents(r){
  // Reconstruct seeded events, including their historical timestamps and evidence.
  const plus=d=>new Date(Date.parse(r.created_at)+d*86400000).toISOString().replace('.000Z','Z')
  r.events=[];r.alerts=[]
  await append(r,'register',r.created_at,initialPayload(r),r.org)
  const level=flow.indexOf(r.status)
  if(level>=1)await append(r,'validate',plus(1),{method:'visit'},'field')
  if(level>=2)await append(r,'allocate',plus(2),{amount:r.amount},'coordinator')
  if(level>=3)await append(r,'deliver',plus(3),{amount:r.amount,channel:r.channel},r.org)
  if(level>=4)await append(r,'reconcile',plus(4),{amount:r.amount,method:'signed',receipt_digest:r.receipt.digest},'control')
  for(const {at,...payload} of r.followups)await append(r,'followup',at,payload,'field')
}
async function validChain(r){
  if(!r.events?.length||r.events.length!==r.version)return false
  let last='0'.repeat(64),n=0
  const proof=r.receipt
  for(const {digest:hash,...e} of r.events){
    if(e.previous!==last||e.sequence!==++n||e.claim!==r.ref||await digest(e)!==hash)return false
    last=hash
  }
  if(canonical(r.events[0].payload)!==canonical(initialPayload(r)))return false
  if(r.status==='verified'&&!proof)return false
  if(proof){
    const expected=receiptFields(r,proof.code,proof.month)
    const e=r.events.find(e=>e.action==='reconcile')
    if(e?.payload.receipt_digest!==proof.digest||e?.at.slice(0,7)!==proof.month||
       await digest(expected)!==proof.digest||canonical(proof)!==canonical({...expected,digest:proof.digest}))return false
  }
  return true
}
class View {
  constructor(rows,workspace){
    this.rows=rows;this.workspace=workspace
    this.changes=new Map()
    this.units=new Map()
    this.tokens=new Map()
    this.salt=rows[0]?.salt||crypto.randomUUID()
    for (const row of rows){
      this.changes.set(row.ref,JSON.parse(row.snapshot))
      this.units.set(row.ref,row.unit)
      if(row.subject)this.tokens.set(row.subject,row.unit)
    }
  }
  get(ref){return this.changes.get(ref)||base.get(ref)}
  unit(ref){return this.units.get(ref)||ref}
  *all(){
    for(const [ref,r] of base)if(!this.changes.has(ref))yield r
    yield* this.changes.values()
  }
  async detail(ref){
    const source=this.get(ref)
    check(source,'No se encontró el caso.',404)
    const r=structuredClone(source)
    if(!r.events)await initialEvents(r)
    if(r.related)r.match=select(this.get(r.related),['org','status'])
    r.audit_ok=await validChain(r)
    return r
  }
  summary(){
    if(!this.rows.length)return {groups:DATA.groups,synthetic:true}
    const counted=new Set(), served=new Set()
    const groups=structuredClone(DATA.groups)
    const index=new Map(groups.map(g=>[g.zone+g.sector,g]))
    for(const [ref,r] of this.changes){
      const unit=this.unit(ref), origin=base.get(unit)
      const g=index.get(r.zone+r.sector)
      if(!origin&&!counted.has(unit)){
        counted.add(unit)
        g.registered++
        if(g.estimate)g.estimate=g.estimate.map(x=>Math.max(g.registered,x))
      }
      if(r.status==='verified'&&base.get(ref)?.status!=='verified'){
        if(!served.has(unit)&&origin?.status!=='verified')g.served++
        served.add(unit)
        g.amount+=r.amount
      }
    }
    return {synthetic:true,groups}
  }
  recovery(){
    const data=new Map(),observed=new Map(),served=new Set()
    for(const r of this.all()){
      if(r.status!=='verified')continue
      const city=zones[r.zone].city,sector=r.sector,unit=this.unit(r.ref)
      for(const day of [30,60,90]){
        const key=city+sector+day
        if(!data.has(key))data.set(key,{city,sector,day,served:0,responses:0,jobs:0,open:0,partial:0,closed:0,
          sales_high:0,sales_known:0,needs:{stock:0,tools:0,space:0,none:0,unknown:0}})
        if(!served.has(unit))data.get(key).served++
        const follow=r.followups.find(f=>f.day===day)
        if(follow&&(!observed.has(unit+day)||observed.get(unit+day).at<=follow.at))observed.set(unit+day,{...follow,key})
      }
      served.add(unit)
    }
    for (const f of observed.values()){
      const d=data.get(f.key)
      d.responses++; d[f.operating]++; d.jobs+=f.jobs; d.needs[f.needs]++
      d.sales_known+=Number(f.revenue!=='unknown')
      d.sales_high+=Number(f.revenue==='high')
    }
    return [...data.values()].sort((a,b)=>(a.city+a.sector+a.day).localeCompare(b.city+b.sector+b.day))
  }
}
async function register(view,v){
  closed(v,['org','zone','sector','loss','channel','amount','subject','evidence',...indicators])
  validNeed(v)
  check(typeof v.subject==='string'&&pattern.profile.test(v.subject.trim().toUpperCase())&&money(v.amount))
  for(const [field,dict] of Object.entries({zone:zones,sector:cat.sectors,org:cat.orgs,loss:cat.losses,channel:cat.channels,evidence:cat.evidence})){
    check(typeof v[field]==='string'&&Object.hasOwn(dict,v[field]))
  }
  const profile=v.subject.trim().toUpperCase()
  const subject=await scoped(view.salt,cat.episode,profile)
  const ref=code('TC')
  const example=Object.values(cat.examples).find(x=>x.claim.subject===profile)
  const unit=example?.original||view.tokens.get(subject)||ref
  const other=view.get(unit)
  if(other)check(other.zone===v.zone&&other.sector===v.sector,
    'La ficha corresponde a otra zona o actividad. Verifica la ficha con el equipo de campo.',409)
  const related=other?.loss===v.loss?other.ref:
    [...view.changes.values()].find(r=>view.unit(r.ref)===unit&&r.loss===v.loss&&!r.related)?.ref||null
  const at=time()
  const r={ref,...select(v,['org','zone','sector','loss','channel','amount','evidence']),
    indicators:select(v,indicators),priority:priority(v),
    created_at:at,updated_at:at,version:1,status:related?'review':'pending',
    evidence_score:cat.scores[v.evidence],risk:related?75:0,related,receipt:null,
    followups:[],events:[],alerts:[]}
  if(related)r.alerts.push({kind:'duplicate',score:75,status:'open',at})
  await append(r,related?'duplicate':'register',at,initialPayload(r),r.org)
  return {r,unit,subject}
}
async function update(view,ref,v){
  closed(v,['action','version','amount','method','provider','day','operating','jobs','revenue','needs'])
  check(typeof v.action==='string'&&Object.hasOwn(rules,v.action)&&Number.isInteger(v.version))
  const r=await view.detail(ref)
  check(r.audit_ok,'El historial requiere revisión antes de actualizarlo.',409)
  delete r.audit_ok;delete r.match
  check(r.version===v.version,'El caso cambió. Vuelve a abrirlo.',409)
  check(rules[v.action].includes(r.status),'Este paso no corresponde al estado actual del caso.',409)
  const unit=view.unit(ref),at=time()
  let provider=null,proof=null,actor='coordinator',action=v.action,payload={}
  if(action==='validate'){
    check(['visit','witness'].includes(v.method))
    r.status='eligible';r.evidence_score=Math.max(r.evidence_score,cat.scores[v.method])
    actor='field';payload.method=v.method
  }else if(action==='resolve'){
    r.status='linked';r.risk=0;payload.related=r.related
  }else if(action==='allocate'){
    let reserved=0
    for(const candidate of view.all()){
      if(!['allocated','discrepancy','delivered','verified'].includes(candidate.status))continue
      check(!(view.unit(candidate.ref)===unit&&candidate.loss===r.loss),'Ya existe una reserva para esta pérdida.',409)
      if(candidate.org===r.org)reserved+=candidate.amount
    }
    check(reserved+r.amount<=cat.budget,'El presupuesto disponible no cubre esta reserva.',409)
    payload.amount=r.amount;r.status='allocated'
  }else if(action==='deliver'){
    check(money(v.amount)&&typeof v.provider==='string'&&pattern.provider.test(v.provider))
    provider=await scoped(view.salt,'payment:v1',v.provider)
    check(!view.rows.some(x=>x.provider===provider),'La referencia de entrega ya fue utilizada. Revisa el comprobante.',409)
    actor=r.org;payload={amount:v.amount,channel:r.channel}
    if(v.amount===r.amount){r.status='delivered';r.risk=0}
    else{
      r.risk=70;r.status='discrepancy';action='mismatch'
      r.alerts.push({kind:action,score:r.risk,status:'open',at})
    }
  }else if(action==='reconcile'){
    check(['signed','community'].includes(v.method)&&money(v.amount))
    check(v.amount===r.amount,'El valor recibido no coincide con la reserva.',409)
    proof=code('VR')
    const data=receiptFields(r,proof,at.slice(0,7))
    r.receipt={...data,digest:await digest(data)}
    actor='control';r.status='verified'
    payload={method:v.method,amount:r.amount,receipt_digest:r.receipt.digest}
  }else if(action==='followup'){
    check([30,60,90].includes(v.day)&&['open','partial','closed'].includes(v.operating)&&
      Number.isInteger(v.jobs)&&v.jobs>=0&&v.jobs<=100&&['low','medium','high','unknown'].includes(v.revenue)
      &&['stock','tools','space','none','unknown'].includes(v.needs))
    check(!r.followups.some(f=>f.day===v.day),'Ese periodo ya tiene una observación.',409)
    payload=select(v,['day','operating','jobs','revenue','needs'])
    r.followups.push({...payload,at})
    r.followups.sort((a,b)=>a.day-b.day)
    actor='field'
  }
  if(['deliver','resolve'].includes(action))for(const a of r.alerts)a.status='resolved'
  r.version++
  r.updated_at=at
  await append(r,action,at,payload,actor)
  return {r,provider,proof,unit}
}

async function exercise(DB,id){
  const {results}=await DB.prepare('SELECT * FROM operations WHERE workspace=? ORDER BY sequence').bind(id).all()
  return new View(results,id)
}
async function issue(DB,view,endpoint,body,requestKey,ref){
  check(typeof requestKey==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(requestKey))
  const fingerprint=await digest({path:endpoint,values:body})
  for(let attempt=0;attempt<4;attempt++){
    const existing=view.rows.find(x=>x.request_key===requestKey)
    if(existing){
      check(existing.fingerprint===fingerprint,'La clave de envío ya se usó para otros datos.',409)
      const result=JSON.parse(existing.snapshot)
      if(result.related)result.match=select(view.get(result.related),['org','status'])
      return {...result,audit_ok:await validChain(result)}
    }
    check(view.rows.length<250,'Este ejercicio alcanzó el límite de 250 operaciones.',429)
    const {r,unit,subject=null,provider=null,proof=null}=ref?await update(view,ref,body):await register(view,body)
    try{
      // One insert atomically publishes the event, idempotency key, assignment and receipt.
      await DB.prepare('INSERT INTO operations (workspace,sequence,request_key,fingerprint,salt,subject,unit,provider,ref,snapshot,proof,status,month) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)')
        .bind(view.workspace,view.rows.length+1,requestKey,fingerprint,view.rows.length===0?view.salt:null,
          subject,unit,provider,r.ref,JSON.stringify(r),proof,r.status,r.updated_at.slice(0,7)).run()
      if(r.related)r.match=select(view.get(r.related),['org','status'])
      return {...r,audit_ok:await validChain(r)}
    }catch(err){
      if(!String(err).includes('UNIQUE constraint'))throw err
      view=await exercise(DB,view.workspace)
    }
  }
  check(false,'Otro equipo modificó este ejercicio. Reintenta la operación.',409)
}
async function verify(DB,view,body){
  closed(body,['code','amount'])
  check(typeof body.code==='string'&&(body.amount==null||money(body.amount)))
  const key=body.code.trim().toUpperCase()
  const missing='No encontramos ese código. Comprueba las letras y los números.'
  if(pattern.ref.test(key)){
    const r=view.get(key)
    if(r)return {type:'case',status:r.status,month:r.updated_at.slice(0,7)}
    const record=await DB.prepare('SELECT status,month FROM operations WHERE ref=? ORDER BY sequence DESC LIMIT 1').bind(key).first()
    check(record,missing,404)
    return {type:'case',status:record.status,month:record.month}
  }
  check(pattern.proof.test(key))
  let r
  if(knownProofs.has(key))r=await view.detail(knownProofs.get(key))
  else {
    const row=await DB.prepare('SELECT snapshot FROM operations WHERE proof=?').bind(key).first()
    check(row,missing,404)
    r=JSON.parse(row.snapshot)
  }
  check(r.status==='verified'&&r.receipt.code===key&&await validChain(r),'No se pudo validar el historial.',409)
  return {type:'receipt',receipt:r.receipt,audit_ok:true,matches:body.amount==null||body.amount===r.receipt.amount}
}
function portfolio(view,v){
  closed(v,['refs','budget'])
  check(Number.isInteger(v.budget)&&v.budget>=0&&v.budget<=100000000&&
    Array.isArray(v.refs)&&v.refs.length>=1&&v.refs.length<=24&&new Set(v.refs).size===v.refs.length)
  const plans=new Map([[0,{score:0,refs:[]}]])
  for(const ref of v.refs.sort()){
    const r=view.get(ref)
    check(r)
    if(r.status!=='eligible')continue
    for(const [spent,plan] of [...plans]){
      const total=spent+r.amount,score=plan.score+Math.round(r.priority*10)
      if(total<=v.budget&&score>(plans.get(total)?.score??-1))plans.set(total,{score,refs:[...plan.refs,ref]})
    }
    let best=-1
    for(const total of [...plans.keys()].sort((a,b)=>a-b)){
      if(plans.get(total).score<=best)plans.delete(total)
      else best=plans.get(total).score
    }
  }
  const spent=Math.max(...plans.keys()),plan=plans.get(spent)
  return {spent,points:plan.score/10,unspent:v.budget-spent,refs:plan.refs}
}
const headers={'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Permissions-Policy':'geolocation=(), camera=(), microphone=()'}
const json=(body,status=200)=>new Response(JSON.stringify(body),{status,headers:{...headers,
  'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store'}})
const byRecent=(a,b)=>b.updated_at.localeCompare(a.updated_at)||a.ref.localeCompare(b.ref)
async function handle(req,env) {
  const url=new URL(req.url), path=url.pathname, q=url.searchParams, city=q.get('city')
  const method=req.method
  if(method==='GET'||method==='HEAD'){
    const asset=ASSETS[path==='/'?'/index.html':path]
    if(asset){
      const [mime,content,binary]=asset
      const body=binary?Uint8Array.from(atob(content),x=>x.charCodeAt(0)):content
      return new Response(method==='HEAD'?null:body,{headers:{...headers,'Content-Type':mime,
        'Cache-Control':path.startsWith('/assets/')?'public, max-age=3600':'no-cache',
        'Content-Security-Policy':DATA.csp}})
    }
    if(path==='/healthz')return json({status:'ok',synthetic:true})
    if(path==='/api/v1/catalog')return json(cat)
    if(path==='/api/v1/zones.geojson')return json({type:'FeatureCollection',features:
      cat.zones.filter(z=>!city||z.city===city).map(z=>({type:'Feature',id:z.id,geometry:z.geometry,
        properties:{zone:z.name,h3:z.id,divipola:z.city,synthetic:true}}))})
  }
  check(path.startsWith('/api/v1/'),'Ruta no disponible.',404)
  let body
  if(method==='POST'){
    check(req.headers.get('Content-Type')?.split(';')[0].trim()==='application/json')
    check(Number(req.headers.get('Content-Length')||0)<8192)
    const raw=await req.text()
    check(raw.length<8192)
    try {body=JSON.parse(raw)}catch{check(false)}
    check(body&&typeof body==='object'&&!Array.isArray(body))
    if(path==='/api/v1/priority'){
      closed(body,indicators);validNeed(body)
      return json({priority:priority(body),weights:cat.weights})
    }
  }
  const token=req.headers.get('X-Demo-Workspace')
  const workspace=token&&/^[0-9A-F]{48}$/.test(token)?await digest(token):null
  const view=workspace?await exercise(env.DB,workspace):new View([],null)
  if(method==='GET'){
    if(path==='/api/v1/summary')return json(view.summary())
    if(path==='/api/v1/recovery')return json(view.recovery())
    if(path==='/api/v1/deliveries'){
      check(Object.hasOwn(cat.cities,city))
      const list=[]
      for(const r of view.all())if(r.receipt&&r.receipt.city===city){
        const at=r.events?.find(e=>e.action==='reconcile')?.at || new Date(Date.parse(r.created_at)+4*86400000).toISOString()
        list.push({at,receipt:r.receipt})
      }
      list.sort((a,b)=>b.at.localeCompare(a.at)||a.receipt.code.localeCompare(b.receipt.code))
      return json(list.map(x=>x.receipt))
    }
    if(path==='/api/v1/cases'){
      const sector=q.get('sector'),status=q.get('status'),page=Number(q.get('page')||1),search=(q.get('search')||'').trim().toUpperCase()
      check(Object.hasOwn(cat.cities,city)&&Number.isInteger(page)&&page>=1&&search.length<=32)
      const counts={}, all=[]
      for(const r of view.all()){
        if(zones[r.zone].city!==city||sector&&r.sector!==sector||!r.ref.includes(search))continue
        counts[r.status]=(counts[r.status]||0)+1
        if(!status||r.status===status)all.push(r)
      }
      return json({counts,total:all.length,records:all.sort(byRecent).slice((page-1)*24,page*24).map(makeListRow)})
    }
    const match=path.match(/^\/api\/v1\/cases\/([^/]+)$/)
    if(match)return json(await view.detail(match[1]))
  }
  if(method==='POST'){
    if(path==='/api/v1/verify')return json(await verify(env.DB,view,body))
    if(path==='/api/v1/portfolio')return json(portfolio(view,body))
    const match=path.match(/^\/api\/v1\/cases\/([^/]+)\/actions$/)
    if(match||path==='/api/v1/cases'){
      check(workspace,'El ejercicio necesita una sesión de demostración.',400)
      return json(await issue(env.DB,view,path,body,req.headers.get('Idempotency-Key'),match?.[1]),match?200:201)
    }
  }
  return json({detail:'Ruta no disponible.'},404)
}
export default {
  async fetch(request,env){
    try{return await handle(request,env)}
    catch(error){
      if(error.status)return json({detail:error.message},error.status)
      return json({detail:'No se pudo completar la operación. Intenta de nuevo.'},500)
    }
  }
}
