import {advice} from './claims.js'
import {mapCenter,coords,surveyArea} from './globe.js?v=2'
import {draftLead} from './sites.js'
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
  if(!area)return [{site:el('aiSite').value}]
  return [...el('aiTargets').querySelectorAll('input:checked')].map(x=>x.targetRecord)
}
function update(){
  const n=targets().length
  el('aiCount').textContent=n+' selected'
  el('aiSettings').hidden=!n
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
      if(rows.length&&title==='New leads')append(section,'p','Approximate sample locations for review.')
      if(!rows.length)append(section,'p',title==='New leads'&&!data.indexed?'Local sample index unavailable.':'None within this radius. Try a wider search or pick another centre.')
      for(const row of rows){
        const label=append(section,'label'),box=append(label,'input')
        box.type='checkbox'
        box.targetRecord=row.lead?{lead:row.lead}:{site:row.site}
        box.onchange=update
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
function label(f){
  const prefix={interpretation:'Source interpretation · ',hypothesis:'Hypothesis · '}[f.category]||''
  return prefix+f.claim
}
function card(section,item){
  const box=append(section,'article')
  append(box,'strong',item.site)
  append(box,'div',item.status,'aiStatus')
  for(const f of item.findings){
    const p=append(box,'p',label(f))
    append(p,'sup',' ['+(f.source+1)+']')
  }
  if(item.flagged?.length){
    const group=append(box,'details','','coverageRows')
    append(group,'summary','Needs review · '+item.flagged.length)
    for(const f of item.flagged){
      append(group,'small',advice[f.screen]+' · Claim '+f.id+' ['+(f.source+1)+']')
      append(group,'p',label(f))
      if(f.context)append(group,'p',f.context,'aiHint')
      append(group,'blockquote',f.quote)
    }
  }
  item.sources.forEach((s,i)=>{
    const href=citation(s.url)
    if(!href)return
    const a=append(box,'a','['+(i+1)+'] '+s.title+' ↗')
    a.href=href;a.rel='noopener';a.target='_blank'
    if(s.credit)append(box,'em',s.credit)
  })
  if(item.lead){
    append(box,'em','p3k14c · '+item.lab+' · '+item.oldest+' ¹⁴C BP, uncalibrated · location approximate')
    const finding=item.findings.find(f=>f.category==='observation')
    const link=finding&&citation(item.sources[finding.source].url)
    if(link)append(box,'button','Review as personal site ↗').onclick=()=>{
      desk.close()
      draftLead(item,finding.claim,link.href)
    }
  }else if(item.findings.length){
    append(box,'em','Review in CLI · claim IDs '+item.findings.map(f=>f.id).join(', '))
  }
}
function show(data){
  clearTimeout(poll)
  last=data
  const {phase,items}=data,ready=phase==='ready'
  el('aiSetup').hidden=true
  el('aiReview').hidden=false
  const cards=el('aiCards')
  cards.replaceChildren()
  const n=items.reduce((sum,s)=>sum+s.sources.length,0)
  const count=items.reduce((sum,s)=>sum+s.findings.length,0)
  el('aiProgress').textContent=({searching:'Searching literature…',ready:'Source preview',running:'Checking evidence…',
    done:count+' candidate findings',cancelled:'Research stopped',empty:'No sources ready',stopping:'Stopping…'})[phase]
  for(const [title,leads] of [['Catalogue',false],['New leads',true]]){
    const group=items.filter(s=>!!s.lead===leads)
    if(!group.length)continue
    append(cards,'h3',title+' · '+group.length)
    for(const item of group)card(cards,item)
  }
  el('aiLimit').textContent=ready?'Up to '+n+(n===1?' passage':' passages')+' · '+(n*2)+' billable calls. Site details and public passages go to Venice and OpenRouter.':
    busy(phase)?'You can close this panel while research continues.':'Private review only. Check citations before adding anything to the atlas.'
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
export function setupAI(sites,selected){
  const catalogue=sites.filter(s=>!s.local)
  for(const s of catalogue)el('aiSite').add(new Option(s.name+' · '+s.country,s.name))
  document.addEventListener('researcharea',event=>open(event.detail))
  async function open(origin){
    const s=selected()
    centre=origin?.centre||(s&&!s.local&&!origin?[s.lat,s.lon]:mapCenter())
    el('aiOrigin').textContent=origin?.name||''
    if(origin?.radius)el('aiRadius').value=origin.radius
    if(!origin&&s&&!s.local)el('aiSite').value=s.name
    else el('aiSite').value=nearest(catalogue,centre).name
    area=!!origin
    desk.showModal()
    setup()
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
  el('aiPreview').onclick=()=>act('preview',{targets:targets(),topic:el('aiFocus').value,
    depth:Number(desk.querySelector('[name=aiDepth]:checked').value)})
  el('aiRun').onclick=()=>act('run',{id:last.id})
  el('aiCancel').onclick=()=>act('cancel',{id:last.id})
  el('aiReset').onclick=setup
  el('aiPrevious').onclick=()=>show(last)
}
function nearest(sites,[lat,lon]){
  const r=Math.PI/180
  const distance=s=>Math.sin((s.lat-lat)*r/2)**2+Math.cos(lat*r)*Math.cos(s.lat*r)*Math.sin((s.lon-lon)*r/2)**2
  return sites.reduce((a,b)=>distance(a)<distance(b)?a:b)
}
