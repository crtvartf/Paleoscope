import {citation} from './notebook.js'
import {names} from './glyphs.js'
import {countryAt} from './region.js?v=2'

const storage='paleoscope.sites.v1'
const $=id=>document.getElementById(id)
const form=$('siteForm'),dialog=$('siteEditor'),prompt=$('placement')
const fields=form.elements
const error=form.querySelector('output')
let editing

function record({name,country,lat,lon,summary,age,source,feature}){
  if(![name,country,summary].every(s=>typeof s==='string'&&s.trim())||
      name in Object.prototype||!citation(source)||
      !Number.isFinite(lat)||Math.abs(lat)>90||!Number.isFinite(lon)||Math.abs(lon)>180||
      (age!==null&&(!Number.isInteger(age)||age<1||age>10000000))||
      (feature&&!Object.hasOwn(names,feature)))return
  const evidence=feature?[{keys:[feature],note:summary,url:source}]:[]
  const phases=[{status:age===null?'unknown':'reference',subject:name,young:age,old:age,
    basis:'Personal site',evidence:age===null?'No date supplied.':'Approximate age supplied with this record.',source}]
  return {name,country,lat,lon,summary,age,source,feature,phases,evidence,scope:'lead',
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

export function draftLead({site,country,lat,lon},summary,source){
  editSite()
  place(false)
  const values={name:site,country,lat,lon,summary,source}
  for(const [name,value] of Object.entries(values))fields.namedItem(name).value=value
  dialog.showModal()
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
    fields.siteFeature.add(new Option(names[key],key))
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
}
