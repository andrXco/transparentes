export const $ = (sel, root = document) => root.querySelector(sel)
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)]
export const icon = (name, size = 20) => `<svg class="icon" width="${size}" height="${size}" aria-hidden="true"><use href="/assets/icons.svg#${name}"></use></svg>`
export const esc = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]))
export const num = n => new Intl.NumberFormat('es-CO').format(n)
export const cop = n => '$' + num(n)
export const pct = (n, d) => d ? num(Math.round(1000*n/d)/10) + ' %' : 'Sin datos'
export const sum = (rows, key) => rows.reduce((n, row) => n+row[key], 0)
export const month = m => new Intl.DateTimeFormat('es-CO', {month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(m+'-01T00:00:00Z'))
export const date = iso => new Intl.DateTimeFormat('es-CO', {day:'numeric',month:'short',year:'numeric',timeZone:'America/Bogota'}).format(new Date(iso))
export const codeShort = code => code.slice(0,12)+'…'+code.slice(-4)
export const pageSize = 24
export const state = {
  catalog: null, summary: null, city: '76001', sector: '', page:'territorio',
  zones:{}, online: navigator.onLine, synced: true, selected:null, metric:'gap',
  caseStatus:'', casePage:1, caseQuery:'', deliveryPage:1, deliveryOrg:'', deliveryQuery:'',
  pending: false, recoveryDay:30, renderId:0, detail:null
}
export const actions = {}
export function bind(map) { Object.assign(actions, map) }
export function options(values, current, placeholder) {
  return Object.entries(placeholder ? {'':placeholder,...values} : values)
    .map(([key,value]) => `<option value="${esc(key)}"${current===key?' selected':''}>${esc(value)}</option>`).join('')
}
export function dropdown(name, label, choices, value, glyph, placeholder) {
  return `<div class="select ${glyph?'with-icon':''}">${glyph?icon(glyph,18):''}<select id="${name}" name="${name}" aria-label="${esc(label)}">${options(choices,value,placeholder)}</select>${icon('chevron-down',17)}</div>`
}
export function selectors() {
  const s = state
  return `<div class="filters">
    ${dropdown('city','Ciudad',s.catalog.cities,s.city,'map-pin')}
    ${dropdown('sector','Sector económico',s.catalog.sectors,s.sector,'layers','Todos los sectores')}
  </div>`
}
export function heading(title, desc, extra = '') {
  return `<div class="page-heading">
    <div><div class="title-line"><h1>${title}</h1><button class="demo" data-action="about">${icon('flask-conical',14)} Datos simulados</button></div>
    <p>${desc}</p></div>${extra || selectors()}</div>`
}
export const statuses = {
  pending:['Por verificar','amber'],eligible:['Verificado en campo','blue'],review:['Revisar coincidencia','amber'],
  allocated:['Reservado','blue'],delivered:['Por confirmar','amber'],verified:['Entrega verificada','green'],
  linked:['Vinculado','gray'],discrepancy:['Revisar valor','amber']
}
export const statusTag = status => `<span class="tag ${statuses[status][1]}">${icon(status==='verified'?'circle-check':status==='review'||status==='discrepancy'?'triangle-alert':'clock-3',15)} ${statuses[status][0]}</span>`
export function metric(label, value, hint, glyph, color = 'mint') {
  return `<div class="stat"><div class="stat-top"><span class="well ${color}">${icon(glyph,21)}</span><span>${label}</span></div><strong>${value}</strong><div class="subline">${hint}</div></div>`
}
export const line = (caption, value) => `<div class="pair"><span>${caption}</span><strong>${value}</strong></div>`
export const info = (content, tone = 'soft', glyph = 'info') => `<div class="callout ${tone}">${icon(glyph)}<div>${content}</div></div>`
export const closeButton = `<button class="icon-button" data-action="close" aria-label="Cerrar">${icon('x',22)}</button>`
export function showModal(title, body, mode='', subtitle='') {
  const el = $('#dialog')
  if ($('#notice',el)) document.body.append($('#notice',el))
  el.className = mode
  el.innerHTML = `<div class="dialog-head"><div>${subtitle?`<p class="eyebrow">${subtitle}</p>`:''}<h2 id="dialog-title" tabindex="-1">${title}</h2></div>${closeButton}</div>
    <div class="dialog-body">${body}</div>`
  if (!el.open) el.showModal()
  document.body.classList.add('locked')
  $('#dialog-title').focus({preventScroll:true})
  el.scrollTop = 0
}
export function closeModal() {
  $('#dialog').close()
  document.body.classList.remove('locked')
}
export function reportError(error, root = $('#dialog')) {
  const target = root.open === false ? null : $('.form-error',root)
  if (target) {
    target.innerHTML = info(esc(error.message),'warn','circle-alert')
    target.scrollIntoView({block:'nearest'})
  } else {
    toast(error.message)
  }
}
let noticeTimer
export function toast(message) {
  const el = $('#notice')
  if ($('#dialog').open) $('#dialog').append(el)
  else document.body.append(el)
  el.textContent = message
  el.classList.add('visible')
  clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => el.classList.remove('visible'), 4800)
}
export function empty(title, desc, action = '') {
  return `<div class="empty">${icon('search',26)}<h3>${title}</h3><p>${desc}</p>${action}</div>`
}
export function pagination(page, total, size, action) {
  if (total<=size) return ''
  return `<div class="pagination"><span>${num((page-1)*size+1)}–${num(Math.min(total,page*size))} de ${num(total)}</span>
      <button class="icon-button boxed" data-action="${action}" data-id="${page-1}" aria-label="Página anterior" ${page===1?'disabled':''}>${icon('chevron-left')}</button>
      <button class="icon-button boxed" data-action="${action}" data-id="${page+1}" aria-label="Página siguiente" ${page*size>=total?'disabled':''}>${icon('chevron-right')}</button>
  </div>`
}
export function saveCsv(filename, rows) {
  const quote = value => '"' + String(value ?? '').replaceAll('"','""') + '"'
  const data = rows.map(row => row.map(quote).join(',')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob(['\ufeff'+data], {type:'text/csv;charset=utf-8'}))
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 2000)
}
export function printView(title, body) {
  $('#print').innerHTML = `<h2>Transparentes · ${title}</h2><p>Simulación · Sin valor oficial</p>${body}<p>Consulta en ${esc(location.origin)} · Verificar código</p>`
  window.print()
}
export function randomHex(len=8) {
  return Array.from(crypto.getRandomValues(new Uint8Array(len)), b=>b.toString(16).padStart(2,'0')).join('').toUpperCase()
}
export function uuid() {
  if (crypto.randomUUID) return crypto.randomUUID()
  const h=randomHex(16)
  return `${h.slice(0,8)}-${h.slice(8,12)}-4${h.slice(13,16)}-8${h.slice(17,20)}-${h.slice(20)}`
}
export async function api(endpoint, body, idempotencyKey) {
  const headers = {'Accept':'application/json'}
  let workspace=localStorage.getItem('transparentes:workspace')
  if(!workspace){workspace=randomHex(24);localStorage.setItem('transparentes:workspace',workspace)}
  headers['X-Demo-Workspace']=workspace
  const key = sessionStorage.getItem('operator')
  if (key && /^\/(cases|portfolio)/.test(endpoint)) headers.Authorization = 'Bearer '+key
  if (body) headers['Content-Type'] = 'application/json'
  if (idempotencyKey) headers['Idempotency-Key'] = idempotencyKey
  const control = new AbortController()
  const timer = setTimeout(()=>control.abort(), 13000)
  try {
    const response = await fetch('/api/v1'+endpoint, {
      method:body?'POST':'GET', headers, body:body?JSON.stringify(body):undefined,
      signal:control.signal, cache:'no-store',
    })
    if (response.headers.get('X-Offline')) state.online = false
    const result = await response.json().catch(()=>null)
    if (!response.ok || result === null) {
      const err = new Error(result?.detail || 'El servicio no está disponible. Intenta de nuevo.')
      err.status = response.status
      throw err
    }
    return result
  } catch (err) {
    if (err.status) throw err
    const offline = new Error('No hay conexión con el servidor. Intenta de nuevo cuando tengas señal.')
    offline.network = true
    throw offline
  } finally { clearTimeout(timer) }
}
export const deliveryCache = {}
export async function getDeliveries(city, force = false) {
  if (!deliveryCache[city] || force) deliveryCache[city] = await api('/deliveries?city='+city)
  return deliveryCache[city]
}
export async function refresh() {
  delete deliveryCache[state.city]
  state.summary = await api('/summary')
}
export function go(page) {
  if (location.hash === '#'+page) actions.render()
  else location.hash = page
}
