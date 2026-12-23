import {published} from './catalogue.js'
import {thumbnail as savedThumb,original,putStill,removeStill,localFrame,jpeg} from './stills.js'
import {youtube,stamp,at,interval,momentText,moments,saveMoment} from './moments.js'
import {names,glyph,glyphOption} from './glyphs.js'

const el=id=>document.getElementById(id)
const dialog=el('study')
const pending=new Set()
const clamp=(x,low,high)=>Math.max(low,Math.min(x,high))
function add(host,tag,text='',cls=''){
  const node=document.createElement(tag)
  node.className=cls
  node.textContent=text
  host.append(node)
  return node
}
function button(host,text,fn,cls){
  const node=add(host,'button',text,cls)
  node.type='button'
  node.onclick=fn
  return node
}
function subtitles(text){
  const cues=[]
  const seconds=t=>t.replace(',','.').split(':').reduce((n,s)=>n*60+Number(s),0)
  for(const block of text.replaceAll('\r','').split(/\n\s*\n/)){
    const lines=block.split('\n'),i=lines.findIndex(line=>line.includes('-->'))
    if(i<0)continue
    const [,a,b]=lines[i].match(/^\s*([\d:.,]+)\s+-->\s+([\d:.,]+)/)||[]
    const value=lines.slice(i+1).join(' ').replace(/<[^>]*>/g,'').trim()
    if(a&&value&&seconds(a)>=0&&seconds(b)>seconds(a)&&seconds(b)<604800)
      cues.push([seconds(a),seconds(b),value.slice(0,2000)])
  }
  if(!cues.length||cues.length>50000)throw Error('Choose a valid SRT or WebVTT track.')
  return cues.sort((a,b)=>a[0]-b[0])
}

async function api(action,fields,signal){
  if(published){
    if(action==='open')return {external:true}
    throw Error('Available in the local edition')
  }
  const r=await fetch('/api/video',{method:'POST',signal,
    headers:{'Content-Type':'application/json','X-Paleoscope':'video'},
    body:JSON.stringify({action,...fields})})
  const data=await r.json()
  if(!r.ok)throw Error(data.error||'Video data unavailable.')
  return data
}

