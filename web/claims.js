import {phases} from './dates.js'
import {proposals} from './finds.js'

// Build the site's claim list only when the board is open. Keep source wording intact.
export function catalogueClaims(site){
  const entries=[]
  function add(label,text,url){
    if(text)entries.push({label,text,url:url||''})
  }
  add(site.local?'Personal site':'Site overview',site.summary,site.source)
  for(const p of phases(site)){
    if(p.basis==='Catalogue estimate'||p.basis==='Personal site')continue
    const category=({personal:'Personal hypothesis',hypothesis:'Hypothesis',reuse:'Later use'})[p.status]||'Chronology'
    add(category+' · '+p.subject,p.evidence,p.source)
    add('Counterpoint · '+p.subject,p.counter,p.response)
  }
  for(const s of [site,...site.places||[]]){
    for(const e of s.evidence)add(s===site?'Observation':s.name,e.note,e.url)
    for(const e of proposals(s))add('Personal proposal · '+s.name,e.note,e.url)
  }
  return entries
}

// Each response is scoped to the current site and excludes pending research.
export async function publishedClaims(site,signal,append){
  if(site.local)return
  for(const kind of ['Research','Videos']){
    let page=1
    while(!signal.aborted){
      const params=new URLSearchParams({site:site.name,kind,page})
      const response=await fetch('/api/library?'+params,{signal})
      if(!response.ok)throw Error('Library unavailable')
      const data=await response.json()
      if(signal.aborted)return
      const entries=[]
      for(const row of data.items){
        if(kind==='Research')entries.push({label:'Reviewed · '+row.credit,text:row.label,url:row.url})
        else for(const [t,text] of row.moments||[]){
          entries.push({label:'Video · '+row.label,text,url:row.url+'&t='+t+'s'})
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
  const ids=new Set()
  const validText=v=>typeof v==='string'&&v.trim().length>0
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
