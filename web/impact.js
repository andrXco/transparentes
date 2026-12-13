import { $, api, bind, heading, icon, info, line, metric, num, pct, saveCsv, showModal, state, sum } from './ui.js'

let groups = []
const periods = [30,60,90]
function aggregate(rows) {
  return Object.fromEntries(['responses','served','open','partial','closed','jobs','sales_high','sales_known'].map(k=>[k,sum(rows,k)]))
}
function draw() {
  const selected=groups.filter(r=>r.day===state.recoveryDay)
  const stats=aggregate(selected)
  const op=stats.open+stats.partial
  const shares = periods.map(day=>({day,...aggregate(groups.filter(r=>r.day===day))}))
  const bars=shares.map(r=>`<div class="time-row"><div class="flex-line"><b>Día ${r.day}</b><span>${num(r.responses)} respuestas</span></div>
    <div class="stack-bar">${['open','partial','closed'].map((k,i)=>`<span class="bar-${k}" style="width:${r.responses?100*r[k]/r.responses:0}%">${r[k]&&r[k]/r.responses>.1?pct(r[k],r.responses):''}</span>`).join('')}</div>
    <div class="distribution">${num(r.open)} abiertos · ${num(r.partial)} parciales · ${num(r.closed)} cerrados</div></div>`).join('')
  $('#impact').innerHTML=`<div class="flex-line subhead"><h2>Seguimiento a los ${state.recoveryDay} días</h2>
    <div class="segments" role="group" aria-label="Periodo de seguimiento">${periods.map(day=>`<button data-action="period" data-id="${day}" aria-pressed="${day===state.recoveryDay}">${day} días</button>`).join('')}</div></div>
    <div class="stats">
      ${metric('Con actividad',pct(op,stats.responses),num(op)+' con apertura total o parcial','store')}
      ${metric('Puestos de trabajo',num(stats.jobs),'Reportados en la visita','users-round','aqua')}
      ${metric('Ventas recuperadas',pct(stats.sales_high,stats.sales_known),'Al menos 80 % de las ventas previas','chart-line','lilac')}
      ${metric('Con seguimiento',num(stats.responses)+' / '+num(stats.served),'Negocios con entrega verificada','clipboard-check','sand')}
    </div>
    <section class="two-col">
    <div class="panel pad"><h2>Estado de los negocios</h2>
      <div class="key"><span><i class="bar-open"></i>Abierto</span><span><i class="bar-partial"></i>Parcial</span><span><i class="bar-closed"></i>Cerrado</span></div>
      ${bars}</div>
    <div class="panel pad"><h2>Necesidades pendientes</h2><p>Principal necesidad en cada visita.</p>
      <div class="facts">${Object.entries({...state.catalog.losses,none:'Ninguna',unknown:'Sin información'}).map(([k,v])=>line(v,num(selected.reduce((n,r)=>n+r.needs[k],0)))).join('')}</div>
      ${line('Sin visita para este periodo',num(stats.served-stats.responses))}
      <button class="text-button" data-action="impactInfo">${icon('info',18)} Interpretar los resultados</button>
    </div></section>
    <div class="flex-line impact-info">${info('Seguimiento descriptivo de visitas simuladas. Los cambios observados no demuestran que la ayuda causó la recuperación.')}
    <button class="text-button" data-action="impactCSV">${icon('download',17)} Descargar CSV</button></div>`
}
export async function renderImpact() {
  const id=state.renderId
  const data=await api('/recovery')
  if(id!==state.renderId)return
  groups=data.filter(r=>r.city===state.city&&(!state.sector||r.sector===state.sector))
  $('#principal').innerHTML=heading('Recuperación económica','Sigue la reapertura, el empleo y las ventas después de cada entrega.')+'<div id="impact"></div>'
  draw()
}
bind({
  period(id){state.recoveryDay=Number(id);draw()},
  impactCSV(){
    const fields=['city','sector','day','served','responses','open','partial','closed','jobs','sales_high','sales_known']
    saveCsv('seguimientos-simulados.csv',[['simulado',...fields],...groups.map(row=>['si',...fields.map(k=>row[k])])])
  },
  impactInfo(){
    showModal('Cómo interpretar las visitas',`<p>Cada periodo cuenta una vez a cada negocio con una entrega verificada. Si hay varios reportes, se conserva el último del periodo.</p>
      <p>La tasa de actividad usa solo negocios con visita. La recuperación de ventas se calcula entre quienes reportaron una banda de ventas. Los puestos son los observados, no una estimación de empleos creados.</p>
      <p>La cobertura del seguimiento usa todas las unidades con apoyo, incluidas las que aún no llegan al periodo. Los grupos de respuesta pueden cambiar entre visitas.</p>
      ${info('Para estimar un efecto causal se necesitarían mediciones iniciales, un grupo de comparación válido y seguimiento de quienes no respondieron.')}`)
  }
})
