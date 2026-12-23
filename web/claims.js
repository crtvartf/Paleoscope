import {library} from './catalogue.js'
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
      if(e.claim)continue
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
    if(p.claim||p.basis==='Catalogue estimate'||p.basis==='Personal site')continue
    const category=({personal:'Personal hypothesis',hypothesis:'Hypothesis',reuse:'Later use'})[p.status]||'Chronology'
    if(p.evidence)entries.push({name:p.subject,label:category+' · '+p.subject,text:p.evidence,url:p.source||'',symbol:'clock'})
    if(p.counter)entries.push({name:p.subject,label:'Counterpoint · '+p.subject,text:p.counter,url:p.response||'',symbol:'clock'})
  }
  for(const item of site.research||[]){
    const url=item.source?.url
    if(!item.note||!url)continue
    const symbol=(item.glyphs||[]).find(k=>Object.hasOwn(names,k))||'claim'
    const label=(item.source.class==='independent'?'Independent voice':'Curated source')+(item.local?' · My research':'')
    const name=names[symbol]||'Research claim'
    // The quote lets a reader check the claim against its source in the Sources dialog.
    const refs=item.quote?{refs:[{id:item.id,title:item.source.title,credit:item.source.credit,url,quote:item.quote}]}:{}
    entries.push({name:item.place&&item.place!==site.name?name+' · '+item.place:name,label,
      text:item.note,url,symbol,claimId:item.id,local:!!item.local,...refs})
  }
  return entries
}

// Each response is scoped to the current site.
export async function publishedClaims(site,signal,append){
  if(site.local)return
  let page=1
  while(!signal.aborted){
    const params=new URLSearchParams({site:site.name,kind:'Videos',page})
    const response=await library(params,{signal})
    if(!response.ok)throw Error('Library unavailable')
    const data=await response.json()
    if(signal.aborted)return
    const entries=[]
    for(const row of data.items){
      for(const [t,text] of row.moments||[]){
        entries.push({symbol:'video',label:'Video · '+row.label,text,url:row.url+'&t='+t+'s'})
      }
    }
    if(entries.length)append(entries)
    if(!data.items.length||page*data.size>=data.total)break
    page++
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
