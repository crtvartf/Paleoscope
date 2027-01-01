import {loadRelief,requestView} from './basemap.js'
import {setupRivers,drawRivers,inspectRiver} from './rivers.js'
import {drawDoggerland,inspectSurvey} from './doggerland.js'
import {setupAreas} from './areas.js'
import {drawImpact} from './impacts.js'
import {glyph,names as symbols,kind} from './glyphs.js'
import {coastlines} from './coast.js'
import * as region from './region.js?v=2'
import {terrainRenderer} from './terrain.js?v=2'
let renderGPU,ctx,pixels,localMap,patch,localPixels
const rad = Math.PI / 180
const earth = document.querySelector('#earth')
const traces = document.querySelector('#traces'), ink = traces.getContext('2d')
const wrap = document.querySelector('#pins')
let w,h,r,cx,cy,origin,cos,sin,texture,sites=[],names=true
let lastView, clusters=[], openGroup
let focus=36,lon=23,zoom=1,frame,animation
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b))
const norm=a=>((a+180)%360+360)%360-180
export const coords=(a,b)=>Math.abs(a).toFixed(2)+'°'+(a>=0?'N':'S')+'  '+Math.abs(norm(b)).toFixed(2)+'°'+(norm(b)>=0?'E':'W')
const regions=[['ATLANTIC OCEAN',26,-32],['AFRICA',14,14],['EUROPE',53,19],['ASIA',53,85],['INDIAN OCEAN',-13,74],['NORTH AMERICA',50,-105],['SOUTH AMERICA',-14,-58],['AUSTRALIA',-24,135],['PACIFIC OCEAN',8,-147],['ARABIAN SEA',13,65]]
function point(a,b){
  if(region.inRegion())return region.project(a,b)
  const u=(b-lon)*rad,v=a*rad,z=Math.cos(v)*Math.cos(u),y=Math.sin(v)
  return [cx+r*Math.cos(v)*Math.sin(u),cy-r*(y*cos-z*sin),z*cos+y*sin]
}
let researchSites=new Set()
let candidates=[]
export function highlightSites(names,outline,places=[]){
  if(boundary!==outline||candidates.length||places.length){
    for(const p of candidates)p.marker?.remove()
    candidates=places
    boundary=outline
    refresh()
  }
  researchSites=new Set(names)
  for(const pin of wrap.querySelectorAll('.pin:not([hidden]),.researchSelected'))markSite(pin)
}
function markSite(pin){
  pin.classList.toggle('researchSelected',pin.researchSites.some(name=>researchSites.has(name)))
}
function location(x,y){
  if(region.inRegion())return region.unproject(x,y)
  const u=(x-cx)/r,v=(cy-y)/r,z=Math.sqrt(1-u*u-v*v)
  if(!Number.isFinite(z))return
  return [Math.asin(v*cos+z*sin)/rad,lon+Math.atan2(u,z*cos-v*sin)/rad]
}
// The server tests coordinates in this projection, before labels and clusters move pins.
// Keep the boundary in geographic coordinates so it follows subsequent pans and zooms.
export function researchBox({left,top,width,height}){
  const rect=earth.getBoundingClientRect()
  const x0=clamp(left-rect.left,0,w),x1=clamp(left+width-rect.left,0,w)
  const y0=clamp(top-rect.top,0,h),y1=clamp(top+height-rect.top,0,h)
  if(x1-x0<5||y1-y0<5)return
  const regional=region.inRegion()
  const [lat,b,scale,aspect]=regional?region.camera():[origin,lon,r,1]
  const x=regional?w/2:cx,y=regional?h/2:cy
  const box=[(x0-x)/(scale*aspect),(y-y1)/scale,(x1-x)/(scale*aspect),(y-y0)/scale]
  const outline=[]
  function sample(px,py){
    const p=location(px,py)
    outline.push(p&&Math.abs(p[0])<=90?p:null)
  }
  for(const [a,b,c,d] of [[x0,y0,x1,y0],[x1,y0,x1,y1],[x1,y1,x0,y1],[x0,y1,x0,y0]]){
    const n=Math.ceil(Math.hypot(c-a,d-b)/6)
    for(let i=0;i<=n;i++)sample(a+(c-a)*i/n,b+(d-b)*i/n)
  }
  if(!regional&&outline.includes(null)){
    outline.push(null)
    for(let i=0;i<=360;i++){
      const px=cx+(r-.001)*Math.cos(i*rad),py=cy+(r-.001)*Math.sin(i*rad)
      if(px>=x0&&px<=x1&&py>=y0&&py<=y1)sample(px,py)
      else outline.push(null)
    }
  }
  if(!outline.some(Boolean))return
  return {view:{projection:regional?'region':'globe',lat,lon:norm(b),box},outline}
}
let boundary
function drawCandidates(){
  if(!candidates.length)return
  ink.save()
  ink.font='600 12px Space'
  ink.textAlign='center'
  ink.textBaseline='middle'
  const occupied=[]
  candidates.forEach(({lat,lon,marker},i)=>{
    const [x,y,z]=point(lat,lon)
    if(marker){
      if(!marker.isConnected)wrap.append(marker)
      const hidden=z<0||x<0||y<0||x>w||y>h
      setHidden(marker,hidden)
      if(hidden)return
      const gap=marker.classList.contains('compact')?27:34
      // Fan out nearby buttons and keep the exact findspots at the ends of the leaders.
      let a=x,b=y
      for(let j=0;j<90&&occupied.some(([u,v])=>(u-a)**2+(v-b)**2<gap*gap);j++){
        // Each successive ring fits six more numbers.
        const ring=Math.ceil((Math.sqrt(1+4*(j+1)/3)-1)/2)
        const angle=j*Math.PI/(3*ring),distance=(gap+2)*ring
        a=clamp(x+Math.cos(angle)*distance,16,w-16)
        b=clamp(y+Math.sin(angle)*distance,16,h-16)
      }
      if(a!==x||b!==y){
        ink.beginPath()
        ink.moveTo(x,y);ink.lineTo(a,b)
        ink.strokeStyle='#a2e3de';ink.lineWidth=2;ink.stroke()
      }
      occupied.push([a,b])
      place(marker,a,b)
      return
    }
    if(z<0)return
    ink.beginPath()
    ink.arc(x,y,12,0,Math.PI*2)
    ink.fillStyle='#ffda91'
    ink.fill()
    ink.strokeStyle='#271f16'
    ink.lineWidth=1.5
    ink.stroke()
    ink.fillStyle='#271f16'
    ink.fillText(i+1,x,y)
  })
  ink.restore()
}
function drawBoundary(){
  if(!boundary)return
  ink.save()
  ink.beginPath()
  let prev
  for(const p of boundary){
    const q=p&&point(...p)
    if(!q||q[2]<0){prev=null;continue}
    if(prev&&Math.abs(q[0]-prev[0])<w/2)ink.lineTo(q[0],q[1])
    else ink.moveTo(q[0],q[1])
    prev=q
  }
  ink.strokeStyle='#102f37';ink.lineWidth=3;ink.stroke()
  ink.strokeStyle='#8ddfde';ink.lineWidth=1.6;ink.stroke()
  ink.restore()
}
function geometry(){
  const radius=Math.max(h*1.12,w*.61)
  const whole=Math.min(w,h)*.43
  r=zoom<1?whole+(radius-whole)*(zoom-.48)/.52:radius*zoom
  cx=w/2;cy=h*.5+Math.min(r*.66,Math.max(0,r-h*.415)*clamp((zoom-.48)*4,0,1),r*Math.sin((Math.min(0,focus)+89)*rad))
  origin=clamp(focus-Math.asin((cy-h*.5)/r)/rad,-89,89)
  cos=Math.cos(origin*rad);sin=Math.sin(origin*rad)
}
// Keep one canvas size and filtering mode through motion and rest.
let rebuildWorld
function terrain(){
  if(rebuildWorld)rebuildWorld()
  const key=[earth.width,earth.height,w,h,lon,focus,zoom].join()
  if(key===lastView)return
  lastView=key
  // Switch earlier on wide displays when a world texel exceeds two CSS pixels.
  const local=zoom>=1.35||(zoom>1&&Math.PI*r>4096)
  const nextPatch=local?localMap(focus,lon,r,w,h):null
  if(patch!==nextPatch){
    patch=nextPatch
    earth.dataset.detail=patch?'local':'world'
    if(renderGPU)renderGPU.detail(patch)
    else localPixels=patch?new Uint32Array(patch.image.getContext('2d').getImageData(0,0,3072,2048).data.buffer):null
  }
  if(renderGPU)return renderGPU(w,h,cx,cy,r,lon,cos,sin)
  const {width,height}=earth
  const out=new Uint32Array(pixels.data.buffer)
  out.fill(0)
  for(let j=0;j<height;j++){
    const y=(cy-(j+.5)*h/height)/r,limit=1-y*y
    if(limit<=0)continue
    for(let i=0;i<width;i++){
      const x=((i+.5)*w/width-cx)/r
      if(x*x>limit)continue
      const z=Math.sqrt(limit-x*x)
      const u=(lon+540+Math.atan2(x,z*cos-y*sin)/rad)%360
      const v=90-Math.asin(y*cos+z*sin)/rad
      let data=texture,stride=4096,tx=u*4096/360,ty=Math.min(2046.999,v*2048/180)
      if(patch){
        const px=1535.5+norm(u-180-patch.lon)*patch.sx
        const py=1023.5+(v-90+patch.lat)*patch.sy
        if(px>=0&&px<3071&&py>=0&&py<2047){
          data=localPixels;stride=3072;tx=px;ty=py
        }
      }
      const idx=(ty|0)*stride+(tx|0)
      let color=0
      const next=idx+((tx|0)===stride-1?1-stride:1)
      const f=tx%1,g=ty%1
      const a=data[idx],b=data[next],c=data[idx+stride],d=data[next+stride]
      // Interpolate each channel independently to avoid bleeding between bytes.
      for(let shift=0;shift<24;shift+=8){
        const top=(a>>shift&255)*(1-f)+(b>>shift&255)*f
        const bottom=(c>>shift&255)*(1-f)+(d>>shift&255)*f
        color|=(top*(1-g)+bottom*g)<<shift
      }
      const glow=Math.exp(-z*12),light=.72+.31*z+.11*y-.09*x
      const red=(color&255)*light+95*glow
      const green=((color>>8)&255)*light+80*glow
      const blue=((color>>16)&255)*light+65*glow
      out[j*width+i]=0xff000000|(Math.min(255,blue)<<16)|(Math.min(255,green)<<8)|Math.min(255,red)
    }
  }
  ctx.putImageData(pixels,0,0)
}
function draw(){
  if(!texture&&!renderGPU)return
  geometry()
  if(region.inRegion()){
    const [lat,lon,scale,aspect]=region.camera()
    requestView({regional:true,lat,lon,halfWidth:w/(2*scale*aspect),halfHeight:h/(2*scale)})
    if(lastView&&earth.dataset.relief==='loading'){
      lastView=null
      localMap=region.localMap(()=>{lastView=null;refresh()})
    }
    region.drawRegion(w,h)
  }
  else{
    requestView({lat:focus,lon,cos,sin,left:w/(2*r),top:cy/r,bottom:(cy-h)/r})
    terrain()
  }
  ink.clearRect(0,0,w,h)
  if(region.inRegion())region.regionalIce(ink)
  else{
    ink.save()
    ink.strokeStyle='#e4c49b52';ink.shadowColor='#c7aa86';ink.shadowBlur=15
    ink.beginPath();ink.arc(cx,cy,r,0,2*Math.PI);ink.stroke()
    ink.restore()
  }
  ink.lineWidth=.65
  if(names&&!region.inRegion()){
    ink.font='500 13px Lithic,serif';ink.fillStyle='#ffe8c8a8';ink.textAlign='center'
    for(const [name,a,b] of regions){
      const [x,y,z]=point(a,b)
      if(z>.3&&x>name.length*9&&x<w-name.length*9)ink.fillText(name.split('').join('  '),x,y)
    }
  }
  drawDoggerland(ink,point,w,h)
  drawImpact(ink,point,w,h)
  // Reserve space for map controls before choosing a side for each label.
  const top=earth.getBoundingClientRect().top
  const taken=['#layers','#tools','#time','#historyDock'].map(id=>{
    const box=document.querySelector(id).getBoundingClientRect()
    return [box.left,box.top-top,box.right,box.bottom-top]
  })
  const groups=[]
  const detailed=region.detailed()
  for(const s of sites){
    if(s.site){
      if(!detailed){s.el.remove();continue}
      if(!s.el.isConnected)wrap.prepend(s.el)
    }
    if(detailed&&s.places?.some(p=>!p.unmapped)){setHidden(s.el,true);continue}
    const [x,y,z]=point(s.lat,s.lon)
    const show=z>.01&&x>0&&x<w&&y>0&&y<h
    setHidden(s.el,!show)
    if(!show)continue
    const group=!s.site&&groups.find(g=>!g.members[0].site&&!g.members[0].el.classList.contains('chosen')&&Math.hypot(g.x-x,g.y-y)<29)
    if(!group)groups.push({x,y,members:[s]})
    else{
      group.members.push(s)
      group.x+=(x-group.x)/group.members.length
      group.y+=(y-group.y)/group.members.length
    }
  }
  const visible=[]
  let count=0
  for(const {x,y,members} of groups){
    const first=members[0]
    let el=first.el,name=first.name
    if(members.length>1&&!el.classList.contains('chosen')){
      for(const s of members)setHidden(s.el,true)
      el=clusters[count++]
      if(!el){
        el=document.createElement('button')
        el.className='pin cluster'
        el.append(document.createElement('span'))
        wrap.append(el)
        clusters.push(el)
      }
      setHidden(el,false)
      const title=members.map(s=>s.name).join(', ')
      name=first.name+' +'+(members.length-1)
      if(el.title!==title){
        el.title=title
        el.dataset.count=members.length
        el.setAttribute('aria-label',members.length+' sites: '+title)
        el.firstChild.textContent=name
      }
      el.researchSites=members.map(s=>s.name)
      el.onclick=()=>openGroup(members)
    }
    let px=x,py=y
    for(let i=0;i<32&&visible.some(p=>Math.hypot(p.x-px,p.y-py)<27);i++){
      const angle=i*Math.PI/4,distance=30*(1+Math.floor(i/8))
      px=clamp(x+distance*Math.cos(angle),12,w-12)
      py=clamp(y+distance*Math.sin(angle),12,h-12)
    }
    if(px!==x||py!==y){
      ink.strokeStyle='#ffdec7c0';ink.lineWidth=1
      ink.beginPath();ink.moveTo(x,y);ink.lineTo(px,py);ink.stroke()
    }
    markSite(el)
    place(el,px,py)
    visible.push({el,name,x:px,y:py})
  }
  for(let i=count;i<clusters.length;i++)setHidden(clusters[i],true)
  drawRivers(ink,point,w,h,visible,taken)
  drawBoundary()
  drawCandidates()
  const hits=(x,y,w,h,rect)=>x<rect[2]&&x+w>rect[0]&&y<rect[3]&&y+h>rect[1]
  ink.font='600 16px Lithic,serif'
  for(const {x,y,el,name} of visible){
    if(!names){setHidden(el.firstChild,true);continue}
    let fit=false
    const width=labelWidth(name)
    const gap=el.classList.contains('cluster')?19:13
    const positions=[
      ['right',x+gap,y-13],['left',x-gap-width,y-13],
      ['above',x-width/2,y-gap-28],['below',x-width/2,y+gap+2]
    ]
    if(el.classList.contains('landmark')){
      el.firstChild.style.removeProperty('left')
      for(const inset of [width-12,12,width/2]){
        const left=clamp(x-inset,4,w-width-4)
        positions.push(['below',left,y+gap+2],['above',left,y-gap-28])
        if(inset===width/2)positions.push(['below',left,y+gap+32],['above',left,y-gap-58])
      }
      el.firstChild.style.removeProperty('margin-top')
      el.firstChild.style.removeProperty('margin-bottom')
    }
    for(const [side,l,t] of positions){
      if(l<3||l+width>w-3||t<0||t+26>h||taken.some(box=>hits(l,t,width,26,box))||
          visible.some(p=>p.el!==el&&hits(l,t,width,26,[p.x-14,p.y-14,p.x+14,p.y+14])))continue
      taken.push([l-3,t-2,l+width+3,t+28])
      el.classList.toggle('left',side==='left')
      el.classList.toggle('above',side==='above')
      el.classList.toggle('below',side==='below')
      if(el.classList.contains('landmark')&&(side==='above'||side==='below')){
        el.firstChild.style.left=(12+l+width/2-x)+'px'
        const extra=Math.round(Math.abs(y-t-13)-gap-15)
        if(extra>0){
          el.firstChild.style[side==='above'?'marginBottom':'marginTop']=extra+'px'
          if(names){
            ink.strokeStyle='#352920';ink.lineWidth=1
            ink.beginPath();ink.moveTo(x,y);ink.lineTo(x,t+13);ink.stroke()
          }
        }
      }
      fit=true;break
    }
    setHidden(el.firstChild,!(fit||el.classList.contains('chosen')))
  }
  document.querySelector('#position').textContent=region.inRegion()?coords(...region.center()):coords(focus,lon)+'  ·  '+zoom.toFixed(1)+'×'
}
// Label widths depend only on the name and the fixed label font, so each is measured once.
const labelWidths=new Map()
document.fonts?.addEventListener('loadingdone',()=>{labelWidths.clear();refresh()})
function labelWidth(name){
  let width=labelWidths.get(name)
  if(width===undefined){width=Math.ceil(ink.measureText(name).width)+10;labelWidths.set(name,width)}
  return width
}
// Writing a DOM property, even to its current value, invalidates style for that pin on every frame.
function setHidden(el,value){if(el.hidden!==value)el.hidden=value}
function place(el,x,y){
  const left=x+'px',top=y+'px'
  if(el.style.left!==left)el.style.left=left
  if(el.style.top!==top)el.style.top=top
}
export function refresh(){
  if(!frame)frame=requestAnimationFrame(()=>{frame=0;draw()})
}
export function setLabels(value){
  names=value
  refresh()
}
export function update(list,features,labels,active,open,group,placeCard){
  clusters=[];openGroup=group
  names=labels
  // Sites with a lower data rank claim their label space first; unranked sites keep catalogue order.
  const rank=s=>s===active?-1e12:Number.isFinite(s.rank)?s.rank:1e9
  sites=[...list].sort((a,b)=>rank(a)-rank(b))
  const parents=new Map()
  for(const parent of list){
    for(const place of parent.places||[]){
      if(place.unmapped||parent.areaOnly)continue
      parents.set(place,parent)
      sites.push(place)
    }
  }
  wrap.replaceChildren()
  for(const s of sites){
    const el=s.el=document.createElement('button')
    el.researchSites=[s.site||s.name]
    el.className='pin'+(s.site?' landmark':'')+(s.form?' megalith':'')+(s===active?' chosen':'')
    if(s.areaOnly)el.classList.add('areaMarker')
    const label=document.createElement('span');label.textContent=s.name+(s.areaOnly?' · Area':'');el.append(label)
    if(s.tags.length){
      el.classList.add('engraved')
      el.insertAdjacentHTML('beforeend',glyph(s.tags[0]))
    }
    const matches=s.tags.filter(k=>features.has(k))
    if(matches.length){
      const badge=document.createElement('b')
      badge.className='matchBadge'
      badge.innerHTML=matches.length>1?matches.length:glyph(matches[0])
      el.append(badge)
    }else if(features.size&&s.site)el.classList.add('context')
    const tip=document.createElement('div')
    tip.className='pinInfo'
    tip.textContent=s.site?s.site+" · "+symbols[s.tags[0]]:[s.country,symbols[s.tags[0]]||kind(s),s.match.display+(s.match.phase.old==null?'':' BP'),s.match.label].filter(Boolean).join(' · ')
    label.append(tip)
    el.setAttribute('aria-label',s.name+(s.areaOnly?', approximate area':''));el.onclick=s.site?()=>placeCard(parents.get(s),s):()=>open(s)
    wrap.prepend(el)
  }
  draw()
}
export function move(a=36,b=23,q=1,animate=true){
  hideSample()
  if(region.inRegion())region.leave()
  cancelAnimationFrame(animation)
  if(!animate){
    focus=a;lon=norm(b);zoom=q
    refresh()
    return
  }
  const from=[focus,lon,zoom],start=performance.now()
  function tick(now){
    // A frame stamp can predate start after a long handler; negative t would extrapolate past the ease.
    const t=clamp((now-start)/650,0,1),f=t*t*(3-2*t)
    focus=from[0]+(a-from[0])*f;lon=norm(from[1]+norm(b-from[1])*f);zoom=from[2]+(q-from[2])*f
    refresh()
    if(t<1)animation=requestAnimationFrame(tick)
  }
  animation=requestAnimationFrame(tick)
}
const pointers=new Map()
const distance=()=>{const [a,b]=[...pointers.values()];return Math.hypot(a.x-b.x,a.y-b.y)}
let tap
function magnify(k,x,y){
  cancelAnimationFrame(animation)
  hideSample()
  if(region.inRegion()){
    region.magnify(k,x,y)
    if(k<1&&region.atOverview()){
      ;[focus,lon]=region.center()
      focus=clamp(focus,-85,85)
      zoom=1
      region.leave()
    }
  }
  else zoom=clamp(zoom*k,.48,9)
  refresh()
}
const tip=document.querySelector('#sample')
let tipTimer
function hideSample(){
  clearTimeout(tipTimer)
  tip.hidden=true
}
earth.onpointerleave=hideSample
earth.oncontextmenu=e=>{
  if(!region.selectedCountries.size)return
  e.preventDefault()
  hideSample()
  region.select('')
}
earth.onpointerdown=e=>{
  if(e.button===2)return
  tap=pointers.size===0&&e.button===0?e:null
  hideSample()
  cancelAnimationFrame(animation);earth.setPointerCapture(e.pointerId);pointers.set(e.pointerId,e)
}
earth.onpointermove=e=>{
  const last=pointers.get(e.pointerId)
  if(!last){
    const loc=location(e.offsetX,e.offsetY)
    const country=loc&&region.countryAt(loc)
    if(!country)hideSample()
    else if(country.name!==tip.textContent){
      hideSample()
      tip.textContent=country.name
      tip.hidden=false
      tipTimer=setTimeout(hideSample,2500)
    }
    if(!tip.hidden){
      tip.style.left=Math.min(e.offsetX+12,w-180)+'px'
      tip.style.top=Math.max(2,e.offsetY-34)+'px'
    }
    if(loc)document.querySelector('#position').textContent=coords(...loc)+(region.inRegion()?'':'  ·  '+zoom.toFixed(1)+'×')
    return
  }
  if(tap&&Math.hypot(e.x-tap.x,e.y-tap.y)>4)tap=null
  if(pointers.size===2){
    const before=distance();pointers.set(e.pointerId,e);if(before){
      const [a,b]=[...pointers.values()],box=earth.getBoundingClientRect()
      magnify(distance()/before,(a.x+b.x)/2-box.left,(a.y+b.y)/2-box.top)
    }
    return
  }
  if(region.inRegion()){
    region.pan(e.x-last.x,e.y-last.y);pointers.set(e.pointerId,e);refresh();return
  }
  lon=norm(lon-(e.x-last.x)/r/rad/Math.max(.25,Math.cos(focus*rad)))
  focus=clamp(focus+(e.y-last.y)/r/rad,-85,85)
  pointers.set(e.pointerId,e);refresh()
}
earth.onpointerup=e=>{
  if(tap&&tap.pointerId===e.pointerId){
    const loc=location(e.offsetX,e.offsetY)
    const country=loc&&region.countryAt(loc)
    if(earth.closest('.placing')){
      if(loc&&Math.abs(loc[0])<=90)earth.dispatchEvent(new CustomEvent('sitepoint',{detail:[loc[0],norm(loc[1])]}))
    }else if(!e.shiftKey&&(inspectSurvey(ink,e.offsetX,e.offsetY,loc)||inspectRiver(ink,e.offsetX,e.offsetY))){
      hideSample()
    }else if(country&&(e.shiftKey||!region.inRegion()||!region.selectedCountries.has(country.name))){
      region.select(country.name,country,e.shiftKey)
    }
  }
  tap=null
}
earth.onlostpointercapture=e=>pointers.delete(e.pointerId)
wrap.onwheel=earth.onwheel=e=>{
  e.preventDefault()
  cancelAnimationFrame(animation)
  const box=earth.getBoundingClientRect()
  magnify(Math.exp(-clamp(e.deltaY,-150,150)*.002),e.clientX-box.left,e.clientY-box.top)
}
earth.onkeydown=e=>{
  if(e.key==='+'||e.key==='=')magnify(1.3)
  if(e.key==='-')magnify(1/1.3)
  if(e.key.startsWith('Arrow')){
    hideSample()
    if(region.inRegion()){
      region.pan(e.key==='ArrowRight'?-80:e.key==='ArrowLeft'?80:0,e.key==='ArrowUp'?80:e.key==='ArrowDown'?-80:0)
      refresh();return
    }
    lon=norm(lon+(e.key==='ArrowRight'?8:e.key==='ArrowLeft'?-8:0)/zoom)
    focus=clamp(focus+(e.key==='ArrowUp'?8:e.key==='ArrowDown'?-8:0)/zoom,-85,85);refresh()
  }
}
document.querySelector('#plus').onclick=()=>magnify(1.35)
document.querySelector('#minus').onclick=()=>magnify(1/1.35)
document.querySelector('#fit').onclick=()=>move(18,lon,.48)
document.querySelector('#north').onclick=()=>move()
function resize(){
  w=earth.clientWidth;h=earth.clientHeight
  const d=Math.min(devicePixelRatio,2,Math.max(1,3200/w))
  const scale=renderGPU?Math.min(d,2,3200/w):Math.min(1,1100/w)
  const width=Math.round(w*scale),height=Math.round(h*scale)
  if((ctx&&!pixels)||earth.width!==width||earth.height!==height){
    earth.width=width;earth.height=height
    lastView=null
    if(ctx)pixels=ctx.createImageData(width,height)
  }
  traces.width=w*d;traces.height=h*d;ink.setTransform(d,0,0,d,0,0)
  draw()
}
export async function init(events){
  const composite=await region.countries(refresh)
  renderGPU=terrainRenderer(earth)
  if(!renderGPU)ctx=earth.getContext('2d')
  function upload(){
    rebuildWorld=null
    localMap=region.localMap(()=>{lastView=null;refresh()})
    const image=composite()
    if(renderGPU)renderGPU.upload(image)
    else texture=new Uint32Array(image.getContext('2d').getImageData(0,0,4096,2048).data.buffer)
    lastView=null
    refresh()
  }
  function invalidate(ground=true){
    if(ground)region.dirty()
    rebuildWorld=upload
    refresh()
  }
  document.querySelector('#country').addEventListener('selection',invalidate)
  document.querySelector('#country').addEventListener('wide',e=>move(...e.detail,.48))
  upload()
  setupAreas(move,refresh)
  setupRivers(refresh)
  const stars=document.createElement('canvas');stars.width=820;stars.height=620
  const sky=stars.getContext('2d')
  for(let i=0;i<620;i++){
    sky.fillStyle='rgba(195,216,240,'+Math.random()*.55+')'
    sky.fillRect(Math.random()*820,Math.random()*620,Math.random()*1.7,1)
  }
  document.querySelector('#sky').style.backgroundImage='url('+stars.toDataURL()+')'
  const layout=new ResizeObserver(refresh)
  for(const id of ['#layers','#historyDock'])layout.observe(document.querySelector(id))
  window.addEventListener('resize',resize);resize()
  const timeline=await events
  loadRelief(invalidate)
  coastlines(invalidate,timeline)
  refresh()
}

export const camera=()=>region.inRegion()?region.camera():[focus,norm(lon),zoom]
