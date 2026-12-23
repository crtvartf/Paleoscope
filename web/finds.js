import {citation} from './notebook.js'
import {openLibrary} from './library.js'
import {glyph,glyphOption,names,tags} from './glyphs.js'

const dialog=document.querySelector('#finds')
const form=dialog.querySelector('form')
const type=form.querySelector('select')
const note=form.querySelector('#findNote')
const source=form.querySelector('#findSource')
const mine=dialog.querySelector('#myFinds')
const storage='paleoscope.finds.v1'
const saved=JSON.parse(localStorage.getItem(storage)||'{}')
for(const key of Object.keys(names).sort((a,b)=>names[a].localeCompare(names[b])))
  type.add(glyphOption(key))
dialog.querySelector('.close').onclick=()=>dialog.close()

const id=s=>s.site?s.site+'/'+s.name:s.name
// Group old waste observations with middens without rewriting saved records.
const featureKey=f=>f.key==='waste'?'midden':f.key
const active=f=>!f.retracted&&names[featureKey(f)]&&citation(f.url)

export function proposals(s){
  return (saved[id(s)]||[]).filter(active)
}

export function applyFinds(s){
  const personal=proposals(s)
  s.ownTags=[...new Set([...tags(s),...personal.map(featureKey)])]
  s.findText=[...s.ownTags.map(k=>names[k]),...personal.map(f=>f.note),
    ...(s.research||[]).map(r=>[r.note,r.place,r.part].filter(Boolean).join(' '))].join(' ')
  s.filterTags=new Set(s.ownTags)
  for(const place of s.places||[]){
    applyFinds(place)
    for(const key of place.tags)s.filterTags.add(key)
    s.findText+=' '+place.name+' '+place.findText
  }
  s.tags=[...s.filterTags]
}

function claimPicker(site,initial){
  const picker=document.querySelector('#chooseClaim')
  const search=document.querySelector('#claimLookup')
  const results=document.querySelector('#claimMatches')
  const controller=new AbortController()
  const {signal}=controller
  let linked=null,started=false
  const items=[]
  function choose(item){
    linked=item
    picker.open=false
    note.value=item.text
    source.value=item.url||''
    for(const input of [source,note])input.setCustomValidity('')
    if(!type.value&&Object.hasOwn(names,item.symbol)){
      type.value=item.symbol
      type.onchange()
    }
    if(dialog.open)(type.value?note:type).focus()
  }
  function render(){
    const term=search.value.toLowerCase().trim()
    const matches=items.filter(i=>[i.text,i.name,i.label,i.url].join(' ').toLowerCase().includes(term))
    results.replaceChildren()
    for(const item of matches.slice(0,limit)){
      const button=document.createElement('button')
      button.type='button'
      button.textContent=item.text
      button.onclick=()=>choose(item)
      results.append(button)
    }
    if(matches.length>limit){
      const more=document.createElement('button')
      more.type='button';more.textContent='Show more · '+(matches.length-limit)
      more.onclick=()=>{limit+=30;render()}
      results.append(more)
    }else if(!matches.length)results.textContent='No matching claims'
  }
  let limit=30
  picker.open=false
  search.value=''
  search.oninput=()=>{limit=30;render()}
  picker.ontoggle=async()=>{
    if(!picker.open||started)return
    started=true
    results.textContent='Loading claims…'
    const {catalogueClaims,journal,publishedClaims}=await import('./claims.js')
    if(signal.aborted)return
    let saved
    try{saved=journal(site).value}
    catch{saved={claims:[]};form.querySelector('output').textContent='Personal claims unavailable.'}
    function append(rows){
      if(signal.aborted)return
      const seen=new Set(items.map(i=>i.text))
      for(const row of rows){
        if(!row.text||seen.has(row.text))continue
        seen.add(row.text);items.push(row)
      }
      render()
    }
    append([...saved.claims.map(i=>({...i,url:i.url||saved.sources?.find(s=>s.key===i.id)?.url})),...catalogueClaims(site)])
    const loads=await Promise.allSettled([publishedClaims(site,signal,append)])
    if(!signal.aborted&&loads.some(r=>r.status==='rejected'))results.append('Some sources could not load.')
  }
  dialog.addEventListener('close',()=>{controller.abort();results.replaceChildren();picker.ontoggle=search.oninput=null},{once:true})
  if(initial)choose(initial)
  return ()=>linked&&linked.text===note.value&&(!linked.url||linked.url===source.value)?linked:null
}

const attribute=value=>String(value).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll("'",'&#39;').replaceAll('<','&lt;').replaceAll('>','&gt;')
export function symbols(s){
  const personal=[s,...s.places||[]].flatMap(place=>saved[id(place)]||[]).filter(active)
  return s.tags.filter(k=>Object.hasOwn(names,k)).map(k=>`<button data-find="${attribute(k)}" aria-haspopup="dialog" aria-label="${attribute(names[k])}" class="${personal.some(f=>featureKey(f)===k)?'personal':''}">${glyph(k)}<span role="tooltip" popover="manual">${attribute(names[k])}</span></button>`).join('')
}

function card(host,label,text,url){
  const row=document.createElement('article')
  const heading=document.createElement('small')
  heading.textContent=label
  const p=document.createElement('p')
  p.textContent=text
  row.append(heading,p)
  if(url){
    const a=document.createElement('a')
    a.href=url.href;a.textContent=url.hostname.replace(/^www\./,'')+' ↗'
    a.target='_blank';a.rel='noopener';a.title=url.href
    row.append(a)
  }
  host.append(row)
  return row
}

