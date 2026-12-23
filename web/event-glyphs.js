import {setWreck} from './glyphs.js'
const designs={
  shipwreck:[
    ['Listing hull','M3 9l18 6-5 3M3 9l1 5 3 2M11 11l3-9m-5 2 9 3M2 19q2-2 5 0t5 0 5 0 5 0'],
    ['Split keel','M2 2.5l8 4.08-2 2.72 3 5.44H7Q3 12.02 2 2.5ZM22 2.5l-8 4.08 2 2.72-3 5.44h4q4-2.72 5-12.24ZM2 20.18q2-2.72 5 0t5 0 5 0 5 0'],
    ['Sunken mast','M2 3.62q2-2.24 5 0t5 0 5 0 5 0M3 14.79l18 2.24-4 4.47H8zM11 14.79l3-7.82M9 9.21l8 2.24']
  ],
  comet:[
    ['Fireball','M8 9a5 5 0 1 0 6 6M8 9l10-7m-4 13 8-11m-10 7 6-5M2 21h20'],
    ['Crater','M18 2l-5 6m9-4-5 6M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM2 17l5 1q5 6 10 0l5-1M6 14l-3-3m15 3 3-3'],
    ['Strike','M11 5l-3 6 5-2-2 6 9-12-5 2 1-3ZM2 20h20M7 17l-4-4m13 4 5-6']
  ],
  melt:[
    ['Droplet','M12 2C10 6 6 9 6 13a6 6 0 0 0 12 0C18 9 14 6 12 2ZM9 13q0 3 3 3M5 22h14'],
    ['Ice shelf','M3 15V6l6-3 5 4 4-2 3 3v7M9 3v8l-2 3M14 7l2 5M2 16q3-2 5 0t5 0 5 0 5 0M2 20q3-2 5 0t5 0 5 0 5 0'],
    ['Rising water','M12 13V2M7 7l5-5 5 5M2 15q3-2 5 0t5 0 5 0 5 0M2 20q3-2 5 0t5 0 5 0 5 0']
  ],
  cold:[
    ['Snowflake','M12 2v20M3.3 7l17.4 10M3.3 17 20.7 7M9 4l3 3 3-3M9 20l3-3 3 3M4 10l4-1-1-4M17 19l-1-4 4-1M4 14l4 1-1 4M17 5l-1 4 4 1'],
    ['Icicles','M2 2.5h20M3 2.5l3 13.41L9 2.5l3 19 4-19 2 11.18 3-11.18'],
    ['Cooling','M5 14V5a3 3 0 0 1 6 0v9a4.5 4.5 0 1 1-6 0ZM8 12v6M18 5v11m-3-3 3 3 3-3']
  ],
  wave:[
    ['Curl and swell','M3 18c4-1 5-15 13-15 3.5 0 6 3 6 6.5-2-2-5.5-1.8-6 1.5-.6 3.6 2 6.5 6 7M2 21.5q2.5-2 5 0t5 0 5 0 5 0M2 18h1'],
    ['Surge','M2 21.54c6 0 7-19.04 15-19.04 4 0 5 4.08 5 4.08-4-1.36-7 0-7 5.44 0 4.08 3 8.16 7 9.52H2ZM8 21.54q4-4.08 4-9.52'],
    ['Wave train','M2 8.06q5 0 6-5.56 2 6.67 7 5.56 3 0 4-3.33l3 3.33M2 14.72q5 0 6-5.56 2 6.67 7 5.56 3 0 4-3.33l3 3.33M2 21.39q5 0 6-5.56 2 6.67 7 5.56 3 0 4-3.33l3 3.33']
  ],
  eruption:[
    ['Eruption','M2 21l7-11h6l7 11H2Zm6-9 3 3 2-3 3 2M12 6V2M7 7 4 4M17 7l3-3'],
    ['Ash plume','M2 21l7-8h6l7 8H2ZM10 10 8 8C2 8 3 2 9 4c1-3 6-3 7 0 5-1 6 4 0 4l-2 2'],
    ['Lava flow','M2 21q5-4 7-12h6q2 8 7 12M12 9l2 5-4 2 4 5M11 5Q8 1 4 4M14 5q2-4 6-2']
  ]
}

const el=id=>document.getElementById(id)
function icon(path,cls=''){
  return '<svg class="'+cls+'" viewBox="0 0 24 24" aria-hidden="true"><path d="'+path+'"/></svg>'
}

export function eventPicker(events,markers){
  const key='paleoscope.eventGlyphs.v1'
  const dialog=el('eventPicker'),host=el('eventOptions')
  let saved={},draft
  try{saved=JSON.parse(localStorage.getItem(key))||{}}catch{}
  function apply(){
    setWreck(designs.shipwreck[saved.shipwreck]?.[1]||designs.shipwreck[0][1])
    for(const [i,{glyph:type}] of events.entries()){
      if(!designs[type])continue
      const index=[0,1,2].includes(saved[type])?saved[type]:0
      markers[i].querySelector('svg')?.remove()
      markers[i].insertAdjacentHTML('afterbegin',icon(designs[type][index][1]))
    }
  }
  function mark(){
    const choices=[]
    for(const row of host.children){
      const index=draft[row.dataset.type]
      choices.push('ABC'[index])
      for(const [i,button] of row.querySelectorAll('button').entries())button.setAttribute('aria-pressed',i===index)
    }
    el('eventChoices').textContent=choices.join(' · ')
  }
  function open(){
    if(dialog.open)return
    draft={}
    host.replaceChildren()
    // One row per glyph type: events that share a glyph share its row, and a type no event uses keeps its own name.
    const named=new Map()
    for(const e of events)named.set(e.glyph,[...(named.get(e.glyph)||[]),e.title+'  ·  '+e.bp.toLocaleString('en-US')+' BP'])
    for(const [type,title] of [['shipwreck','Shipwreck · Water'],['comet','Comet impact']])if(!named.has(type))named.set(type,[title])
    for(const [type,titles] of named){
      if(!designs[type])continue
      draft[type]=[0,1,2].includes(saved[type])?saved[type]:0
      const row=document.createElement('fieldset')
      row.dataset.type=type
      const legend=document.createElement('legend')
      legend.textContent=titles.join(', ')
      row.append(legend)
      designs[type].forEach(([name,path],i)=>{
        const b=document.createElement('button')
        b.innerHTML=icon(path,'largeIcon')+icon(path)+'<span><b>'+'ABC'[i]+'</b> '+name+'</span>'
        b.onclick=()=>{draft[type]=i;mark()}
        row.append(b)
      })
      host.append(row)
    }
    mark()
    dialog.showModal()
  }
  dialog.querySelector('.close').onclick=()=>dialog.close()
  el('useGlyphs').onclick=()=>{
    try{localStorage.setItem(key,JSON.stringify(draft))}
    catch{el('eventChoices').textContent='Unable to save';return}
    saved=draft
    apply()
    dialog.close()
  }
  dialog.onclose=()=>{
    if(location.hash==='#event-glyphs')history.replaceState(null,'',location.pathname+location.search)
  }
  apply()
  if(document.documentElement.hasAttribute('data-public')||!['localhost','127.0.0.1','[::1]'].includes(location.hostname))return
  const route=()=>{if(location.hash==='#event-glyphs')open()}
  window.addEventListener('hashchange',route)
  route()
}
