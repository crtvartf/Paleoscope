import {camera,highlightSites,researchBox} from './globe.js?v=2'
import {citation} from './notebook.js'

const el=id=>document.getElementById(id)
const desk=el('aiDesk')
const busy=phase=>['searching','running','stopping'].includes(phase)
const selection=new Set()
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
  el('aiError').textContent=''
  el('aiPrevious').hidden=!last?.items
  if(id==='aiSetup')update()
  else highlightSites([],id==='aiReview'&&area?.job===last?.id?area?.outline:undefined)
}
const batchSize=5
let area,offset=0,nearby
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
    rows.forEach((s,i)=>{
      const row=append(names,'div','','aiCandidate')
      append(row,'strong',(i+1)+'  '+s.site)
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
  highlightSites(area?.external?[]:selection,area?.outline,area?.external?rows:[])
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
    selectSites(sites(pin),true)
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
function card(section,item){
  const box=append(section,'article')
  append(box,'strong',item.site)
  if(item.references){
    append(box,'em','Candidate · '+item.kind)
    list('Map records',item.references.map(r=>({...r,title:r.title+' · '+r.url.split('/').pop()})))
  }else if(item.lead)append(box,'em','Unverified sample · '+item.country+' · '+item.lab)
  if(item.status!=='Ready')append(box,'div',item.status,'aiStatus')
  if(item.claims!==undefined){
    const parts=[item.lead?(item.findings?.length?'Private report':'No verified findings'):item.claims+(item.claims===1?' claim':' claims')]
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
      const note=[row.origin,row.kind,row.locator,row.credit].filter(Boolean).join(' · ')
      if(note)append(details,'em',note)
      for(const observation of row.visible||[])append(details,'p',observation)
    }
  }
  list('Findings to verify',item.findings)
  list('Sources',item.sources)
  list('Photos',item.photos)
  list('Unverified observations',item.visionLeads)
  list('Further reading',item.leads)
  const misses=item.unavailable?.filter(name=>!item.indexes?.[name])
  if(misses?.length)append(box,'em','Unavailable · '+misses.join(', '))
  if(item.failedCalls)append(box,'em','Failed text requests · '+item.failedCalls)
  if(item.unassessed)append(box,'em','Photos skipped · '+item.unassessed)
  if(item.path)append(box,'em','Saved privately · '+item.path)
}
function show(data){
  clearTimeout(poll)
  last=data
  const {phase,items}=data,ready=phase==='ready'
  panel('aiReview')
  const cards=el('aiCards')
  cards.replaceChildren()
  const n=items.reduce((sum,s)=>sum+(s.planned_calls||0),0)
  const count=items.reduce((sum,s)=>sum+(s.claims||0),0)
  const {found,readable}=papers(items)
  const other=new Set(items.flatMap(i=>[...(i.leads||[]),...i.sources])
    .filter(s=>s.url&&['dataset','archive','report','book','reference','check location'].includes(s.kind)).map(s=>s.url)).size
  const partial=items.some(i=>i.unavailable?.length||i.failed&&i.planned_calls===undefined)
  const summary=!found&&partial?'Paper search incomplete':found+(found===1?' paper':' papers')+' found'
  el('aiProgress').textContent=({searching:'Finding papers…',ready:summary,running:'Researching…',
    done:items.some(s=>s.failedCalls||s.failed&&s.planned_calls)?'Analysis incomplete':
      items.every(s=>s.lead)?'Lead research complete':count+(count===1?' claim':' claims')+' added',cancelled:'Research stopped',empty:summary,stopping:'Stopping…'})[phase]
  if((ready||phase==='empty')&&found){
    const links=found-readable
    append(cards,'p',readable+' with text or abstracts'+(links?' · '+links+(links===1?' link only':' links only'):''))
  }
  if(ready||phase==='empty'){
    if(other)append(cards,'p',other+(other===1?' other record':' other records'))
    if(!found)append(cards,'p',partial?'Some sources were unavailable. Try again or select other sites.':
      'No matching papers for these sites. Try another group or a broader area.')
    if(!ready&&found&&!readable)append(cards,'p','Only citations are available. AI needs readable text or photos.')
    if(ready&&!readable)append(cards,'p','AI can review the other sources or photos listed below.')
  }
  const coverage=new Map()
  for(const item of items){
    for(const [name,state] of Object.entries(item.indexes||{})){
      if(!coverage.has(name))coverage.set(name,new Set())
      coverage.get(name).add(state)
    }
  }
  if(coverage.size){
    const details=append(cards,'details')
    const limited=[...coverage.values()].some(states=>states.has('rate limited')||states.has('unavailable')||states.has('timed out'))
    append(details,'summary','Research indexes · '+coverage.size+(limited?' · partial':''))
    for(const [name,states] of coverage)append(details,'p',name+' · '+[...states].join(', '))
  }
  if(data.topic)append(cards,'p',data.topic)
  for(const item of items)card(cards,item)
  const roles=Object.entries(data.models||{})
  if(roles.length){
    const details=append(cards,'details')
    append(details,'summary','Models')
    for(const [role,m] of roles)append(details,'p',(role==='text'?'Text':'Photos')+' · '+m.model+' · '+m.host)
  }
  const hosts=[...new Set(roles.map(([,m])=>m.host))].join(', ')
  el('aiLimit').textContent=ready?'About '+n+' model '+(n===1?'call':'calls')+(provider==='chatgpt'?' using your ChatGPT plan or credits.':(hosts?' to '+hosts:'')+'. Charges may apply.'):
    busy(phase)?'Research continues if you close this panel.':phase==='done'?'Private · Check citations before sharing.':''
  el('aiRun').hidden=!ready
  el('aiReset').hidden=busy(phase)
  el('aiCancel').hidden=!busy(phase)||phase==='stopping'
  el('aiError').textContent=data.warning||''
  if(desk.open&&busy(phase))poll=setTimeout(()=>act('status'),1000)
}
async function act(action,options={}){
  clearTimeout(poll)
  el('aiError').textContent=''
  const buttons=['aiRun','aiPreview','aiCancel'].map(el)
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
export function setupAI(catalogue,selected,icon){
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
    panel(session?'connecting':'aiConnect')
    desk.show()
    ask.setAttribute('aria-expanded','true')
    try{await connection()}
    catch(e){el('aiError').textContent=e.message}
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
  el('aiRun').onclick=()=>act('run',{id:last.id})
  el('aiCancel').onclick=()=>act('cancel',{id:last.id})
  el('aiReset').onclick=()=>panel('aiSetup')
  el('aiPrevious').onclick=()=>show(last)
}
