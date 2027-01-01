import {library} from './catalogue.js'
import {youtube,siteMoments} from './moments.js'
import {links,editSource} from './notebook.js'
function stamp(seconds){
  return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60]
    .map(n=>String(n).padStart(2,'0')).join(':')
}

function link(url,label){
  const a=document.createElement('a')
  a.href=url
  a.target='_blank'
  a.rel='noopener'
  a.textContent=label+' ↗'
  return a
}

const dialog=document.querySelector('#library')
const $=selector=>dialog.querySelector(selector)
const rows=$('#sourceRows'),query=$('#sourceQuery'),status=$('#sourceStatus')
const categories=$('#categories'),controls=$('#pageControls')
let site,kind,page,request,timer,counts,reference,scope
const personal='My sources',savedShots='My moments'
let catalogue=[]
export function librarySites(sites){catalogue=sites}

async function study(item,sourceSite=site){
  try{
    const {openStudy}=await import('./study.js')
    await openStudy(sourceSite,item,catalogue,()=>{
      if(!dialog.open)return
      categories.replaceChildren()
      load()
    })
  }catch{
    status.textContent='Video workspace unavailable. Reopen the library to retry.'
  }
}
document.addEventListener('studyvideo',e=>study(e.detail.item,e.detail.site))
$('#libraryAdd').onclick=()=>editSource(site)
document.addEventListener('sourceschange',event=>{
  if(!dialog.open||event.detail!==site)return
  kind=personal;page=1;query.value=''
  categories.replaceChildren()
  clearTimeout(timer);load()
})

function entry(item){
  const card=document.createElement('article')
  const host=new URL(item.url).hostname.replace(/^www\./,'')
  const credit=document.createElement('small')
  credit.textContent=[item.credit,host].filter(Boolean).join(' · ')
  card.append(credit)
  if(item.sample){
    const s=item.sample
    const age=document.createElement('strong')
    age.textContent=s.raw_date.toLocaleString('en-US')+' ± '+s.error+' ¹⁴C BP · uncalibrated'
    credit.textContent=[s.author,item.credit,s.license].join(' · ')
    card.append(age)
    if(s.calibrated_range){
      const calendar=document.createElement('div')
      calendar.textContent=s.calibrated_range.map(([young,old])=>old+'–'+young).join(' / ')+' cal BP · '+s.calibration_curve
      card.append(calendar)
    }
    for(const text of [s.label+' · '+s.lab, 'Material · '+(s.material||'Unspecified'),
      'Source · '+(s.source||'p3k14c'), 'Reference · '+(s.reference||'Not listed'),
      'Sample context unknown. A connection to construction has not been established.']){
      const p=document.createElement('div')
      p.textContent=text;card.append(p)
    }
    card.append(link(item.url,'View dataset'))
  }else if(item.thumbnail){
    const figure=document.createElement('figure')
    const photo=link(item.url,'')
    const image=new Image()
    image.alt=item.label;image.src=item.thumbnail;image.loading='lazy';image.referrerPolicy='no-referrer'
    image.onerror=()=>image.remove()
    photo.replaceChildren(image,item.label+' ↗')
    figure.append(photo)
    card.append(figure)
  }else if('frame' in item){
    const figure=document.createElement('figure')
    const time=Number.parseInt(new URL(item.url).searchParams.get('t'),10)
    if(item.frame){
      const image=new Image()
      image.loading='lazy'
      image.alt=item.label
      image.src='/api/thumbnail?frame='+encodeURIComponent(item.frame)
      image.onerror=()=>image.replaceWith('Open original')
      const full=link('media/'+item.frame,'')
      full.replaceChildren(image)
      full.title='Open local image'
      figure.append(full)
    }
    const caption=document.createElement('figcaption')
    caption.append(link(item.url,stamp(time)),item.frame?' · Local frame':' · Video only')
    figure.append(caption,item.label)
    card.append(figure)
  }else{
    card.append(link(item.url,item.label))
  }
  if(kind===personal){
    credit.textContent=item.type+' · '+host+' · This browser'
    const note=document.createElement('div')
    note.textContent=item.note
    const edit=document.createElement('button')
    edit.textContent='Edit source'
    edit.onclick=()=>editSource(site,item)
    card.append(note,edit)
  }
  if(item.moment){
    const note=document.createElement('p')
    note.textContent=item.note;card.append(note)
  }
  if(youtube(item.url)&&!('frame' in item)){
    const open=document.createElement('button')
    open.className='studyVideo'
    open.textContent=item.moment?'Revisit moment':'Study video'
    open.onclick=()=>study(item,item.parentSite||item.moment?.site||site)
    card.append(open)
  }
  if(item.moments){
    card.className='video'
    const notes=document.createElement('details')
    const summary=document.createElement('summary')
    summary.textContent=item.moments.length+' timestamped notes'
    notes.append(summary)
    for(const [t,text] of item.moments){
      const p=document.createElement('p')
      p.append(link(item.url+'&t='+t+'s',stamp(t)),' ',text)
      notes.append(p)
    }
    card.append(notes)
  }
  return card
}

