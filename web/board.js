import {citation} from './notebook.js'
import {catalogueClaims,publishedClaims,journal,removeCard} from './claims.js'

const el=id=>document.getElementById(id)
const board=el('board'),surface=el('surface'),world=el('world'),editor=el('claimEdit')
const papers=el('papers'),edges=el('edges'),clusters=el('clusters'),list=el('claimList')
const text=el('claimText'),url=el('claimURL')
const uid=()=>crypto.randomUUID()
const width=232,height=154
function add(parent,tag,content='',cls=''){
  const node=document.createElement(tag)
  node.className=cls
  node.textContent=content
  parent.append(node)
  return node
}
function action(parent,label,title,handler,cls){
  const button=add(parent,'button',label,cls)
  button.title=button.ariaLabel=title
  button.onclick=handler
  return button
}
function source(host,url){
  const link=citation(url)
  if(!link)return
  const a=add(host,'a',link.hostname.replace(/^www\./,'')+' ↗')
  a.href=link.href;a.target='_blank';a.rel='noopener';a.title=link.href
}
function box(nodes){
  const x=Math.min(...nodes.map(n=>n.x)),y=Math.min(...nodes.map(n=>n.y))
  return {x,y,w:Math.max(...nodes.map(n=>n.x))+width-x,h:Math.max(...nodes.map(n=>n.y))+height-y}
}
function move(el,x,y){
  el.style.transform='translate('+x+'px,'+y+'px)'
}
const same=(card,item)=>item.id?card.claim===item.id:
  !card.claim&&!card.note&&item.text===card.text&&card.url===item.url&&card.label===item.label

