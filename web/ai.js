import {highlightSites} from './globe.js?v=2'
import {citation} from './notebook.js'

const el=id=>document.getElementById(id)
const desk=el('aiDesk')
const busy=phase=>['searching','running','stopping'].includes(phase)
const selection=new Set()
const draw=el('aiDraw'),question=el('aiQuestion')
let last,poll,version=0,session=sessionStorage.getItem('researchSession'),drag,focusPlace=''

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
  else highlightSites([])
}
function update(){
  const host=el('aiTargets')
  host.replaceChildren()
  for(const name of selection){
    const chip=append(host,'button',name+' ×')
    chip.setAttribute('aria-label','Remove '+name)
    chip.onclick=()=>selectSites([name],true)
  }
  el('aiPreview').disabled=!selection.size
  el('aiPrompt').textContent=selection.size?selection.size+' of 5 sites selected':'Click sites on the map'
  highlightSites(selection)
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
  if(next.size>5){
    error.textContent=next.size+' sites. Select up to five at a time. Zoom in or draw a smaller area.'
    return
  }
  error.textContent=''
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
    el('aiPrompt').textContent='Drag around sites'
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
    const {left,top,width,height}=rectangle(e)
    const found=new Set()
    for(const pin of el('pins').querySelectorAll('.pin:not([hidden])')){
      const box=pin.getBoundingClientRect()
      const x=box.left+box.width/2,y=box.top+box.height/2
      if(box.width&&x>=left&&x<=left+width&&y>=top&&y<=top+height){
        for(const name of sites(pin))found.add(name)
      }
    }
    drawing(false)
    selectSites([...found])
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
  if(item.status!=='Ready')append(box,'div',item.status,'aiStatus')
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
  panel('aiReview')
  const cards=el('aiCards')
  cards.replaceChildren()
  const n=items.reduce((sum,s)=>sum+(s.planned_calls||0),0)
  const count=items.reduce((sum,s)=>sum+(s.claims||0),0)
  const {found,readable}=papers(items)
  const summary=found+(found===1?' paper':' papers')+' found'
  el('aiProgress').textContent=({searching:'Finding papers…',ready:summary,running:'Researching…',
    done:count+(count===1?' claim':' claims')+' added',cancelled:'Research stopped',empty:summary,stopping:'Stopping…'})[phase]
  if((ready||phase==='empty')&&found){
    const links=found-readable
    append(cards,'p',readable+' with text or abstracts'+(links?' · '+links+(links===1?' link only':' links only'):''))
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
  el('aiLimit').textContent=ready?'About '+n+' model '+(n===1?'call':'calls')+(hosts?' to '+hosts:'')+'. Charges may apply.':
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
    if(data.items)show(data)
    else panel('aiSetup')
  }catch(e){
    if(e.message==='Connect AI to continue.')panel('aiConnect')
    el('aiError').textContent=e.message
  }
  finally{buttons.forEach(b=>b.disabled=false);el('aiPreview').disabled=!selection.size}
}
async function connected(data){
  if(data.session){
    session=data.session
    sessionStorage.setItem('researchSession',session)
  }
  el('aiKey').value=''
  el('aiKeys').open=false
  el('aiAccount').title='Disconnect '+({openai:'OpenAI',openrouter:'OpenRouter',server:'server models'})[data.provider]
  const status=await request('status')
  if(!desk.open)return
  last=status
  if(busy(status.phase))show(status)
  else panel('aiSetup')
}
async function connection(){
  const data=await request('connection')
  if(data.provider)return connected(data)
  session=null
  sessionStorage.removeItem('researchSession')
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
  button('aiAccount',async()=>{
    await request('disconnect')
    session=null
    last=null
    await connection()
  })
  button('aiSignIn',async()=>{
    const tab=window.open('about:blank','_blank')
    if(!tab)throw Error('Allow the sign-in tab and try again.')
    tab.opener=null
    const seq=version
    const {ticket,url}=await request('authorize').catch(error=>{tab.close();throw error})
    if(!desk.open||seq!==version){tab.close();return}
    tab.location.replace(url)
    el('aiError').textContent='Complete sign-in in the OpenRouter tab.'
    while(desk.open&&seq===version){
      await new Promise(resolve=>setTimeout(resolve,1500))
      if(!desk.open||seq!==version)return
      const result=await request('finish',{ticket})
      if(!result.waiting){
        tab.close()
        await connected(result)
        return
      }
      if(tab.closed)throw Error('Sign-in cancelled.')
    }
  })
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
  document.addEventListener('researcharea',()=>open(true))
  async function open(area=false){
    const {site,place}=area?{}:selected()
    const record=el('areaSelect').selectedOptions[0]?.dataset.record
    const target=site?.name||(!area&&catalogue.find(s=>s.name===record)?.name)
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
    clearTimeout(poll)
    drawing(false)
    highlightSites([])
    el('aiKey').value=''
    ask.setAttribute('aria-expanded','false')
  }
  el('aiPreview').onclick=()=>act('preview',{targets:[...selection].map(site=>({site})),topic:question.value.trim(),offline:el('aiOffline').checked})
  el('aiRun').onclick=()=>act('run',{id:last.id})
  el('aiCancel').onclick=()=>act('cancel',{id:last.id})
  el('aiReset').onclick=()=>panel('aiSetup')
  el('aiPrevious').onclick=()=>show(last)
}
