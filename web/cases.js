import { $, actions, api, bind, codeShort, cop, date, dropdown, empty, esc, heading, icon, info, line,
  num, pageSize, pagination, randomHex, refresh, reportError, showModal, state, statuses, statusTag, toast, uuid } from './ui.js'

const stages = {
  pending: ['validate','Verificar en territorio'],eligible:['allocate','Reservar apoyo'],
  allocated:['deliver','Reportar entrega'],discrepancy:['deliver','Conciliar valor'],
  delivered:['reconcile','Confirmar recepción'],review:['resolve','Resolver coincidencia'],
  verified:['followup','Registrar seguimiento']
}
const names = {register:'Solicitud recibida',duplicate:'Posible coincidencia',validate:'Verificación asistida',
  allocate:'Apoyo reservado',deliver:'Entrega reportada',reconcile:'Recepción confirmada',mismatch:'Diferencia de valor',
  resolve:'Solicitud vinculada',followup:'Visita de seguimiento'}
const actors = {field:'Equipo de campo',coordinator:'Coordinación',control:'Control de entregas'}
const openStates = {open:'Abierto',partial:'Apertura parcial',closed:'Cerrado'}
const revenue = {low:'Menos del 50 %',medium:'Del 50 al 79 %',high:'80 % o más',unknown:'Sin información'}
const alertLabels = {duplicate:'Misma ficha y pérdida',mismatch:'Valor por conciliar'}
let eligible = []
let searchTimer
function caseTable(records) {
  if(!records.length)return empty('No encontramos casos','Prueba con otra selección o registra una nueva solicitud.',
    '<button class="secondary" data-action="clearCases">Quitar filtros</button>')
  return `<table class="list-table cases">
    <thead><tr><th>Solicitud</th><th>Zona y sector</th><th>Entidad</th><th>Pérdida</th><th>Prioridad</th><th>Estado</th><th><span class="sr">Abrir</span></th></tr></thead>
    <tbody>${records.map(r=>`<tr data-action="case" data-id="${r.ref}">
      <td><button class="receipt-link" aria-label="Abrir ${r.ref}">${codeShort(r.ref)}</button><small>${date(r.updated_at)}</small></td>
      <td><strong>${state.zones[r.zone].name}</strong><small>${state.catalog.sectors[r.sector]}</small></td>
      <td>${state.catalog.orgs[r.org]}</td>
      <td>${state.catalog.losses[r.loss]}<small>${cop(r.amount)}</small></td>
      <td class="price">${num(r.priority)} <small class="inline">/ 100</small></td>
      <td>${statusTag(r.status)}</td><td>${icon('chevron-right',18)}</td></tr>`).join('')}</tbody></table>`
}
let searchId=0
async function search() {
  const i=++searchId
  const query=new URLSearchParams({city:state.city,sector:state.sector,status:state.caseStatus,page:state.casePage,search:state.caseQuery})
  const result=await api('/cases?'+query)
  if(state.page!=='casos'||searchId!==i||!$('#caseResults'))return
  const filters={ '':'Todos',pending:'Por verificar',review:'Coincidencias',eligible:'Para reservar',allocated:'Reservados',delivered:'Por confirmar',discrepancy:'Revisar valor',verified:'Confirmados',linked:'Vinculados'}
  $('#caseFilter').innerHTML=dropdown('caseStatus','Estado del caso',Object.fromEntries(Object.entries(filters).map(([k,v])=>
    [k,v+' ('+num(k?(result.counts[k]||0):Object.values(result.counts).reduce((a,b)=>a+b,0))+')'])),state.caseStatus,'list-filter')
  $('#caseStatus').onchange=e=>{state.caseStatus=e.target.value;state.casePage=1;search().catch(reportError)}
  $('#caseResults').innerHTML=caseTable(result.records)+pagination(state.casePage,result.total,pageSize,'casePage')
}
export async function renderCases() {
  $('#principal').innerHTML=heading('Gestión de casos','Registra pérdidas, revisa coincidencias y confirma cada entrega.')+
    `<div class="notice-bar"><div class="emblem">${icon('network',25)}</div>
      <div><h2>Cruce entre entidades</h2><p>Prueba qué ocurre cuando dos entidades registran la misma pérdida.</p></div>
      <button class="primary" data-action="duplicateDemo">${icon('scan-search',18)} Probar cruce</button>
    </div>
    <section class="panel registry"><div class="table-controls">
      <div class="search">${icon('search',18)}<input id="searchCase" aria-label="Buscar solicitud" type="search" maxlength="32" placeholder="Código de solicitud" value="${esc(state.caseQuery)}"></div>
      <div id="caseFilter"></div>
      <button class="text-button" data-action="planner">${icon('calculator',18)} Simular presupuesto</button>
    </div><div id="caseResults" aria-live="polite"><div class="loading">Cargando casos…</div></div></section>
    <p class="footnote">${icon('lock-keyhole',16)} Vista de equipo simulada. Ninguna acción realiza pagos ni modifica registros oficiales.</p>`
  $('#searchCase').oninput=e=>{
    state.casePage=1;state.caseQuery=e.target.value
    clearTimeout(searchTimer)
    searchTimer=setTimeout(()=>search().catch(reportError),180)
  }
  await search()
}
function scoreBar(name,value,color) {
  return `<div class="score-bar"><div class="flex-line"><span>${name}</span><b>${num(value)} / 100</b></div>
    <div class="track"><span style="width:${value}%;background:${color}"></span></div></div>`
}
function related(caseData){
  const r=caseData
  if (!r.related)return ''
  return `<div class="inset match-note"><h3>${icon('network')} Cruce por la misma pérdida</h3>
    <p>La ficha de ${state.catalog.orgs[r.org]} coincide con una solicitud de ${state.catalog.orgs[r.match.org]}. Coinciden el sismo, la unidad económica y el tipo de pérdida.</p>
    <div class="flex-line">${statusTag(r.match.status)}
      <button class="text-button" data-action="case" data-id="${r.related}">Abrir caso original</button></div></div>`
}
function recommendation(r) {
  if (r.status==='review')return info('Una coincidencia requiere revisión. No se puede reservar dos veces por la misma pérdida.','warn','network')
  if (r.status==='discrepancy')return info('El valor reportado difiere de la reserva. Comprueba la referencia y corrige el reporte.','warn','scale')
  if (r.status==='pending') return info('Verifica la actividad y el daño con una visita o testimonio. La falta de documentos no reduce la prioridad.','soft','hand-heart')
  if (r.status==='linked') return info('Solicitud vinculada al registro original. No se creó una segunda reserva.','soft','link-2')
  if (r.status==='verified')return info('La entrega tiene una confirmación independiente. Puedes registrar una visita de seguimiento.','soft','badge-check')
  if (r.status==='eligible')return info('La verificación está completa. Revisa la necesidad y el presupuesto antes de reservar.','soft','clipboard-check')
  if (r.status==='allocated')return info('Se reservó el apoyo. La entrega debe registrarse con una referencia única.')
  return info('Falta corroborar el valor con una constancia de recepción independiente.')
}
function actionPanel(r){
  const stage=stages[r.status]
  if (!r.audit_ok)return info('La revisión del historial falló. Los cambios están en pausa.','warn')
  return `<div class="buttons">
    ${r.receipt?`<button class="secondary" data-action="receipt" data-id="${r.receipt.code}">${icon('receipt-text',17)} Ver recibo</button>`:''}
    ${stage&&r.followups.length<3?`<button class="primary" data-action="next">${icon('clipboard-check',17)} ${stage[1]}</button>`:''}
  </div>`
}
function detail(r) {
  state.detail=r
  const c=state.catalog
  const zone=state.zones[r.zone]
  showModal(esc(zone.name)+' · '+c.sectors[r.sector],`<div class="flex-line">
    ${statusTag(r.status)}<button class="simple mono" data-action="copy" data-id="${r.ref}">${r.ref} ${icon('copy',16)}</button></div>
    ${related(r)}
    <div class="facts">${line('Entidad',c.orgs[r.org])+line('Pérdida',c.losses[r.loss]+' · '+cop(r.amount))+line('Modalidad',c.channels[r.channel])+line('Evidencia inicial',c.evidence[r.evidence])}</div>
    <div class="inset scores">
      ${scoreBar('Prioridad económica',r.priority,'#097765')}
      ${scoreBar('Evidencia disponible',r.evidence_score,'#457bb8')}
      ${scoreBar('Señales de irregularidad',r.risk,'#e59241')}
      <details><summary>Cómo se calculan</summary>
        ${Object.entries({damage:'Daño',vulnerability:'Vulnerabilidad',criticality:'Importancia local',unmet:'Necesidad sin cubrir'}).map(([k,v])=>line(v+' ('+c.weights[k]+' %)',r.indicators[k]+' / 100')).join('')}
        <p>Solo esas cuatro condiciones determinan la prioridad. La evidencia se puntúa por el método más sólido. Las señales reflejan reglas de revisión, sin estimar una probabilidad de fraude.</p>
      </details>
    </div>
    ${recommendation(r)}${actionPanel(r)}
    ${r.followups.length?`<details><summary>Seguimientos (${r.followups.length})</summary>
      ${r.followups.map(f=>line('Día '+f.day,openStates[f.operating]+' · '+f.jobs+' empleos')).join('')}</details>`:''}
    <details><summary>Historial de auditoría (${r.events.length})</summary>
      <ol class="timeline">${r.events.map(e=>`<li><strong>${names[e.action]}</strong><small>${date(e.at)} · ${actors[e.actor]||c.orgs[e.actor]}</small>
        <p>${esc(e.reason)}${e.payload.amount?' '+cop(e.payload.amount)+' COP.':''}</p></li>`).join('')}</ol>
      <p class="muted">${r.audit_ok?'Secuencia y huellas comprobadas':'Integridad pendiente de revisión'}</p>
      <code class="break">${r.events.at(-1)?.digest||''}</code>
    </details>`,'case-dialog','Caso simulado · '+c.cities[zone.city])
}
async function openCase(ref) {detail(await api('/cases/'+encodeURIComponent(ref)))}
function next() {
  const r=state.detail, [action,title]=stages[r.status]
  const available=Object.fromEntries([30,60,90].filter(day=>!r.followups.some(f=>f.day===day)).map(day=>[day,day+' días']))
  const amountField=`<label>Valor en pesos (COP)<input name="amount" type="number" min="10000" max="20000000" step="1000" required value="${r.amount}"></label>`
  const field=(label,name,choices)=>`<label>${label}${dropdown(name,label,choices,'')}</label>`
  const fields={
    validate:field('¿Cómo se comprobó la actividad y el daño?','method',{visit:'Visita de campo',witness:'Testimonio comunitario'}),
    allocate:info('Se reservarán '+cop(r.amount)+' COP del presupuesto de '+state.catalog.orgs[r.org]+'. Esta operación simulada no mueve dinero.','soft','wallet'),
    deliver:`${amountField}<label>Referencia simulada de la entrega<input name="provider" value="TX-${randomHex()}" required pattern="TX-[A-F0-9]{16}" maxlength="19" class="mono"></label>
      <small>Usa solo la referencia de prueba. Cada referencia se acepta una vez.</small>`,
    reconcile:field('Constancia de recepción','method',{signed:'Recibo firmado en papel',community:'Confirmación comunitaria'})+amountField,
    resolve:`${related(r)}${info('Se conservarán las dos solicitudes en el historial y una sola reserva para esta pérdida. Si tienes dudas, vuelve al caso y deja abierta la revisión.','warn')}`,
    followup:field('Visita simulada','day',available)+field('Estado del negocio','operating',openStates)+
      '<label>Puestos de trabajo actuales<input type="number" name="jobs" inputmode="numeric" required min="0" max="100" value="1"></label>'+
      field('Ventas frente a antes del sismo','revenue',revenue)+field('Necesidad principal','needs',{...state.catalog.losses,none:'Ninguna',unknown:'Sin información'}),
  }
  const labels={validate:'Confirmo la verificación en territorio.',allocate:'Revisé la pérdida y autorizo la reserva simulada.',
    deliver:'La entidad reportó la entrega simulada.',reconcile:'Comprobé la recepción con una fuente independiente.',
    resolve:'Revisé ambas solicitudes y corresponden a la misma pérdida.',followup:'La visita simulada cuenta con consentimiento.'}
  showModal(title,`<form id="actionForm" class="stack">
    <div class="choice-note">${state.catalog.orgs[r.org]} · ${state.catalog.losses[r.loss]} · ${cop(r.amount)}</div>
    ${fields[action]}<label class="check"><input type="checkbox" required>${labels[action]}</label>
    <div class="form-error" role="alert"></div>
    <div class="buttons"><button type="button" class="secondary" data-action="case" data-id="${r.ref}">Volver</button>
    <button class="primary">${action==='resolve'?'Vincular al original':'Confirmar'}</button></div>
  </form>`,'','Simulación · '+r.ref)
  const form=$('#actionForm')
  let sendKey=uuid()
  form.onsubmit=async e=>{
    e.preventDefault()
    const btn=$('.primary',form)
    btn.disabled=true
    const payload=Object.fromEntries(new FormData(form))
    for (const k of ['amount','day','jobs']) if (k in payload) payload[k]=Number(payload[k])
    try {
      const updated=await api('/cases/'+r.ref+'/actions',{action,version:r.version,...payload},sendKey)
      if(form.isConnected&&$('#dialog').open)detail(updated)
      await refresh()
      actions.render()
    }catch(err){reportError(err);btn.disabled=false;if(err.status)sendKey=uuid()}
  }
}
async function planner(){
  const result=await api('/cases?'+new URLSearchParams({city:state.city,status:'eligible',sector:state.sector}))
  eligible=result.records
  if(!eligible.length) return showModal('Simular presupuesto',info('No hay solicitudes verificadas en esta selección.'))
  showModal('Simular presupuesto',`<form id="planForm" class="stack"><p>Se comparan los ${eligible.length} casos verificados más recientes de esta selección. Se maximiza la suma de prioridades sin superar el presupuesto.</p>
    <label>Presupuesto de ejemplo (COP)<input type="number" min="0" max="100000000" step="1000" name="budget" required value="3500000"></label>
    <button class="primary">Calcular propuesta</button><div class="form-error"></div><div id="proposal" aria-live="polite"></div>
    ${info('La propuesta no reserva recursos. No estima beneficios causales ni reemplaza la revisión de equidad territorial.')}
  </form>`)
  const form=$('#planForm')
  form.onsubmit=async e=>{
    e.preventDefault()
    try{
      const plan=await api('/portfolio',{budget:Number(form.elements.budget.value),refs:eligible.map(r=>r.ref)})
      if(!$('#proposal'))return
      $('#proposal').innerHTML=`<div class="facts inset">${line('Casos sugeridos',plan.refs.length)+line('Total',cop(plan.spent))+line('Saldo',cop(plan.unspent))+line('Puntos de prioridad',num(plan.points))}</div>`+
        plan.refs.map(id=>{const r=eligible.find(x=>x.ref===id);return `<button class="plan-row" data-action="case" type="button" data-id="${id}"><b>${state.zones[r.zone].name}</b><span>${num(r.priority)} pts · ${cop(r.amount)}</span></button>`}).join('')
    } catch(err){reportError(err)}
  }
  form.requestSubmit()
}
bind({case:openCase,next,planner,casePage(n){state.casePage=Number(n);$('.registry').scrollIntoView({block:'start'});return search()},
  clearCases(){state.casePage=1;state.caseQuery='';state.caseStatus='';state.sector='';actions.render()}})