const comparison=document.querySelector('#featureSources')
comparison.querySelector('.close').onclick=()=>comparison.close()
function supportCards(host,place,keys,comparison=false){
  for(const entry of place.support||[]){
    if(!keys.has(entry.key))continue
    const label=comparison?names[entry.key]:place.name
    card(host,[label,entry.locator].filter(Boolean).join(' · '),entry.note,citation(entry.url))
  }
}

export function compareSources(sites,keys){
  const host=comparison.querySelector('.citations')
  host.replaceChildren()
  for(const site of sites)for(const s of [site,...site.places||[]]){
    if(!s.ownTags.some(k=>keys.has(k))&&!s.support?.some(e=>keys.has(e.key)))continue
    const heading=document.createElement('h3')
    heading.textContent=s.site?s.site+' · '+s.name:s.name
    host.append(heading)
    for(const e of s.evidence){
      const features=e.keys.filter(k=>keys.has(k)).map(k=>names[k])
      if(features.length)card(host,features.join(' · '),e.note,citation(e.url))
    }
    supportCards(host,s,keys,true)
    for(const f of saved[id(s)]||[]){
      if(active(f)&&keys.has(featureKey(f)))card(host,names[featureKey(f)]+' · My proposal',f.note,citation(f.url))
    }
  }
  comparison.showModal()
  comparison.scrollTop=0
}

export function editFinds(s,changed,key='',site=s,initial=null){
  dialog.querySelector('h2').textContent=s.name
  const recorded=dialog.querySelector('#recorded')
  const output=form.querySelector('output')
  const submit=form.querySelector('[type=submit]')
  const entries=saved[id(s)]||[]
  let draft
  function save(list){
    try{
      localStorage.setItem(storage,JSON.stringify({...saved,[id(s)]:list}))
    }catch{
      output.textContent='Unable to save in this browser.'
      return
    }
    saved[id(s)]=list
    applyFinds(s)
    dialog.close()
    changed()
  }
  function refresh(){
    draft=null
    source.setCustomValidity('')
    mine.replaceChildren()
    const k=type.value
    note.placeholder=k==='pigment'?'Which substance, where and how was it identified?':'What was found and where?'
    recorded.textContent=k?'':s.finds||tags(s).map(t=>names[t]).join(', ')
    recorded.hidden=!!k
    if(k)for(const place of [s,...s.places||[]]){
      const label=place===s?'Catalogue citation':place.name+' · Catalogue citation'
      for(const e of place.evidence){
        if(!e.keys.includes(k))continue
        const row=card(mine,e.claim?place.name:label,e.note,citation(e.url))
        if(k==='carbon'&&!e.claim){
          const button=document.createElement('button')
          button.type='button'
          button.textContent='Inspect samples'
          button.onclick=()=>openLibrary(place.site||place.name,'Radiocarbon',place.site?place.name:'')
          row.append(button)
        }
      }
      supportCards(mine,place,new Set([k]))
      if(place!==s)for(const f of saved[id(place)]||[]){
        if(active(f)&&featureKey(f)===k)card(mine,place.name+' · My proposal',f.note,citation(f.url))
      }
    }
    entries.forEach((f,i)=>{
      if(k&&featureKey(f)!==k)return
      const url=citation(f.url)
      if(f.key==='wedge'){
        card(mine,'Wedge slots · Retired feature',f.note,url)
        return
      }
      const state=f.retracted?'Retracted':f.claim?'Linked claim':url?'My proposal':'Draft · needs a source'
      const row=card(mine,(k?'':names[featureKey(f)]+' · ')+state,f.note,url)
      const action=document.createElement('button')
      action.type='button'
      if(!url){
        action.textContent='Attach source'
        action.onclick=()=>{
          type.value=featureKey(f);refresh();draft=i
          note.value=f.note;source.value='';source.focus()
          submit.textContent='Save with source'
        }
      }else{
        row.classList.toggle('retracted',!!f.retracted)
        action.textContent=f.retracted?'Restore':'Retract'
        action.onclick=()=>save(entries.map((entry,j)=>i===j?{...entry,retracted:f.retracted?null:new Date().toISOString()}:entry))
      }
      row.append(action)
    })
    submit.textContent=s.tags.includes(k)?'Add supporting source':'Propose feature'
  }
  form.reset()
  note.setCustomValidity('')
  type.value=Object.hasOwn(names,key)?key:''
  type.onchange=refresh
  source.oninput=()=>source.setCustomValidity('')
  note.oninput=()=>note.setCustomValidity('')
  output.textContent=''
  refresh()
  const linked=claimPicker(site,initial)
  dialog.showModal()
  if(initial)(type.value?note:type).focus()
  dialog.scrollTop=0
  form.onsubmit=e=>{
    e.preventDefault()
    if(!note.value.trim()){
      note.setCustomValidity('Describe the observation.');note.reportValidity();return
    }
    const url=citation(source.value)
    const k=type.value
    const claim=linked()
    const duplicate=(other,text)=>citation(other)?.href===url?.href&&(!claim||text===note.value.trim())
    if(!url)source.setCustomValidity('Use an HTTPS link without embedded credentials.')
    else if(s.evidence.some(e=>e.keys.includes(k)&&duplicate(e.url,e.note))||
            entries.some(f=>featureKey(f)===k&&duplicate(f.url,f.note)))
      source.setCustomValidity('Already cited for this feature. Restore it if retracted.')
    if(!source.reportValidity())return
    const list=[...entries]
    list[draft??list.length]={key:k,note:note.value.trim(),url:url.href,...(claim?{claim:claim.claimId||claim.id||claim.refs?.[0]?.id||claim.label,claimLabel:claim.label}:{}),created:new Date().toISOString()}
    save(list)
  }
}
