import {mapCenter,coords,surveyArea} from './globe.js?v=2'
import {citation} from './notebook.js'

const el=id=>document.getElementById(id)
const desk=el('aiDesk')
const busy=phase=>['searching','running','stopping'].includes(phase)
let centre,area=false,last,poll,version=0

function append(parent,tag,text='',cls=''){
  const node=document.createElement(tag)
  node.textContent=text
  node.className=cls
  parent.append(node)
  return node
}
async function request(action,options={}){
  const res=await fetch('/api/research',{method:'POST',
    headers:{'Content-Type':'application/json','X-Paleoscope':'research'},
    body:JSON.stringify({action,...options})})
  if(!res.headers.get('Content-Type')?.includes('application/json'))throw Error('Research server unavailable. Restart the local preview.')
  const data=await res.json()
  if(!res.ok)throw Error(data.error||'Research request failed')
  return data
}
function targets(){
  if(!area)return el('aiSite').value?[{site:el('aiSite').value}]:[]
  return [...el('aiTargets').querySelectorAll('input:checked')].map(x=>x.targetRecord)
}
function update(){
  const n=targets().length
  el('aiCount').textContent=n+' selected'
  el('aiSettings').hidden=area&&!n
  el('aiPreview').disabled=!n
  for(const x of el('aiTargets').querySelectorAll('input'))x.disabled=!x.checked&&n>=5
}
async function choose(many){
  const seq=++version
  area=many
  el('aiSingle').setAttribute('aria-pressed',!area)
  el('aiArea').setAttribute('aria-pressed',area)
  el('aiOne').hidden=area
  el('aiMany').hidden=!area
  el('aiError').textContent=''
  surveyArea(null)
  const host=el('aiTargets'),filter=el('aiFilter')
  filter.hidden=true
  filter.value=''
  host.replaceChildren()
  update()
  if(!area)return
  const [lat,lon]=centre,radius=Number(el('aiRadius').value)
  el('aiPick').querySelector('span').textContent=coords(lat,lon)
  surveyArea({lat,lon,radius})
  try{
    const data=await request('area',{lat,lon,radius})
    if(seq!==version)return
    filter.hidden=data.sites.length+data.leads.length<=8
    for(const [title,rows] of [['Catalogue',data.sites],['New leads',data.leads]]){
      const section=append(host,'section')
      append(section,'h3',title+' · '+(title==='New leads'&&rows.length===40?'nearest 40':rows.length))
      if(rows.length&&title==='New leads')append(section,'p','Approximate sample locations. Leads are shown for context; research runs on catalogue sites.')
      if(!rows.length)append(section,'p',title==='New leads'&&!data.indexed?'Local sample index unavailable.':'None within this radius. Try a wider search or pick another centre.')
      for(const row of rows){
        const label=append(section,'label')
        if(!row.lead){
          const box=append(label,'input')
          box.type='checkbox'
          box.targetRecord={site:row.site}
          box.onchange=update
        }
        const caption=append(label,'span',row.site)
        if(row.lead)append(caption,'em',row.samples+(row.samples===1?' sample · ':' samples · ')+row.lab)
        append(label,'b',Math.round(row.km)+' km')
      }
    }
    if(!data.leads.length)return
    const note=append(host,'p','Approximate locations from ')
    const link=append(note,'a','p3k14c ↗')
    link.href='https://www.p3k14c.org/download/'
    link.target='_blank';link.rel='noopener'
    note.append('. Sample ages do not establish site dates.')
  }catch(e){el('aiError').textContent=e.message}
}
function setup(){
  clearTimeout(poll)
  el('aiReview').hidden=true
  el('aiSetup').hidden=false
  el('aiPrevious').hidden=!last?.items
  choose(area)
}
function card(section,item){
  const box=append(section,'article')
  append(box,'strong',item.site)
  append(box,'div',item.status,'aiStatus')
  if(item.claims!==undefined){
    const parts=[item.claims+(item.claims===1?' claim':' claims')]
    if(typeof item.seconds==='number')parts.push(Math.round(item.seconds)+' s')
    if(typeof item.cost==='number')parts.push('$'+item.cost.toFixed(4))
    append(box,'p',parts.join(' · '))
  }
  function list(title,rows){
    if(!rows?.length)return
    const details=append(box,'details')
    append(details,'summary',title+' · '+rows.length)
    for(const row of rows){
      const link=citation(row.url||row.image)
      if(!link)continue
      const a=append(details,'a',(row.title||row.label||row.caption||link.href.replace(/^https?:\/\//,''))+' ↗')
      a.href=link.href;a.rel='noopener';a.target='_blank'
      const note=[row.kind,row.locator,row.credit].filter(Boolean).join(' · ')
      if(note)append(details,'em',note)
      for(const observation of row.visible||[])append(details,'p',observation)
    }
  }
  list('Sources',item.sources)
  list('Photos',item.photos)
  list('Unverified observations',item.visionLeads)
  list('Further reading',item.leads)
  if(item.unavailable?.length)append(box,'em','Unavailable · '+item.unavailable.join(', '))
  if(item.failedCalls)append(box,'em','Failed text requests · '+item.failedCalls)
  if(item.unassessed)append(box,'em','Photos skipped · '+item.unassessed)
  if(item.path)append(box,'em','Saved privately · '+item.path)
}
function show(data){
  clearTimeout(poll)
  last=data
  const {phase,items}=data,ready=phase==='ready'
  el('aiSetup').hidden=true
  el('aiReview').hidden=false
  const cards=el('aiCards')
  cards.replaceChildren()
  const n=items.reduce((sum,s)=>sum+(s.planned_calls||0),0)
  const count=items.reduce((sum,s)=>sum+(s.claims||0),0)
  el('aiProgress').textContent=({searching:'Finding sources…',ready:'Source preview',running:'Researching…',
    done:count+(count===1?' claim':' claims')+' added',cancelled:'Research stopped',empty:'No sources ready',stopping:'Stopping…'})[phase]
  if(data.topic)append(cards,'p',data.topic)
  for(const item of items)card(cards,item)
  const roles=Object.entries(data.models||{})
  if(roles.length){
    const details=append(cards,'details')
    append(details,'summary','Models')
    for(const [role,m] of roles)append(details,'p',(role==='text'?'Text':'Photos')+' · '+m.model+' · '+m.host)
  }
  const hosts=[...new Set(roles.map(([,m])=>m.host))].join(', ')
  el('aiLimit').textContent=ready?'About '+n+' model '+(n===1?'call':'calls')+(hosts?' to '+hosts:'')+'. Charges may apply.':
    busy(phase)?'Research continues if you close this panel.':phase==='done'?'Private · Check citations before sharing.':''
  el('aiRun').hidden=!ready
  el('aiReset').hidden=busy(phase)
  el('aiCancel').hidden=!busy(phase)||phase==='stopping'
  el('aiError').textContent=data.warning||''
  if(busy(phase))poll=setTimeout(()=>act('status'),1000)
}
async function act(action,options={}){
  clearTimeout(poll)
  el('aiError').textContent=''
  const buttons=['aiRun','aiPreview','aiCancel'].map(el)
  buttons.forEach(b=>b.disabled=true)
  try{
    const data=await request(action,options)
    if(data.items)show(data)
    else setup()
  }catch(e){el('aiError').textContent=e.message}
  finally{buttons.forEach(b=>b.disabled=false);update()}
}
export function setupAI(catalogue,selected,icon){
  const ask=append(document.querySelector('nav'),'button','Ask AI')
  ask.id='askAI'
  ask.setAttribute('aria-haspopup','dialog')
  ask.insertAdjacentHTML('afterbegin',icon)
  ask.onclick=()=>open()
  el('detail').addEventListener('click',event=>{
    if(event.target.closest('#askHere'))open()
  })
  const picker=el('aiSite'),question=el('aiQuestion'),region=el('areaSelect')
  picker.add(new Option('Choose a site…',''))
  for(const s of catalogue)picker.add(new Option(s.name+' · '+s.country,s.name))
  picker.onchange=()=>{
    if(question.value===question.defaultValue)question.value=''
    update()
  }
  document.addEventListener('researcharea',event=>open(event.detail))
  async function open(origin){
    const {site:current,place}=origin?{}:selected()
    const record=region.selectedOptions[0]?.dataset.record
    const site=current||(!origin&&record&&catalogue.find(s=>s.name===record))
    if(!origin&&!site&&region.value)return el('areaNearby').click()
    centre=origin?.centre||(site?[site.lat,site.lon]:mapCenter())
    el('aiOrigin').textContent=origin?.name||''
    if(origin?.radius)el('aiRadius').value=origin.radius
    picker.value=site?.name||''
    question.value=question.defaultValue=place?.name||''
    area=!!origin
    desk.showModal()
    setup()
    if(!origin)(site?question:picker).focus()
    const seq=version
    try{
      const data=await request('status')
      if(seq!==version||!desk.open)return
      last=data
      if(busy(data.phase))show(data)
      else el('aiPrevious').hidden=!last.items
    }catch(e){el('aiError').textContent=e.message}
  }
  desk.querySelector('.close').onclick=()=>desk.close()
  desk.onclose=()=>{
    ++version
    surveyArea(null)
  }
  el('aiSingle').onclick=()=>choose(false)
  el('aiArea').onclick=()=>choose(true)
  el('aiRadius').onchange=()=>choose(true)
  el('aiFilter').oninput=e=>{
    const term=e.target.value.trim().toLowerCase()
    for(const row of el('aiTargets').querySelectorAll('label')){
      row.hidden=!row.firstChild.checked&&!row.textContent.toLowerCase().includes(term)
    }
    el('aiTargets').scrollTop=0
  }
  el('aiPick').onclick=()=>{
    desk.close()
    document.body.classList.add('researchPicking')
    el('aiPicking').hidden=false
    el('stopPicking').focus()
  }
  function pick(point){
    document.body.classList.remove('researchPicking')
    el('aiPicking').hidden=true
    if(point){
      centre=point
      el('aiOrigin').textContent='Picked point'
    }
    desk.showModal()
    choose(true)
  }
  el('earth').addEventListener('researchpoint',e=>pick(e.detail))
  el('stopPicking').onclick=()=>pick()
  window.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&!el('aiPicking').hidden){e.stopImmediatePropagation();pick()}
  },true)
  el('aiPreview').onclick=()=>act('preview',{targets:targets(),topic:el('aiQuestion').value.trim(),offline:el('aiOffline').checked})
  el('aiRun').onclick=()=>act('run',{id:last.id})
  el('aiCancel').onclick=()=>act('cancel',{id:last.id})
  el('aiReset').onclick=setup
  el('aiPrevious').onclick=()=>show(last)
}
