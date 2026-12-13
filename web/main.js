import { $, $$, actions, api, bind, closeModal, empty, esc, icon, info, refresh, reportError, showModal, state } from './ui.js'
import { drawMap, exitFullscreen, renderTerritory } from './territory.js'
import { renderDeliveries } from './ledger.js'
import { renderImpact } from './impact.js'
import { renderCases } from './cases.js'
import { connectivity, sync } from './intake.js'

const sections = {
  territorio: ['Cobertura','map',renderTerritory],
  casos: ['Casos','clipboard-list',renderCases],
  entregas: ['Entregas','package-check',renderDeliveries],
  impacto: ['Impacto','chart-no-axes-combined',renderImpact]
}
function header(){
  $('#top').innerHTML=`<div class="container header-wrap">
    <a class="logo" href="#territorio" aria-label="Transparentes, inicio"><img src="/assets/mark.svg" width="38" height="38" alt="">Transparentes</a>
    <nav aria-label="Secciones">${Object.entries(sections).map(([id,[title,glyph]])=>`<a href="#${id}" ${state.page===id?'aria-current="page"':''}>${icon(glyph,18)}${title}</a>`).join('')}</nav>
    <div class="header-actions">
      <button data-action="verify" class="verify-button" aria-label="Verificar código">${icon('scan-line',19)}<span>Verificar<span class="long"> código</span></span></button>
      <button data-action="register" class="accent" aria-label="Registrar caso">${icon('plus',21)}<span>Registrar<span class="long"> caso</span></span></button>
    </div></div>`
  $('#footer').innerHTML=`<div class="foot-links"><button data-action="queue" id="signal" class="signal"></button>
    <button class="simple" data-action="about">Metodología y fuentes</button>
    <button class="simple" data-action="privacy">Privacidad</button></div>
    <span>Transparentes · Piloto con datos simulados</span>`
  connectivity()
}
function about(){
  showModal('Sobre Transparentes',`<p>Este piloto muestra cómo coordinar el apoyo a negocios informales afectados por el sismo del 10 de agosto de 2026 en Cali, Pereira y Manizales.</p>
    ${info('Todas las solicitudes, entidades de ayuda, cifras de cobertura y visitas son simuladas. No se reciben solicitudes oficiales ni se envía dinero.','warn','flask-conical')}
    <h3>Recorre el piloto</h3>
    <p>Elige una zona del mapa para ver cuántos negocios podrían faltar. Registra una ficha asistida o prueba una coincidencia entre dos entidades. Comprueba después el recibo anónimo.</p>
    <div class="buttons"><button class="secondary" data-action="duplicateDemo">Probar cruce</button>
    <button class="primary" data-action="verify">Verificar código</button></div>
    <h3>Fuentes y límites</h3>
    <p>Se usan áreas H3 de resolución 8 y nombres orientativos. La cartografía de calles, parques y ríos procede de <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap, ODbL</a>.</p>
    <p>El <a href="https://censoeconomiconacionalurbano.dane.gov.co/resultados/" target="_blank" rel="noopener">CENU 2024 del DANE</a> ofrece contexto previo al sismo. Los conteos municipales no identifican negocios damnificados.</p>
    <p>Las prioridades son ejemplos de política. Siempre se requiere revisión humana. Las visitas describen resultados observados y no prueban el efecto del apoyo.</p>
    <button class="text-button" data-action="method">Cómo se estiman las brechas</button>`)
}
function privacy(){
  showModal('Privacidad del piloto',`<p>Usa únicamente los ejemplos de la demostración. No ingreses documentos, nombres, datos bancarios ni números de teléfono.</p>
    <p>La ficha SIM sirve para comparar dos registros dentro del ejercicio. El código TC permite consultar un estado. El comprobante VR publica únicamente la entidad, ciudad, mes, sector, tipo de apoyo, modalidad y valor.</p>
    <p>Las solicitudes sin conexión quedan guardadas en este navegador hasta que se envían. Los registros del servidor, los recibos y el historial son simulados.</p>
    ${info('La vista de equipo de la demostración está abierta para probar el flujo. Un uso real requiere controles de acceso, acuerdos institucionales y evaluación de privacidad.','soft','lock-keyhole')}
    <button data-action="queue" class="text-button">Revisar registros de este dispositivo</button>`)
}
async function render(){
  if (!state.catalog||!state.summary) return
  const page=location.hash.slice(1)
  state.page=Object.hasOwn(sections,page)?page:'territorio'
  const id=++state.renderId
  document.title=sections[state.page][0]+' · Transparentes'
  header()
  if(state.page!=='territorio') $('#principal').innerHTML='<div class="loading" role="status">Cargando…</div>'
  try {
    await sections[state.page][2]()
    if (id===state.renderId)connectivity()
  } catch(err){
    if(id!==state.renderId)return
    if(err.status===401){login();return}
    $('#principal').innerHTML=empty('No pudimos abrir esta sección',esc(err.message),'<button class="primary" data-action="retry">Intentar de nuevo</button>')
  }
}
function login(){
  showModal('Acceso de equipo',`<form id="auth" class="stack"><label>Clave de operador<input name="key" type="password" autocomplete="current-password" required></label>
    <p>La clave se conserva solo en esta pestaña.</p><button class="primary">Entrar</button></form>`)
  $('#auth').onsubmit=e=>{e.preventDefault();sessionStorage.setItem('operator',e.target.elements.key.value);closeModal();render()}
}
async function start(){
  try {
    const [catalog,summary]=await Promise.all([api('/catalog'),api('/summary')])
    state.catalog=catalog;state.summary=summary
    state.zones=Object.fromEntries(catalog.zones.map(z=>[z.id,z]))
    await render()
    if (navigator.onLine) sync().catch(()=>{})
  } catch (err) {
    $('#principal').innerHTML=empty('No hay conexión con el piloto',esc(err.message),'<button class="primary" data-action="retry">Reintentar</button>')
  }
}
function resetFilters(){
  state.selected=null
  state.casePage=1;state.caseQuery='';state.caseStatus=''
  state.deliveryPage=1;state.deliveryQuery='';state.deliveryOrg=''
}
bind({about,privacy,render,close:closeModal,retry:start})
document.addEventListener('click',async e=>{
  const btn=e.target.closest('[data-action]')
  if(!btn||btn.disabled)return
  const callback=actions[btn.dataset.action]
  if(!callback)return
  try {await callback(btn.dataset.id,btn)}
  catch (error) {
    if(error.status===401)login()
    else reportError(error)
  }
})
document.addEventListener('change',e=>{
  const el=e.target
  if(el.id==='layer'){state.metric=el.value;state.selected=null;drawMap(false)}
  if(el.id==='city'||el.id==='sector') {
    state[el.id]=el.value
    resetFilters()
    render()
  }
})
const modal=$('#dialog')
modal.addEventListener('close',()=>{
  document.body.classList.remove('locked')
  if($('#notice',modal))document.body.append($('#notice',modal))
})
modal.addEventListener('click',e=>{
  if(e.target!==modal)return
  const r=modal.getBoundingClientRect()
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)closeModal()
})
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&!modal.open)exitFullscreen()})
window.addEventListener('hashchange',()=>{
  if(location.hash==='#principal'){$('#principal').focus();return}
  if (modal.open)closeModal()
  exitFullscreen()
  resetFilters()
  window.scrollTo(0,0)
  render()
})
window.addEventListener('offline',()=>{state.online=false;connectivity()})
window.addEventListener('online',async()=>{
  state.online=true
  connectivity()
  try {
    if(!state.catalog)await start()
    else {
      await sync()
      await refresh()
      if(!modal.open)render()
    }
  } catch {state.online=false;connectivity()}
})
window.addEventListener('storage',()=>{if(state.catalog)connectivity()})
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(()=>{})
start()