export function openBoard(site){
  const controller=new AbortController()
  const {signal}=controller
  let log,mode='',picked=new Set(),drag,visible=20
  let tx=0,ty=0,zoom=1
  const entries=catalogueClaims(site)
  const status=el('boardSaved')
  const hint=el('boardHint')
  const search=el('claimSearch')
  const small=()=>innerWidth<=740
  function sidebar(open){
    el('claimShelf').hidden=!open
    el('toggleClaims').setAttribute('aria-expanded',open)
  }
  function report(message,error=false){
    status.textContent=message
    status.classList.toggle('error',error)
  }
  function tool(next=''){
    mode=next;picked.clear()
    board.dataset.tool=mode
    el('linkCards').setAttribute('aria-pressed',mode==='connect')
    el('groupCards').setAttribute('aria-pressed',mode==='group')
    el('groupCards').textContent=mode==='group'?'Finish group':'Group'
    hint.textContent=mode==='connect'?'Pick two cards to connect':mode==='group'?'Choose cards, then finish the group':'Drag to pan · Double-click to write'
    for(const node of papers.children)node.classList.remove('picked')
  }
  function update(edit){
    if(drag||!log)return false
    try{
      if(typeof edit==='number')log.go(edit)
      else log.change(edit)
    }catch(error){
      report(error.name==='QuotaExceededError'?'Storage full · change not saved':error.message,true)
      return false
    }
    report('Saved on this device')
    tool();draw();showList()
    return true
  }
  function transform(){
    world.style.transform='translate('+tx+'px,'+ty+'px) scale('+zoom+')'
    surface.style.backgroundPosition=tx+'px '+ty+'px'
    surface.style.backgroundSize=24*zoom+'px '+24*zoom+'px'
  }
  function center(x,y){
    tx=surface.clientWidth/2-x*zoom
    ty=surface.clientHeight/2-y*zoom
    transform()
  }
  function fit(){
    if(!log?.value.nodes.length){zoom=1;center(0,0);return}
    const b=box(log.value.nodes)
    zoom=Math.min(1.15,(surface.clientWidth-48)/b.w,(surface.clientHeight-70)/b.h)
    zoom=Math.max(.05,zoom)
    center(b.x+b.w/2,b.y+b.h/2)
  }
  function scale(factor,x=surface.clientWidth/2,y=surface.clientHeight/2){
    const value=Math.min(2.5,Math.max(.05,zoom*factor))
    tx=x-(x-tx)*value/zoom;ty=y-(y-ty)*value/zoom
    zoom=value;transform()
  }
  function point(e){
    const r=surface.getBoundingClientRect()
    return {x:(e.clientX-r.left-tx)/zoom,y:(e.clientY-r.top-ty)/zoom}
  }
  function insert(item,where){
    const nodes=log.value.nodes
    if(!where){
      const placed=nodes.find(n=>same(n,item))
      if(placed){if(small())sidebar(false);zoom=1;center(placed.x+width/2,placed.y+height/2);return}
    }
    let x=(surface.clientWidth/2-tx)/zoom-width/2,y=(surface.clientHeight/2-ty)/zoom-height/2
    if(where){x=where.x;y=where.y}
    else if(nodes.length){
      const anchor=nodes[0],columns=small()?1:3
      let i=0
      do{
        x=anchor.x+(i%columns)*(width+144)
        y=anchor.y+Math.floor(i/columns)*(height+70)
        i++
      }while(nodes.some(n=>Math.abs(n.x-x)<width+12&&Math.abs(n.y-y)<height+12))
    }
    const ok=update(data=>{
      if(item.id&&!data.claims.some(c=>c.id===item.id))data.claims.unshift(item)
      data.nodes.push({...item,id:uid(),claim:item.id,x,y})
    })
    if(ok){
      if(small())sidebar(false)
      if(!where&&nodes.length<(small()?3:6))fit()
      else{zoom=Math.max(.85,zoom);center(x+width/2,y+height/2)}
    }
    return ok
  }
  function showList(){
    const q=search.value.trim().toLowerCase()
    const rows=[...log.value.claims,...entries].filter(item=>[item.text,item.label,item.url].join(' ').toLowerCase().includes(q))
    el('claimCount').textContent=rows.length
    list.replaceChildren()
    for(const item of rows.slice(0,visible)){
      const row=add(list,'article')
      add(row,'small',item.label)
      add(row,'p',item.text)
      const footer=add(row,'div')
      source(footer,item.url)
      if(item.id)action(footer,'Edit','Edit claim',()=>edit('claim',item))
      const placed=log.value.nodes.some(n=>same(n,item))
      action(footer,placed?'Locate':'+ Board',placed?'Locate on board':'Place on board',()=>insert(item),'placeClaim')
    }
    if(!rows.length)add(list,'p','No matching claims.')
    if(rows.length>visible)action(list,'More claims','Show more claims',()=>{visible+=20;showList()})
  }
  function edit(kind,item,where){
    tool()
    const note=kind==='note'
    el('claimHeading').textContent=(item?'Edit ':'New ')+(note?'note':'claim')
    text.value=item?.text||''
    url.value=item?.url||''
    text.setCustomValidity('');url.setCustomValidity('')
    el('urlLabel').hidden=note
    el('editHint').textContent=note?'On this board only.':'Personal claim · Unreviewed. A source can be added later.'
    el('deleteClaim').hidden=!item
    el('saveClaim').textContent=item?'Save':'Add to board'
    el('deleteClaim').onclick=()=>{
      if(!confirm(note?'Delete this note and its connections?':'Delete this personal claim, card and connections?'))return
      if(update(data=>{
        if(note)removeCard(data,item.id)
        else{
          data.claims=data.claims.filter(c=>c.id!==item.id)
          for(const node of data.nodes)if(node.claim===item.id)removeCard(data,node.id)
        }
      }))editor.close()
      else el('editHint').textContent=status.textContent
    }
    el('claimForm').onsubmit=e=>{
      e.preventDefault()
      const fields={text:text.value.trim(),url:note?'':url.value.trim(),label:note?'Note':'Personal · Unreviewed'}
      if(!fields.text){text.setCustomValidity('Write something first.');text.reportValidity();return}
      if(fields.url&&!citation(fields.url)){url.setCustomValidity('Use a public HTTPS source.');url.reportValidity();return}
      const ok=item?update(data=>{
        for(const row of [...data.claims,...data.nodes])if(row.id===item.id||row.claim===item.id)Object.assign(row,fields)
      }):insert({...fields,note,id:note?undefined:uid()},where)
      if(ok)editor.close()
      else el('editHint').textContent=status.textContent
    }
    editor.showModal()
  }
  function pick(id){
    if(!mode)return
    if(picked.has(id))picked.delete(id)
    else picked.add(id)
    for(const card of papers.children)card.classList.toggle('picked',picked.has(card.dataset.id))
    if(mode==='connect'&&picked.size===2){
      const [a,b]=picked
      if(log.value.edges.some(edge=>[edge.a,edge.b].every(k=>picked.has(k)))){
        tool();hint.textContent='Already connected · click the link to change it';return
      }
      update(data=>data.edges.push({a,b,type:'Related'}))
    }
  }
  function group(){
    if(mode!=='group'){tool('group');return}
    if(picked.size<2){tool();return}
    const id=uid()
    update(data=>{
      for(const n of data.nodes)if(picked.has(n.id))n.group=id
      for(const n of data.nodes)if(n.group&&!data.nodes.some(m=>m!==n&&n.group===m.group))delete n.group
    })
  }
  function positionLink(path,label,a,b){
    path.setAttribute('d','M'+(a.x+width/2)+' '+(a.y+height/2)+' L'+(b.x+width/2)+' '+(b.y+height/2))
    label.style.left=(a.x+b.x+width)/2+'px'
    label.style.top=(a.y+b.y+height)/2+'px'
    label.style.setProperty('--direction',Math.atan2(b.y-a.y,b.x-a.x)+'rad')
  }
  function draw(){
    const {nodes,edges:links,claims}=log.value
    el('undoBoard').disabled=!log.canUndo
    el('redoBoard').disabled=!log.canRedo
    el('boardEmpty').hidden=!!nodes.length
    papers.replaceChildren();clusters.replaceChildren();edges.replaceChildren()
    const byId=new Map(nodes.map(n=>[n.id,n]))
    const groups=new Map()
    for(const n of nodes){
      if(n.group){
        if(!groups.has(n.group))groups.set(n.group,[])
        groups.get(n.group).push(n)
      }
      const card=add(papers,'article','','paper')
      card.dataset.id=n.id
      card.tabIndex=0
      card.classList.toggle('writing',!!n.note)
      const head=add(card,'div')
      add(head,'small',n.label).title=n.label
      const writable=n.note||n.claim
      if(writable){
        const open=()=>edit(n.note?'note':'claim',n.note?n:claims.find(c=>c.id===n.claim))
        action(head,'✎','Edit text',open)
        card.ondblclick=e=>{if(!mode&&!e.target.closest('button,a'))open()}
      }
      action(head,'×','Remove from board',()=>update(data=>removeCard(data,n.id)))
      const body=add(card,'p',n.text)
      body.title=n.text
      source(card,n.url)
      card.onkeydown=e=>{
        if(e.target!==card)return
        if(e.key==='Enter'||e.key===' '){e.preventDefault();pick(n.id)}
        if(e.key==='Delete'||e.key==='Backspace'){e.preventDefault();update(data=>removeCard(data,n.id))}
      }
      move(card,n.x,n.y)
    }
    for(const [id,members] of groups){
      const b=box(members)
      const frame=add(clusters,'div','','clusterBox')
      frame.dataset.group=id
      frame.style.width=b.w+32+'px';frame.style.height=b.h+49+'px'
      move(frame,b.x-16,b.y-33)
      add(frame,'span','Group · '+members.length)
      action(frame,'Ungroup','Ungroup cards',()=>update(d=>{for(const n of d.nodes)if(n.group===id)delete n.group}))
    }
    for(const [i,link] of links.entries()){
      const a=byId.get(link.a),b=byId.get(link.b)
      const path=document.createElementNS(edges.namespaceURI,'path')
      edges.append(path)
      const label=add(clusters,'div','','edgeLabel')
      if(link.type!=='Related'){
        add(label,'span','➜').title='From first to second card'
        label.title=a.text.slice(0,70)+' → '+b.text.slice(0,70)
      }
      const select=add(label,'select')
      select.ariaLabel='Relationship'
      for(const name of ['Related','Supports','Challenges'])select.add(new Option(name,name))
      select.value=link.type
      select.onchange=()=>update(d=>d.edges[i].type=select.value)
      action(label,'×','Disconnect',()=>update(d=>d.edges.splice(i,1)))
      positionLink(path,label,a,b)
    }
  }
  function pointerDown(e){
    if(e.button!==0||drag||e.target.closest('button,a,select'))return
    const node=e.target.closest('.paper'),group=e.target.closest('.clusterBox')
    if(mode&&node){pick(node.dataset.id);return}
    const card=log.value.nodes.find(n=>n.id===node?.dataset.id)
    const groupId=group?.dataset.group||card?.group
    const members=log.value.nodes.filter(n=>groupId?n.group===groupId:n===card)
    const ids=new Set(members.map(n=>n.id))
    const cards=[...papers.children].filter(c=>ids.has(c.dataset.id))
    const frame=groupId&&[...clusters.children].find(c=>c.dataset.group===groupId)
    const byId=new Map(log.value.nodes.map(n=>[n.id,n]))
    const labels=clusters.querySelectorAll('.edgeLabel')
    const links=[]
    log.value.edges.forEach(({a,b},i)=>{
      if(ids.has(a)||ids.has(b))links.push([edges.children[i],labels[i],byId.get(a),byId.get(b)])
    })
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,tx,ty,members,ids,cards,links,frame,dx:0,dy:0}
    surface.setPointerCapture(e.pointerId)
  }
  function pointerMove(e){
    if(!drag||drag.id!==e.pointerId)return
    drag.dx=e.clientX-drag.x;drag.dy=e.clientY-drag.y
    if(!drag.members.length){
      tx=drag.tx+drag.dx;ty=drag.ty+drag.dy;transform()
    }else{
      dragLayout(drag,drag.dx/zoom,drag.dy/zoom)
    }
  }
  function dragLayout({members,ids,cards,frame,links},dx,dy){
    const offset=n=>ids.has(n.id)?{x:n.x+dx,y:n.y+dy}:n
    members.forEach((n,i)=>move(cards[i],n.x+dx,n.y+dy))
    if(frame){
      const b=box(members)
      move(frame,b.x-16+dx,b.y-33+dy)
    }
    for(const [path,label,a,b] of links)positionLink(path,label,offset(a),offset(b))
  }
  function pointerEnd(e){
    if(!drag||drag.id!==e.pointerId)return
    const current=drag,{dx,dy,members}=drag
    drag=null
    if(!members.length)return
    if(e.type==='pointerup'&&Math.hypot(dx,dy)>3&&update(data=>{
      for(const n of data.nodes)if(current.ids.has(n.id)){
        n.x+=dx/zoom;n.y+=dy/zoom
      }
    }))return
    dragLayout(current,0,0)
  }
  board.onclose=()=>{
    controller.abort()
    board.onclose=null
    el('claimForm').onsubmit=el('deleteClaim').onclick=null
    for(const n of [list,papers,clusters,edges])n.replaceChildren()
  }
  function on(node,type,callback){node.addEventListener(type,callback,{signal})}
  function click(id,callback){on(el(id),'click',callback)}
  click('leaveBoard',()=>board.close())
  search.value=''
  el('boardName').textContent=site.name
  report('This browser only')
  board.showModal()
  sidebar(true)
  tool()
  try{log=journal(site)}
  catch{
    report('Cannot load this board. Saved data preserved.',true)
    add(list,'p','Browser storage is unavailable or the board data is invalid.')
    return
  }
  on(search,'input',()=>{visible=20;showList()})
  click('toggleClaims',()=>{sidebar(el('claimShelf').hidden);fit()})
  click('newClaim',()=>edit('claim'))
  click('addNote',()=>edit('note'))
  click('linkCards',()=>tool(mode==='connect'?'':'connect'))
  click('groupCards',group)
  click('undoBoard',()=>update(-1))
  click('redoBoard',()=>update(1))
  click('fitBoard',fit)
  click('largerBoard',()=>scale(1.2))
  click('smallerBoard',()=>scale(1/1.2))
  on(surface,'wheel',e=>{
    if(e.target.closest('.paper p')&&e.target.scrollHeight>e.target.clientHeight)return
    e.preventDefault()
    if(drag)return
    const r=surface.getBoundingClientRect()
    scale(e.deltaY>0?.88:1/.88,e.clientX-r.left,e.clientY-r.top)
  })
  on(surface,'pointerdown',pointerDown)
  on(surface,'pointermove',pointerMove)
  for(const name of ['pointerup','pointercancel','lostpointercapture'])on(surface,name,pointerEnd)
  on(surface,'dblclick',e=>{
    if(!e.target.closest('.paper,.clusterBox,.edgeLabel'))edit('note',null,point(e))
  })
  on(board,'cancel',e=>{if(mode){e.preventDefault();tool()}})
  on(window,'keydown',e=>{
    if(!log||!board.open||editor.open||e.target.closest('input,textarea,select'))return
    if(e.key==='n'&&!e.ctrlKey&&!e.metaKey&&!e.altKey){e.preventDefault();edit('note');return}
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){
      e.preventDefault()
      const delta=e.shiftKey?1:-1
      if(delta>0?log.canRedo:log.canUndo)update(delta)
    }
  })
  on(window,'resize',()=>{if(!drag)fit()})
  showList();draw();fit()
  publishedClaims(site,signal,items=>{entries.push(...items);showList()})
    .catch(()=>{if(!signal.aborted)hint.textContent='Some library claims could not load.'})
}

text.oninput=()=>text.setCustomValidity('')
url.oninput=()=>url.setCustomValidity('')
el('cancelClaim').onclick=editor.querySelector('.close').onclick=()=>editor.close()
