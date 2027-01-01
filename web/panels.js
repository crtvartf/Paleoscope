import {library} from './catalogue.js'
import {editSource,links} from './notebook.js'
import {glyph} from './glyphs.js'
import {openLibrary} from './library.js'
const $=q=>document.querySelector(q)

export function syncLayers(){
  const satellite=$('#satellite').checked
  $('#blendRow').hidden=!satellite
  const opacity=Number($('#blend').value)
  $('#opacity').textContent='Satellite '+opacity+'%'
  $('#reliefShare').textContent='Relief '+(100-opacity)+'%'
  $('#blend').setAttribute('aria-valuetext',opacity+'% satellite, '+(100-opacity)+'% relief')
  $('#satHint').hidden=!$('#region').hidden
  $('#labels').disabled=!$('#markers').checked
  $('#layerState').textContent=satellite&&!$('#region').hidden&&opacity?'Satellite':'Relief'
}
export function resetLayers(){
  for(const input of document.querySelectorAll('#display input')){
    if(input.type==='range')input.value=input.defaultValue
    else input.checked=input.defaultChecked
  }
  for(const input of document.querySelectorAll('#riverDock input'))input.checked=input.defaultChecked
  $('#rivers').dispatchEvent(new Event('change'))
  $('#satellite').dispatchEvent(new Event('change',{bubbles:true}))
  $('#coasts').dispatchEvent(new Event('change'))
  $('#markers').dispatchEvent(new Event('change',{bubbles:true}))
}
$('#display').addEventListener('viewchange',syncLayers)
$('#resetLayers').onclick=resetLayers
$('#blend').addEventListener('input',syncLayers)

function sourceLink(item){
  const a=document.createElement('a')
  a.href=item.url;a.target='_blank';a.rel='noopener noreferrer'
  a.textContent=item.label+' ↗'
  return a
}

function notebook(site){
  const host=$('#recentLinks')
  const sources=links(site)
  host.replaceChildren()
  if(!sources.length)host.textContent='Save a link with a note about what it shows.'
  for(const item of sources.slice(0,3)){
    const row=document.createElement('article')
    const edit=document.createElement('button')
    edit.textContent='Edit'
    edit.onclick=()=>editSource(site,item)
    row.append(sourceLink(item),edit)
    host.append(row)
  }
  if(sources.length){
    const more=document.createElement('button')
    more.textContent='Browse my sources · '+sources.length
    more.onclick=()=>openLibrary(site,'My sources')
    host.append(more)
  }
}
document.addEventListener('sourceschange',e=>{
  if($('#recentLinks')&&$('#detail h2').textContent===e.detail)notebook(e.detail)
})

export function gallery(site,items,total,records=null){
  const strip=$('#photoStrip')
  const photos=items.filter(item=>item.frame||item.thumbnail).slice(0,3)
  if(!total)return
  const button=document.createElement('button')
  button.setAttribute('aria-label','Browse sourced images of '+site)
  button.onclick=()=>openLibrary(site,'Images','',null,records)
  for(const photo of photos){
    const image=new Image()
    image.alt=image.title=photo.label
    image.loading='lazy';image.referrerPolicy='no-referrer'
    image.onerror=()=>{
      image.remove()
      if(!button.querySelector('img'))caption.textContent='Image sources · '+total
    }
    image.src=photo.thumbnail||'/api/thumbnail?frame='+encodeURIComponent(photo.frame)
    button.append(image)
  }
  const caption=document.createElement('span')
  caption.textContent=(photos.length?'Gallery':'Image sources')+' · '+total
  button.append(caption)
  strip.append(button)
}

function observations(host,entries,site){
  for(const item of entries.slice(0,6)){
    const article=document.createElement('article')
    const text=document.createElement('p')
    text.textContent=item.note
    article.append(text,sourceLink({url:item.url,label:item.place||'Source'}))
    host.append(article)
  }
  if(entries.length>6){
    const more=document.createElement('button')
    more.textContent='Browse all feature sources'
    more.onclick=()=>openLibrary(site,'Features')
    host.append(more)
  }
}

