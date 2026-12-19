const designs={
  melt:[
    ['Droplet','M12 2C10 6 6 9 6 13a6 6 0 0 0 12 0C18 9 14 6 12 2ZM9 13q0 3 3 3M5 22h14'],
    ['Ice shelf','M3 15V6l6-3 5 4 4-2 3 3v7M9 3v8l-2 3M14 7l2 5M2 16q3-2 5 0t5 0 5 0 5 0M2 20q3-2 5 0t5 0 5 0 5 0'],
    ['Rising water','M12 13V2M7 7l5-5 5 5M2 15q3-2 5 0t5 0 5 0 5 0M2 20q3-2 5 0t5 0 5 0 5 0']
  ],
  cold:[
    ['Snowflake','M12 2v20M3.3 7l17.4 10M3.3 17 20.7 7M9 4l3 3 3-3M9 20l3-3 3 3M4 10l4-1-1-4M17 19l-1-4 4-1M4 14l4 1-1 4M17 5l-1 4 4 1'],
    ['Icicles','M2 4h20M3 4l3 12L9 4l3 17 4-17 2 10 3-10'],
    ['Cooling','M5 14V5a3 3 0 0 1 6 0v9a4.5 4.5 0 1 1-6 0ZM8 12v6M18 5v11m-3-3 3 3 3-3']
  ],
  wave:[
    ['Breaker','M2 17c5-1 5-11 13-11 4 0 6 3 6 6-2-2-5-2-6 0-2 3 2 6 7 5M2 20q3 2 5 0t5 0 5 0 5 0'],
    ['Surge','M2 18c6 0 7-14 15-14 4 0 5 3 5 3-4-1-7 0-7 4 0 3 3 6 7 7H2ZM8 18q4-3 4-7'],
    ['Wave train','M2 8q5 0 6-5 2 6 7 5 3 0 4-3l3 3M2 14q5 0 6-5 2 6 7 5 3 0 4-3l3 3M2 20q5 0 6-5 2 6 7 5 3 0 4-3l3 3']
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
    for(const [i,[,,,,type]] of events.entries()){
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
    for(const [age,title,,,type] of events){
      draft[type]=[0,1,2].includes(saved[type])?saved[type]:0
      const row=document.createElement('fieldset')
      row.dataset.type=type
      const legend=document.createElement('legend')
      legend.textContent=title+'  ·  '+age.toLocaleString('en-US')+' BP'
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
  el('chooseEvents').onclick=open
  const route=()=>{if(location.hash==='#event-glyphs')open()}
  window.addEventListener('hashchange',route)
  apply();route()
}
