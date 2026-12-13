import { $, actions, api, bind, codeShort, cop, dropdown, empty, esc, getDeliveries, heading, icon,
  info, line, metric, month, num, pagination, pct, printView, reportError, saveCsv,
  showModal, state, statuses, statusTag, sum, toast, uuid } from './ui.js'

let receipts = []
let visible = []
let currentReceipt
const pageSize = 12
export function deliveryTable(data) {
  const c = state.catalog
  if (!data.length) return empty('Sin entregas para esta selección','Prueba con otro filtro o código.')
  return `<table class="list-table ledger">
    <thead><tr><th>Comprobante</th><th>Entidad</th><th>Apoyo</th><th>Valor en COP</th><th>Periodo</th><th>Estado</th><th><span class="sr">Consultar</span></th></tr></thead>
    <tbody>${data.map(r=>`<tr data-action="receipt" data-id="${r.code}">
      <td><button class="receipt-link" title="${r.code}" aria-label="Ver comprobante ${r.code}">${icon('receipt-text',18)} ${codeShort(r.code)}</button></td>
      <td>${c.orgs[r.org]}</td>
      <td><strong>${c.losses[r.loss]}</strong><small>${c.channels[r.channel]}</small></td>
      <td class="price">${cop(r.amount)}</td><td>${month(r.month)}</td>
      <td><span class="tag green">${icon('circle-check',15)} Verificada</span></td><td>${icon('chevron-right',18)}</td></tr>`).join('')}</tbody></table>`
}
function filterDeliveries() {
  visible = receipts.filter(r=>(!state.sector||r.sector===state.sector) && (!state.deliveryOrg||r.org===state.deliveryOrg)
    && r.code.replaceAll('-','').includes(state.deliveryQuery.toUpperCase().replaceAll('-','').trim()))
  $('#results').innerHTML = `<div class="table-meta">${num(visible.length)} entregas · ${cop(sum(visible,'amount'))} COP</div>`+
    deliveryTable(visible.slice(pageSize*(state.deliveryPage-1),pageSize*state.deliveryPage))+
    pagination(state.deliveryPage,visible.length,pageSize,'deliveryPage')
}
export async function renderDeliveries() {
  const id=state.renderId
  const data=await getDeliveries(state.city, state.online)
  if(state.renderId!==id)return
  receipts=data
  $('#principal').innerHTML=heading('Entregas verificadas','Consulta los apoyos confirmados por la entidad y por quien los recibió.')+
    `<div class="notice-bar">
      <div class="emblem">${icon('shield-check',26)}</div><div><h2>¿Tienes un comprobante?</h2><p>Comprueba el código y el valor recibido. No necesitas crear una cuenta.</p></div>
      <button class="primary" data-action="verify">${icon('scan-line')} Verificar código</button></div>
    <section class="panel registry">
      <div class="table-controls">
        <div class="search">${icon('search',19)}<input type="search" placeholder="Buscar comprobante" maxlength="32" aria-label="Buscar comprobante" id="deliverySearch" value="${esc(state.deliveryQuery)}"></div>
        ${dropdown('org','Entidad',state.catalog.orgs,state.deliveryOrg,'landmark','Todas las entidades')}
        <button class="text-button" data-action="exportDeliveries">${icon('download',18)} Descargar CSV</button>
      </div><div id="results" aria-live="polite"></div>
    </section><p class="footnote">${icon('lock-keyhole',16)} Solo se publican recibos anónimos. No se muestran fichas de negocio, documentos ni ubicaciones individuales.</p>`
  filterDeliveries()
  $('#deliverySearch').oninput=e=>{state.deliveryQuery=e.target.value;state.deliveryPage=1;filterDeliveries()}
  $('#org').onchange=e=>{state.deliveryOrg=e.target.value;state.deliveryPage=1;filterDeliveries()}
}
export function proofDetails(r) {
  const c=state.catalog
  return `<div class="proof-code"><span>Comprobante de entrega</span><strong class="mono">${r.code}</strong></div>
    <div class="facts">${line('Valor verificado',cop(r.amount)+' COP') + line('Entidad',c.orgs[r.org])+line('Apoyo',c.losses[r.loss])+
      line('Modalidad',c.channels[r.channel])+line('Ciudad',c.cities[r.city])+line('Sector',c.sectors[r.sector])+line('Periodo',month(r.month))}</div>`
}
function verifyForm(value='') {
  return `<form id="verifyForm" class="stack">
    <p>Escribe el código de tu solicitud (TC) o de una entrega (VR). Lo encuentras en el papel que te dio la entidad.</p>
    <label>Código del comprobante<input autofocus type="text" class="mono" name="code" autocapitalize="characters" autocomplete="off" spellcheck="false" placeholder="VR-XXXX-XXXX-XXXX-XXXX" required maxlength="32" value="${esc(value)}"></label>
    <label>Valor recibido en pesos <span class="optional">(opcional)</span>
      <input type="number" name="amount" min="10000" max="20000000" step="1000" inputmode="numeric" placeholder="Ej. 850000"></label>
    <div class="form-error" role="alert"></div>
    <button class="primary wide">${icon('scan-line')} Consultar código</button>
    <button class="text-button center" type="button" data-action="verifySample">Probar con un recibo simulado</button>
    ${info('No necesitas dar tu nombre, cédula ni número de cuenta.','soft','shield-check')}
  </form>`
}
async function consult(code, amount) {
  const result=await api('/verify',{code,...(amount?{amount}:{} )})
  if (!$('#dialog').open) return
  if (result.type==='case') {
    showModal('Estado de la solicitud',`<p class="mono">${esc(code)}</p>
      <div class="facts inset">${line('Estado',statusTag(result.status))+line('Actualización',month(result.month))}</div>
      <p>${{
        review:'Un equipo revisará si hay otra solicitud por la misma pérdida. Conserva el comprobante.',
        pending:'Falta verificar la actividad. Un equipo puede acompañarte sin pedir historial bancario.',
        eligible:'La actividad está verificada. Aún no se ha reservado el apoyo.',
        allocated:'La entidad reservó el apoyo. Conserva tu código para la entrega.',
        delivered:'La entidad reportó una entrega. Falta confirmar la recepción.',
        verified:'La entrega quedó confirmada. Solicita tu código VR a la entidad para consultar el recibo.',
        linked:'El equipo vinculó la solicitud con un caso existente. Pide ayuda a la entidad para consultarlo.',
        discrepancy:'El valor está en revisión. Lleva el comprobante al punto de atención.'
      }[result.status]}</p><button class="primary wide" data-action="verify">Consultar otro código</button>`,'','Datos simulados')
    return
  }
  const r=currentReceipt=result.receipt
  showModal('Comprobante verificado',`<div class="success-intro">${icon('badge-check',27)}
    <div><strong>Entrega confirmada</strong><p>El registro coincide con el historial de la entidad.</p></div></div>
    ${!result.matches?info('El valor que ingresaste es distinto al del registro. Conserva tu recibo y pide una revisión a la entidad.','warn','triangle-alert'):amount?info('El valor que ingresaste coincide.','soft','circle-check'):''}
    ${proofDetails(r)}
    <details><summary>Integridad del registro</summary><p>El servidor comprobó la secuencia de eventos y la huella SHA-256 de este recibo. Esto detecta inconsistencias internas. La entrega física requiere corroboración independiente.</p>
    <code class="break">${r.digest}</code></details>
    <div class="buttons"><button class="secondary" data-action="copy" data-id="${r.code}">${icon('copy',17)} Copiar código</button>
    <button class="primary" data-action="printReceipt">${icon('printer',17)} Imprimir</button></div>
    <button class="text-button center" data-action="verify">Consultar otro código</button>`,'','Datos simulados · Sin valor oficial')
}
function openVerify(code='') {
  showModal('Verificar código',verifyForm(code))
  const form=$('#verifyForm')
  form.onsubmit=async e=>{
    e.preventDefault()
    const fields=new FormData(form)
    const code=String(fields.get('code')).trim().toUpperCase()
    const btn=$('button.primary',form)
    btn.disabled=true
    try {await consult(code,Number(fields.get('amount')))} catch(err) {reportError(err)}
    finally{btn.disabled=false}
  }
}
bind({
  deliveryPage(n){state.deliveryPage=Number(n);filterDeliveries();$('.registry').scrollIntoView({block:'start'})},
  exportDeliveries(){
    if(!visible.length)return toast('No hay filas que descargar.')
    saveCsv('entregas-simuladas-'+state.city+'.csv',[
      ['simulado','codigo','divipola','periodo','entidad','sector','apoyo','modalidad','valor_cop','sha256'],
      ...visible.map(r=>['si',r.code,r.city,r.month,r.org,r.sector,r.loss,r.channel,r.amount,r.digest])
    ])
  },
  receipt(code){openVerify(code);$('#verifyForm').requestSubmit()},
  verify(){openVerify()},
  verifySample(){
    const form=$('#verifyForm')
    form.elements.code.value=state.catalog.examples[state.city].receipt
    form.elements.amount.value=850000
    form.elements.code.focus()
  },
  printReceipt(){printView('Entrega verificada', proofDetails(currentReceipt))},
  async copy(code) {
    try {await navigator.clipboard.writeText(code);toast('Código copiado')}
    catch {toast('Puedes seleccionar el código para copiarlo.')}
  }
})
