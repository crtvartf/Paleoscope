import {library,published} from './catalogue.js'
import {siteMoments} from './moments.js'
import {phases} from './dates.js'
import {names} from './glyphs.js'
import {proposals} from './finds.js'

// Build the site's claim list only when the board is open. Keep source wording intact.
export function catalogueClaims(site){
  const entries=[]
  for(const item of siteMoments(site.name)){
    entries.push({name:item.label,label:'Personal video · '+item.moment.id,text:item.note,
      url:item.url,symbol:item.moment.symbol||'video'})
  }
  // Put individual monuments first, then expose each documented feature in its own right.
  for(const place of site.places||[]){
    if(!place.unmapped)entries.push({name:place.name,label:place.name,text:place.summary,url:place.source,symbol:place.tags[0]})
  }
  for(const s of [site,...site.places||[]]){
    for(const e of s.evidence){
      if(e.research)continue
      const monument=s!==site&&e.note===s.summary
      for(const symbol of e.keys){
        if(monument&&symbol===s.tags[0])continue
        const name=names[symbol]+(s===site?'':' · '+s.name)
        entries.push({name,label:s===site?'Observation':s.name,text:e.note,url:e.url,symbol})
      }
    }
    for(const e of proposals(s)){
      if(e.claim)continue
      const symbol=e.key==='waste'?'midden':e.key
      entries.push({name:names[symbol]+' · '+s.name,label:'Personal proposal · '+s.name,text:e.note,url:e.url,symbol})
    }
  }
  for(const p of phases(site)){
    if(p.research||p.basis==='Catalogue estimate'||p.basis==='Personal site')continue
    const category=({personal:'Personal hypothesis',hypothesis:'Hypothesis',reuse:'Later use'})[p.status]||'Chronology'
    if(p.evidence)entries.push({name:p.subject,label:category+' · '+p.subject,text:p.evidence,url:p.source||'',symbol:'clock'})
    if(p.counter)entries.push({name:p.subject,label:'Counterpoint · '+p.subject,text:p.counter,url:p.response||'',symbol:'clock'})
  }
  if(!published)for(const item of site.research||[]){
    if(!item.note||!item.url)continue
    const symbol=Object.hasOwn(names,item.glyph)?item.glyph:'claim'
    const source=item.sourceClass==='independent'?'Independent voice':'Curated source'
    entries.push({name:names[symbol]||'Research claim',label:'Unreviewed research · '+source,
      text:item.note,url:item.url,symbol,research:true})
  }
  return entries
}

export const advice={
  wrong_or_uncertain_site:'Check location',weak_evidence:'Check evidence',unsupported:'Check wording',
  conflict:'Check for contradiction',unchecked:'Awaiting check',check_sequence:'Check dating context',
  missing_quote:'Missing quotation',untestable:'Missing test'
}

// Private drafts are requested only for the open catalogue site on loopback.
export async function researchClaims(site,signal){
  if(site.local||published)return
  const response=await fetch('/api/research',{method:'POST',signal,
    headers:{'Content-Type':'application/json','X-Paleoscope':'research'},
    body:JSON.stringify({action:'site-claims',site:site.name})})
  if(!response.ok)throw Error('Drafts unavailable')
  const {report}=await response.json()
  const items=[...report.findings,...report.flagged].map(f=>{
    const refs=f.citations
    const type={interpretation:'Source interpretation',hypothesis:'Hypothesis',observation:'Observation'}[f.category]
    const topic=f.topics.find(t=>t!=='Other')
    const symbol=f.glyphHints.find(k=>Object.hasOwn(names,k))||'claim'
    const title=topic||names[symbol]||type
    const label=(f.screen?advice[f.screen]:'Draft')+' · '+type
    return {name:title,label,text:f.claim,symbol,url:refs[0].url,refs,test:f.test,
      topics:f.topics,grouping:f.screen?'review':'draft',screen:f.screen}
  })
  return {items,pairs:report.comparisons||[]}
}

