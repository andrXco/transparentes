import { $, $$, actions, api, bind, closeModal, cop, dropdown, esc, go, icon, info, line,
  num, printView, randomHex, refresh, reportError, showModal, state, statusTag, toast, uuid } from './ui.js'

let draft, ticket
const prefix='transparentes:queue:v1:'
const archive='transparentes:synced:v1'
let sending = false
const indicatorLabels = {damage:'Daño sufrido',vulnerability:'Vulnerabilidad',criticality:'Importancia para la comunidad',unmet:'Necesidad sin cubrir'}
function score(s) {
  return Math.floor((Object.entries(state.catalog.weights).reduce((n,[k,w])=>n+w*s[k],0)+5)/10)/10
}
function pending() {
  return Object.keys(localStorage).filter(k=>k.startsWith(prefix)).map(k=>JSON.parse(localStorage.getItem(k))).filter(Boolean)
}
function synced() { return JSON.parse(localStorage.getItem(archive)||'[]') }
export function connectivity() {
  const n=pending().length
  const ok=state.online
  const signal=$('#signal')
  if (signal) {
    signal.className='signal '+(ok?'':'offline')
    signal.innerHTML=icon(ok?'wifi':'wifi-off',16)+(ok?'En línea':'Sin conexión')
    signal.title='Consultar registros pendientes'
  }
  $('#sync').innerHTML = ok&&!n&&!synced().length?'':`<div class="connectivity ${ok?'':'offline'}"><div class="container">
      <span>${icon(ok?'refresh-cw':'cloud-off',18)}
      ${!ok?'Sin conexión. Puedes registrar casos. La información guardada puede estar desactualizada.':n?'Hay registros por sincronizar.':'Registros sincronizados. Ya puedes entregar los comprobantes.'}</span>
      <button class="simple" data-action="queue">${n?n+' pendiente'+(n>1?'s':''):synced().length?'Ver códigos':'Ver cola'}</button></div></div>`
}
function queueView() {
  const items=pending(), complete=synced()
  showModal('Registros de este dispositivo',`<p>Se guardan solo fichas simuladas. Los envíos salen automáticamente cuando regresa la señal.</p>
    ${items.map(d=>`<section class="inset small-stack"><h3>${esc(state.zones[d.values.zone].name)} · ${state.catalog.sectors[d.values.sector]}</h3>
      <code>${esc(d.values.subject)}</code><p>${esc(d.error||'Pendiente de conexión')}</p>
      <button class="text-button" data-action="editDraft" data-id="${d.key}">${icon('pencil',16)} Revisar ficha</button>
    </section>`).join('')}
    ${items.length?'<button class="primary" data-action="sync">Sincronizar ahora</button>':''}
    ${complete.map(d=>`<section class="inset small-stack"><h3>Envío recibido</h3><code>${esc(d.subject)}</code><br><strong class="mono">${esc(d.ref)}</strong>
      <button class="text-button" data-action="case" data-id="${esc(d.ref)}">Ver caso</button></section>`).join('')}
    ${complete.length?'<button class="text-button" data-action="clearSynced">Ya guardé los códigos</button>':''}
    ${!items.length&&!complete.length?info('No hay registros pendientes.','soft','circle-check'):''}`)
}
export async function sync() {
  if(sending||!navigator.onLine)return
  sending=true
  let count=0
  try{
    for (const item of pending()) {
      if(item.error) continue
      try {
        const record=await api('/cases',item.values,item.key)
        const codes = [{ref:record.ref,subject:item.values.subject},...synced().filter(d=>d.ref!==record.ref)]
        localStorage.setItem(archive,JSON.stringify(codes))
        localStorage.removeItem(prefix+item.key)
        count++
      } catch (e) {
        if(e.network||e.status>=500){state.online=false;break}
        item.error=e.message
        localStorage.setItem(prefix+item.key,JSON.stringify(item))
      }
    }
    if (count) {await refresh();if(!$('#dialog').open) actions.render()}
  } finally {
    sending=false
    connectivity()
  }
}
function steps(n) {
  return `<div class="steps"><span class="active"></span><span class="${n===2?'active':''}"></span></div>`
}
function formField(label,name,choices,current) {
  return `<label>${label}${dropdown(name,label,choices,current)}</label>`
}
function zonesIn(city) {
  return Object.fromEntries(state.catalog.zones.filter(z=>z.city===city)
    .sort((a,b)=>a.name.localeCompare(b.name,'es')).map(z=>[z.id,z.name]))
}
function newDraft(zone, sample=false) {
  const z=state.zones[zone]
  const city=z?.city||state.city
  const values = sample ? {...state.catalog.examples[city].claim} : {
    subject:'SIM-'+randomHex(), org:'network',zone:z?.id||'', sector:state.sector||'food', loss:'stock',
    evidence:'assisted',channel:'goods',amount:850000,damage:85,vulnerability:90,criticality:75,unmet:100,
  }
  draft={values,city, sample, existing:sample, key:uuid()}
  firstStep()
}
function firstStep(){
  const v=draft.values, c=state.catalog
  showModal(draft.sample?'Cruzar dos entidades':'Registrar un negocio',`<form id="stepOne" class="stack">${steps(1)}
    ${draft.sample?info('Red Municipal ya verificó una entrega de inventario. Registra la misma ficha desde Fondo Semilla para comprobar el cruce.','soft','network'):
       info('Registro asistido con datos simulados. No se necesita celular, cuenta bancaria ni documento.','soft','hand-heart')}
    <div class="form-grid">
      ${formField('Ciudad','formCity',c.cities,draft.city)}
      <label>Zona del negocio${dropdown('zone','Zona del negocio',zonesIn(draft.city),v.zone,null,'Elige una zona')}</label>
    </div>
    ${formField('¿A qué se dedica?','formSector',c.sectors,v.sector)}
    ${formField('¿Qué perdió en el sismo?','loss',c.losses,v.loss)}
    <div><label class="check"><input type="checkbox" id="existing" ${draft.existing?'checked':''}>Ya tiene una ficha de otra entidad</label>
      <div id="ficha" ${draft.existing?'':'hidden'}><label>Código de ficha simulada<input name="subject" type="text" value="${draft.existing?esc(v.subject):''}" class="mono" placeholder="SIM-…" autocomplete="off" spellcheck="false" maxlength="20"></label>
      <small>Usa una ficha SIM. No escribas una cédula ni datos personales.</small></div>
    </div>
    <div class="form-error" role="alert"></div>
    <button class="primary wide">Continuar</button>
    ${draft.sample?'':'<button type="button" data-action="duplicateDemo" class="text-button center">Probar cruce entre entidades</button>'}
    </form>`,'','Paso 1 de 2 · Actividad y pérdida')
  const form=$('#stepOne')
  $('#zone').required=true
  $('#formCity').onchange=e=>{
    const holder=$('#zone').parentElement
    holder.outerHTML=dropdown('zone','Zona del negocio',zonesIn(e.target.value),'',null,'Elige una zona')
    $('#zone').required=true
  }
  $('#existing').onchange=e=>{$('#ficha').hidden=!e.target.checked;if(e.target.checked)form.elements.subject.focus()}
  form.onsubmit=e=>{
    e.preventDefault()
    const existing=$('#existing').checked
    const subject=existing?form.elements.subject.value.trim().toUpperCase():draft.existing?'SIM-'+randomHex():v.subject
    if(!/^SIM-([A-F0-9]{16}|CALI|PEREIRA|MANIZALES)$/.test(subject)){
      reportError(new Error('Revisa la ficha de simulación. Copia el código que empieza por SIM-.')); return
    }
    draft.existing=existing
    draft.city=$('#formCity').value
    Object.assign(v,{subject, zone:$('#zone').value,sector:$('#formSector').value,loss:$('#loss').value})
    secondStep()
  }
}
function secondStep() {
  const v=draft.values,c=state.catalog
  const sliders=Object.entries(indicatorLabels).map(([k,label])=>`<label class="slider">
    <span>${label} · ${c.weights[k]} % <output id="${k}Val">${v[k]}</output></span>
    <input type="range" name="${k}" min="0" max="100" step="1" value="${v[k]}">
  </label>`).join('')
  showModal('Necesidad y verificación',`<form id="stepTwo" class="stack">${steps(2)}
      <div class="choice-note">${icon('map-pin',17)} ${esc(state.zones[v.zone].name)} · ${c.sectors[v.sector]} · ${c.losses[v.loss]}</div>
      <div class="form-grid">${formField('Entidad que registra','formOrg',c.orgs,v.org)}
        <label>Pérdida estimada (COP)<input type="number" name="amount" inputmode="numeric" min="10000" max="20000000" step="1000" required value="${v.amount}"></label></div>
      ${formField('Modalidad solicitada','channel',c.channels,v.channel)}
      ${formField('Evidencia disponible','evidence',c.evidence,v.evidence)}
      <details class="scoring"><summary>Prioridad simulada <b id="priority">${num(score(v))} / 100</b></summary>
        <p>Ajusta las condiciones del ejemplo. Una mayor necesidad aumenta la prioridad. La evidencia se revisa por separado.</p>
        ${sliders}</details>
      <p class="muted">Valores de ejemplo. El registro inicia una revisión humana y no genera un pago.</p>
      <div class="form-error" role="alert"></div>
      <div class="buttons"><button type="button" class="secondary" id="back">Volver</button>
        <button class="primary" id="submitClaim">${icon('clipboard-check',18)} ${state.online?'Registrar caso':'Guardar sin conexión'}</button></div>
    </form>`,'','Paso 2 de 2 · Datos simulados')
  const form=$('#stepTwo')
  function read() {
    const values=Object.fromEntries(new FormData(form))
    for (const k of Object.keys(indicatorLabels)) v[k]=Number(values[k])
    Object.assign(v,{org:values.formOrg,channel:values.channel,amount:Number(values.amount),evidence:values.evidence})
  }
  form.oninput=e=>{
    read()
    const output=$('#'+e.target.name+'Val')
    if(output)output.value=e.target.value
    $('#priority').textContent=num(score(v))+' / 100'
  }
  $('#back').onclick=()=>{read();firstStep()}
  form.onsubmit=async e=>{
    e.preventDefault()
    read()
    const btn=$('#submitClaim')
    btn.disabled=true
    const item={key:draft.key,values:{...v}}
    try {
      if(!navigator.onLine){saveOffline(item);return}
      let r
      try {r=await api('/cases',item.values,item.key)}
      catch(error) {
        if(error.network||error.status>=500){saveOffline(item);return}
        throw error
      }
      localStorage.removeItem(prefix+item.key)
      connectivity()
      state.city=state.zones[r.zone].city
      state.sector=''
      state.selected=null
      state.casePage=1;state.caseStatus='';state.caseQuery=''
      if (form.isConnected&&$('#dialog').open) confirmation(r,v.subject)
      await refresh().catch(()=>{})
      actions.render()
    } catch(err) {reportError(err);btn.disabled=false}
  }
}
function saveOffline(item){
  try {localStorage.setItem(prefix+item.key,JSON.stringify(item))}
  catch {throw new Error('Este dispositivo no permitió guardar la ficha. Mantén el formulario abierto y vuelve a intentar con señal.')}
  state.online=false
  connectivity()
  showModal('Guardado en este dispositivo',`<div class="success-intro">${icon('cloud-off',25)}<div>Sin enviar · En espera de conexión</div></div>
    <p>La ficha se enviará automáticamente al volver a tener señal con la aplicación abierta. La revisión de coincidencias ocurre después del envío.</p>
    <div class="proof-code"><span>Ficha provisional</span><strong class="mono">${item.values.subject}</strong></div>
    ${info('Mantén los datos de este navegador hasta que aparezca el código de solicitud.')}
    <button class="primary wide" data-action="close">Entendido</button>`)
}
function confirmation(r,subject){
  ticket={r,subject}
  const match=r.status==='review'
  showModal(match?'Posible apoyo repetido':'Solicitud registrada',`<div class="success-intro ${match?'yellow':''}">
    ${icon(match?'network':'circle-check',26)}<div><strong>${match?'Se requiere revisión humana':'Caso listo para verificar'}</strong>
    <p>${match?'Se pausó una segunda reserva. La coincidencia no prueba fraude.':'Entrega este código en papel para consultar el estado.'}</p></div></div>
    ${match?`<div class="match-flow">
      <div>${icon('landmark',20)}<b>${state.catalog.orgs[r.match.org]}</b>${statusTag(r.match.status)}</div>
      ${icon('link-2',20)}
      <div>${icon('landmark',20)}<b>${state.catalog.orgs[r.org]}</b>${statusTag(r.status)}</div>
    </div><p>Coinciden la ficha, el sismo y la pérdida de <b>${state.catalog.losses[r.loss].toLowerCase()}</b>. Una pérdida diferente puede recibir un apoyo complementario.</p>`:''}
    <div class="proof-code"><span>Código de solicitud</span><strong class="mono">${r.ref}</strong>
      <span>Ficha del negocio · Uso interno</span><strong class="mono">${subject}</strong></div>
    <div class="buttons"><button class="secondary" data-action="printTicket">${icon('printer',17)} Imprimir</button>
    <button class="primary" data-action="case" data-id="${r.ref}">${match?'Revisar cruce':'Ver caso'}</button></div>`,'','Datos simulados')
}
bind({
  register(id) {newDraft(id||state.selected)},
  duplicateDemo(){newDraft(null,true)},
  printTicket(){
    const {r,subject}=ticket
    printView('Solicitud',`<div class="facts">${line('Código de solicitud',r.ref)}${line('Ficha del negocio',subject)}
      ${line('Entidad',state.catalog.orgs[r.org])}${line('Estado',statusTag(r.status))}</div>
      <p>Puedes consultar con tu código TC en el punto de atención. Este papel no acredita una entrega.</p>`)
  },
  queue:queueView,
  async sync(){await sync();queueView();if(!state.online)toast('Aún no hay conexión.')},
  clearSynced(){localStorage.removeItem(archive);connectivity();closeModal()},
  editDraft(id) {
    const saved=pending().find(d=>d.key===id)
    if(!saved)return
    draft={...saved,city:state.zones[saved.values.zone].city,existing:true}
    firstStep()
  }
})
