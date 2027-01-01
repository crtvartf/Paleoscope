import {camera,highlightSites,researchBox} from './globe.js?v=2'
import {fitResearch} from './region.js?v=2'
import {candidateRecord} from './sites.js'
import {glyph,names} from './glyphs.js'
import {citation} from './notebook.js'

const el=id=>document.getElementById(id)
const desk=el('aiDesk')
const busy=phase=>['searching','running','stopping'].includes(phase)
const selection=new Set()
const picks=new Set()
const draw=el('aiDraw'),question=el('aiQuestion')
let provider,last,poll,version=0,session=sessionStorage.getItem('researchSession'),drag,focusPlace=''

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
    body:JSON.stringify({action,session,...options})})
  if(!res.headers.get('Content-Type')?.includes('application/json'))throw Error('Research server unavailable. Restart the local preview.')
  const data=await res.json()
  if(!res.ok)throw Error(data.error||'Research request failed')
  return data
}
function panel(id){
  clearTimeout(poll)
  for(const name of ['aiConnect','aiSetup','aiReview'])el(name).hidden=name!==id
  el('aiHeading').textContent=id==='aiConnect'?'Connect AI':'AI research'
  el('aiAccount').hidden=id!=='aiSetup'
  el('aiOpenReport').hidden=id!=='aiConnect'&&id!=='aiSetup'
  el('aiError').textContent=''
  el('aiPrevious').hidden=!last?.items
  if(id==='aiSetup')update()
  else highlightSites([],id==='aiReview'&&area?.job===last?.id?area?.outline:undefined)
}
const batchSize=5
let area,offset=0,nearby,personalSites
function batch(){
  const all=area?.external?area.candidates:Array.from(selection,site=>({site})).concat(area?.leads||[])
  return all.slice(offset,offset+batchSize)
}
function canPreview(){
  return !area?.loading&&batch().some(s=>!s.unnamed)
}
function reference(parent,record){
  const url=citation(record.url)
  if(!url)return
  const link=append(parent,'a',record.title+' ↗')
  link.href=url.href
  link.rel='noopener'
  link.target='_blank'
}
function choice(title,item,change){
  const key=item.lead||item.site
  title.replaceChildren()
  const label=append(title,'label','','aiPick')
  const input=append(label,'input')
  input.type='checkbox'
  input.checked=picks.has(key)
  label.append(item.site)
  input.onchange=()=>{
    if(input.checked)picks.add(key)
    else picks.delete(key)
    change?.()
  }
}
function update(){
  const host=el('aiTargets'),leads=area?.leads.length||0,local=selection.size+leads
  const count=area?.candidates.length||0
  if(area&&!local&&count)area.external=true
  const total=area?.external?count:local
  host.replaceChildren()
  function chip(name,remove){
    const button=append(host,'button',name+' ×')
    button.setAttribute('aria-label','Remove '+name)
    button.onclick=remove
  }
  if(area){
    chip(area.label,()=>{
      for(const name of area.sites)selection.delete(name)
      area=null
      offset=0
      update()
    })
  }
  for(const name of selection){
    if(!area?.sites.has(name))chip(name,()=>selectSites([name],true))
  }
  el('aiPreview').disabled=!canPreview()
  const prompt=el('aiPrompt')
  prompt.textContent=area?.loading?'Finding sites…':area?.pending&&!area.interacted?'Searching open maps…':area?.external?
    count+(count===1?' possible site':' possible sites'):area?
    selection.size+(selection.size===1?' site':' sites')+(leads?' · '+leads+(leads===1?' sample lead':' sample leads'):''):
    selection.size?selection.size+' of 5 sites selected':'Click sites on the map'
  el('aiMatches').hidden=!area||area.loading
  el('aiGroups').hidden=!count||!local
  el('aiNew').textContent='Candidates · '+count
  el('aiLocal').textContent='Local · '+local
  el('aiNew').setAttribute('aria-pressed',String(!!area?.external))
  el('aiLocal').setAttribute('aria-pressed',String(!area?.external))
  el('aiBatch').hidden=total<=batchSize
  el('aiPrev').disabled=offset===0
  el('aiNext').disabled=offset+batchSize>=total
  el('aiRange').textContent='Search '+(offset+1)+'–'+Math.min(offset+batchSize,total)+' of '+total
  const names=el('aiNames'),rows=batch()
  names.textContent=rows.filter(s=>!s.lead).map(s=>s.site).join(' · ')
  names.scrollTop=0
  const status=el('aiSurvey')
  status.textContent=area?.pending?(area.interacted?'Searching open maps…':''):area?.warnings.join(' · ')||''
  if(area&&!area.pending&&!count&&total&&!area.warnings.length)status.textContent='No additional sites found.'
  if(area?.external){
    rows.forEach(s=>{
      const row=append(names,'div','','aiCandidate')
      const title=append(row,'strong',s.site)
      if(!s.unnamed&&rows.length>1)choice(title,s)
      if(!s.unnamed)append(row,'small',s.kind)
      for(const source of new Map(s.references.map(r=>[r.title,r])).values())reference(row,source)
    })
    if(rows.some(s=>s.unnamed))append(status,'em','Paper search skips unnamed locations.')
    if(rows.some(s=>s.references.some(r=>r.title==='OpenStreetMap'))){
      reference(status,{title:'© OpenStreetMap contributors',url:'https://www.openstreetmap.org/copyright'})
    }
  }else{
    for(const s of rows.filter(s=>s.lead))append(names,'span',s.site+' · '+s.country+' · '+s.lab)
    if(leads&&rows.some(s=>s.lead))append(names,'em','p3k14c · Approximate sample locations. Verify before citing.')
    if(area&&!area.loading&&!area.pending&&!total)names.textContent=area.warnings.length?
      'No matches in the available records.':'No matches in the sources searched. Try a wider area.'
  }
  if(area?.external)mapResults(rows,[...names.children],true)
  else highlightSites(selection,area?.outline)
}
async function survey(current){
  current.pending=true
  const id=++current.request
  if(draw.hidden)update()
  try{
    const result=await request('survey',{view:current.view})
    if(area!==current||id!==current.request||!desk.open)return
    area.candidates=result.candidates
    area.warnings=result.warnings
    if(!area.interacted){
      area.external=!!area.candidates.length
      offset=0
    }
  }catch(e){
    if(area!==current||id!==current.request||!desk.open)return
    area.warnings=[e.message]
    if(e.message==='Connect AI to continue.')panel('aiConnect')
  }
  area.pending=false
  if(draw.hidden&&!el('aiSetup').hidden)update()
}
async function discover(scope){
  picks.clear()
  selection.clear()
  offset=0
  if(question.value===focusPlace)question.value=''
  focusPlace=''
  const current=area={sites:new Set(),leads:[],outline:scope.outline,candidates:[],warnings:[],request:0,
    view:scope.view||{centre:scope.centre,radius:scope.radius},
    label:scope.radius?scope.name+' · '+scope.radius+' km':'Map area',loading:true}
  update()
  try{
    const result=scope.view?await request('discover',{view:scope.view}):
      await request('area',{lat:scope.centre[0],lon:scope.centre[1],radius:scope.radius})
    if(area!==current||!desk.open)return
    for(const {site} of result.sites){
      area.sites.add(site)
      selection.add(site)
    }
    Object.assign(area,{loading:false,leads:result.leads})
    return survey(current)
  }catch(e){
    if(area!==current||!desk.open)return
    area=null
    if(e.message==='Connect AI to continue.')panel('aiConnect')
    el('aiError').textContent=e.message
  }
  if(draw.hidden)update()
}
function selectSites(names,toggle=false){
  const next=new Set(selection)
  const remove=toggle&&names.every(name=>next.has(name))
  for(const name of names)remove?next.delete(name):next.add(name)
  const error=el('aiError')
  if(!names.length){
    error.textContent='No catalogue sites here. Try another part of the map.'
    return
  }
  if([...next].filter(name=>!area?.sites.has(name)).length>batchSize){
    error.textContent='Select up to five individual sites. Zoom in or use Area.'
    return
  }
  error.textContent=''
  if(area){area.external=false;area.interacted=true}
  offset=0
  selection.clear()
  for(const name of next)selection.add(name)
  if(question.value===focusPlace)question.value=''
  focusPlace=''
  update()
}
function drawing(on){
  drag=null
  desk.classList.toggle('drawing',on)
  draw.hidden=!on
  draw.firstElementChild.hidden=true
  el('aiArea').setAttribute('aria-pressed',String(on))
  el('aiArea').lastChild.textContent=on?'Cancel':'Area'
  if(on){
    el('aiError').textContent=''
    el('aiPrompt').textContent='Drag to search for sites'
    highlightSites([])
  }else if(desk.open&&!el('aiSetup').hidden)update()
}
function bindMap(catalogue){
  const names=new Set(catalogue.map(s=>s.name))
  const sites=pin=>pin.researchSites.filter(name=>names.has(name))
  el('pins').addEventListener('click',e=>{
    const pin=e.target.closest('.pin')
    if(!pin||!desk.open||el('aiSetup').hidden)return
    e.stopPropagation()
    if(!area?.external)selectSites(sites(pin),true)
  },true)
  function results(external,start){
    area.external=external
    area.interacted=true
    offset=start
    update()
  }
  el('aiNew').onclick=()=>results(true,0)
  el('aiLocal').onclick=()=>results(false,0)
  el('aiPrev').onclick=()=>results(area.external,offset-batchSize)
  el('aiNext').onclick=()=>results(area.external,offset+batchSize)
  el('aiArea').onclick=()=>drawing(draw.hidden)
  draw.onpointerdown=e=>{
    if(drag||e.button!==0)return
    draw.setPointerCapture(e.pointerId)
    drag={id:e.pointerId,x:e.clientX,y:e.clientY}
  }
  function rectangle(e){
    return {left:Math.min(drag.x,e.clientX),top:Math.min(drag.y,e.clientY),
            width:Math.abs(drag.x-e.clientX),height:Math.abs(drag.y-e.clientY)}
  }
  draw.onpointermove=e=>{
    if(drag?.id!==e.pointerId)return
    draw.firstElementChild.hidden=false
    for(const [key,value] of Object.entries(rectangle(e)))draw.firstElementChild.style[key]=value+'px'
  }
  draw.onpointerup=e=>{
    if(drag?.id!==e.pointerId)return
    const scope=researchBox(rectangle(e))
    drawing(false)
    if(scope)discover(scope)
    else el('aiError').textContent='Drag a rectangle across the map to select an area.'
  }
  draw.onpointercancel=()=>drawing(false)
  window.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&desk.open&&!document.querySelector('dialog:modal')){
      e.stopImmediatePropagation()
      if(!draw.hidden)drawing(false)
      else desk.close()
    }
  },true)
}
function papers(items){
  const records=new Map()
  for(const item of items){
    for(const source of [...(item.leads||[]),...item.sources]){
      if(!['paper','abstract','article'].includes(source.kind)||!source.url)continue
      const url=citation(source.url)
      if(!url||url.hostname.endsWith('wikipedia.org'))continue
      const key=url.href.toLowerCase().replace(/\/$/,'')
      records.set(key,records.get(key)||source.kind!=='paper')
    }
  }
  return {found:records.size,readable:[...records.values()].filter(Boolean).length}
}
const located=item=>Number.isFinite(item.lat)&&Math.abs(item.lat)<=90&&Number.isFinite(item.lon)&&Math.abs(item.lon)<=180
function mapResults(items,boxes,setup=false){
  const points=[]
  function select(point,locate){
    for(const p of points){
      p.marker.classList.toggle('active',p===point)
      p.box.classList.toggle('active',p===point)
    }
    point.box.scrollIntoView({block:'start'})
    if(locate&&!setup)fitResearch(points,desk.getBoundingClientRect())
  }
  for(const [i,item] of items.entries()){
    if(!located(item))continue
    const box=boxes[i],marker=document.createElement('button')
    const point={lat:item.lat,lon:item.lon,marker,box}
    points.push(point)
    marker.className='researchResult'
    marker.textContent=points.length
    marker.title='Show '+item.site
    marker.setAttribute('aria-label',marker.title)
    marker.onclick=()=>select(point,false)
    const head=box.querySelector(setup?'strong':'.top')
    const locate=document.createElement('button')
    locate.className='aiNumber'
    locate.textContent=points.length
    locate.setAttribute('aria-label','Locate '+item.site)
    locate.title='Locate '+item.site
    locate.onclick=()=>select(point,true)
    head.prepend(locate)
  }
  if(setup){highlightSites([],area.outline,points);return}
  el('aiMap').hidden=!points.length
  el('aiMap').onclick=()=>fitResearch(points,desk.getBoundingClientRect())
  highlightSites([],area?.job===last.id?area?.outline:undefined,points)
}
function reportFiles(){
  const file=el('aiFile')
  el('aiOpenReport').onclick=()=>file.click()
  file.onchange=async()=>{
    const input=file.files[0]
    file.value=''
    if(!input)return
    try{
      if(input.size>8000000)throw Error()
      const data=JSON.parse(await input.text())
      if(data.phase!=='done'||!Array.isArray(data.items)||!data.items.length||data.items.length>5||
          !data.items.every(i=>typeof i.site==='string'&&Array.isArray(i.sources)))throw Error()
      show(data,true)
    }catch{
      panel(provider?'aiSetup':'aiConnect')
      el('aiError').textContent='Choose a completed Paleoscope research report (.json).'
    }
  }
  el('aiSaveReport').onclick=()=>{
    const {items,models,topic,phase,chatgpt}=last
    const report={items:items.map(({path,lead,...item})=>({...item,lead:!!lead})),models,topic,phase,chatgpt}
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([JSON.stringify(report)],{type:'application/json'}))
    link.download='paleoscope-research.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1000)
  }
}
function card(section,item,done){
  const box=append(section,'article')
  const head=append(box,'div','','top')
  append(head,'strong',item.site)
  const record=candidateRecord(item)
  if(done&&located(item)&&item.references){
    const add=append(head,'button','Add to map','aiAdd')
    function saved(){
      add.textContent='On map'
      add.disabled=true
    }
    if(personalSites.duplicate(item.site))saved()
    add.onclick=()=>{
      el('aiError').textContent=''
      try{
        if(!personalSites.add(record))throw Error('A site with that name already exists.')
        saved()
      }catch(error){el('aiError').textContent=error.message}
    }
  }
  if(!done&&item.status!=='Ready')append(box,'div',item.status,'aiStatus')
  if(done&&item.skipped){
    append(box,'em',item.status)
  }else if(done){
    if(item.description)append(box,'p',item.description,'aiFinding')
    else if(item.references)append(box,'p',item.kind||'No verified description yet.','aiStatus')
    if(item.failed||item.failedCalls)append(box,'em',item.failed?(item.status||'Review unavailable').replace(/^Not researched · preview failed: /,''):'Review incomplete')
    const answer=item.findings?.find(f=>f.direct)
    if(answer)reference(box,answer)
    const features=new Map()
    for(const claim of record.research){
      const keys=claim.glyphs.length?claim.glyphs:item.references&&claim.kind==='observation'&&claim.part?['#'+claim.part]:[]
      for(const key of keys){
        if(!features.has(key))features.set(key,[])
        features.get(key).push(claim)
      }
    }
    if(features.size||item.references){
      const section=fold('Features',features.size)
      if(!features.size)append(section,'em','No supported features yet.')
      for(const [key,claims] of features){
        const label=append(section,'b',key.startsWith('#')?key.slice(1):names[key])
        if(!key.startsWith('#'))label.insertAdjacentHTML('afterbegin',glyph(key))
        for(const c of claims)reference(section,{title:c.note,url:c.source.url})
      }
    }
    const claims=record.research.length?record.research.map(c=>({title:c.note,url:c.source.url,quote:c.quote,kind:c.kind})):item.findings||[]
    if(claims.length||item.references){
      const section=fold('Claims',claims.length)
      if(!claims.length)append(section,'em','No cited claims yet.')
      for(const c of claims){
        reference(section,c)
        if(c.quote&&c.quote!==c.title)append(section,'blockquote',c.quote)
      }
    }
  }
  function fold(title,count){
    const details=append(box,'details')
    append(details,'summary',title+' · '+count)
    return details
  }
  function links(parent,rows){
    for(const row of rows){
      const url=citation(row.url||row.image)
      if(!url)continue
      reference(parent,{title:row.title||row.label||url.href.slice(8),url})
      const note=[row.origin,row.locator,row.credit].filter(Boolean).join(' · ')
      if(note)append(parent,'em',note)
      for(const observation of row.visible||[])append(parent,'p',observation)
    }
  }
  const sources=[...new Map([...(item.references||[]),...item.sources].map(s=>[s.url,s])).values()]
  const further=(item.leads||[]).filter(row=>!sources.some(s=>s.url===row.url))
  if(sources.length||further.length){
    const section=fold('Sources',sources.length||further.length)
    links(section,sources)
    if(further.length){
      const extra=append(section,'details')
      append(extra,'summary','Further reading · '+further.length)
      links(extra,further)
    }
  }
  if(record.images.length){
    const section=fold('Photos',record.images.length)
    for(const photo of record.images){
      const a=append(section,'a',photo.label+' · '+photo.credit+' ↗')
      a.href=photo.url;a.target='_blank';a.rel='noopener'
      const image=new Image()
      image.alt=photo.label;image.loading='lazy';image.referrerPolicy='no-referrer'
      image.onerror=()=>image.remove()
      image.src=photo.thumbnail
      a.prepend(image)
    }
  }
  if(item.visionLeads?.length)links(fold('Unverified observations',item.visionLeads.length),item.visionLeads)
  return box
}
function show(data,imported=false){
  clearTimeout(poll)
  last=data
  const {phase,items}=data,ready=phase==='ready',done=phase==='done'
  const leads=items.every(i=>i.lead)
  el('aiMap').hidden=true
  el('aiSaveReport').hidden=!done
  el('aiReset').textContent=imported?'Back':'Edit selection'
  el('aiReset').onclick=()=>panel(provider?'aiSetup':'aiConnect')
  panel('aiReview')
  const cards=el('aiCards')
  cards.replaceChildren()
  if(!busy(phase))cards.scrollTop=0
  const count=items.reduce((sum,s)=>sum+(s.claims||0),0)
  const {found,readable}=papers(items)
  const other=new Set(items.flatMap(i=>[...(i.leads||[]),...i.sources])
    .filter(s=>s.url&&['dataset','archive','report','book','reference','check location'].includes(s.kind)).map(s=>s.url)).size
  const partial=items.some(i=>i.unavailable?.length||i.failed&&i.planned_calls===undefined)
  const summary=!found&&partial?'Paper search incomplete':found+(found===1?' paper':' papers')+' found'
  const size=n=>n+(n===1?' site':' sites')
  const total=size(items.length)
  const processing=items.filter(i=>!i.skipped&&!i.failed).length
  el('aiProgress').textContent=({searching:'Finding papers…',ready:total+' · '+summary,running:'Researching '+size(processing)+'…',
    done:total+(leads?'':' · '+count+(count===1?' claim':' claims')+' added'),
    cancelled:'Research stopped',empty:total+' · '+summary,stopping:'Stopping…'})[phase]
  if((ready||phase==='empty')&&found){
    const links=found-readable
    append(cards,'p',readable+' with text or abstracts'+(links?' · '+links+(links===1?' link only':' links only'):''))
  }
  if(ready||phase==='empty'){
    if(other)append(cards,'p',other+(other===1?' other record':' other records'))
    if(!found&&!ready)append(cards,'p',partial?'Some sources were unavailable. Try again or select other sites.':
      'No matching papers for these sites. Try another group or a broader area.')
    if(!ready&&found&&!readable)append(cards,'p','Only citations are available. AI needs readable text or photos.')
    if(ready&&!readable)append(cards,'p','AI can use the available site records.')
  }
  if(data.topic)append(cards,'p',data.topic,'aiTopic')
  const boxes=items.map(item=>card(cards,item,done))
  const run=el('aiRun'),limit=el('aiLimit')
  function scope(){
    const selected=items.flatMap((item,i)=>picks.has(item.lead||item.site)?[i]:[])
    const indices=selected.filter(i=>!items[i].failed)
    const available=selected.length?indices.map(i=>items[i]):items.filter(item=>!item.failed)
    const n=available.reduce((sum,s)=>sum+(s.planned_calls||0),0)
    const hosts=[...new Set(Object.values(data.models||{}).map(m=>m.host))].join(', ')
    run.disabled=!available.length
    const all=!selected.length&&available.length===items.length
    run.textContent='Process with AI'+(items.length>1?' · '+(all?'All ':'')+size(available.length):'')
    limit.textContent=!available.length?'Clear the selection or choose an available site.':
      'Up to '+n+' model '+(n===1?'call':'calls')+(provider==='chatgpt'?' using '+data.models.text.model+' on your ChatGPT plan or credits.':(hosts?' to '+hosts:'')+'. Charges may apply.')
    run.onclick=run.disabled?null:()=>act('run',{id:data.id,indices})
  }
  if(ready){
    if(items.length>1)items.forEach((item,i)=>{
      if(!item.failed||picks.has(item.lead||item.site))choice(boxes[i].querySelector('strong'),item,scope)
    })
    scope()
  }else limit.textContent=busy(phase)?'Research continues if you close this panel.':''
  limit.hidden=!limit.textContent
  run.hidden=!ready
  if(done||phase==='empty'||ready&&leads){
    mapResults(items,boxes)
    if(done&&leads&&!el('aiMap').hidden)el('aiMap').click()
  }else if(ready||busy(phase)){
    highlightSites(items.map(i=>i.site),area?.job===last.id?area?.outline:undefined,items.filter(i=>i.lead&&located(i)))
  }
  el('aiReset').hidden=busy(phase)
  el('aiCancel').hidden=!busy(phase)||phase==='stopping'
  el('aiError').textContent=data.warning||''
  if(desk.open&&busy(phase))poll=setTimeout(()=>act('status'),1000)
}
async function act(action,options={}){
  clearTimeout(poll)
  el('aiError').textContent=''
  const buttons=['aiPreview','aiCancel'].map(el)
  if(action==='run')buttons.push(el('aiRun'),...document.querySelectorAll('#aiCards .aiPick input'))
  buttons.forEach(b=>b.disabled=true)
  try{
    const data=await request(action,options)
    if(!desk.open)return
    if(action==='preview'&&area)area.job=data.id
    if(data.items)show(data)
    else panel('aiSetup')
  }catch(e){
    if(e.message==='Connect AI to continue.')panel('aiConnect')
    el('aiError').textContent=e.message
  }
  finally{buttons.forEach(b=>b.disabled=false);el('aiPreview').disabled=!canPreview()}
}
async function connected(data){
  if(data.session){
    session=data.session
    sessionStorage.setItem('researchSession',session)
  }
  el('aiKey').value=''
  el('aiKeys').open=false
  provider=data.provider
  const picker=el('aiModel')
  picker.replaceChildren(...(data.models||[]).map(m=>new Option(m.label,m.id,false,m.id===data.selected)))
  picker.hidden=!data.models?.length
  el('aiPlan').hidden=provider!=='chatgpt'||!!localStorage.getItem('chatgptPlanNotice')
  el('aiAccount').title='Disconnect '+({chatgpt:'ChatGPT',openai:'OpenAI',openrouter:'OpenRouter',server:'server models'})[data.provider]
  const status=await request('status')
  if(!desk.open)return
  last=status
  if(busy(status.phase))show(status)
  else{
    panel('aiSetup')
    if(nearby){
      const scope=nearby
      nearby=null
      await discover(scope)
    }
  }
}
async function connection(){
  const data=await request('connection')
  if(data.provider)return connected(data)
  provider=null
  session=null
  sessionStorage.removeItem('researchSession')
  const accounts=el('aiAccounts')
  accounts.hidden=!data.accounts?.length
  accounts.replaceChildren(...(data.accounts||[]).map(a=>new Option(a.label,a.id)),new Option('Add a ChatGPT account',''))
  el('aiServer').hidden=!data.configured
  if(data.configured)el('aiServer').title=Object.values(data.configured).map(m=>m.model+' · '+m.host).join('\n')
  panel('aiConnect')
}
function bindConnection(){
  function button(id,action){
    const node=el(id)
    node.onclick=async()=>{
      el('aiError').textContent=''
      const buttons=desk.querySelectorAll('#aiConnect button,#aiAccount')
      buttons.forEach(b=>b.disabled=true)
      try{await action()}
      catch(e){el('aiError').textContent=e.message}
      finally{buttons.forEach(b=>b.disabled=false)}
    }
  }
  button('aiServer',async()=>connected(await request('connect',{provider:'server'})))
  button('aiSaveKey',async()=>{
    const key=el('aiKey').value.trim()
    el('aiKey').value=''
    await connected(await request('connect',{provider:el('aiProvider').value,key,
      model:el('aiTextModel').value.trim(),vision:el('aiVisionModel').value.trim()}))
  })
  el('aiProvider').onchange=()=>{
    el('aiKey').value=el('aiTextModel').value=el('aiVisionModel').value=''
    el('aiTextModel').placeholder=(el('aiProvider').value==='openai'?'':'openai/')+'gpt-5.4-mini'
  }
  el('aiPlan').querySelector('button').onclick=()=>{
    localStorage.setItem('chatgptPlanNotice','1')
    el('aiPlan').hidden=true
  }
  button('aiAccount',async()=>{
    try{await request('disconnect')}
    finally{
      session=null
      last=null
      await connection()
    }
  })
  button('aiSignIn',()=>signIn('openrouter','OpenRouter'))
  button('aiChatGPT',()=>signIn('chatgpt','ChatGPT'))
  async function signIn(provider,name){
    const tab=window.open('about:blank','_blank')
    if(!tab)throw Error('Allow the sign-in tab and try again.')
    tab.opener=null
    const seq=version
    const {ticket,url}=await request('authorize',{provider,account:el('aiAccounts').value}).catch(error=>{tab.close();throw error})
    if(!desk.open||seq!==version){tab.close();return}
    tab.location.replace(url)
    el('aiError').textContent='Complete sign-in in the '+name+' tab.'
    while(desk.open&&seq===version){
      await new Promise(resolve=>setTimeout(resolve,1500))
      if(!desk.open||seq!==version)return
      const result=await request('finish',{ticket})
      if(!result.waiting){
        tab.close()
        await connected(result)
        return
      }
      // A provider can isolate its tab with COOP. Only the server knows whether it returned.
      if(tab.closed&&provider==='openrouter')throw Error('Sign-in cancelled.')
    }
  }
}
export function setupAI(catalogue,selected,icon,storage){
  personalSites=storage
  const ask=append(document.querySelector('nav'),'button','AI')
  ask.id='askAI'
  ask.setAttribute('aria-haspopup','dialog')
  ask.setAttribute('aria-expanded','false')
  ask.insertAdjacentHTML('afterbegin',icon)
  ask.onclick=()=>desk.open?desk.close():open()
  bindConnection()
  bindMap(catalogue)
  el('detail').addEventListener('click',event=>{
    if(event.target.closest('#askHere'))open()
  })
  document.addEventListener('researcharea',e=>open(e.detail))
  async function open(scope){
    picks.clear()
    nearby=scope&&{centre:camera().slice(0,2),radius:150,...scope}
    area=null
    offset=0
    const {site,place}=scope?{}:selected()
    const record=el('areaSelect').selectedOptions[0]?.dataset.record
    const target=site?.name||(!scope&&catalogue.find(s=>s.name===record)?.name)
    selection.clear()
    if(target)selection.add(target)
    focusPlace=place?.name||''
    question.value=focusPlace
    panel('connecting')
    desk.show()
    ask.setAttribute('aria-expanded','true')
    try{await connection()}
    catch(e){panel('aiConnect');el('aiError').textContent=e.message}
  }
  desk.querySelector('.close').onclick=()=>desk.close()
  desk.onclose=()=>{
    ++version
    area=null
    clearTimeout(poll)
    drawing(false)
    highlightSites([])
    el('aiKey').value=''
    ask.setAttribute('aria-expanded','false')
  }
  el('aiPreview').onclick=()=>{
    if(area)area.interacted=true
    act('preview',{targets:batch().filter(s=>!s.unnamed).map(({site,lead})=>lead?{lead}:{site}),topic:question.value.trim(),model:el('aiModel').value||undefined})
  }
  el('aiCancel').onclick=()=>act('cancel',{id:last.id})
  reportFiles()
  el('aiPrevious').onclick=()=>show(last)
}