// Each response is scoped to the current site and excludes pending research.
export async function publishedClaims(site,signal,append){
  if(site.local)return
  for(const kind of ['Research','Videos']){
    let page=1
    while(!signal.aborted){
      const params=new URLSearchParams({site:site.name,kind,page})
      const response=await library(params,{signal})
      if(!response.ok)throw Error('Library unavailable')
      const data=await response.json()
      if(signal.aborted)return
      const entries=[]
      for(const row of data.items){
        if(kind==='Research')entries.push({symbol:'claim',label:'Reviewed · '+row.credit,text:row.label,url:row.url})
        else for(const [t,text] of row.moments||[]){
          entries.push({symbol:'video',label:'Video · '+row.label,text,url:row.url+'&t='+t+'s'})
        }
      }
      if(entries.length)append(entries)
      if(!data.items.length||page*data.size>=data.total)break
      page++
    }
  }
}

export const newBoard=()=>({claims:[],nodes:[],edges:[]})
export function validBoard(data){
  if(!data||!['claims','nodes','edges'].every(k=>Array.isArray(data[k])))return false
  if(data.sources!==undefined&&(!Array.isArray(data.sources)||
     !data.sources.every(s=>s&&typeof s.key==='string'&&typeof s.url==='string')))return false
  const ids=new Set()
  const validText=v=>typeof v==='string'&&v.trim().length>0
  if(data.groupNames!==undefined&&(!data.groupNames||typeof data.groupNames!=='object'||
     Array.isArray(data.groupNames)||!Object.values(data.groupNames).every(v=>validText(v)&&v.length<=80)))return false
  for(const node of [...data.claims,...data.nodes]){
    if(!node||!validText(node.id)||ids.has(node.id)||!validText(node.text)||
       !validText(node.label)||typeof node.url!=='string')return false
    ids.add(node.id)
  }
  const claims=new Set(data.claims.map(c=>c.id)),nodes=new Set(data.nodes.map(n=>n.id))
  return data.nodes.every(n=>[n.x,n.y].every(v=>Number.isFinite(v)&&Math.abs(v)<1e7)&&
    (!n.claim||claims.has(n.claim))&&(!n.group||validText(n.group)))&&
    data.edges.every(e=>e&&nodes.has(e.a)&&nodes.has(e.b)&&e.a!==e.b&&
      ['Related','Supports','Challenges'].includes(e.type))
}

export function removeCard(data,id){
  const group=data.nodes.find(n=>n.id===id)?.group
  data.nodes=data.nodes.filter(n=>n.id!==id)
  data.edges=data.edges.filter(e=>e.a!==id&&e.b!==id)
  if(group){
    const members=data.nodes.filter(n=>n.group===group)
    if(members.length===1)delete members[0].group
  }
}

// Save complete, undoable operations. Pointer movement never writes to storage.
export function journal(site){
  const key='paleoscope.board.v1.'+site.name
  let stored=localStorage.getItem(key)
  const data=stored===null?newBoard():JSON.parse(stored)
  if(!validBoard(data))throw Error('Invalid board')
  let states=[data],index=0
  function save(next){
    if(!validBoard(next))throw Error('Could not validate the board.')
    if(localStorage.getItem(key)!==stored)throw Error('Board changed elsewhere. Reopen to reload.')
    const raw=JSON.stringify(next)
    localStorage.setItem(key,raw)
    stored=raw
  }
  return {
    get value(){return states[index]},
    get canUndo(){return index>0},
    get canRedo(){return index+1<states.length},
    change(edit){
      const next=structuredClone(states[index])
      edit(next)
      if(next.groupNames){
        const groups=new Set(next.nodes.map(n=>n.group))
        for(const id of Object.keys(next.groupNames))if(!groups.has(id))delete next.groupNames[id]
      }
      save(next)
      states=states.slice(Math.max(0,index-39),index+1)
      states.push(next)
      index=states.length-1
    },
    go(delta){
      const next=states[index+delta]
      if(next){save(next);index+=delta}
    }
  }
}
