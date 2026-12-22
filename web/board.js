import {glyph,names} from './glyphs.js'
import {citation} from './notebook.js'
import {advice,researchClaims,catalogueClaims,publishedClaims,journal,removeCard} from './claims.js'

const el=id=>document.getElementById(id)
const board=el('board'),surface=el('surface'),world=el('world'),editor=el('claimEdit')
const papers=el('papers'),edges=el('edges'),clusters=el('clusters'),list=el('claimList')
const text=el('claimText'),url=el('claimURL')
const uid=()=>crypto.randomUUID()
const noteInput=el('noteInput'),symbol=el('claimSymbol')
const width=52,height=52,noteWidth=234
const preview=el('claimPreview'),sources=el('boardSources')
const categories={
  claim:['Claim','M4 4h16v13H9l-5 4ZM8 9h8M8 13h5'],
  clock:['Chronology','M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 6v6l4 2'],
  video:['Video','M3 5h18v14H3ZM10 9l5 3-5 3Z']
}
for(const [key,[label]] of Object.entries(categories))symbol.add(new Option(label,key))
for(const key of Object.keys(names).sort((a,b)=>names[a].localeCompare(names[b])))symbol.add(new Option(names[key],key))
function badge(host,key){
  const icon=add(host,'span','','claimGlyph')
  if(Object.hasOwn(names,key)){
    icon.innerHTML=glyph(key)
    icon.title=names[key]
  }else{
    const [label,path]=Object.hasOwn(categories,key)?categories[key]:categories.claim
    icon.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="'+path+'"/></svg>'
    icon.title=label
  }
  icon.setAttribute('aria-label',icon.title)
  return icon
}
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
  const a=add(host,'a',link.hostname+link.pathname+link.search+' ↗')
  a.href=link.href;a.target='_blank';a.rel='noopener';a.title=link.href
}
function box(nodes){
  // Include captions in group frames and Fit, leaving ports anchored to the glyph.
  const x=Math.min(...nodes.map(n=>n.x-n.overhang)),y=Math.min(...nodes.map(n=>n.y-n.above))
  return {x,y,w:Math.max(...nodes.map(n=>n.x+n.w+n.overhang))-x,h:Math.max(...nodes.map(n=>n.y+n.h))-y}
}
function move(el,x,y){
  el.style.transform='translate('+x+'px,'+y+'px)'
}
const same=(card,item)=>item.id?card.claim===item.id:
  !card.claim&&!card.note&&item.text===card.text&&card.url===item.url&&card.label===item.label&&
    (!card.symbol||card.symbol===item.symbol)

// Personal claims retain their identity through edits. Catalogue snapshots keep their exact evidence.
const sourceKey=item=>item.claim||(item.label==='Personal · Unreviewed'?item.id:JSON.stringify([item.label,item.symbol,item.text,item.url]))
function titleOf(item){
  if(item.name)return item.name
  if(item.label==='Observation')return names[item.symbol]||'Observation'
  if(item.claim||item.label==='Personal · Unreviewed')return names[item.symbol]||item.text.slice(0,70)
  return item.label.replace(/^(Counterpoint|Chronology|Hypothesis|Later use|Personal hypothesis|Reviewed|Video) · /,'')
}

