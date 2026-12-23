import {depth} from './coast.js'
import {phases,shown} from './dates.js'
import {citation} from './notebook.js'

const el=id=>document.getElementById(id)
const max=10000000
const clamp=(v,min,high)=>Math.min(high,Math.max(min,v))
const num=n=>Math.round(n).toLocaleString('en-US')
const types={personal:'Your hypothesis',hypothesis:'Alternative date',reference:'Estimate',reuse:'Later use',unknown:'Undated'}

export function setupHistory(sites,fold,closePanels,selected){
  const dock=el('historyDock'),tracks=el('tracks'),axis=el('axis'),info=el('phaseInfo')
  const sea=el('sea'),compare=el('compareSite'),results=el('compareResults')
  let pinned=[],expanded,all,end=0,span=24000,focus
  const x=age=>100*(end+span-age)/span
  const date=age=>num(age)+' BP'
  const range=p=>p.old==null?'Undated':'≈ '+(p.old===p.young?'':num(p.old)+'–')+date(p.young)
  const choice=document.createElement('select')
  choice.id='phaseChoice'
  choice.ariaLabel='Choose a phase at this position'
  info.querySelector('strong').before(choice)
  function show(site,p,group=[p]){
    choice.hidden=group.length<2
    choice.replaceChildren(...group.map((entry,i)=>new Option(entry.subject+' · '+range(entry),i)))
    choice.selectedIndex=group.indexOf(p)
    choice.onchange=()=>show(site,group[choice.selectedIndex],group)
    info.scrollTop=0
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
      const records=phases(site).sort((a,b)=>b.old-a.old)
      const row=document.createElement('div')
      row.className='trackName'
      const name=document.createElement('button')
      name.className='expandPhases'
      name.setAttribute('aria-expanded',expanded===site)
      name.textContent=site.name
      name.title=site.name+' · Show individual phases'
      name.onclick=()=>{expanded=expanded===site?null:site;all=null;drawTracks()}
      const rails=document.createElement('div')
      const meta=document.createElement('div')
      meta.className='trackMeta'
      const dated=records.filter(p=>p.old!=null)
      const remove=document.createElement('button')
      remove.textContent='×';remove.ariaLabel='Remove '+site.name+' from comparison'
      remove.onclick=()=>{pinned=pinned.filter(s=>s!==site);clearSearch();fit()}
      const summary=document.createElement('button')
      summary.textContent=!dated.length?'Undated':
        records.length>1?records.length+' phases':range(records[0])
      summary.onclick=()=>records.length===1?show(site,records[0]):name.click()
      meta.append(summary,remove)
      row.append(name,rails,meta)
      tracks.append(row)
      // Collapse only overlapping marks at this scale. The source intervals stay intact.
      const marks=[]
      const pixel=100/Math.max(1,axis.clientWidth)
      let more=0
      for(const [i,p] of records.entries()){
        const title=p.subject+' · '+(p.old==null?'':p.old===p.young?'Point · ':'Period · ')+range(p)
        if(expanded===site&&all!==site&&!shown(p,i))more++
        else if(expanded===site){
          const caption=document.createElement('button')
          caption.className='trackText'
          caption.title=caption.textContent=title
          caption.onclick=()=>show(site,p)
          tracks.append(caption)
        }
        if(p.old==null||p.old<end||p.young>end+span)continue
        const start=clamp(x(p.old),0,100),stop=clamp(x(p.young),0,100)
        const last=marks.at(-1)
        if(last&&start<=last.stop+12*pixel){
          last.stop=Math.max(last.stop,stop)
          last.phases.push(p)
          last.titles.push(title)
        }else marks.push({start,stop,phases:[p],titles:[title]})
      }
      if(more){
        const button=document.createElement('button')
        button.className='trackText trackMore'
        button.textContent='Show '+more+' more phases'
        button.onclick=()=>{all=site;drawTracks()}
        tracks.append(button)
      }
      if(!marks.length){rails.textContent=dated.length?'Outside view':'—';continue}
      rails.className='phaseTrack'
      for(const {start,stop,phases:group,titles} of marks){
        const bar=document.createElement('button')
        bar.className='phaseBar'
        bar.classList.toggle('instant',group.every(p=>p.old===p.young))
        bar.classList.toggle('combined',group.length>1)
        bar.style.left=(start+stop)/2+'%'
        bar.style.width=(stop-start)+'%'
        bar.title=bar.ariaLabel=titles.join('\n')
        bar.onclick=()=>show(site,group[0],group)
        rails.append(bar)
      }
    }
    tracks.scrollTop=scroll
  }
  const cursor=el('earthCursor')
  function earth(){
    const age=+sea.value
    cursor.value=age
    el('chronoAge').textContent=age?date(age):'Today'
    el('earthText').textContent=el('level').textContent
    const inside=age>=end&&age<=end+span
    dock.style.setProperty('--cursor',inside?x(age)+'%':'-100%')
    cursor.classList.toggle('outside',!inside)
  }
  function curve(){
    const low=Math.ceil(end/50)*50,high=Math.min(24000,Math.floor((end+span)/50)*50)
    const points=[]
    if(high>=low){
      const samples=[high]
      for(let t=Math.floor((high-1)/1000)*1000;t>low;t-=1000)samples.push(t)
      for(const age of [...samples,low])points.push(x(age)*4.8+','+(4+depth(age)*.30))
    }
    el('historyCurve').innerHTML=points.length?'<polygon points="'+x(high)*4.8+',48 '+points.join(' ')+' '+x(low)*4.8+',48" fill="#58cfc633"/><polyline points="'+points.join(' ')+'" fill="none" stroke="#6bdece" stroke-width="2" vector-effect="non-scaling-stroke"/>':''
    cursor.disabled=high<=low
    cursor.min=low;cursor.max=Math.max(low,high)
    cursor.style.left='calc('+clamp(x(high),0,100)+'% - 7px)'
    cursor.style.width='calc('+Math.max(0,x(low)-x(high))+'% + 14px)'
    cursor.hidden=cursor.disabled
    el('earthRail').classList.toggle('noEarth',cursor.disabled)
    earth()
  }
  sea.addEventListener('input',earth)
  cursor.oninput=()=>{
    sea.value=cursor.value
    sea.dispatchEvent(new Event('input'))
  }
  // The range covers only the visible dates. Holding past either edge widens the window on that side.
  const rail=el('earthRail')
  cursor.onpointerdown=e=>{
    if(e.button!==0||!e.isPrimary||rail.onpointermove)return
    e.preventDefault()
    cursor.focus({preventScroll:true})
    rail.setPointerCapture(e.pointerId)
    let frame,last=performance.now(),carry=0,clientX=e.clientX
    function scrub(now){
      if(dock.hidden||!rail.hasPointerCapture(e.pointerId))return
      const rect=rail.getBoundingClientRect()
      const fraction=(clientX-rect.left)/rect.width
      const direction=fraction<=0?1:fraction>=1?-1:0
      const speed=Math.max(500,Math.min(span,24000))*(.25+Math.min(1,Math.abs(fraction-clamp(fraction,0,1))*5))
      carry=direction?carry+direction*speed*Math.min(80,now-last)/1000:0
      last=now
      const shift=Math.trunc(carry/50)*50
      if(shift){
        carry-=shift
        // Widen the window toward the drag and keep the far edge fixed, so the compared sites stay on screen and shrink.
        const top=end+span
        const low=direction>0?end:Math.max(0,end+shift)
        const size=direction>0?Math.min(Math.max(span,24000-end),span+shift):top-low
        if(low!==end||size!==span)view(low,size)
      }
      const age=clamp(Math.round((end+span*(1-fraction))/50)*50,+cursor.min,+cursor.max)
      if(age!==+sea.value){cursor.value=age;cursor.oninput()}
      if(direction)frame=requestAnimationFrame(scrub)
    }
    rail.onpointermove=ev=>{
      if(ev.pointerId!==e.pointerId)return
      clientX=ev.clientX
      cancelAnimationFrame(frame)
      scrub(performance.now())
    }
    rail.onlostpointercapture=ev=>{
      if(ev.pointerId!==e.pointerId)return
      cancelAnimationFrame(frame)
      rail.onpointermove=rail.onlostpointercapture=null
    }
    scrub(last)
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
    curve()
  }
  function view(low,size){
    span=clamp(Math.round(size),100,max)
    end=clamp(Math.round(low),0,max-span)
    info.hidden=true
    draw()
  }
  function fit(){
    const records=pinned.flatMap(s=>phases(s)).filter(p=>p.old!=null)
    let low=records.length?Math.min(...records.map(p=>p.young)):0
    let high=records.length?Math.max(...records.map(p=>p.old)):24000
    const pad=records.length?Math.max(100,Math.round((high-low)*.12)):0
    const unit=10**Math.max(0,Math.floor(Math.log10(high-low+2*pad))-1)
    const start=Math.max(0,Math.floor((low-pad)/unit)*unit)
    view(start,Math.ceil((high+pad-start)/(unit*4))*unit*4)
  }
  function clearSearch(){
    compare.value=''
    results.hidden=true
    results.replaceChildren()
  }
  function pin(s){
    expanded=all=null
    if(s&&!pinned.includes(s))pinned.unshift(s)
    clearSearch();fit()
    tracks.scrollTop=0
  }
  compare.oninput=()=>{
    const query=fold(compare.value.trim())
    results.replaceChildren()
    if(!query){clearSearch();return}
    info.hidden=true
    for(const s of sites){
      if(pinned.includes(s)||!fold(s.name+' '+s.country).includes(query))continue
      const option=document.createElement('button')
      option.textContent=s.name
      const country=document.createElement('span')
      country.textContent=s.country
      option.append(country)
      option.onclick=()=>{pin(s);compare.focus({preventScroll:true})}
      results.append(option)
      if(results.childElementCount===8)break
    }
    if(!results.childElementCount)results.textContent='No other matching sites'
    results.hidden=false
  }
  const tools=el('historyTools')
  results.onmousedown=e=>e.preventDefault()
  tools.onfocusout=e=>{if(!tools.contains(e.relatedTarget))clearSearch()}
  tools.onkeydown=e=>{
    e.stopPropagation()
    if(e.key==='Escape'){
      e.preventDefault()
      if(results.hidden)close()
      else{clearSearch();compare.focus()}
    }
    if(results.hidden)return
    if(e.key==='Enter'&&e.target===compare)results.firstElementChild?.click()
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      e.preventDefault()
      const next=e.key==='ArrowDown'?(e.target===compare?results.firstElementChild:e.target.nextElementSibling):e.target.previousElementSibling
      if(next?.tagName==='BUTTON')next.focus()
      else compare.focus()
    }
  }
  function open(site){
    if(innerWidth<=740)closePanels()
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
  el('expandTime').onclick=()=>open(selected())
  el('closeHistory').onclick=close
  function zoom(factor,anchor=.5){
    const size=clamp(span*factor,100,max)
    view(end+(span-size)*(1-anchor),size)
  }
  el('fitHistory').onclick=fit
  el('sharedRuler').onwheel=e=>{
    e.preventDefault()
    zoom(e.deltaY>0?1.25:.8,(e.clientX-axis.getBoundingClientRect().left)/axis.clientWidth)
  }
  axis.onpointerdown=e=>{
    if(e.button!==0)return
    const initial=end
    axis.setPointerCapture(e.pointerId)
    axis.onpointermove=ev=>{
      if(ev.pointerId===e.pointerId)view(initial+(ev.clientX-e.clientX)*span/axis.clientWidth,span)
    }
    axis.onlostpointercapture=()=>axis.onpointermove=null
  }
  new ResizeObserver(()=>{if(!dock.hidden)draw()}).observe(axis)
  return {open,close,
    comparison:()=>dock.hidden?[]:pinned.filter(s=>!s.local).map(s=>s.name),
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
    reset(){close();pinned=[];clearSearch()}
  }
}