async function scans(s,host,signal,showPlace){
  const response=await library(new URLSearchParams({site:s.name,kind:'3D scans'}),{signal})
  if(!response.ok)throw Error(response.status)
  const {items,total}=await response.json()
  for(const item of items.slice(0,3)){
    const [label,place]=item.label.split(' · ')
    const article=document.createElement('article')
    const heading=document.createElement('strong')
    heading.textContent=label
    const location=document.createElement('p')
    const monument=s.places?.find(p=>p.name===place)
    if(monument){
      const button=document.createElement('button')
      button.textContent=place+' ›'
      button.onclick=()=>showPlace(monument)
      location.append(button)
    }else location.textContent=place||s.name
    const credit=document.createElement('div')
    credit.textContent=item.credit
    article.append(heading,location,credit,sourceLink({url:item.url,label:'Open 3D scan'}))
    host.append(article)
  }
  if(total>3){
    const more=document.createElement('button')
    more.textContent='View all '+total+' scans'
    more.onclick=()=>openLibrary(s.name,'3D scans')
    host.append(more)
  }
}

let request
export async function card(s,showPlace){
  request?.abort()
  const {signal}=request=new AbortController()
  const tabs=[...document.querySelectorAll('#detail [role=tab]')]
  const body=$('.siteBody')
  let loaded=false
  function select(index){
    tabs.forEach((tab,i)=>{
      tab.setAttribute('aria-selected',String(index===i))
      tab.tabIndex=index===i?0:-1
      document.getElementById(tab.getAttribute('aria-controls')).hidden=index!==i
    })
    body.scrollTop=0
    if(index===3)notebook(s.name)
    if(index===2&&!loaded){
      loaded=true
      const host=$('#artifacts')
      if(!s.local)scans(s,host,signal,showPlace).catch(()=>{
        if(!signal.aborted){host.textContent='Could not load scans.';loaded=false}
      })
    }
  }
  tabs.forEach((tab,i)=>{
    tab.onclick=()=>select(i)
    tab.onkeydown=e=>{
      const next={ArrowLeft:(i+3)%4,ArrowRight:(i+1)%4,Home:0,End:3}[e.key]
      if(next===undefined)return
      e.preventDefault();select(next);tabs[next].focus()
    }
  })
  select(0)
  $('#addSource').onclick=()=>editSource(s.name)
  const monuments=$('#monuments')
  for(const place of s.places||[]){
    const button=document.createElement('button')
    button.className='placeLink'
    if(place.tags.length)button.innerHTML=glyph(place.tags[0])
    button.append(place.name)
    button.onclick=()=>showPlace(place)
    monuments.append(button)
  }
  const records=(s.places||[]).flatMap(place=>place.evidence.map(item=>({...item,place:place.name})))
  for(const item of s.evidence){
    if(!records.some(e=>e.place&&e.url===item.url&&item.keys.every(k=>e.keys.includes(k))))records.push(item)
  }
  const finds=new Set(['tool','bead','point','ceramic','jewel','pigment','statue','remains','midden','track','layers','painting','petro','relief'])
  if(!s.places){
    const structures=records.filter(e=>e.part||e.keys.some(k=>!['carbon','submerged','sky','outcrop'].includes(k)&&!finds.has(k)))
    if(!structures.length)monuments.textContent='No individual monuments catalogued here yet.'
    else observations(monuments,structures,s.name)
  }
  const found=records.filter(e=>e.keys.some(k=>finds.has(k)))
  const host=$('#findRecords')
  if(found.length){
    host.innerHTML='<small>Recorded observations</small>'
    observations(host,found,s.name)
  }else host.textContent='No individual finds listed yet.'
  if(s.local)return gallery(s.name,s.images,s.images.length)
  try{
    const response=await library(new URLSearchParams({site:s.name,kind:'Images'}),{signal})
    if(!response.ok)return
    const {items,total}=await response.json()
    if(body.isConnected)gallery(s.name,items,total)
  }catch(error){if(!signal.aborted)console.warn('Photo preview unavailable',error)}
}
