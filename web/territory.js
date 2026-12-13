import { $, actions, api, bind, cop, dropdown, esc, getDeliveries, heading, icon, info, line,
  metric, num, pct, saveCsv, showModal, state, sum } from './ui.js'
import { deliveryTable } from './ledger.js'

const layers = {gap:'Brecha estimada', hidden:'Por identificar', known:'En espera'}
const colors = ['#41b993','#f4d04f','#ff974f','#eb574a','#a5afb5']
const tiers = ['Baja', 'Media', 'Alta', 'Crítica', 'Sin estimación']
const context = {
  '76001': [['CALI',493,169,18],['Río Cauca',1026,341,13,70],['El Guabal',455,636],['San Fernando',142,448],['Calipso',974,534],['Norte',747,173],['Ciudad Modelo',681,627]],
  '66001': [['PEREIRA',550,169,18],['Río Otún',812,237,13,-14],['Cerritos',127,453],['La Villa',226,318],['Universidad',836,567],['El Oso',381,615]],
  '17001': [['MANIZALES',476,161,18],['Chipre',176,308],['La Francia',217,487],['La Estación',578,584],['Bosques',924,283],['El Trébol',893,445]],
}
function aggregate(rows) {
  const sampled = rows.filter(r=>r.estimate)
  // Illustrative independent strata. Accumulate sampling variances, not interval endpoints.
  const center = sampled.reduce((s,r)=>s+r.estimate[1],0)
  const variance = sampled.reduce((s,{samples:[a,b,m]})=>
    s+(a+1)*(b+1)*(a-m)*(b-m)/((m+1)**2*(m+2)),0)
  const width=1.96*Math.sqrt(variance)
  const range = [Math.max(sum(sampled,'registered'),Math.floor(center-width)),center,Math.ceil(center+width)]
  const registered = sum(rows,'registered'), served = sum(rows,'served')
  const hidden = sampled.length ? range[1]-sum(sampled,'registered') : null
  const existing = sum(sampled,'served')
  return {
    registered, served, known: registered-served, hidden,
    amount: sum(rows,'amount'), omitted: rows.length-sampled.length, range,
    gap: sampled.length ? range[1]-existing : null,
    gapRange: range.map(n=>n-existing), sampled:sampled.length,
    observed:sum(sampled,'registered'), existing
  }
}
export function territoryData() {
  const rows = state.summary.groups.filter(r=>state.zones[r.zone].city===state.city && (!state.sector || r.sector===state.sector))
  const zones = Object.values(state.zones).filter(z=>z.city===state.city).map(z=>{
    const records = rows.filter(r=>r.zone===z.id)
    const a = aggregate(records)
    const value = a[state.metric]
    const scale = state.sector?1:3
    const cuts = {gap:[8,15,26],hidden:[3,6,12],known:[5,10,15]}[state.metric].map(n=>n*scale)
    const tier = value===null ? 4 : cuts.filter(c=>value>=c).length
    return {...z, ...a, tier, value, cuts, records}
  }).sort((a,b)=>(b.value??-1)-(a.value??-1)||a.name.localeCompare(b.name,'es'))
  return {all:aggregate(rows), zones}
}
const xy = ([lng, lat]) => {
  const [y,x] = state.catalog.centers[state.city]
  return [580+(lng-x)*10000,410-(lat-y)*10000]
}
const labelValue = z => z.value===null ? 'Sin datos' : (state.metric==='known'?'':'≈ ')+num(z.value)
function hex(z, rank) {
  const points = z.geometry.coordinates[0].slice(0,-1).map(xy)
  const [cx,cy] = [0,1].map(i=>points.reduce((s,p)=>s+p[i],0)/points.length)
  const inset = (p,r) => [(cx+(p[0]-cx)*r).toFixed(2),(cy+(p[1]-cy)*r).toFixed(2)]
  const path = points.map((p,i)=>{
    const next = points[(i+1)%6], prev = points[(i+5)%6]
    const corner = edge=>inset(p.map((n,j)=>n*0.91+edge[j]*0.09),.976)
    return `${i?'L':'M'}${corner(prev)} Q${inset(p,.976)} ${corner(next)}`
  }).join(' ')+'Z'
  const current = state.selected===z.id
  const show = rank<=5 || current
  return `<g class="hex${current?' selected':''}" role="button" data-id="${z.id}" data-action="zone"
    aria-label="${esc(z.name)}, ${labelValue(z)}" tabindex="0" aria-pressed="${current}">
    <title>${esc(z.name)} · ${labelValue(z)}</title>
    <path d="${path}" fill="${z.tier===4?'url(#unmeasured)':colors[z.tier]}"/>
    ${show?`<g class="pin" transform="translate(${cx},${cy})"><circle r="20"/>
      <text text-anchor="middle" y="7">${rank}</text></g>`:''}</g>`
}
function mapMarkup(zones) {
  const labels = context[state.city].map(([label,x,y,size=14,angle=0])=>`<text transform="translate(${x} ${y}) rotate(${angle})"
    font-size="${size}" class="${size===18?'capital':angle?'river':''}">${label}</text>`).join('')
  const [a,b,c] = zones[0].cuts
  const ranges = ['0–'+(a-1), a+'–'+(b-1), b+'–'+(c-1), c+' o más','Sin datos']
  return `<div class="map" id="map">
    <svg viewBox="0 0 1160 820" preserveAspectRatio="xMidYMid slice" id="geo" role="group" aria-label="Zonas de ${state.catalog.cities[state.city]} por ${layers[state.metric]}">
      <defs><pattern id="unmeasured" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(40)">
        <rect width="10" height="10" fill="#c7d0d0"/><path d="M0 0 V10" stroke="#8c999e" stroke-width="4"/></pattern></defs>
      <image href="/assets/${state.city}.svg" width="1160" height="820"/>
      <g class="carto-labels">${labels}</g>
      <g class="hexes">${zones.map((z,i)=>hex(z,i+1)).reverse().join('')}</g>
    </svg>
    <div class="map-top">${dropdown('layer','Indicador del mapa',layers,state.metric,'layers')}
      <button class="map-button" data-action="fullMap" aria-label="Ampliar mapa" title="Ampliar mapa">${icon('maximize-2',19)}</button>
    </div>
    <div class="zoom">
      <div class="zoom-pair"><button class="map-button" data-action="zoom" data-id="1" aria-label="Acercar">${icon('plus')}</button>
      <button class="map-button" data-action="zoom" data-id="-1" aria-label="Alejar">${icon('minus')}</button></div>
      <button class="map-button" data-action="resetMap" aria-label="Centrar mapa" title="Centrar">${icon('locate-fixed',19)}</button>
    </div>
    <div class="legend"><div class="legend-title">${{gap:'Estimación de negocios sin apoyo',known:'Negocios en espera',hidden:'Negocios por identificar'}[state.metric]}
    <button data-action="method" class="simple" aria-label="Cómo se calcula">${icon('circle-help',16)}</button></div>
    <div class="swatches">${ranges.map((r,i)=>`<span><i style="--chip:${colors[i]}"></i>${r}</span>`).join('')}</div></div>
    <a class="attribution" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap</a>
    <div id="map-tip" hidden></div>
  </div>`
}
function zoneRow(z,i, max) {
  return `<button class="zone-row" data-action="zone" data-id="${z.id}"><span class="rank">${i+1}</span>
    <span class="zone-name"><strong>${esc(z.name)}</strong>
      <span class="track"><span style="width:${Math.round((z.value||0)/Math.max(1,max)*100)}%;background:${colors[z.tier]}"></span></span>
    </span><b>${labelValue(z)}</b>${icon('chevron-right',18)}</button>`
}
function ranking(zones) {
  const heading = {gap:'Zonas prioritarias',known:'Mayor espera',hidden:'Dónde buscar'}[state.metric]
  const desc = {gap:'Negocios que podrían seguir sin apoyo.',known:'Registrados sin una entrega confirmada.',hidden:'Negocios que podrían faltar en los registros.'}[state.metric]
  return `<div class="rank-head"><div><h2>${heading}</h2><p>${desc}</p></div>
    <button class="icon-button" data-action="method" aria-label="Cómo se prioriza" title="Cómo se prioriza">${icon('info',19)}</button></div>
    <div class="ranks">${zones.slice(0,5).map((z,i)=>zoneRow(z,i,zones[0].value)).join('')}</div>
    <button class="all-zones" data-action="allZones">${icon('list',18)} Ver las ${zones.length} zonas</button>`
}
export function zoneDetail(z) {
  return `<div class="detail-head">
    <div><span class="mini-title">${esc(state.catalog.cities[z.city])} · Zona de visita</span><h2>${esc(z.name)}</h2></div>
    <button class="icon-button" data-action="deselect" aria-label="Volver a la lista">${icon('x')}</button></div>
    <div class="detail-amount"><strong>${z.gap==null?'Sin estimación':('≈ '+num(z.gap))}</strong>
      <span>${z.gap==null?'Faltan datos para estimar la brecha':'negocios sin apoyo · rango '+z.gapRange[0]+'–'+z.gapRange[2]}</span></div>
    <div class="facts">${line('En los registros',num(z.registered))}${line('Con apoyo verificado',num(z.served))}
      ${line('Registrados en espera',num(z.known))}${line('Por identificar',z.hidden===null?'Sin estimación':'≈ '+num(z.hidden))}</div>
    <button class="text-button" data-action="zoneMethod" data-id="${z.id}">${icon('calculator',17)} Revisar estimación</button>
    <button class="primary wide" data-action="register" data-id="${z.id}">${icon('plus',18)} Registrar en esta zona</button>`
}
let transform = {zoom:0, x:580, y:410}
function applyTransform() {
  const svg=$('#geo')
  if (!svg) return
  const t=transform, factor=1.33**t.zoom
  const w=1160/factor, h=820/factor
  const extra = Math.max(0, Math.min(36, (svg.clientWidth/svg.clientHeight-1.55)*105))
  t.x=Math.min(1160-w/2,Math.max(w/2,t.x))
  t.y=Math.min(820-h/2,Math.max(h/2,t.y))
  svg.setAttribute('viewBox',[t.x-w/2,t.y-h/2+(t.zoom?0:extra),w,h].join(' '))
  svg.classList.toggle('pannable',t.zoom>0)
  $('[data-action="zoom"][data-id="-1"]').disabled = t.zoom<=0
  $('[data-action="zoom"][data-id="1"]').disabled = t.zoom>=4
}
function mapEvents(zones) {
  let point
  const svg=$('#geo'), tip=$('#map-tip'), map=$('#map')
  svg.addEventListener('pointerdown',e=>{
    if (transform.zoom) point = {x:e.clientX,y:e.clientY,cx:transform.x,cy:transform.y}
  })
  svg.addEventListener('pointermove',e=>{
    if (point && e.buttons) {
      const scale = svg.getScreenCTM().a, dx = point.x-e.clientX, dy = point.y-e.clientY
      if (Math.abs(dx)+Math.abs(dy)>6) {
        svg.setPointerCapture(e.pointerId)
        Object.assign(transform,{x:point.cx+dx/scale,y:point.cy+dy/scale})
        applyTransform()
      }
      tip.hidden=true
      return
    }
    if(e.pointerType!=='mouse') return
    const id=e.target.closest('.hex')?.dataset.id
    const z=zones.find(z=>z.id===id)
    if(!z) {tip.hidden=true;return}
    const rect=map.getBoundingClientRect()
    tip.textContent=z.name+' · '+labelValue(z)
    tip.hidden=false
    tip.style.left=Math.max(8,Math.min(rect.width-tip.offsetWidth-8,e.clientX-rect.left+10))+'px'
    tip.style.top=Math.max(8,e.clientY-rect.top-48)+'px'
  })
  for(const name of ['pointerleave','pointerup','pointercancel']) svg.addEventListener(name,()=>{point=null;tip.hidden=true})
  svg.addEventListener('keydown',e=>{
    if (e.key==='Enter'||e.key===' ') {e.preventDefault();actions.zone(e.target.closest('.hex').dataset.id)}
  })
  applyTransform()
}
export function drawMap(reset=true) {
  const {zones}=territoryData()
  if(reset) transform={zoom:0,x:580,y:410}
  const selected=zones.find(z=>z.id===state.selected)
  const holder=$('#geography')
  holder.innerHTML=mapMarkup(zones)+`<aside id="ranking" class="panel ${selected?'zone-detail':''}" aria-live="polite">${selected?zoneDetail(selected):ranking(zones)}</aside>`
  mapEvents(zones)
  if(holder.classList.contains('expanded')) syncFullscreen()
}
export async function renderTerritory() {
  const id=state.renderId
  const {all}=territoryData()
  $('#principal').innerHTML = heading('Cobertura territorial','Identifica qué zonas necesitan más apoyo para reactivar sus negocios.')+
    `<section class="stats" aria-label="Resumen de cobertura">
      ${metric('Negocios registrados',num(all.registered),'Sin contar fichas repetidas','store','aqua')}
      ${metric('Con apoyo verificado',num(all.served),pct(all.served,all.registered)+' de los registrados','badge-check','mint')}
      ${metric('En espera',num(all.known),'Registrados sin entrega verificada','clock-3','sand')}
      ${metric('Por identificar', '≈ '+num(all.hidden),`<button class="simple" data-action="method">Estimación · ${num(all.range[0]-all.observed)}–${num(all.range[2]-all.observed)} ${icon('info',15)}</button>`,'scan-search','lilac')}
    </section>
    <section class="geography" id="geography" aria-label="Mapa y priorización"></section>
    <section class="panel latest"><div class="panel-head"><h2>Últimas entregas verificadas</h2>
      <a href="#entregas" class="text-button">Ver todas ${icon('chevron-right',17)}</a></div><div id="recent" class="recent"><div class="loading">Cargando entregas…</div></div></section>`
  drawMap()
  try {
    const data=await getDeliveries(state.city, state.online)
    if (state.renderId!==id) return
    $('#recent').innerHTML=deliveryTable(data.filter(d=>!state.sector||d.sector===state.sector).slice(0,4))
  } catch {
    if (state.renderId===id) $('#recent').innerHTML=info('Conéctate para consultar el registro de entregas.','soft','cloud-off')
  }
}
function syncFullscreen(){
  const on=$('#geography')?.classList.contains('expanded')
  const btn=$('[data-action="fullMap"]')
  if(btn) {
    btn.innerHTML=icon(on?'minimize-2':'maximize-2',19)
    btn.setAttribute('aria-label',on?'Reducir mapa':'Ampliar mapa')
    btn.title=btn.getAttribute('aria-label')
  }
  document.body.classList.toggle('map-lock',!!on)
}
export function exitFullscreen() {
  $('#geography')?.classList.remove('expanded')
  syncFullscreen()
}
bind({
  fullMap() { $('#geography').classList.toggle('expanded');syncFullscreen() },
  zoom(delta) {transform.zoom=Math.max(0,Math.min(4,transform.zoom+Number(delta)));applyTransform()},
  resetMap() {transform={zoom:0,x:580,y:410};applyTransform()},
  zone(id) {
    if ($('#dialog').open) actions.close()
    state.selected=id
    drawMap(false)
    if (window.innerWidth<=920) $('#ranking').scrollIntoView({block:'nearest'})
  },
  deselect() {state.selected=null;drawMap(false)},
  allZones(){
    const {zones}=territoryData()
    showModal('Todas las zonas',`<div class="flex-line"><p>${layers[state.metric]} · ${state.catalog.cities[state.city]}</p>
      <button class="text-button" data-action="zoneCSV">${icon('download',18)} CSV</button></div>
      <div class="ranks all">${zones.map((z,i)=>zoneRow(z,i,zones[0].value)).join('')}</div>`)
  },
  zoneCSV(){
    const {zones}=territoryData()
    saveCsv('zonas-simuladas-'+state.city+'.csv', [
      ['simulado','divipola','h3','zona','sector','registrados','con_apoyo','en_espera','por_identificar','brecha_min','brecha_estimada','brecha_max'],
      ...zones.map(z=>['si',z.city,z.id,z.name,state.sector||'todos',z.registered,z.served,z.known,z.hidden,z.gap===null?null:z.gapRange[0],z.gap,z.gap===null?null:z.gapRange[2]])
    ])
  },
  zoneMethod(id){
    const z=territoryData().zones.find(x=>x.id===id)
    showModal('Estimación de '+esc(z.name),`<p>Se comparan dos listados simulados que se levantaron por separado. Se suman los sectores con cruce suficiente.</p>
      ${z.records.map(r=>`<div class="facts inset"><h3>${state.catalog.sectors[r.sector]}</h3>
        ${line('Lista municipal',r.samples[0])}${line('Lista vecinal',r.samples[1])}${line('En ambas listas',r.samples[2])}
        ${line('Total registrado hoy',r.registered)}${line('Población estimada',r.estimate?`${r.estimate[1]} (${r.estimate[0]}–${r.estimate[2]})`:'Cruce insuficiente')}
        ${line('Con apoyo verificado',r.served)}</div>`).join('')}
      ${info('Los hexágonos H3 son áreas de visita simuladas. Los nombres de barrio son orientativos.')}
      <button class="text-button" data-action="method">Conocer el método</button>`)
  },
  method(){
    const {all, zones}=territoryData()
    const [a,b,c]=zones[0].cuts
    showModal('Cómo leer la cobertura',`<p>En ${state.catalog.cities[state.city]} hay ${num(all.registered)} negocios registrados. De ellos, ${num(all.known)} siguen sin una entrega verificada.</p>
      <div class="facts inset">
        ${line('Registros en zonas con estimación',num(all.observed))}${line('Negocios estimados en esas zonas',num(all.range[1]))}
        ${line('Por identificar','≈ '+num(all.hidden))}${line('Brecha en esas zonas','≈ '+num(all.gap))}
      </div>
      <h3>¿A quién falta encontrar?</h3>
      <p>Comparamos una lista municipal y una vecinal por zona y sector. Una coincidencia pequeña puede indicar que faltan negocios por descubrir. Una visita permite comprobarlo.</p>
      <p>La brecha suma los registrados en espera y los que faltaría identificar. La prioridad de visita crece con el número de negocios en el indicador seleccionado.</p>
      <div class="thresholds">${tiers.map((t,i)=>line(`<i style="--chip:${colors[i]}"></i> ${t}`,['0–'+(a-1),a+'–'+(b-1),b+'–'+(c-1),c+' o más','Cruce insuficiente'][i])).join('')}</div>
      ${info(`Se omiten ${all.omitted} combinaciones de zona y sector por tener menos de dos coincidencias. Los rangos son aproximados. Todos los casos son simulados.`,'warn')}
      <details><summary>Fórmula y límites</summary>
        <p>Para Chapman se calcula (A + 1) × (B + 1) / (coincidencias + 1) − 1. El mínimo es la cantidad ya registrada. Para el rango orientativo se suman las varianzas de Chapman y se usa un margen de 1,96 errores estándar. Se supone independencia entre áreas y sectores. La incertidumbre real puede ser mayor.</p>
        <p>Supone listas independientes, población estable y coincidencias correctas. El desplazamiento puede alterar estas condiciones. El CENU 2024 sirve de contexto municipal. No permite identificar negocios afectados.</p>
      </details><a class="text-button" href="https://censoeconomiconacionalurbano.dane.gov.co/resultados/" target="_blank" rel="noopener">CENU 2024 · DANE ${icon('external-link',16)}</a>`)
  }
})
