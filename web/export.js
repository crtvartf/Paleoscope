import {names} from './glyphs.js'
import {citation} from './notebook.js'

// Export the person's research in the open dataset format (paleoscope-research/1).
// Server results (local/research/) are merged with this browser's personal sites, claims and feature links.
const format='paleoscope-research/1'
const slug=s=>String(s).toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g,'').replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'')
const hex=async text=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text)))]
  .map(b=>b.toString(16).padStart(2,'0')).join('')
async function claimId(site,url,note){
  const norm=note.toLowerCase().split(/\s+/).filter(Boolean).join(' ').replace(/\.+$/,'')
  return slug(site)+'-'+(await hex(url+'\n'+norm)).slice(0,8)
}
const stored=(key,fallback)=>{
  try{return JSON.parse(localStorage.getItem(key)??'')??fallback}catch{return fallback}
}
const glyph=key=>{
  key=key==='waste'?'midden':key
  return Object.hasOwn(names,key)?key:''
}

export async function exportResearch(){
  const docs=new Map()
  const doc=site=>docs.get(site)||docs.set(site,{site,claims:[]}).get(site)
  function add(site,claim){
    const claims=doc(site).claims
    const held=claims.find(c=>c.id===claim.id)
    if(!held)return claims.push(claim)
    for(const g of claim.glyphs)if(!held.glyphs.includes(g))held.glyphs.push(g)
  }
  const make=async(site,{note,url,glyphs=[],place='',kind='observation',part='',young=-1,old=-1,id})=>({
    id:id||await claimId(site,url,note),kind,note,glyphs,place,part,young,old,quote:'',author:'person',
    source:{url,title:new URL(url).hostname,credit:'',class:'independent'}})

  // The local server's own results, when there is a server (the static site has none).
  if(!document.documentElement.hasAttribute('data-public')){
    try{
      const response=await fetch('/api/research-export',{headers:{'X-Paleoscope':'research'}})
      const data=response.ok&&await response.json()
      if(data?.format===format&&Array.isArray(data.sites))
        for(const s of data.sites){
          const {claims=[],...rest}=s
          Object.assign(doc(s.site),rest)
          for(const c of claims)add(s.site,c)
        }
    }catch{/* offline or no server: browser data only */}
  }

  for(const s of stored('paleoscope.sites.v1',[])){
    const url=citation(s?.source)?.href
    if(!url||typeof s.name!=='string'||!s.name||typeof s.summary!=='string'||!s.summary.trim())continue
    const d=doc(s.name)
    if(!d.record&&Number.isFinite(s.lat)&&Number.isFinite(s.lon))
      d.record={country:s.country||'',lat:s.lat,lon:s.lon,summary:s.summary}
    // A dated personal site becomes a phase (years BP, as the site form records them); otherwise no dates.
    const dated=Number.isInteger(s.age)&&s.age>=0
    for(const c of s.research||[])add(s.name,c)
    if(s.images?.length)d.images=s.images
    if(s.references?.length&&!dated&&!s.feature)continue
    add(s.name,await make(s.name,{note:s.summary,url,glyphs:[glyph(s.feature)].filter(Boolean),
      ...dated?{kind:'phase',part:'Age estimate',young:s.age,old:s.age}:{}}))
  }

  // Personal board claims, remembering which dataset id each board id became.
  const ids=new Map()
  const prefix='paleoscope.board.v1.'
  for(const key of Object.keys(localStorage).filter(k=>k.startsWith(prefix))){
    const site=key.slice(prefix.length),board=stored(key,{})
    for(const c of board.claims||[]){
      if(c?.label!=='Personal'||typeof c.text!=='string'||!c.text.trim())continue
      const url=citation(c.url||board.sources?.find(s=>s.key===c.id)?.url)?.href
      if(!url)continue
      const id=await claimId(site,url,c.text.trim())
      ids.set(site+'\n'+c.id,id)
      add(site,await make(site,{id,note:c.text.trim(),url,glyphs:[glyph(c.symbol)].filter(Boolean)}))
    }
  }

  // Feature links become glyphs on the claim they point to; plain proposals become claims.
  for(const [owner,list] of Object.entries(stored('paleoscope.finds.v1',{}))){
    const cut=owner.indexOf('/'),site=cut<0?owner:owner.slice(0,cut),place=cut<0?'':owner.slice(cut+1)
    for(const f of Array.isArray(list)?list:[]){
      const g=glyph(f?.key),url=citation(f?.url)?.href
      if(!g||!url||f.retracted||typeof f.note!=='string'||!f.note.trim())continue
      const linked=ids.get(site+'\n'+f.claim)||(typeof f.claim==='string'&&f.claim.startsWith(slug(site)+'-')&&
        /-[0-9a-f]{8}$/.test(f.claim)?f.claim:'')
      add(site,await make(site,{id:linked||undefined,note:f.note.trim(),url,glyphs:[g],place}))
    }
  }
  const sites=[...docs.values()].filter(d=>d.claims.length||d.record)
  return new Blob([JSON.stringify({format,sites},null,2)+'\n'],{type:'application/json'})
}

export async function downloadResearch(){
  const blob=await exportResearch(),data=JSON.parse(await blob.text())
  const n=data.sites.reduce((t,s)=>t+s.claims.length,0)
  if(!n)return 'Nothing to export yet. Add a source to a personal claim, site or feature first.'
  const a=document.createElement('a')
  a.href=URL.createObjectURL(blob)
  a.download='paleoscope-research-'+new Date().toISOString().slice(0,10)+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
  return `Exported ${n} claim${n===1?'':'s'} from ${data.sites.length} site${data.sites.length===1?'':'s'}. Only claims with a source can be merged.`
}