export async function openStudy(site,item,sites,changed){
  const {id,start}=youtube(item.url)
  const controller=new AbortController(),{signal}=controller
  const screen=el('screen'),seek=el('vtSeek'),form=el('shotEdit'),browse=el('vtBrowse')
  const transcript=el('vtTranscript'),rows=el('transcriptRows'),query=el('transcriptSearch')
  const frames=el('vtFrames'),marks=el('vtMarks')
  const externalHint='Manual study · Use a local video or add a screenshot to a saved moment.'
  const message=text=>el('vtMessage').textContent=text||(!video&&info.external?externalHint:'')
  let t=start,duration=0,manualEnd=0,left=0,span=1,inTime=null,selection,editing,dirty=false
  let info={},shots=[],track=[],iframe,video,url,localFile,ready=false,timeout,previewEnd,cover
  let activeCue,following=true,trackRevision=0,stripTimer,stripRevision=0
  const title=()=>info.title||item.moment?.title||item.label
  const mine=()=>moments().filter(m=>m.video===id).sort((a,b)=>a.start-b.start)
  const range=()=>duration||Math.max(600,manualEnd,start+120,Math.ceil(track.at(-1)?.[1]||0),
    ...shots.map(m=>(m.end??m.start)+30))
  const thumbnail=at=>'/api/thumbnail?frame='+id+'-'+at+'.jpg'
  const playButton=el('vtPlay')
  const thumbs=new Map()
  let seekTarget=null,seekId=0,markedImage
  let previews=[],selectedStill,playing=false,buffering=false
  const labelFor=m=>m.visible||m.narration||m.idea||m.quote||m.site
  function state(active=false,waiting=false){
    playing=active;buffering=waiting
    playButton.disabled=!!iframe&&!ready
    const external=info.external&&!video
    el('watchAt').hidden=!!external
    playButton.title=external?'Open YouTube at the selected second':'Play or pause (Space)'
    playButton.textContent=external?'Watch ↗':waiting?'Loading…':active?'Ⅱ Pause':video||iframe?'▶ Play':'▶ Play YouTube'
    playButton.classList.toggle('playing',active)
  }
  function clearCover(){
    selectedStill=null
    cover?.remove();cover=null
    screen.querySelector('.stillCaption')?.remove()
    if(video||iframe)(video||iframe).hidden=false
    frames.querySelector('.current')?.classList.remove('current')
  }
  function displayStill(entry){
    clearCover()
    if(video||iframe)(video||iframe).hidden=true
    selectedStill=entry
    cover=add(screen,'img')
    cover.alt=entry.label
    cover.src=entry.src||entry.thumb
    if(entry.key)original(entry.key).then(src=>{
      if(src&&entry===selectedStill)cover.src=src
    }).catch(()=>{})
    const kind=entry.key?'My still':entry.sample?'Preview':'Catalogue'
    add(screen,'span',(entry.time===t?kind+' · ':'Preview from ')+stamp(entry.time)+'  '+entry.label,'stillCaption')
    entry.button?.classList.add('current')
  }
  let stills=[]
  function nearest(){
    if(!stills.length||video||iframe)return
    const best=stills.reduce((a,b)=>Math.abs(a.time-t)<Math.abs(b.time-t)?a:b)
    if(selectedStill!==best||t===best.time||!cover)displayStill(best)
    else screen.querySelector('.stillCaption').textContent='Preview from '+stamp(best.time)+'  '+best.label
  }
  function renderStills(){
    const offset=frames.scrollLeft
    frames.replaceChildren()
    stills=(info.frames||[]).map(([time,label])=>({time,label,src:'media/'+id+'-'+time+'.jpg',thumb:thumbnail(time)}))
    for(const [time,label,thumb] of info.previews||[]){
      if(thumb.startsWith('data:image/jpeg;base64,'))stills.push({time,label,thumb,sample:true})
    }
    for(const m of shots)if(thumbs.has(m.id))stills.push({time:m.start,label:labelFor(m),thumb:thumbs.get(m.id),key:m.id})
    const strip=[...stills,...previews].sort((a,b)=>a.time-b.time)
    for(const entry of strip){
      const {time,label,thumb,key,preview}=entry
      const b=entry.button=button(frames,'',()=>{
        pause()
        if(preview)jump(time)
        else{position(time);displayStill(entry)}
        if(form.hidden&&track.length){
          query.value=''
          follow(true)
          tab(true)
        }else if(key){
          const row=el('cueList').querySelector('[data-id="'+key+'"]')
          if(form.hidden&&row){tab(false);el('cueList').scrollTop=row.offsetTop}
        }
      },preview?'sample':key?'saved':'reviewed')
      b.dataset.time=time
      b.title=(key?'My still':preview||entry.sample?'Preview':'Catalogue')+' · '+stamp(time)+' · '+label
      const image=add(b,'img')
      image.alt=label;image.src=thumb
      if(entry.src)image.onerror=()=>{image.onerror=null;image.src=entry.src}
      add(b,'span',stamp(time))
    }
    frames.scrollLeft=offset
    if(selectedStill){
      const match=stills.find(s=>s.time===selectedStill.time&&s.key===selectedStill.key)
      if(match)displayStill(match)
      else clearCover()
    }
    if(!iframe&&!video){
      screen.querySelector('.vtPlaceholder')?.remove()
      if(stills.length)nearest()
      else{
        const card=add(screen,'div','','vtPlaceholder')
        add(card,'h3',info.external?'Watch on YouTube':'Ready to study')
        add(card,'p',info.external?'Choose a time below and select Watch. Use Local video to play a matching copy here.':'Play YouTube or choose a matching local video below.')
      }
    }
  }
  frames.onwheel=e=>{
    if(!e.deltaY||e.ctrlKey||e.metaKey||frames.scrollWidth<=frames.clientWidth)return
    e.preventDefault()
    frames.scrollLeft+=e.deltaY
  }
  function post(data){if(ready)iframe.contentWindow.postMessage(data,info.player)}
  function pause(){
    video?.pause()
    post({play:false})
    previewEnd=null
    state()
  }
  function stopPlayer(){
    clearTimeout(timeout);clearTimeout(stripTimer);stripRevision++
    el('vtRestart').hidden=true
    ready=false
    seekTarget=null;seekId=0
    previewEnd=null
    if(video){
      video.onloadedmetadata=video.ontimeupdate=video.onerror=video.onplay=video.onplaying=video.onpause=video.onwaiting=null
      video.pause();video.removeAttribute('src');video.load()
    }
    if(url)URL.revokeObjectURL(url)
    video=iframe=url=localFile=null
    clearCover()
    screen.replaceChildren()
    previews=[]
    state()
  }
  dialog.addEventListener('paste',event=>{
    if(event.target.closest('input:not([type=range]),textarea,select,[contenteditable]'))return
    const text=event.clipboardData?.getData('text/plain').trim()
    const link=youtube(text)
    if(!link||link.id!==id||!/[?&](t|start)=/.test(text))return
    event.preventDefault()
    if(!duration&&link.start>range()){manualEnd=link.start+60;fit()}
    pause();jump(link.start)
    message('Jumped to '+stamp(t)+' · Press M to mark this moment.')
  },{signal})
  function manualOnly(){
    info.external=true
    info.frames=info.previews=info.moments=[]
    stopPlayer()
    trackRevision++
    if(!el('vtLang').textContent.startsWith('Imported · '))setTrack([],'Import a local transcript.')
    renderStills();renderCues();rail();message('')
  }
  let checking=false
  async function loadYT(){
    if(checking)return
    if(info.external){
      if(video){
        stopPlayer()
        el('loadYT').hidden=true
        duration=info.duration||0
        fit();renderStills();message('')
      }
      el('watchAt').click()
      return
    }
    if(!info.player){message('Reload the atlas to connect the player.');return}
    stopPlayer()
    checking=true
    const revision=stripRevision
    message('Checking public playback…')
    playButton.disabled=true
    let meta
    try{meta=await api('metadata',{id},signal)}
    catch{if(!signal.aborted&&revision===stripRevision){state();message('Cannot verify a public embed. Retry or use a local video.')};return}
    finally{checking=false}
    if(signal.aborted||revision!==stripRevision)return
    info.duration=meta.duration
    updateDuration(meta.duration)
    if(meta.external!==false){manualOnly();return}
    message('Connecting to YouTube…')
    el('loadYT').hidden=true
    iframe=add(screen,'iframe')
    iframe.title=title()
    iframe.allow='autoplay; encrypted-media; picture-in-picture; fullscreen'
    iframe.src=info.player+'/yt-player.html?'+new URLSearchParams({atlas:location.origin,id,start:t})
    state(false,true)
    renderStills()
    timeout=setTimeout(stalled,12000)
  }
  function stalled(){
    el('vtRestart').hidden=false
    message('Still buffering? Restart, open YouTube ↗ or use a local copy.')
  }
  function play(){
    if(!video&&!iframe){loadYT();return}
    if(selectedStill)jump(t)
    if(video)video.play().catch(()=>message('Press play in the video to resume.'))
    else post({play:true})
  }
  playButton.onclick=()=>playing||buffering?pause():play()
  function updateDuration(value){
    if(Number.isFinite(value)&&value>0&&value<=604800&&duration!==value){
      duration=value
      fit()
    }
  }
  window.addEventListener('message',e=>{
    if(!iframe||e.origin!==info.player||e.source!==iframe.contentWindow||!e.data)return
    const data=e.data
    if(data.error){
      clearTimeout(timeout)
      if([100,101,150].includes(data.error)){manualOnly();return}
      stopPlayer();renderStills()
      message('Player error '+data.error+'. Try YouTube ↗ or a local copy.')
      return
    }
    if(data.ready){
      ready=true;clearTimeout(timeout);message('');state()
      if(seekTarget!=null)post({seek:seekTarget,seekId})
      if(!selectedStill)post({play:true})
    }
    updateDuration(data.duration)
    if(selectedStill){if(data.playing)post({play:false});return}
    if(typeof data.playing==='boolean')state(data.playing,data.buffering)
    if(data.buffering){
      clearTimeout(timeout)
      timeout=setTimeout(stalled,9500)
    }else if(data.playing){clearTimeout(timeout);el('vtRestart').hidden=true;message('')}
    if(ready&&data.seekId===seekId&&Number.isFinite(data.time)&&!data.buffering){
      // A paused player can echo its old clock after seekTo.
      if(seekTarget!=null&&Math.abs(data.time-seekTarget)>.4&&!data.playing)return
      seekTarget=null
      sync(data.time)
    }
  },{signal})

  // Sample a bounded set from a user-selected file, without uploading or retaining it.
  function sampleWindow(){
    if(!video||!duration)return
    clearTimeout(stripTimer)
    const revision=++stripRevision
    stripTimer=setTimeout(()=>filmstrip(url,revision,left,span),250)
  }
  async function filmstrip(fileURL,revision,from,length){
    const sample=document.createElement('video')
    sample.muted=true
    sample.src=fileURL
    const current=()=>revision===stripRevision&&url===fileURL&&!signal.aborted
    try{
      const samples=[]
      for(let i=0;i<10&&current();i++){
        const time=Math.floor(from+length*(i+.5)/10)
        await new Promise((resolve,reject)=>{
          const wait=setTimeout(reject,5000)
          sample.onseeked=()=>{clearTimeout(wait);resolve()}
          sample.onerror=()=>{clearTimeout(wait);reject()}
          sample.currentTime=time
        })
        if(!current())return
        samples.push({time,preview:true,label:'Local video',thumb:jpeg(sample,192,108)})
      }
      if(current()){previews=samples;renderStills()}
    }catch{if(current())message('Some previews could not be generated.')}
    finally{sample.removeAttribute('src');sample.load()}
  }
  el('localVideo').onchange=e=>{
    const file=e.target.files[0]
    if(!file)return
    e.target.value=''
    stopPlayer()
    localFile=file
    url=URL.createObjectURL(file)
    el('loadYT').hidden=false
    video=add(screen,'video')
    video.controls=true;video.playsInline=true
    renderStills();state()
    video.onplay=video.onplaying=()=>state(true)
    video.onpause=()=>state()
    video.onwaiting=()=>state(false,true)
    video.onloadedmetadata=()=>{
      updateDuration(video.duration)
      jump(t)
      sampleWindow()
      message('Local playback · '+file.name)
    }
    video.ontimeupdate=()=>sync(video.currentTime)
    video.onerror=()=>message('Video format unavailable. Choose another file.')
    video.src=url
  }
  function sync(time){
    if(selectedStill)return
    if(previewEnd!=null&&time>=previewEnd)pause()
    if(time!==t)position(time)
  }
  function position(time,cue){
    t=clamp(time,0,range())
    if(t<left||t>left+span){
      left=clamp(t-Math.floor(span/2),0,range()-span)
      rail();sampleWindow()
    }else if(inTime!=null)rail()
    seek.value=Math.floor(t)
    el('vtNow').textContent=stamp(t)
    seek.setAttribute('aria-valuetext',stamp(t))
    el('watchAt').href=at(id,t)
    nearest()
    if(!transcript.hidden&&track.length)highlight(cue)
  }
  function jump(time,cue){
    if(video||iframe)clearCover()
    previewEnd=null
    position(time,cue)
    const target=clamp(time,0,range())
    if(video)video.currentTime=target
    if(iframe){
      seekTarget=target
      post({seek:target,seekId:++seekId})
    }
  }
  function playRange(m){
    jump(m.start)
    if(video||ready){previewEnd=m.end;play()}
  }
  function rail(){
    seek.min=left;seek.max=left+span;seek.value=Math.floor(t)
    el('vtTotal').textContent=duration?'/ '+stamp(duration):'/ estimated'
    marks.replaceChildren()
    const pos=time=>100*(time-left)/span
    function mark(start,end,cls,label){
      if(start>left+span||(end??start)<left)return
      const node=label?button(marks,'',()=>{
        const frame=stills.find(s=>!s.key&&s.time===start)
        if(cls==='reviewed'&&frame)frame.button.click()
        else jump(start)
      },cls):add(marks,'span','',cls)
      node.dataset.time=start
      if(label)node.title=node.ariaLabel=stamp(start)+' · '+label
      node.style.left=Math.max(0,pos(start))+'%'
      if(end>start)node.style.width=Math.max(0,Math.min(100,pos(end))-Math.max(0,pos(start)))+'%'
    }
    const originals=new Map(info.moments||[])
    for(const still of stills)if(!still.key)originals.set(still.time,still.label)
    for(const [time,label] of originals)mark(time,null,'reviewed',label)
    for(const m of shots)mark(m.start,m.end,'saved',m.place||m.site)
    if(inTime!=null)mark(Math.min(t,inTime),Math.max(t,inTime),'selection')
    const ticks=el('vtTicks')
    ticks.replaceChildren()
    for(let i=0;i<=4;i++)add(ticks,'span',stamp(left+span*i/4))
  }
  function fit(){
    left=0;span=range()
    rail();position(t);sampleWindow()
  }
  function zoom(factor){
    const offset=(t-left)/span
    span=Math.min(range(),Math.max(10,Math.round(span*factor)))
    left=clamp(Math.round(t-span*offset),0,range()-span)
    rail();sampleWindow()
  }
  seek.oninput=()=>{pause();jump(+seek.value)}
  el('vtRail').onwheel=e=>{
    e.preventDefault()
    if(e.ctrlKey||e.metaKey)zoom(e.deltaY>0?2:.5)
    else{pause();jump(t+Math.sign(e.deltaY||e.deltaX)*Math.max(1,Math.round(span/200)))}
  }
  el('vtFit').onclick=fit
  el('loadYT').onclick=loadYT
  el('vtRestart').onclick=()=>{position(0);loadYT()}
  el('vtFile').onclick=()=>el('localVideo').click()
  el('vtSubs').onclick=()=>el('subFile').click()
  function tab(show){
    transcript.hidden=!show
    el('cueList').hidden=show
    el('showTranscript').setAttribute('aria-pressed',show)
    el('showCues').setAttribute('aria-pressed',!show)
    if(show&&track.length)listTranscript()
  }
  el('showTranscript').onclick=()=>tab(true)
  el('showCues').onclick=()=>tab(false)
  function currentIndex(){
    let lo=0,hi=track.length
    while(lo<hi){
      const mid=(lo+hi)>>1
      if(track[mid][0]<=t)lo=mid+1
      else hi=mid
    }
    return Math.max(0,lo-1)
  }
  function highlight(cue){
    const i=cue??currentIndex()
    if(activeCue===i)return
    activeCue=i
    rows.querySelector('.current')?.classList.remove('current')
    const active=rows.querySelector('[data-index="'+i+'"]')
    if(!active&&following&&!query.value){listTranscript(i);return}
    if(active){
      active.classList.add('current')
      if(cue==null&&following&&!query.value){
        const top=active.offsetTop,bottom=top+active.offsetHeight
        if(top<rows.scrollTop||bottom>rows.scrollTop+rows.clientHeight)
          rows.scrollTop=top-rows.clientHeight/3
      }
    }
  }
  function listTranscript(index=currentIndex()){
    const q=query.value.trim().toLowerCase()
    rows.replaceChildren()
    const first=q?0:Math.max(0,index-28)
    if(first)button(rows,'Earlier lines',()=>{follow(false);listTranscript(first-1)})
    let count=0
    for(let i=first;i<track.length;i++){
      const [time,,text]=track[i]
      if(q&&!text.toLowerCase().includes(q))continue
      const row=button(rows,'',()=>jump(time,i))
      row.dataset.index=i
      add(row,'time',stamp(time))
      add(row,'span',text)
      if(++count===80){
        if(!q&&i<track.length-1)button(rows,'Later lines',()=>{follow(false);listTranscript(i+28)})
        if(q)add(rows,'p','Showing the first 80 matches. Refine your search.')
        break
      }
    }
    if(!count)add(rows,'p','No matching lines.')
    activeCue=null;rows.scrollTop=0;highlight()
  }
  function follow(value){
    following=value
    el('followVideo').hidden=value
  }
  rows.onwheel=rows.ontouchstart=()=>follow(false)
  query.oninput=()=>{follow(!query.value);listTranscript()}
  el('followVideo').onclick=()=>{query.value='';follow(true);listTranscript()}
  function setTrack(cues,label){
    track=cues
    query.hidden=!track.length
    el('fetchCaptions').hidden=!!track.length||!!info.external
    el('vtSubs').hidden=!!track.length
    el('vtLang').textContent=label
    follow(true);query.value=''
    if(track.length)listTranscript()
    else rows.replaceChildren()
  }
  el('fetchCaptions').onclick=async e=>{
    const revision=++trackRevision
    const b=e.currentTarget
    b.disabled=true
    el('vtLang').textContent='Checking public captions…'
    try{
      const {track}=await api('captions',{id},signal)
      if(!signal.aborted&&revision===trackRevision){setTrack(track.cues,captionLabel(track));if(!duration)fit()}
    }catch(error){if(!signal.aborted&&revision===trackRevision)el('vtLang').textContent=error.message}
    finally{if(!signal.aborted)b.disabled=false}
  }
  function captionLabel(track){return [track.generated?'Auto captions':'Captions',track.language,track.cues.length+' lines'].filter(Boolean).join(' · ')}
  el('subFile').onchange=async e=>{
    const file=e.target.files[0]
    if(!file)return
    e.target.value=''
    const revision=++trackRevision
    try{
      if(file.size>5000000)throw Error('Subtitle file exceeds 5 MB.')
      const cues=subtitles(await file.text())
      if(signal.aborted||revision!==trackRevision)return
      setTrack(cues,'Imported · '+file.name)
      fit()
      if(form.hidden)tab(true)
    }catch(error){if(!signal.aborted)message(error.message)}
  }
  async function readSaved(){
    const saved=shots
    await Promise.all(saved.map(async m=>{
      const thumb=await savedThumb(m.id).catch(()=>null)
      if(thumb)thumbs.set(m.id,thumb)
    }))
    if(!signal.aborted){renderStills();renderCues()}
  }
  dialog.addEventListener('stillready',event=>{
    if(event.detail===id)readSaved()
  },{signal})
  function captureSource(time){
    const still=stills.find(s=>!s.key&&s.time===time)
    return still?.src||still?.thumb
  }
  function screenshot(m){
    const input=document.createElement('input')
    input.type='file'
    input.accept='image/png,image/jpeg,image/webp'
    input.onchange=async()=>{
      const file=input.files[0]
      if(!file||signal.aborted)return
      if(file.size>16000000||!['image/png','image/jpeg','image/webp'].includes(file.type)){
        message('Choose a PNG, JPEG or WebP under 16 MB.')
        return
      }
      const image=await createImageBitmap(file).catch(()=>null)
      if(!image){if(!signal.aborted)message('Could not read the image.');return}
      try{if(!signal.aborted)await capture(m,jpeg(image,1280,720))}finally{image.close()}
    }
    input.click()
  }
  async function capture(m,screenshot){
    if(!screenshot&&!localFile&&info.external){message('');return}
    if(pending.has(m.id))return
    pending.add(m.id)
    renderCues()
    const replacing=thumbs.has(m.id)
    message(replacing?'Replacing screenshot…':'Moment saved · Capturing '+stamp(m.start)+'…')
    try{
      const src=screenshot||(localFile?await localFrame(localFile,m.start):captureSource(m.start)||(await api('frame',{id,second:m.start})).image)
      const thumb=await putStill(m.id,src)
      if(!mine().some(s=>s.id===m.id)){await removeStill(m.id);return}
      if(!signal.aborted){
        thumbs.set(m.id,thumb)
        renderStills()
        const frame=stills.find(s=>s.key===m.id)
        if(frame&&!playing&&form.hidden&&t===m.start){
          frames.scrollLeft=frame.button.offsetLeft-frames.clientWidth/2+frame.button.offsetWidth/2
          displayStill(frame)
        }
        message('Moment and still saved in this browser')
      }
    }catch{
      if(!signal.aborted)message(replacing?'Could not replace the screenshot. The original is still saved.':'Note saved without a still. Retry or use a matching local video.')
    }finally{
      pending.delete(m.id)
      if(signal.aborted)dialog.dispatchEvent(new CustomEvent('stillready',{detail:id}))
      else renderCues()
    }
  }
  function renderCues(){
    const list=el('cueList')
    const expanded=new Set([...list.querySelectorAll('details[open]')].map(d=>d.parentNode.dataset.id))
    const offset=list.scrollTop
    list.replaceChildren()
    const reviewed=info.moments||[]
    el('showCues').textContent='Moments · '+(shots.length+reviewed.length)
    for(const m of shots){
      const row=add(list,'article','','myShot')
      row.dataset.id=m.id
      const go=button(row,'',()=>playRange(m))
      if(Object.hasOwn(names,m.symbol)){
        const icon=add(go,'span')
        icon.innerHTML=glyph(m.symbol)
      }
      add(go,'time',interval(m))
      add(go,'span',m.place||m.site)
      if(m.visible)add(row,'p',m.visible,'observation')
      if(m.idea){
        add(row,'small','My interpretation')
        add(row,'p',m.idea)
      }
      if(m.narration){
        add(row,'small',m.ai?'Narration · AI draft':'Narration')
        add(row,'p',m.narration)
      }
      if(m.quote){
        const details=add(row,'details')
        details.open=expanded.has(m.id)
        add(details,'summary',m.track?.startsWith('Auto captions')?'Transcript · automatic':'Transcript')
        add(details,'p',m.quote+(m.truncated?'…':''))
      }
      const tools=add(row,'div')
      button(tools,'Edit',()=>edit(m))
      if(pending.has(m.id))add(tools,'small','Capturing…')
      else if(thumbs.has(m.id))button(tools,'Replace screenshot',()=>screenshot(m))
      else{
        button(tools,'Add screenshot',()=>screenshot(m))
        if(url||!info.external){
          const retry=button(tools,'Retry frame',()=>capture(m))
          retry.title=url?'Capture from local file':'Request this second from YouTube'
        }
      }
      const a=add(tools,'a','YouTube ↗')
      a.href=at(id,m.start);a.target='_blank';a.rel='noopener'
    }
    if(reviewed.length)add(list,'small',info.site+' · Catalogue')
    for(const [time,text] of reviewed){
      const cue=button(list,'',()=>jump(time),'vtCue')
      add(cue,'time',stamp(time));add(cue,'span',text)
    }
    list.scrollTop=offset
    if(!list.children.length)add(list,'p','Mark a moment with M, or press I and O to select a shot.')
  }
  function inPoint(value){
    inTime=value
    el('markIn').textContent=value==null?'[ In':'[ '+stamp(value)
    el('cancelIn').hidden=value==null
    el('markOut').disabled=value==null
    rail()
  }
  function places(){
    const s=sites.find(s=>s.name===el('shotSite').value)
    const control=el('shotPlace')
    control.replaceChildren(new Option('Whole site',''))
    for(const p of s?.places||[])control.add(new Option(p.name,p.name))
    el('placeLabel').hidden=control.options.length<2
  }
  function edit(previous,end=null){
    pause()
    editing=previous
    if(previous)jump(previous.start)
    // Snapshot the displayed frame at Mark, before the user edits or seeks again.
    markedImage=null
    if(!previous&&end==null&&video&&!selectedStill){
      position(video.currentTime)
      if(!video.seeking&&video.readyState>=2)markedImage=jpeg(video,1280,720)
    }
    const first=end==null?t:Math.min(inTime,end)
    const last=end==null?t:Math.max(inTime,end)
    const padding=first===last?3:0
    const excerpt=track.filter(([a,b])=>a<last+1+padding&&b>first-padding).map(c=>c[2]).join(' ')
    const quote=excerpt.slice(0,2000)
    selection=previous?{...previous}:{start:first,end:last>first?last:null,quote,
      track:quote?el('vtLang').textContent:'',truncated:excerpt.length>2000}
    el('quoteDetails').querySelector('summary').textContent=selection.truncated?'Transcript · first 2,000 characters':
      selection.end==null?'Transcript · nearby lines':'Transcript excerpt'
    inPoint(null)
    el('shotTime').textContent=interval(selection)
    el('captureHint').textContent=previous?'':'Still · '+stamp(first)+(url?' · Local file':info.external?' · Add a screenshot after saving':captureSource(first)?' · Local still':' · Fetch from YouTube')
    el('shotSite').value=previous?.site||site
    places()
    el('shotPlace').value=previous?.place??item.place??''
    el('shotGlyph').value=previous?.symbol||''
    el('shotVisible').value=previous?.visible||''
    el('shotIdea').value=previous?.idea||''
    el('shotNarration').value=previous?.narration||''
    el('shotQuote').textContent=selection.quote
    el('quoteDetails').hidden=!selection.quote
    el('quoteDetails').open=false
    el('draftShot').disabled=false
    el('draftStatus').textContent=selection.ai?'AI draft · Check against the speaker.':''
    el('deleteShot').hidden=!editing
    el('shotError').textContent=''
    browse.hidden=true
    form.hidden=false
    form.scrollTop=0
    if(innerWidth<=760)form.scrollIntoView({block:'nearest'})
  }
  function closeEditor(){
    markedImage=selection=editing=null
    browse.hidden=false
    form.hidden=true
  }
  function save(item){
    try{
      const previous=editing
      saveMoment(item,previous)
      if(!item){
        thumbs.delete(previous.id)
        removeStill(previous.id).catch(()=>message('Could not remove the stored image.'))
      }
      dirty=true
      const snapshot=markedImage
      shots=mine();closeEditor();tab(false);renderCues();rail()
      el('cueList').scrollTop=0
      renderStills()
      if(item&&!previous)capture(item,snapshot)
      else message(item?'Saved in this browser':'Moment deleted')
    }catch{el('shotError').textContent='Could not save. Check browser storage or reopen if another tab changed this moment.'}
  }
  form.onsubmit=e=>{
    e.preventDefault()
    const m={...selection,id:editing?.id||crypto.randomUUID(),video:id,title:title(),
      site:el('shotSite').value,place:el('shotPlace').value,symbol:el('shotGlyph').value,
      visible:el('shotVisible').value.trim(),idea:el('shotIdea').value.trim(),
      narration:el('shotNarration').value.trim()}
    if(!momentText(m)){el('shotError').textContent='Write an observation or interpretation first.';return}
    save(m)
  }
  el('draftShot').onclick=async()=>{
    const current=selection,original=el('shotNarration').value
    if(!confirm('Send only the displayed excerpt to Venice for a paid narration draft? This replaces the narration field.'))return
    const status=el('draftStatus')
    el('draftShot').disabled=true
    status.textContent='Drafting…'
    try{
      const data=await api('draft',{excerpt:current.quote},signal)
      if(!signal.aborted&&selection===current){
        if(el('shotNarration').value!==original){status.textContent='Your newer edit was kept.';return}
        selection.ai=true
        el('shotNarration').value=data.draft
        status.textContent='AI draft · Check against the speaker.'
      }
    }catch(error){if(!signal.aborted&&selection===current)status.textContent=error.message}
    finally{if(!signal.aborted&&selection===current)el('draftShot').disabled=false}
  }
  el('cancelShot').onclick=closeEditor
  el('deleteShot').onclick=()=>{if(confirm('Delete this saved moment?'))save(null)}
  el('shotSite').onchange=places
  el('markPoint').onclick=()=>{if(form.hidden)edit(null)}
  el('markIn').onclick=()=>{if(form.hidden)inPoint(t)}
  el('cancelIn').onclick=()=>inPoint(null)
  el('markOut').onclick=()=>{if(form.hidden&&inTime!=null)edit(null,t)}
  dialog.onkeydown=e=>{
    if(e.target.closest('input:not([type=range]),textarea,select,video')||e.ctrlKey||e.altKey||e.metaKey)return
    const key=e.key.toLowerCase()
    if(key===' '&&!e.target.closest('button,summary,a')){e.preventDefault();playButton.click();return}
    if(key==='arrowleft'||key==='arrowright'){
      e.preventDefault();pause();jump(t+(key==='arrowleft'?-1:1));return
    }
    const tool={m:'markPoint',i:'markIn',o:'markOut'}[key]
    if(tool){e.preventDefault();el(tool).click()}
  }
  function close(){
    if(!form.hidden&&!confirm('Discard this unsaved edit?'))return
    dialog.close()
  }
  dialog.oncancel=e=>{e.preventDefault();if(!form.hidden)closeEditor();else close()}
  el('exitStudy').onclick=close
  dialog.onclose=()=>{
    controller.abort()
    stopPlayer()
    frames.replaceChildren();stills=[];thumbs.clear()
    track=[];shots=[];info={}
    form.reset()
    el('shotQuote').textContent=''
    rows.replaceChildren()
    el('cueList').replaceChildren()
    dialog.onclose=null
    if(dirty)changed()
  }
  el('shotSite').replaceChildren(...sites.map(s=>new Option(s.name,s.name)))
  if(!sites.some(s=>s.name===site))el('shotSite').add(new Option(site,site))
  el('shotGlyph').replaceChildren(...el('shotGlyph').querySelectorAll('button'),new Option('Video observation',''))
  for(const key of Object.keys(names).sort((a,b)=>names[a].localeCompare(names[b])))el('shotGlyph').add(glyphOption(key))
  el('fetchCaptions').disabled=false
  el('videoTitle').textContent=title()
  el('vtSite').textContent=site+' · Video study'
  shots=mine()
  closeEditor()
  setTrack([],'Find captions online or import a local transcript.')
  tab(false)
  renderCues()
  fit();inPoint(null)
  el('loadYT').hidden=true
  state()
  playButton.disabled=true
  renderStills()
  readSaved()
  message('Loading local references…')
  dialog.showModal()
  dialog.scrollTop=0
  try{
    info=await api('open',{id},signal)
    if(signal.aborted)return
    info.frames?.sort((a,b)=>a[0]-b[0])
    el('videoTitle').textContent=title()
    el('vtSite').textContent=[site,info.channel,'Video study'].filter(Boolean).join(' · ')
    if(info.external&&!trackRevision)setTrack([],'Import a local transcript.')
    else if(info.track&&!trackRevision)setTrack(info.track.cues,captionLabel(info.track))
    if(!video&&!iframe){
      duration=info.duration||0
      state();renderStills()
      message('')
    }
    fit();renderCues()
  }catch{if(!signal.aborted)message('Local references unavailable. Try a local video.')}
}