export function openBoard(site,linkFeature){
  const controller=new AbortController()
  const {signal}=controller
  let log,mode='',picked=new Set(),drag,visible=20
  let tx=0,ty=0,zoom=1,layout=[],writing,wire,transfer
  const entries=catalogueClaims(site)
  const filter=el('claimFilter')
  filter.hidden=true
  filter.replaceChildren()
  let drafts=[],pairs=[]
  const status=el('boardSaved')
  const hint=el('boardHint')
  const search=el('claimSearch')
  const small=()=>innerWidth<=740
  let pinned
  function hidePreview(){
    pinned=null
    preview.hidden=true
    preview.replaceChildren()
  }
  function citations(item){
    const key=sourceKey(item)
    const urls=[item.url,...(item.refs||[]).map(r=>r.url),...(log.value.sources||[]).filter(s=>s.key===key).map(s=>s.url)]
    return [...new Set(urls.map(url=>citation(url)?.href).filter(Boolean))]
  }
  function urlsForFeature(item){
    return item.url||log.value.sources?.find(x=>x.key===sourceKey(item))?.url||''
  }
  function sourceButton(host,item){
    const count=citations(item).length
    action(host,count?'Sources · '+count:'+ Source','View or add sources',()=>openSources(item),'sources')
  }
  function openSources(item){
    const key=sourceKey(item),form=el('appendForm'),field=el('boardSourceURL')
    const output=form.querySelector('output')
    el('boardSourceTitle').textContent=titleOf(item)
    el('sourceObservation').textContent=item.text
    const evidence=el('claimEvidence')
    evidence.replaceChildren()
    if(item.refs){
      add(evidence,'small',item.label)
      if(item.test)add(evidence,'p',item.test)
      for(const ref of item.refs){
        add(evidence,'strong',ref.title)
        add(evidence,'small',[ref.credit,ref.locator,'Claim '+ref.id].filter(Boolean).join(' · '))
        if(ref.datedObject)add(evidence,'p','Material under review · '+ref.datedObject)
        if(ref.context)add(evidence,'p',ref.context)
        add(evidence,'blockquote',ref.quote)
      }
    }
    function refresh(){
      el('boardSourceList').replaceChildren()
      for(const url of citations(item)){
        const row=add(el('boardSourceList'),'div')
        source(row,url)
        if(url!==citation(item.url)?.href&&!item.refs?.some(r=>citation(r.url)?.href===url))action(row,'×','Remove added source',()=>{
          if(update(d=>{d.sources=d.sources.filter(s=>s.key!==key||s.url!==url)}))refresh()
          else output.textContent=status.textContent
        })
      }
      field.value='';output.textContent=''
    }
    form.onsubmit=e=>{
      e.preventDefault()
      const link=citation(field.value.trim())
      if(!link){output.textContent='Use an HTTPS link without login details.';return}
      if(citations(item).includes(link.href)){output.textContent='Already attached.';return}
      if(update(data=>(data.sources??=[]).push({key,url:link.href})))refresh()
      else output.textContent=status.textContent
    }
    refresh()
    sources.showModal()
  }
  function inspect(card,n,keep){
    if(mode||wire||drag||writing||transfer||(!keep&&pinned))return
    const closing=pinned===n.id
    hidePreview()
    if(closing)return
    if(keep)pinned=n.id
    preview.hidden=false
    preview.classList.toggle('pinned',keep)
    add(preview,'h3',titleOf(n))
    if(n.claim||n.label.startsWith('Personal'))add(preview,'small','Personal · unreviewed')
    if(n.screen)add(preview,'small',n.label.split(' · ')[0])
    add(preview,'p',n.text)
    if(keep){
      const footer=add(preview,'div')
      sourceButton(footer,n)
      if(n.claim)action(footer,'Edit','Edit claim text',()=>edit(log.value.claims.find(c=>c.id===n.claim)))
      action(preview,'×','Close details',hidePreview,'close')
    }
    const rect=card.getBoundingClientRect(),area=surface.getBoundingClientRect()
    const above=rect.top-area.top-preview.offsetHeight-11
    const below=rect.bottom-area.top+11
    preview.style.top=Math.max(6,above>=60?above:Math.min(below,area.height-preview.offsetHeight-6))+'px'
    preview.style.left=Math.max(6,Math.min(area.width-preview.offsetWidth-6,rect.left-area.left+(rect.width-preview.offsetWidth)/2))+'px'
  }
  function sidebar(open){
    hidePreview()
    el('claimShelf').hidden=!open
    el('toggleClaims').setAttribute('aria-expanded',open)
  }
  function report(message,error=false){
    status.textContent=message
    status.classList.toggle('error',error)
  }
  function tool(next=''){
    hidePreview()
    mode=next;picked.clear()
    board.dataset.tool=mode
    el('linkCards').setAttribute('aria-pressed',mode==='connect')
    el('groupCards').setAttribute('aria-pressed',mode==='group')
    el('groupCards').querySelector('span').textContent=mode==='group'?'Finish':'Group'
    hint.textContent=mode==='connect'?'Pick two cards to connect':mode==='group'?'Choose cards, then finish the group':''
    selection()
  }
  function selection(){
    for(const node of papers.children)node.classList.toggle('picked',picked.has(node.dataset.id))
    el('removePicked').hidden=!picked.size||!!mode
  }
  function removePicked(){
    if(picked.size&&!mode)update(data=>{for(const id of picked)removeCard(data,id)})
  }
  function update(edit){
    if(drag||wire||!log)return false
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
    hidePreview()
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
    const b=box(layout)
    zoom=Math.min(1.15,(surface.clientWidth-48)/b.w,(surface.clientHeight-190)/b.h)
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
    const placed=!item.note&&layout.find(n=>same(n,item))
    if(placed){
      if(where)update(data=>{
        for(const n of data.nodes)if(n.id===placed.id||placed.group&&n.group===placed.group){
          n.x+=where.x-placed.x;n.y+=where.y-placed.y
        }
      })
      else{if(small())sidebar(false);zoom=1;center(placed.x+placed.w/2,placed.y+placed.h/2)}
      picked=new Set([placed.id]);selection()
      return true
    }
    let x=(surface.clientWidth/2-tx)/zoom-width/2,y=(surface.clientHeight/2-ty)/zoom-height/2
    if(where){x=where.x;y=where.y}
    else if(nodes.length){
      const anchor=nodes[0],columns=small()?1:3
      let i=0
      do{
        x=anchor.x+(i%columns)*(width+144)
        y=anchor.y+Math.floor(i/columns)*(height+110)
        i++
      }while(layout.some(n=>n.x<x+width+12&&n.x+n.w>x-12&&n.y<y+height+12&&n.y+n.h>y-12))
    }
    const ok=update(data=>{
      if(item.id&&!data.claims.some(c=>c.id===item.id))data.claims.unshift(item)
      data.nodes.push({...item,id:uid(),claim:item.id,x,y})
    })
    if(ok){
      if(small())sidebar(false)
      if(!where){
        if(nodes.length<(small()?3:6))fit()
        else{zoom=Math.max(.85,zoom);center(x+width/2,y+height/2)}
      }
    }
    return ok
  }
  function showList(){
    if(transfer)return
    const q=search.value.trim().toLowerCase()
    const key=filter.value
    const pair=key.startsWith('pair:')?pairs[Number(key.slice(5))]:null
    const selected=pair?[drafts[pair.first],drafts[pair.second]]:drafts.filter(item=>
      !key?item.grouping==='draft':item.grouping===key||item.screen===key||item.topics.includes(key))
    // Unreviewed research also arrives as local drafts; list each claim once.
    const listed=new Set(selected.map(item=>item.text.trim()))
    const all=key?selected:[...log.value.claims,...entries.filter(item=>!item.research||!listed.has(item.text.trim())),...selected]
    const direct=[],other=[]
    if(q)for(const item of all){
      if(titleOf(item).toLowerCase().includes(q))direct.push(item)
      else if([item.text,item.label,names[item.symbol],...(item.topics||[]),...(item.refs||[]).map(r=>r.title+' '+r.credit+' Claim '+r.id),...citations(item)].join(' ').toLowerCase().includes(q))other.push(item)
    }
    const rows=q?direct.concat(other):all
    el('claimCount').textContent=rows.length
    list.replaceChildren()
    for(const item of rows.slice(0,visible)){
      const row=add(list,'article')
      const icon=badge(row,item.symbol)
      const body=add(row,'div','','claimBody')
      const title=action(body,titleOf(item),'Show full observation',()=>{
        title.setAttribute('aria-expanded',row.classList.toggle('expanded'))
      },'claimTitle')
      title.ariaLabel=titleOf(item)
      title.setAttribute('aria-expanded','false')
      if(item.screen)add(body,'small',item.label.split(' · ')[0])
      else if(item.research)add(body,'small','Unreviewed research')
      add(body,'p',item.text)
      const footer=add(body,'div')
      row.onpointerdown=e=>beginTransfer(e,item,icon)
      sourceButton(footer,item)
      if(linkFeature)action(footer,'+ Feature','Link claim to feature',()=>linkFeature({...item,url:urlsForFeature(item)}))
      if(item.id)action(footer,'Edit','Edit claim',()=>edit(item))
      const placed=log.value.nodes.some(n=>same(n,item))
      row.tabIndex=0
      row.title='Drag onto the board or press Enter'
      row.onkeydown=e=>{
        if(e.target===row&&e.key==='Enter'){e.preventDefault();insert(item)}
      }
      if(placed)action(footer,'Locate','Locate on board',()=>insert(item),'locateClaim')
    }
    if(!rows.length)add(list,'p','No matching claims.')
    if(rows.length>visible)action(list,'More claims','Show more claims',()=>{visible+=20;showList()})
  }
  function beginTransfer(e,item,icon){
    if(e.button!==0||transfer||drag||wire||e.target.closest('button,a'))return
    const handle=e.currentTarget
    const id=e.pointerId
    handle.setPointerCapture(id)
    transfer={id}
    handle.onpointermove=ev=>{
      if(id!==ev.pointerId)return
      if(!transfer.ghost&&Math.hypot(ev.clientX-e.clientX,ev.clientY-e.clientY)>5){
        transfer.ghost=icon.cloneNode(true)
        transfer.ghost.classList.add('carried')
        board.append(transfer.ghost)
      }
      if(!transfer.ghost)return
      const rect=board.getBoundingClientRect()
      move(transfer.ghost,ev.clientX-rect.left-20,ev.clientY-rect.top-20)
      if(small()&&ev.clientX<handle.getBoundingClientRect().left+50)el('claimShelf').classList.add('sliding')
    }
    handle.onpointerup=handle.onpointercancel=handle.onlostpointercapture=ev=>{
      if(id!==ev.pointerId||!transfer)return
      handle.onpointermove=handle.onpointerup=handle.onpointercancel=handle.onlostpointercapture=null
      const {ghost}=transfer
      transfer=null
      ghost?.remove()
      const over=surface.contains(document.elementFromPoint(ev.clientX,ev.clientY))
      el('claimShelf').classList.remove('sliding')
      if(ev.type!=='pointerup')return
      if(ghost&&over){
        const {x,y}=point(ev)
        insert(item,{x:x-26,y:y-26})
      }else if(!ghost&&icon.contains(e.target))insert(item)
    }
  }
  function edit(item){
    tool()
    el('claimHeading').textContent=item?'Edit claim':'New claim'
    el('claimName').value=item?.name||''
    text.value=item?.text||''
    url.value=item?.url||''
    symbol.value=item?.symbol||'claim'
    text.setCustomValidity('');url.setCustomValidity('')
    el('editHint').textContent='Personal claim · Unreviewed. A source can be added later.'
    el('deleteClaim').hidden=!item
    el('saveClaim').textContent=item?'Save':'Add to board'
    el('deleteClaim').onclick=()=>{
      if(!confirm('Delete this personal claim, card and connections?'))return
      if(update(data=>{
        data.claims=data.claims.filter(c=>c.id!==item.id)
        if(data.sources)data.sources=data.sources.filter(s=>s.key!==item.id)
        for(const node of data.nodes)if(node.claim===item.id)removeCard(data,node.id)
      }))editor.close()
      else el('editHint').textContent=status.textContent
    }
    el('claimForm').onsubmit=e=>{
      e.preventDefault()
      const fields={name:el('claimName').value.trim(),text:text.value.trim(),url:url.value.trim(),symbol:symbol.value,label:'Personal · Unreviewed'}
      if(!fields.text){text.setCustomValidity('Write something first.');text.reportValidity();return}
      if(fields.url&&!citation(fields.url)){url.setCustomValidity('Use a public HTTPS source.');url.reportValidity();return}
      const ok=item?update(data=>{
        for(const row of [...data.claims,...data.nodes])if(row.id===item.id||row.claim===item.id)Object.assign(row,fields)
      }):insert({...fields,id:uid()})
      if(ok)editor.close()
      else el('editHint').textContent=status.textContent
    }
    editor.showModal()
  }
  function write(item,where){
    if(writing||drag||wire||!log)return
    tool()
    if(small())sidebar(false)
    const at=item||where||{x:(surface.clientWidth/2-tx)/zoom-noteWidth/2,y:(surface.clientHeight/2-ty)/zoom-20}
    if(!item&&!where){
      const occupied=[...layout,...Array.from(clusters.querySelectorAll('.edgeLabel'),label=>({
        x:label.offsetLeft-label.offsetWidth/2,y:label.offsetTop-label.offsetHeight/2,
        w:label.offsetWidth,h:label.offsetHeight
      }))]
      while(occupied.some(n=>n.x<at.x+noteWidth&&n.x+n.w>at.x&&n.y<at.y+44&&n.y+n.h>at.y-16))at.y+=64
      if(at.y*zoom+ty>surface.clientHeight-95)center(at.x+noteWidth/2,at.y)
    }
    writing={item,where:at}
    el('boardEmpty').hidden=true
    if(item)papers.children[layout.indexOf(item)].classList.add('editing')
    noteInput.hidden=false
    noteInput.value=item?.text||''
    move(noteInput,at.x,at.y)
    noteInput.focus({preventScroll:true})
    sizeNote()
    noteInput.select()
  }
  function sizeNote(){
    noteInput.style.height='auto'
    noteInput.style.height=noteInput.scrollHeight+3+'px'
  }
  function finish(cancel=false){
    if(!writing)return true
    const {item,where}=writing,value=noteInput.value.trim()
    if(!cancel&&value&&value!==item?.text){
      const ok=item?update(d=>{d.nodes.find(n=>n.id===item.id).text=value}):
        insert({note:true,label:'Note',url:'',text:value},where)
      if(!ok){noteInput.focus();return false}
    }
    writing=null
    noteInput.hidden=true
    papers.querySelector('.editing')?.classList.remove('editing')
    el('boardEmpty').hidden=!!log.value.nodes.length
    return true
  }
  function connect(a,b){
    if(a===b||!b)return
    if(log.value.edges.some(edge=>[edge.a,edge.b].every(k=>k===a||k===b))){
      tool();hint.textContent='Already connected';return
    }
    update(data=>data.edges.push({a,b,type:'Related'}))
  }
  function pick(id,multi=false){
    if(!mode&&!multi)picked.clear()
    if(picked.has(id))picked.delete(id)
    else picked.add(id)
    selection()
    if(mode==='connect'&&picked.size===2)connect(...picked)
  }
  function group(){
    if(!mode&&picked.size<2){tool('group');return}
    if(picked.size<2||mode==='connect'){tool();return}
    const id=uid()
    update(data=>{
      for(const n of data.nodes)if(picked.has(n.id))n.group=id
      for(const n of data.nodes)if(n.group&&!data.nodes.some(m=>m!==n&&n.group===m.group))delete n.group
    })
  }
  function groupTitle(frame,id,count){
    const saved=log.value.groupNames?.[id]
    const title=add(frame,'span',saved||'Group · '+count,'groupName')
    title.title=title.textContent+' · Double-click to rename'
    title.tabIndex=0
    title.onkeydown=e=>{
      if(e.key==='Enter'||e.key==='F2'){e.preventDefault();rename()}
    }
    title.ondblclick=rename
    function rename(){
      const field=add(frame,'input')
      field.ariaLabel='Group name'
      field.maxLength=80
      field.value=saved||''
      field.placeholder='Group name'
      title.hidden=true
      title.after(field)
      function finish(cancel){
        field.onblur=null
        const value=field.value.trim()
        field.remove()
        title.hidden=false
        if(!cancel&&value&&value!==saved)update(data=>{
          data.groupNames={...data.groupNames,[id]:value}
        })
      }
      field.onblur=()=>finish(false)
      field.onkeydown=e=>{
        if(e.isComposing)return
        if(e.key==='Enter'||e.key==='Escape'){
          e.preventDefault();e.stopPropagation()
          finish(e.key==='Escape')
        }
      }
      field.focus({preventScroll:true})
      field.select()
    }
  }
  function positionLink(path,label,a,b){
    const ax=a.x+a.w/2,ay=a.y+a.h/2,bx=b.x+b.w/2,by=b.y+b.h/2
    const dx=bx-ax,dy=by-ay
    const trim=n=>Math.min(.5,n.w/2/Math.abs(dx),n.h/2/Math.abs(dy))
    const start=trim(a),end=trim(b)
    const x=(ax+bx+dx*(start-end))/2
    let y=(ay+by+dy*(start-end))/2
    // Route short connections below the pair so their controls never cover either endpoint.
    if([a,b].some(n=>x>n.x-68&&x<n.x+n.w+68&&y>n.y-19&&y<n.y+n.h+19)){
      y=Math.max(a.y+a.h,b.y+b.h)+36
      path.setAttribute('d','M'+ax+' '+(a.y+a.h)+' V'+y+' H'+bx+' V'+(b.y+b.h))
    }else path.setAttribute('d','M'+(ax+dx*start)+' '+(ay+dy*start)+' L'+(bx-dx*end)+' '+(by-dy*end))
    label.style.left=x+'px'
    label.style.top=y+'px'
    label.style.setProperty('--direction',Math.atan2(dy,dx)+'rad')
  }
  function draw(){
    const {nodes,edges:links}=log.value
    el('undoBoard').disabled=!log.canUndo
    el('redoBoard').disabled=!log.canRedo
    el('boardEmpty').hidden=!!nodes.length
    papers.replaceChildren();clusters.replaceChildren();edges.replaceChildren()
    layout=nodes.map(n=>({...n}))
    const byId=new Map(layout.map(n=>[n.id,n]))
    const groups=new Map()
    for(const n of layout){
      if(n.group){
        if(!groups.has(n.group))groups.set(n.group,[])
        groups.get(n.group).push(n)
      }
      const card=add(papers,'article','','paper')
      card.dataset.id=n.id
      card.tabIndex=0
      card.classList.toggle('writing',!!n.note)
      if(n.note){
        add(card,'p',n.text)
        card.ondblclick=()=>write(n)
      }else{
        const key=n.symbol||entries.find(e=>same(n,e))?.symbol||'claim'
        add(card,'span',titleOf(n),'nodeName')
        const icon=badge(card,key)
        icon.removeAttribute('title')
        card.setAttribute('aria-label',titleOf(n))
        card.onpointerenter=e=>{if(e.pointerType==='mouse')inspect(card,n,false)}
        card.onpointerleave=()=>{if(!pinned)hidePreview()}
        card.onfocus=()=>{if(!pinned)inspect(card,n,false)}
        card.onblur=()=>{if(!pinned)hidePreview()}
      }
      const port=action(card,'','Drag to connect',null,'port')
      port.onclick=e=>{
        if(e.detail)return
        if(mode!=='connect')tool('connect')
        pick(n.id)
      }
      card.onkeydown=e=>{
        if(e.target!==card)return
        if(e.key==='Enter'||e.key===' '){
          e.preventDefault()
          if(e.key==='Enter'&&n.note&&!mode)write(n)
          else if(e.key==='Enter'&&!mode)inspect(card,n,true)
          else pick(n.id,e.shiftKey)
        }
        if(!mode&&(e.key==='Delete'||e.key==='Backspace')){
          e.preventDefault()
          if(!picked.has(n.id))pick(n.id)
          removePicked()
        }
      }
      move(card,n.x,n.y)
    }
    for(const [i,n] of layout.entries()){
      const caption=papers.children[i].querySelector('.nodeName')
      n.overhang=caption?(caption.offsetWidth-width)/2:0
      n.above=caption?caption.offsetHeight+7:0
      n.w=papers.children[i].offsetWidth
      n.h=papers.children[i].offsetHeight
    }
    for(const [id,members] of groups){
      const b=box(members)
      const frame=add(clusters,'div','','clusterBox')
      frame.dataset.group=id
      frame.style.width=b.w+32+'px';frame.style.height=b.h+49+'px'
      move(frame,b.x-16,b.y-33)
      groupTitle(frame,id,members.length)
      action(frame,'Ungroup','Ungroup cards',()=>update(d=>{for(const n of d.nodes)if(n.group===id)delete n.group}))
    }
    for(const [i,link] of links.entries()){
      const a=byId.get(link.a),b=byId.get(link.b)
      const path=document.createElementNS(edges.namespaceURI,'path')
      edges.append(path)
      const label=add(clusters,'div','','edgeLabel')
      path.dataset.relation=label.dataset.relation=link.type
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
  function wireTarget(e){
    const target=document.elementFromPoint(e.clientX,e.clientY)?.closest('.paper')
    return target&&target.dataset.id!==wire.source?target:null
  }
  function pointerDown(e){
    if(e.button!==0||drag||wire||transfer||writing)return
    const node=e.target.closest('.paper'),group=e.target.closest('.clusterBox')
    const wasOpen=pinned===node?.dataset.id
    hidePreview()
    if(e.target.closest('.port')){
      const path=document.createElementNS(edges.namespaceURI,'path')
      path.classList.add('draftEdge')
      edges.append(path)
      wire={id:e.pointerId,source:node.dataset.id,path,start:point(e)}
      node.setPointerCapture(e.pointerId)
      return
    }
    if(e.target.closest('button,a,select,textarea,input,.groupName'))return
    if(mode&&node){pick(node.dataset.id);return}
    const card=layout.find(n=>n.id===node?.dataset.id)
    if(card){
      if(e.shiftKey){pick(card.id,true);return}
      if(!picked.has(card.id))pick(card.id)
    }else if(group){
      picked=new Set(layout.filter(n=>n.group===group.dataset.group).map(n=>n.id))
      selection()
    }else tool()
    const groups=new Set(layout.filter(n=>picked.has(n.id)&&n.group).map(n=>n.group))
    const members=layout.filter(n=>picked.has(n.id)||groups.has(n.group))
    const ids=new Set(members.map(n=>n.id))
    const cards=[...papers.children].filter(c=>ids.has(c.dataset.id))
    const frames=[...clusters.children].filter(c=>groups.has(c.dataset.group))
    const byId=new Map(layout.map(n=>[n.id,n]))
    const labels=clusters.querySelectorAll('.edgeLabel')
    const links=[]
    log.value.edges.forEach(({a,b},i)=>{
      if(ids.has(a)||ids.has(b))links.push([edges.children[i],labels[i],byId.get(a),byId.get(b)])
    })
    drag={inspect:card&&!card.note&&!wasOpen?card:null,id:e.pointerId,x:e.clientX,y:e.clientY,tx,ty,members,ids,cards,links,frames,dx:0,dy:0}
    ;(node||group||surface).setPointerCapture(e.pointerId)
  }
  function pointerMove(e){
    if(wire?.id===e.pointerId){
      const p=point(e)
      wire.path.setAttribute('d','M'+wire.start.x+' '+wire.start.y+' L'+p.x+' '+p.y)
      wire.target?.classList.remove('linkTarget')
      wire.target=wireTarget(e)
      wire.target?.classList.add('linkTarget')
      return
    }
    if(!drag||drag.id!==e.pointerId)return
    drag.dx=e.clientX-drag.x;drag.dy=e.clientY-drag.y
    if(!drag.members.length){
      tx=drag.tx+drag.dx;ty=drag.ty+drag.dy;transform()
    }else dragLayout(drag,drag.dx/zoom,drag.dy/zoom)
  }
  function dragLayout({members,ids,cards,frames,links},dx,dy){
    const offset=n=>ids.has(n.id)?{...n,x:n.x+dx,y:n.y+dy}:n
    members.forEach((n,i)=>move(cards[i],n.x+dx,n.y+dy))
    for(const frame of frames){
      const b=box(members.filter(n=>n.group===frame.dataset.group))
      move(frame,b.x-16+dx,b.y-33+dy)
    }
    for(const [path,label,a,b] of links)positionLink(path,label,offset(a),offset(b))
  }
  function pointerEnd(e){
    if(wire?.id===e.pointerId){
      const {source,path,target}=wire
      const end=wireTarget(e)
      target?.classList.remove('linkTarget')
      path.remove();wire=null
      if(e.type==='pointerup')connect(source,end?.dataset.id)
      return
    }
    if(!drag||drag.id!==e.pointerId)return
    const current=drag,{dx,dy,members}=drag
    drag=null
    if(!members.length)return
    if(e.type==='pointerup'&&Math.hypot(dx,dy)>3&&update(data=>{
      for(const n of data.nodes)if(current.ids.has(n.id)){
        n.x+=dx/zoom;n.y+=dy/zoom
      }
    })){
      picked=current.ids;selection()
    }else{
      dragLayout(current,0,0)
      if(current.inspect&&e.type==='pointerup'&&Math.hypot(dx,dy)<=3){
        inspect(current.cards.find(c=>c.dataset.id===current.inspect.id),current.inspect,true)
      }
    }
  }
  board.onclose=()=>{
    controller.abort()
    hidePreview()
    el('appendForm').onsubmit=null
    transfer?.ghost?.remove()
    el('claimShelf').classList.remove('sliding')
    noteInput.hidden=true
    noteInput.value=''
    board.onclose=null
    el('claimForm').onsubmit=el('deleteClaim').onclick=null
    for(const n of [list,papers,clusters,edges])n.replaceChildren()
  }
  function on(node,type,callback){node.addEventListener(type,callback,{signal})}
  function click(id,callback){on(el(id),'click',callback)}
  click('leaveBoard',()=>{if(finish())board.close()})
  on(board,'pointerdown',e=>{
    if(writing&&e.target!==noteInput&&!finish()){
      e.stopPropagation()
      e.preventDefault()
    }
  })
  on(noteInput,'keydown',e=>{
    if(e.isComposing)return
    if(e.key==='Escape'||e.key==='Enter'&&!e.shiftKey){
      e.preventDefault();e.stopPropagation()
      if(finish(e.key==='Escape'))surface.focus({preventScroll:true})
    }
  })
  on(noteInput,'input',sizeNote)
  on(noteInput,'blur',()=>{if(writing&&board.open)finish()})
  search.value=''
  el('boardName').textContent=site.name
  report('This browser only')
  board.showModal()
  sidebar(!small())
  tool()
  try{log=journal(site)}
  catch{
    report('Cannot load this board. Saved data preserved.',true)
    add(list,'p','Browser storage is unavailable or the board data is invalid.')
    return
  }
  function resetList(){visible=20;list.scrollTop=0;showList()}
  on(search,'input',resetList)
  on(filter,'change',resetList)
  click('toggleClaims',()=>{sidebar(el('claimShelf').hidden);fit()})
  click('newClaim',()=>edit())
  click('addNote',()=>write())
  click('removePicked',removePicked)
  click('linkCards',()=>tool(mode==='connect'?'':'connect'))
  click('groupCards',group)
  click('undoBoard',()=>update(-1))
  click('redoBoard',()=>update(1))
  click('fitBoard',fit)
  click('largerBoard',()=>scale(1.2))
  click('smallerBoard',()=>scale(1/1.2))
  on(surface,'wheel',e=>{
    e.preventDefault()
    if(drag||wire||writing)return
    const r=surface.getBoundingClientRect()
    scale(e.deltaY>0?.88:1/.88,e.clientX-r.left,e.clientY-r.top)
  })
  on(surface,'pointerdown',pointerDown)
  on(surface,'pointermove',pointerMove)
  for(const name of ['pointerup','pointercancel','lostpointercapture'])on(surface,name,pointerEnd)
  on(surface,'dblclick',e=>{
    if(!e.target.closest('.paper,.clusterBox,.edgeLabel,textarea'))write(null,point(e))
  })
  on(board,'cancel',e=>{
    if(pinned){e.preventDefault();hidePreview();tool()}
    else if(writing){e.preventDefault();finish(true)}
    else if(mode||picked.size){e.preventDefault();tool()}
  })
  on(window,'keydown',e=>{
    if(!log||!board.open||editor.open||sources.open||e.target.closest('input,textarea,select'))return
    if(e.defaultPrevented)return
    if(e.key==='n'&&!e.ctrlKey&&!e.metaKey&&!e.altKey){e.preventDefault();write();return}
    if(e.key==='Delete'||e.key==='Backspace'){e.preventDefault();removePicked();return}
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){
      e.preventDefault()
      const delta=e.shiftKey?1:-1
      if(delta>0?log.canRedo:log.canUndo)update(delta)
    }
  })
  on(window,'resize',()=>{if(!drag&&!wire&&!writing)fit()})
  showList();draw();fit()
  researchClaims(site,signal).then(data=>{
    if(signal.aborted||!data?.items.length)return
    drafts=data.items
    pairs=data.pairs
    filter.add(new Option('Site claims',''))
    const counts=new Map()
    for(const item of drafts){
      for(const k of [item.grouping,item.screen,...item.topics])if(k)counts.set(k,(counts.get(k)||0)+1)
    }
    for(const k of ['draft','review',...Object.keys(advice),...new Set(drafts.flatMap(d=>d.topics))]){
      if(counts.has(k))filter.add(new Option(({draft:'Research drafts',review:'Needs review'}[k]||advice[k]||k)+' · '+counts.get(k),k))
    }
    pairs.forEach((pair,i)=>filter.add(new Option(pair.reason+' · pair '+(i+1),'pair:'+i)))
    filter.hidden=false
    showList()
  }).catch(()=>{if(!signal.aborted)hint.textContent='Could not load local research drafts.'})
  publishedClaims(site,signal,items=>{entries.push(...items);showList()})
    .catch(()=>{if(!signal.aborted)hint.textContent='Some library claims could not load.'})
}

sources.querySelector('.close').onclick=()=>sources.close()
text.oninput=()=>text.setCustomValidity('')
url.oninput=()=>url.setCustomValidity('')
el('cancelClaim').onclick=editor.querySelector('.close').onclick=()=>editor.close()
