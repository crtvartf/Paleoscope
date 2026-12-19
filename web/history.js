import {visiblePhases} from './dates.js'
import {citation} from './notebook.js'

const el=id=>document.getElementById(id)
const max=10000000
const clamp=(v,min,high)=>Math.min(high,Math.max(min,v))
const num=n=>Math.round(n).toLocaleString('en-US')
const toggles={includeProposals:'hypothesis',includePersonal:'personal',includeReuse:'reuse'}
const types={personal:'Your hypothesis',hypothesis:'Alternative date',reference:'Estimate',reuse:'Later use',unknown:'Undated'}

export function setupHistory(sites,render,collapse,selected){
  const dock=el('historyDock'),tracks=el('tracks'),axis=el('axis'),info=el('phaseInfo')
  const old=el('older'),young=el('younger'),sea=el('sea'),compare=el('compareSite')
  let pinned=[],expanded,calendar=false,end=0,span=24000,period=null,exclude=new Set(),focus
  let bounds={old:12000,young:4000}
  const filters=()=>({period,exclude})
  const active=()=>!!period||exclude.size>0
  const x=age=>100*(end+span-age)/span
  function date(age){
    // Editorial ages in this atlas were rounded from calendar dates relative to about 2000.
    if(!age)return 'Now'
    if(!calendar)return num(age)+' BP'
    return age>=2000?num(Math.max(1,age-2000))+' BCE':num(2000-age)+' CE'
  }
  const range=p=>p.old==null?'Undated':'≈ '+date(p.old)+(p.old===p.young?'':' – '+date(p.young))
  function label(){
    el('periodLabel').textContent=period?num(period.old)+'–'+num(period.young):exclude.size?'Filtered':''
    el('expandTime').firstElementChild.textContent=period?num(period.old)+'–'+num(period.young)+' BP':''
  }
  function show(site,p){
    info.querySelector('strong').textContent=site.name+' · '+p.subject
    info.querySelector('small').textContent=[range(p),types[p.status],p.basis].join(' · ')
    const texts=info.querySelectorAll('p'),links=info.querySelectorAll('a')
    for(const [i,url] of [p.source,p.response].entries()){
      texts[i].textContent=(i?p.counter:p.evidence)||''
      texts[i].hidden=!texts[i].textContent
      const href=citation(url)
      links[i].hidden=!href
      if(href)links[i].href=href.href
      else links[i].removeAttribute('href')
    }
    const mid=(p.old+p.young)/2
    el('zoomPhase').hidden=p.old==null
    el('zoomPhase').onclick=()=>{
      const pad=Math.max(50,Math.round((p.old-p.young)*.25))
      view(p.young-pad,p.old-p.young+pad*2)
    }
    el('phaseEarth').hidden=p.old==null||mid>24000
    el('phaseEarth').onclick=()=>{
      sea.value=mid
      sea.dispatchEvent(new Event('input'))
      info.hidden=true
    }
    info.hidden=false
  }
  info.querySelector('button').onclick=()=>info.hidden=true
  function drawTracks(){
    const scroll=tracks.scrollTop
    tracks.replaceChildren()
    for(const site of pinned){
      const header=document.createElement('div')
      header.className='trackName'
      const name=document.createElement('strong')
      name.textContent=site.name
      const remove=document.createElement('button')
      remove.textContent='×';remove.ariaLabel='Remove '+site.name+' from comparison'
      remove.onclick=()=>{pinned=pinned.filter(s=>s!==site);options();fit()}
      header.append(name,remove)
      tracks.append(header)
      const records=visiblePhases(site,filters()).sort((a,b)=>b.old-a.old)
      if(!records.length)header.append('Phases hidden by filters')
      const compact=pinned.length>1&&expanded!==site
      if(pinned.length>1&&records.length){
        const toggle=document.createElement('button')
        toggle.className='expandPhases'
        toggle.setAttribute('aria-expanded',!compact)
        toggle.textContent=compact?records.length+(records.length===1?' phase +':' phases +'):'Collapse −'
        toggle.onclick=()=>{expanded=compact?site:null;drawTracks()}
        header.insertBefore(toggle,remove)
      }
      // Stack nearby markers so each phase can still be selected at overview scale.
      const lanes=[]
      for(const p of records){
        const visible=p.old!=null&&p.old>=end&&p.young<=end+span
        if(compact&&!visible)continue
        const start=clamp(x(p.old),0,100),stop=clamp(x(p.young),0,100)
        let lane=compact&&lanes.find(l=>l.stop+100*20/axis.clientWidth<=start)
        if(!lane){
          const row=document.createElement('div')
          row.className='phaseTrack'
          tracks.append(row)
          lane={row}
          lanes.push(lane)
        }
        lane.stop=stop
        const title=p.subject+' · '+range(p)
        if(!compact){
          const caption=document.createElement('button')
          caption.className='trackText'
          caption.title=caption.textContent=title
          caption.onclick=()=>show(site,p)
          lane.row.append(caption)
        }
        if(visible){
          const bar=document.createElement('button')
          bar.className='phaseBar'
          bar.classList.toggle('instant',(stop-start)*axis.clientWidth/100<7)
          bar.style.left=start+'%'
          bar.style.width=(stop-start)+'%'
          bar.title=bar.ariaLabel=title
          bar.onclick=()=>show(site,p)
          lane.row.append(bar)
        }
      }
      if(compact&&records.length&&!lanes.length)header.append(records.some(p=>p.old!=null)?'Outside view':'Undated')
    }
    if(!pinned.length)tracks.textContent='Choose a site to compare phases, or drag the handles to filter the map.'
    tracks.scrollTop=scroll
  }
  function earth(){
    el('earthCursor').value=sea.value
    el('earthText').textContent=date(+sea.value)+' · '+el('level').textContent
    dock.style.setProperty('--cursor',x(+sea.value)+'%')
  }
  sea.addEventListener('input',earth)
  el('earthCursor').oninput=e=>{
    sea.value=e.target.value
    sea.dispatchEvent(new Event('input'))
  }
  function drawRange(){
    old.setCustomValidity('')
    old.value=bounds.old;young.value=bounds.young
    for(const [id,k] of [['oldHandle','old'],['youngHandle','young']]){
      const button=el(id)
      button.style.left=clamp(x(bounds[k]),0,100)+'%'
      button.setAttribute('aria-valuenow',bounds[k])
      button.setAttribute('aria-valuetext',date(bounds[k]))
      button.setAttribute('aria-valuemin',k==='old'?bounds.young:0)
      button.setAttribute('aria-valuemax',k==='young'?bounds.old:max)
      button.title=date(bounds[k])
    }
    el('spanFill').style.left=clamp(x(bounds.old),0,100)+'%'
    el('spanFill').style.right=100-clamp(x(bounds.young),0,100)+'%'
    el('interval').classList.toggle('applied',!!period)
    el('clearPeriod').disabled=!period
    label()
  }
  function draw(){
    if(dock.hidden)return
    drawTracks()
    axis.replaceChildren()
    const n=axis.clientWidth<540?2:4
    for(let i=0;i<=n;i++){
      const tick=document.createElement('span')
      tick.textContent=date(Math.round(end+span*(1-i/n)))
      tick.style.left=100*i/n+'%'
      axis.append(tick)
    }
    drawRange()
    earth()
  }
  function view(low,size){
    span=clamp(Math.round(size),100,max)
    end=clamp(Math.round(low),0,max-span)
    info.hidden=true
    draw()
  }
  function fit(){
    const records=pinned.flatMap(s=>visiblePhases(s,filters())).filter(p=>p.old!=null)
    let low=records.length?Math.min(...records.map(p=>p.young)):0
    let high=records.length?Math.max(...records.map(p=>p.old)):24000
    if(period){low=Math.min(low,period.young);high=Math.max(high,period.old)}
    else bounds={old:high,young:low}
    const pad=records.length?Math.max(100,Math.round((high-low)*.12)):0
    const unit=10**Math.max(0,Math.floor(Math.log10(high-low+2*pad))-1)
    const start=Math.max(0,Math.floor((low-pad)/unit)*unit)
    view(start,Math.ceil((high+pad-start)/(unit*4))*unit*4)
  }
  function options(){
    compare.replaceChildren(new Option(pinned.length?'+ Compare site':'+ Choose site',''))
    for(const s of sites)if(!pinned.includes(s))compare.add(new Option(s.name,s.name))
  }
  function pin(s){
    expanded=null
    if(s&&!pinned.includes(s))pinned.unshift(s)
    options();fit()
    tracks.scrollTop=0
  }
  compare.onchange=()=>pin(sites.find(s=>s.name===compare.value))
  function open(site){
    if(innerWidth<=740)collapse(false)
    el('eventClose').click()
    dock.hidden=false
    focus=site
    pin(site)
  }
  function close(){
    dock.hidden=true
    info.hidden=true
    focus=null
  }
  el('showHistory').onclick=el('expandTime').onclick=()=>open(selected())
  el('closeHistory').onclick=close
  el('era').onclick=e=>{
    calendar=!calendar
    e.currentTarget.textContent=calendar?'BCE/CE':'BP'
    info.hidden=true;draw()
  }
  function zoom(factor,anchor=.5){
    const size=clamp(span*factor,100,max)
    view(end+(span-size)*(1-anchor),size)
  }
  el('zoomHistory').onclick=()=>zoom(.5)
  el('outHistory').onclick=()=>zoom(2)
  el('fitHistory').onclick=fit
  axis.onwheel=e=>{
    e.preventDefault()
    zoom(e.deltaY>0?1.25:.8,(e.clientX-axis.getBoundingClientRect().left)/axis.clientWidth)
  }
  function clear(){
    period=null
    drawRange()
  }
  el('clearPeriod').onclick=()=>{clear();render()}
  function apply(){
    period={...bounds}
    el('limitAge').checked=false
    drawRange()
    render()
  }
  old.oninput=young.oninput=()=>old.setCustomValidity('')
  el('periodForm').onsubmit=e=>{
    e.preventDefault()
    if(+old.value<+young.value){
      old.setCustomValidity('From must be the older age.');old.reportValidity();return
    }
    bounds={old:+old.value,young:+young.value}
    apply()
    if(bounds.old>end+span||bounds.young<end)fit()
  }
  for(const [id,key] of Object.entries(toggles))el(id).onchange=e=>{
    if(e.target.checked)exclude.delete(key)
    else exclude.add(key)
    info.hidden=true;label();draw();render()
  }
  function edge(key,value){
    bounds[key]=clamp(Math.round(value),key==='old'?bounds.young:0,key==='young'?bounds.old:max)
    old.setCustomValidity('')
    drawRange()
  }
  for(const [id,key] of [['axis',null],['oldHandle','old'],['youngHandle','young']]){
    const target=el(id)
    target.onpointerdown=e=>{
      if(e.button!==0)return
      const rect=axis.getBoundingClientRect(),initial=end,original={...bounds},start=e.clientX
      target.setPointerCapture(e.pointerId)
      target.onpointermove=ev=>{
        if(ev.pointerId!==e.pointerId)return
        if(key)edge(key,end+span*(1-(ev.clientX-rect.left)/rect.width))
        else view(initial+(ev.clientX-start)*span/rect.width,span)
      }
      target.onpointerup=target.onpointercancel=target.onlostpointercapture=ev=>{
        if(ev.pointerId!==e.pointerId)return
        target.onpointermove=target.onpointerup=target.onpointercancel=target.onlostpointercapture=null
        if(!key)return
        if(ev.type==='pointerup')apply()
        else{bounds=original;drawRange()}
      }
    }
    if(key)target.onkeydown=e=>{
      if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return
      e.preventDefault()
      edge(key,bounds[key]+(['ArrowLeft','ArrowUp'].includes(e.key)?1:-1)*Math.max(1,Math.round(span/200)))
      apply()
    }
  }
  new ResizeObserver(()=>{if(!dock.hidden)draw()}).observe(axis)
  return {open,filters,active,clear,close,
    refresh(site){
      if(dock.hidden)return
      if(site&&site!==focus)pin(site)
      else drawTracks()
      focus=site
    },
    escape(){
      if(dock.hidden)return false
      if(!info.hidden)info.hidden=true
      else close()
      return true
    },
    reset(){
      close();exclude.clear();pinned=[];clear()
      for(const id of Object.keys(toggles))el(id).checked=true
    }}
}
