import {citation} from './notebook.js'
import {openLibrary} from './library.js'
import {glyph,names,tags} from './glyphs.js'

const dialog=document.querySelector('#finds')
const form=dialog.querySelector('form')
const type=form.querySelector('select')
const note=form.querySelector('#findNote')
const source=form.querySelector('#findSource')
const mine=dialog.querySelector('#myFinds')
const storage='paleoscope.finds.v1'
const saved=JSON.parse(localStorage.getItem(storage)||'{}')
for(const key of Object.keys(names).sort((a,b)=>names[a].localeCompare(names[b])))
  type.add(new Option(names[key],key))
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
  s.findText=[...s.ownTags.map(k=>names[k]),...personal.map(f=>f.note)].join(' ')
  s.filterTags=new Set(s.ownTags)
  for(const place of s.places||[]){
    applyFinds(place)
    for(const key of place.tags)s.filterTags.add(key)
    s.findText+=' '+place.name+' '+place.findText
  }
  s.tags=[...s.filterTags]
}

export function symbols(s){
  const personal=[s,...s.places||[]].flatMap(place=>saved[id(place)]||[]).filter(active)
  return s.tags.map(k=>`<button data-find="${k}" aria-haspopup="dialog" aria-label="${names[k]}" class="${personal.some(f=>featureKey(f)===k)?'personal':''}">${glyph(k)}<span role="tooltip">${names[k]}</span></button>`).join('')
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
export function compareSources(sites,keys){
  const host=comparison.querySelector('.citations')
  host.replaceChildren()
  for(const site of sites)for(const s of [site,...site.places||[]]){
    if(!s.ownTags.some(k=>keys.has(k)))continue
    const heading=document.createElement('h3')
    heading.textContent=s.site?s.site+' · '+s.name:s.name
    host.append(heading)
    for(const e of s.evidence){
      const features=e.keys.filter(k=>keys.has(k)).map(k=>names[k])
      if(features.length)card(host,features.join(' · '),e.note,citation(e.url))
    }
    for(const f of saved[id(s)]||[]){
      if(active(f)&&keys.has(featureKey(f)))card(host,names[featureKey(f)]+' · My proposal',f.note,citation(f.url))
    }
  }
  comparison.showModal()
  comparison.scrollTop=0
}

export function editFinds(s,changed,key=''){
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
        const row=card(mine,label,e.note,citation(e.url))
        if(k==='carbon'){
          const button=document.createElement('button')
          button.type='button'
          button.textContent='Inspect samples'
          button.onclick=()=>openLibrary(place.site||place.name,'Radiocarbon',place.site?place.name:'')
          row.append(button)
        }
      }
      if(place!==s)for(const f of saved[id(place)]||[]){
        if(active(f)&&featureKey(f)===k)card(mine,place.name+' · My proposal · unreviewed',f.note,citation(f.url))
      }
    }
    entries.forEach((f,i)=>{
      if(k&&featureKey(f)!==k)return
      const url=citation(f.url)
      if(f.key==='wedge'){
        card(mine,'Wedge slots · Retired feature',f.note,url)
        return
      }
      const state=f.retracted?'Retracted':url?'My proposal · unreviewed':'Draft · needs a source'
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
  type.value=key
  type.onchange=refresh
  source.oninput=()=>source.setCustomValidity('')
  note.oninput=()=>note.setCustomValidity('')
  output.textContent=''
  refresh()
  dialog.showModal()
  dialog.scrollTop=0
  form.onsubmit=e=>{
    e.preventDefault()
    if(!note.value.trim()){
      note.setCustomValidity('Describe the observation.');note.reportValidity();return
    }
    const url=citation(source.value)
    const k=type.value
    const duplicate=other=>citation(other)?.href===url?.href
    if(!url)source.setCustomValidity('Use an HTTPS link without embedded credentials.')
    else if(s.evidence.some(e=>e.keys.includes(k)&&duplicate(e.url))||
            entries.some(f=>featureKey(f)===k&&duplicate(f.url)))
      source.setCustomValidity('Already cited for this feature. Restore it if retracted.')
    if(!source.reportValidity())return
    const list=[...entries]
    list[draft??list.length]={key:k,note:note.value.trim(),url:url.href,created:new Date().toISOString()}
    save(list)
  }
}
