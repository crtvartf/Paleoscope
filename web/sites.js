import {citation} from './notebook.js'
import {glyphOption,names} from './glyphs.js'
import {countryAt} from './region.js?v=2'

const storage='paleoscope.sites.v1'
const $=id=>document.getElementById(id)
const form=$('siteForm'),dialog=$('siteEditor'),prompt=$('placement')
const fields=form.elements
const error=form.querySelector('output')
let editing

const text=value=>typeof value==='string'?value.trim():''
const unique=(rows,key)=>[...new Map(rows.map(row=>[row[key],row])).values()]

// Match Commons originals and resized copies even when a report cites a different page.
function photoKey(url){
  const match=url.match(/^https:\/\/(?:commons\.wikimedia\.org\/wiki\/File:|upload\.wikimedia\.org\/wikipedia\/commons\/(?:thumb\/)?[a-f0-9]\/[a-f0-9]{2}\/)([^/?#]+\.(?:jpe?g|png|gif|webp|tiff?))(?=[/?#]|$)/i)
  if(!match)return url
  try{return 'commons:'+decodeURIComponent(match[1]).normalize().replaceAll(' ','_')}
  catch{return url}
}

// Reports can come from a file. Only persist fields used by the atlas.
function researchData({research=[],images=[],references=[]}){
  const claims=[]
  for(const row of research){
    const {id,kind,young,old,source}=row
    const url=citation(source?.url)?.href
    if(!url||!text(id)||!text(row.note)||!text(row.quote)||!['observation','interpretation','phase'].includes(kind))continue
    if(kind==='phase'&&(!Number.isInteger(young)||!Number.isInteger(old)||young<0||young>old||old>10000000))continue
    const glyphs=kind==='observation'&&Array.isArray(row.glyphs)?
      [...new Set(row.glyphs.filter(k=>typeof k==='string'&&Object.hasOwn(names,k)))]:[]
    claims.push({id,kind,glyphs,note:text(row.note),quote:text(row.quote).slice(0,300),place:text(row.place),part:text(row.part),
      young:kind==='phase'?young:-1,old:kind==='phase'?old:-1,author:'researcher',
      source:{url,title:text(source.title),credit:text(source.credit),class:source.class==='curated'?'curated':'independent'}})
  }
  const photos=[],seen=new Set()
  for(const row of images){
    const url=citation(row.url)?.href,thumbnail=citation(row.thumbnail)?.href
    if(!url||!text(row.credit)||!text(row.license)||!thumbnail?.startsWith('https://upload.wikimedia.org/wikipedia/commons/'))continue
    const source=photoKey(url),file=photoKey(thumbnail)
    if(seen.has(source)||seen.has(file))continue
    seen.add(source)
    seen.add(file)
    photos.push({kind:'Images',url,thumbnail,credit:text(row.credit),license:text(row.license),author:text(row.author),
      label:text(row.label)||text(row.caption)||'Photo',caption:text(row.caption),place:text(row.place)})
  }
  const links=[]
  for(const row of [...references,...claims.map(c=>c.source)]){
    const url=citation(row.url)
    if(url)links.push({kind:'References',url:url.href,label:text(row.label)||text(row.title)||url.hostname,credit:text(row.credit)||text(row.origin)})
  }
  return {research:unique(claims,'id'),images:photos,references:unique(links,'url')}
}

export function candidateRecord(item){
  // Older saved reports have quoted findings but no structured claims or feature links.
  const research=item.research??(item.findings||[]).map((f,i)=>({
    id:'finding-'+i,kind:'observation',note:f.title,quote:f.quote,
    source:item.sources.find(s=>s.url===f.url)||{url:f.url}
  }))
  const extra=researchData({research,images:item.photos,
    references:[...(item.leads||[]),...item.sources,...(item.references||[])]})
  const {lat,lon}=item
  const source=citation(item.references?.[0]?.url)?.href||extra.references[0]?.url
  const summary=text(item.description)||text(item.kind)||'Unverified location'
  return {name:item.site,country:countryAt([lat,lon])?.name||text(item.country)||'Unknown',lat,lon,summary,age:null,source,...extra}
}

function record(raw){
  const {name,country,lat,lon,summary,age,source,feature}=raw
  if(![name,country,summary].every(s=>typeof s==='string'&&s.trim())||
      name in Object.prototype||!citation(source)||
      !Number.isFinite(lat)||Math.abs(lat)>90||!Number.isFinite(lon)||Math.abs(lon)>180||
      (age!==null&&(!Number.isInteger(age)||age<1||age>10000000))||
      (feature&&!Object.hasOwn(names,feature)))return
  const evidence=feature?[{keys:[feature],note:summary,url:source}]:[]
  const phases=[{status:age===null?'unknown':'reference',subject:name,young:age,old:age,
    basis:'Personal site',evidence:age===null?'No date supplied.':'Approximate age supplied with this record.',source}]
  const {research,images,references}=researchData(raw)
  for(const c of research){
    c.local=true
    for(const key of c.glyphs)evidence.push({keys:[key],note:c.note,url:c.source.url,claim:c.id})
    if(c.kind==='observation'&&c.part&&!c.glyphs.length)
      evidence.push({keys:[],note:c.note,url:c.source.url,claim:c.id,part:c.part})
    if(c.kind==='phase'){
      if(phases[0]?.status==='unknown')phases.pop()
      phases.push({status:'reference',subject:[c.place,c.part].filter(Boolean).join(' · ')||name,young:c.young,old:c.old,
        basis:'Source claim',evidence:c.note,source:c.source.url,claim:c.id})
    }
  }
  return {name,country,lat,lon,summary,age,source,feature,phases,evidence,research,images,references,scope:'lead',
          local:true,finds:feature?names[feature]:'Research lead'}
}

function place(enabled){
  prompt.hidden=!enabled
  $('addSite').setAttribute('aria-pressed',String(enabled))
  document.querySelector('main').classList.toggle('placing',enabled)
  if(enabled)$('enterCoords').focus()
}
export function cancelPlacement(){
  if(prompt.hidden)return false
  place(false)
  if(prompt.contains(document.activeElement))$('addSite').focus()
  return true
}

export function editSite(site){
  editing=site
  form.reset()
  error.textContent=''
  $('siteEditorTitle').textContent=site?'Edit site':'Add a site'
  $('removeSite').hidden=!site
  fields.siteName.readOnly=!!site
  if(site){
    for(const input of form.elements)if(input.name)input.value=site[input.name]??''
    dialog.showModal()
  }else place(true)
}

export function setupSites(sites,fold,changed){
  const read=()=>JSON.parse(localStorage.getItem(storage)||'[]')
  const duplicate=name=>sites.some(s=>fold(s.name)===fold(name)||s.places?.some(p=>fold(s.name+'/'+p.name)===fold(name)))
  try{
    for(const raw of read()){
      const site=record(raw)
      if(site&&!duplicate(site.name))sites.push(site)
    }
  }catch{console.warn('Could not read personal sites.')}
  for(const key of Object.keys(names).sort((a,b)=>names[a].localeCompare(names[b])))
    fields.siteFeature.add(glyphOption(key))
  document.querySelector('header').addEventListener('click',e=>{
    if(!e.target.closest('#addSite'))cancelPlacement()
  },true)
  $('addSite').onclick=()=>{if(!cancelPlacement())editSite()}
  $('cancelPlacement').onclick=cancelPlacement
  $('enterCoords').onclick=()=>{place(false);dialog.showModal()}
  $('earth').addEventListener('sitepoint',e=>{
    const [lat,lon]=e.detail
    fields.siteLat.value=lat.toFixed(6)
    fields.siteLon.value=lon.toFixed(6)
    fields.siteCountry.value=countryAt(e.detail)?.name||''
    place(false)
    dialog.showModal()
  })
  $('pickPoint').onclick=()=>{dialog.close();place(true)}
  dialog.querySelector('.close').onclick=()=>dialog.close()
  function save(raw){
    if(raw&&editing)raw={...researchData(editing),...raw}
    const site=raw&&record(raw)
    if(raw&&!site){error.textContent='Check the name, location and description. Use an HTTPS source without login details.';return}
    try{
      const data=read()
      if(!editing&&(duplicate(raw.name)||data.some(s=>fold(s.name)===fold(raw.name)))){
        error.textContent='A site with that name already exists. Add a location to distinguish it.'
        return
      }
      const updated=data.filter(s=>s.name!==editing?.name)
      if(raw)updated.push(raw)
      localStorage.setItem(storage,JSON.stringify(updated))
    }catch{error.textContent='Could not save this site in your browser.';return}
    if(editing)sites.splice(sites.indexOf(editing),1)
    if(site)sites.push(site)
    dialog.close()
    changed(site)
  }
  form.onsubmit=e=>{
    e.preventDefault()
    const raw=Object.fromEntries([...new FormData(form)].map(([k,v])=>[k,v.trim()]))
    raw.lat=fields.siteLat.valueAsNumber
    raw.lon=fields.siteLon.valueAsNumber
    raw.age=raw.age?fields.siteAge.valueAsNumber:null
    raw.source=citation(raw.source)?.href
    save(raw)
  }
  $('removeSite').onclick=()=>{
    if(editing&&confirm('Remove this site from the map? Notes and additional sources stay in this browser under its name.'))save(null)
  }
  return {duplicate,add(raw){
    const site=record(raw)
    if(!site)throw Error('This location needs a valid name, coordinates and source.')
    try{
      const data=read()
      if(duplicate(raw.name)||data.some(s=>fold(s.name)===fold(raw.name)))return false
      localStorage.setItem(storage,JSON.stringify([...data,raw]))
    }catch{throw Error('Could not save this site in your browser.')}
    sites.push(site)
    changed(site,true)
    return true
  }}
}