async function load(){
  request?.abort()
  const controller=request=new AbortController()
  rows.replaceChildren()
  controls.hidden=true
  status.textContent='Loading…'
  try{
    const parent=scope?.find(row=>row.parentSite)?.parentSite
    const mine=scope?[]:links(site)
    const shots=siteMoments(parent||site).filter(row=>!scope||row.moment.place===site)
    let items,total,size=12
    const local=catalogue.find(s=>s.name===site&&s.local)
    let records=scope
    if(!scope&&local){
      records=[...local.references,...local.images,...local.evidence.map(e=>({kind:'Features',url:e.url,label:e.note}))]
      if(!local.references.some(r=>r.url===local.source))
        records.unshift({kind:'References',url:local.source,label:site,credit:'Personal site'})
    }
    if(records){
      counts={}
      if(shots.length||kind===savedShots)counts[savedShots]=shots.length
      for(const row of records)counts[row.kind]=(counts[row.kind]||0)+1
      const term=query.value.trim().toLowerCase()
      const matches=records.filter(row=>row.kind===kind&&[row.label,row.url,row.credit].join(' ').toLowerCase().includes(term))
      total=matches.length
      items=matches.slice((page-1)*size,page*size)
    }else if(reference){
      counts={References:1}
      const item={url:reference,label:site,credit:'Personal site'}
      items=[item].filter(i=>(i.label+' '+i.url).toLowerCase().includes(query.value.toLowerCase().trim()))
      total=items.length
    }else if((kind!==personal&&kind!==savedShots)||!counts){
      const params=new URLSearchParams({site,kind,page,q:kind===personal||kind===savedShots?'':query.value})
      const response=await library(params,{signal:controller.signal})
      if(!response.ok)throw Error(response.status)
      const data=await response.json()
      if(controller.signal.aborted)return
      counts=data.counts
      items=data.items;total=data.total;size=data.size
    }
    if(kind===personal||kind===savedShots){
      const q=query.value.toLowerCase().trim()
      const matches=(kind===personal?mine:shots).filter(item=>[item.label,item.url,item.type,item.note].join(' ').toLowerCase().includes(q))
      total=matches.length
      items=matches.slice((page-1)*size,page*size)
    }
    if(!categories.children.length){
      for(const [name,count] of Object.entries(scope?counts:{...counts,[personal]:mine.length,...(shots.length||kind===savedShots?{[savedShots]:shots.length}:{})})){
        const button=document.createElement('button')
        button.dataset.kind=name
        button.textContent=name+' · '+count.toLocaleString()
        button.onclick=()=>{
          kind=name;query.value='';page=1
          clearTimeout(timer);load()
        }
        categories.append(button)
      }
    }
    for(const button of categories.children)button.setAttribute('aria-pressed',String(button.dataset.kind===kind))
    rows.classList.toggle('images',kind==='Images')
    rows.append(...items.map(entry))
    rows.scrollTop=0
    controls.hidden=total<=size
    $('#prevPage').disabled=page===1
    $('#nextPage').disabled=page*size>=total
    status.textContent=total?((page-1)*size+1)+'–'+Math.min(page*size,total)+' of '+total.toLocaleString():'No matches in '+kind
  }catch(error){
    if(!controller.signal.aborted)status.textContent='Could not load sources. Close and reopen to retry.'
  }
}

export function openLibrary(name,category='References',term='',source=null,records=null){
  scope=records
  $('#libraryAdd').hidden=!!scope
  reference=source
  site=name;kind=category;page=1;counts=null
  $('#libraryTitle').textContent=name
  categories.replaceChildren()
  query.value=term
  dialog.showModal()
  load()
}
$('.close').onclick=()=>dialog.close()
dialog.onclose=()=>{clearTimeout(timer);request?.abort();rows.replaceChildren()}
query.oninput=()=>{
  request?.abort()
  clearTimeout(timer)
  page=1
  controls.hidden=true
  timer=setTimeout(load,160)
}
$('#prevPage').onclick=()=>{page--;load()}
$('#nextPage').onclick=()=>{page++;load()}
