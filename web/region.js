import {borders,shadeMap} from './basemap.js'
import {reliefTiles,cancelRelief} from './relief.js'
import {paintShelf,paintIce} from './coast.js'
// Natural Earth polygons are shared by the globe, hit testing and the terrain mask.
const $=id=>document.getElementById(id)
const canvas=$('region'),ctx=canvas.getContext('2d')
const picker=$('country'),toggle=$('satellite'),status=$('tiles')
export const selectedCountries=new Set()
export const countryName=name=>name==='China'?"People's Republic of China":name
const selected=p=>selectedCountries.size?selectedCountries.has(p.name):active?.landscape||active?.name===p.name
const parts=[],cache=new Map(),hit=document.createElement('canvas').getContext('2d')
const water='#152733',border='#d7cfad70',land='#89745e'
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b))
export const wrap=v=>((v+180)%360+360)%360-180
let active,latitude,longitude,scale,aspect,w,h,refresh,timer,revision=0
export const inRegion=()=>!!active
export const center=()=>[latitude,longitude]

export async function countries(redraw){
  refresh=redraw
  const data=await borders()
  const map=document.createElement('canvas')
  map.width=4096;map.height=2048
  const pen=map.getContext('2d')
  pen.translate(2048,1024);pen.scale(4096/360,-4096/360)
  pen.strokeStyle=border;pen.lineWidth=.065
  let index=0
  for(const name of Object.keys(data).sort((a,b)=>a.localeCompare(b))){
    const label=document.createElement('label'),box=document.createElement('input')
    box.type='checkbox';box.value=name
    label.append(box,name)
    picker.append(label)
    const shade=['#59615d','#636966','#626459','#706b5e','#656a5f'][index++%5]
    for(const rings of data[name]){
      const path=new Path2D()
      let west=180,east=-180,south=90,north=-90
      for(const ring of rings){
        path.moveTo(...ring[0])
        for(const [x,y] of ring){
          path.lineTo(x,y)
          west=Math.min(west,x);east=Math.max(east,x)
          south=Math.min(south,y);north=Math.max(north,y)
        }
        path.closePath()
      }
      parts.push({name,path,west,east,south,north,shade,area:(east-west)*(north-south)})
      pen.fillStyle=shade;pen.fill(path,'evenodd');pen.stroke(path)
    }
  }
  parts.sort((a,b)=>b.area-a.area)
  picker.onchange=e=>toggleCountry(e.target.value)
  $('back').onclick=$('clearMap').onclick=()=>select('')
  $('fitSelection').onclick=fitSelection
  $('countrySearch').oninput=e=>{
    const fold=t=>t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace('turkiye','turkey')
    for(const label of picker.children)label.hidden=!fold(label.textContent).includes(fold(e.target.value.trim()))
  }
  $('blend').oninput=toggle.onchange=$('relief').onchange=()=>{
    invalidate();refresh()
  }
  const composite=document.createElement('canvas')
  composite.width=map.width;composite.height=map.height
  const context=composite.getContext('2d')
  return ()=>{
    context.fillStyle=water
    context.fillRect(0,0,map.width,map.height)
    context.drawImage(map,0,0)
    shadeMap(context,0,0,map.width,map.height)
    highlight(context,0,0,map.width,map.height)
    paintShelf(context,0,0,map.width,map.height)
    paintIce(context,0,0,map.width,map.height)
    return composite
  }
}

export function countryAt([a,b]){
  const x=wrap(b)
  return parts.find(p=>p.west<=x&&x<=p.east&&p.south<=a&&a<=p.north&&hit.isPointInPath(p.path,x,a,'evenodd'))
}

function highlight(ctx,x,y,width,height){
  if(!selectedCountries.size)return
  const transform=new DOMMatrix([width/360,0,0,-height/180,x+width/2,y+height/2])
  const path=new Path2D()
  for(const p of parts)if(selectedCountries.has(p.name))path.addPath(p.path,transform)
  ctx.save()
  ctx.fillStyle='#82e3d535';ctx.strokeStyle='#92eee5';ctx.lineWidth=1.5
  ctx.fill(path,'evenodd');ctx.stroke(path)
  ctx.restore()
}

let controller,lastRegion
export function dirty(){lastRegion=null}
function invalidate(){
  dirty()
  controller?.abort()
  revision++
  clearTimeout(timer)
  $('credits').hidden=!active||!toggle.checked
  status.dataset.state='idle'
  status.textContent=''
}

// Broad views use a standard parallel near 40°. Ease into local proportions at close zoom.
function proportions(lat,span){
  const local=Math.max(.15,Math.cos(lat*Math.PI/180))
  return local+Math.max(0,Math.cos(40*Math.PI/180)-local)*clamp((span-25)/70,0,1)
}

function setView(part){
  cancelRelief()
  active=part
  $('clearMap').hidden=!selectedCountries.size&&!active?.landscape
  $('sample').hidden=true
  canvas.hidden=$('distance').hidden=!active
  $('satHint').hidden=!!active
  $('display').dispatchEvent(new Event('viewchange'))
  invalidate()
  refresh()
}
export function leave(){setView(null)}
function changed(){
  const names=[...selectedCountries]
  for(const label of picker.children)label.firstChild.checked=selectedCountries.has(label.firstChild.value)
  $('regionName').textContent=names.length>1?names.length+' selected':names[0]||'World'
  $('selectedCountries').replaceChildren(...names.map(name=>{
    const button=document.createElement('button')
    button.textContent=name+' ×'
    button.onclick=()=>toggleCountry(name)
    return button
  }))
  $('clearMap').hidden=$('back').disabled=$('fitSelection').disabled=!names.length
  picker.dispatchEvent(new Event('selection'))
}

function bounds(p){
  let {north,south,west,east}=p
  if(west===-180||east===180){
    const other=parts.find(q=>q.name===p.name&&q.south<north&&q.north>south&&
      (west===-180?q.east===180:q.west===-180))
    if(other){
      if(west===-180)west=other.west-360
      else east=other.east+360
      north=Math.max(north,other.north);south=Math.min(south,other.south)
    }
  }
  return {north,south,west,east}
}

function toggleCountry(name){
  if(!selectedCountries.delete(name))selectedCountries.add(name)
  fitSelection()
  changed()
}

export function select(name,part,add=false){
  if(add)return toggleCountry(name)
  selectedCountries.clear()
  if(name)selectedCountries.add(name)
  fitSelection(part)
  changed()
}

export function fitSelection(part){
  const list=[...selectedCountries].map(name=>part?.name===name?part:parts.find(p=>p.name===name))
  setView(list[0])
  if(!active)return
  const boxes=list.map(bounds)
  // Try each western edge as the start of the wrapped interval.
  const intervals=boxes.map(({west})=>({
    west,east:Math.max(...boxes.map(b=>b.east+(b.west<west?360:0)))
  }))
  const {west,east}=intervals.sort((a,b)=>(a.east-a.west)-(b.east-b.west))[0]
  const north=Math.max(...boxes.map(b=>b.north)),south=Math.min(...boxes.map(b=>b.south))
  if(list.length>1&&(east-west>165||north-south>115)){
    leave()
    picker.dispatchEvent(new CustomEvent('wide',{detail:[(north+south)/2,wrap((west+east)/2)]}))
    return
  }
  latitude=(north+south)/2;longitude=wrap((west+east)/2)
  aspect=proportions(latitude,(east-west)*Math.cos(40*Math.PI/180))
  scale=clamp(Math.min(canvas.clientWidth*.68/((east-west)*aspect),canvas.clientHeight*.60/(north-south)),2,12000)
  // Put excess polar space above the map while keeping northern islands below the controls.
  latitude=Math.min(latitude,Math.max(north-(canvas.clientHeight/2-130)/scale,90-canvas.clientHeight*.41/scale))
  refresh()
}

export function project(a,b){
  return [w/2+wrap(b-longitude)*scale*aspect,h/2+(latitude-a)*scale,1]
}
export function unproject(x,y){
  return [latitude+(h/2-y)/scale,wrap(longitude+(x-w/2)/(scale*aspect))]
}
export function pan(dx,dy){
  longitude=wrap(longitude-dx/(scale*aspect))
  latitude=clamp(latitude+dy/scale,-90,90)
  invalidate()
}
export function magnify(k,x=w/2,y=h/2){
  // Zooming out about the cursor moves the centre by a share of the growing span, tens of degrees
  // per step near the overview. Ease the anchor to the centre between 20° and 60° of span.
  if(k<1){
    const pull=clamp((60-w/(scale*aspect))/40,0,1)
    x=w/2+(x-w/2)*pull;y=h/2+(y-h/2)*pull
  }
  const [a,b]=unproject(x,y)
  scale=clamp(scale*k,Math.max(2,w/360/aspect),120000)
  const nextLat=clamp(a+(y-h/2)/scale,-90,90)
  aspect=proportions(nextLat,w*.68/scale)
  scale=Math.max(scale,w/360/aspect)
  const [px,py]=project(a,b)
  pan(x-px,y-py)
}
// Leave country mode once the viewport spans roughly half the world.
export function atOverview(){
  return w/(scale*aspect)>=180
}
export function detailed(){
  return active&&scale>=14000
}
export function explorePlaces(s){
  setView(parts.find(p=>p.name===countryName(s.country)))
  const lats=s.places.filter(p=>!p.unmapped).map(p=>p.lat),lons=s.places.filter(p=>!p.unmapped).map(p=>p.lon)
  const north=Math.max(...lats),south=Math.min(...lats)
  const east=Math.max(...lons),west=Math.min(...lons)
  latitude=(north+south)/2
  longitude=(east+west)/2
  aspect=Math.cos(latitude*Math.PI/180)
  // Leave room above the time panel: pins nudged apart in a tight group can sit a pin's height past the fitted box.
  scale=clamp(Math.min((canvas.clientWidth-152)/((east-west)*aspect),
    (canvas.clientHeight-400)/(north-south)),16000,80000)
  if(canvas.clientWidth<=740)longitude+=24/(scale*aspect)
  invalidate();refresh()
}

// Keep filters and leave the visible part of the map clear of the research panel.
export function fitResearch(points,panel){
  const box=canvas.parentElement.getBoundingClientRect()
  const layers=$('layers').getBoundingClientRect()
  const mobile=panel.width>box.width*.7
  const left=mobile?0:Math.min(layers.right-box.left,panel.left*.55)
  const right=mobile?box.width:panel.left-box.left
  const bottom=mobile?panel.top-box.top:Math.min(...['time','historyDock'].map(id=>
    $(id).hidden?box.height:$(id).getBoundingClientRect().top-box.top))
  const top=mobile?Math.min(layers.bottom-box.top,bottom*.53):80
  const lats=points.map(p=>p.lat),lons=points.map(p=>wrap(p.lon-points[0].lon))
  const north=Math.max(...lats),south=Math.min(...lats),west=Math.min(...lons),east=Math.max(...lons)
  if(!active)setView({name:'landscape',landscape:true})
  latitude=(north+south)/2
  longitude=wrap(points[0].lon+(west+east)/2)
  aspect=proportions(latitude,0)
  scale=clamp(Math.min(Math.max(30,right-left-80)/((east-west)*aspect),Math.max(30,bottom-top-(mobile?72:120))/(north-south)),2,8000)
  pan((left+right-box.width)/2,(top+bottom-box.height)/2)
  refresh()
}

export function focusSite(s){
  if(!active)return false
  if(countryName(s.country)!==active.name){
    setView(parts.find(p=>p.name===countryName(s.country)))
    if(!active)return false
  }
  latitude=s.lat;longitude=s.lon
  aspect=proportions(latitude,0)
  scale=Math.max(scale,Math.min(16000,w*5))
  invalidate();refresh()
  return true
}

// Clip each visible rectangular tile to the selected country's actual polygons.
// A tiny raster mask excludes empty cells, including gaps between islands.
const check=document.createElement('canvas')
function tileList(mask){
  let z=clamp(Math.ceil(Math.log2(scale*180/256)),0,13)
  // Keep the entire visible grid within the 40 MiB decoded tile cache.
  while(z>0){
    const step=180*scale/2**z
    if((Math.ceil(w/(step*aspect))+1)*(Math.ceil(h/step)+1)<=160)break
    z--
  }
  const n=2**z,step=180/n,dx=step*scale*aspect,dy=step*scale
  const left=(longitude+180)/step-w/2/dx,top=(90-latitude)/step-h/2/dy
  if(check.width!==Math.ceil(w/8)||check.height!==Math.ceil(h/8)){
    check.width=Math.ceil(w/8);check.height=Math.ceil(h/8)
  }
  const c=check.getContext('2d',{willReadFrequently:true})
  c.reset()
  c.scale(1/8,1/8);c.fill(mask,'evenodd');c.lineWidth=Math.max(8,2*margin());c.stroke(mask)
  const pixels=c.getImageData(0,0,check.width,check.height).data
  function overlaps(x,y){
    for(let j=Math.max(0,Math.floor(y/8));j<Math.min(check.height,(y+dy)/8);j++)
      for(let i=Math.max(0,Math.floor(x/8));i<Math.min(check.width,(x+dx)/8);i++)
        if(pixels[(j*check.width+i)*4+3])return true
    return false
  }
  const tiles=[]
  for(let row=Math.max(0,Math.floor(top));row<Math.min(n,top+h/dy);row++){
    for(let col=Math.floor(left);col<left+w/dx;col++){
      const x=(col-left)*dx,y=(row-top)*dy
      if(overlaps(x,y))tiles.push({key:z+'/'+row+'/'+((col+2*n)%(2*n)),x,y,dx,dy})
    }
  }
  return tiles
}

// The 1:50m outlines cut corners off coasts and turn small islands into polygons of a few
// points: Easter Island loses Orongo. Let imagery run a few kilometres past the outline.
const margin=()=>Math.max(1,5*scale/111.32)
const layer=document.createElement('canvas'),cover=document.createElement('canvas')
function paint(mask,tiles){
  if(tiles.length)paintTiles(mask,tiles)
  // The generalized outline drifts off the real coast at close zoom, so fade it out there.
  ctx.save()
  ctx.globalAlpha=clamp((8-margin())/6,0,1)
  if(!active.landscape){ctx.strokeStyle='#ffae87';ctx.lineWidth=1.5;ctx.stroke(mask)}
  ctx.restore()
}
function paintTiles(mask,tiles){
  for(const c of [layer,cover])if(c.width!==canvas.width||c.height!==canvas.height){c.width=canvas.width;c.height=canvas.height}
  const pen=layer.getContext('2d'),shape=cover.getContext('2d')
  for(const c of [pen,shape]){c.setTransform(ctx.getTransform());c.clearRect(0,0,w,h)}
  for(const {key,x,y,dx,dy} of tiles){
    // Retain matching lower-resolution pixels while sharper tiles arrive, and under a tile's holes.
    const [z,row,col]=key.split('/').map(Number),stack=[]
    for(let i=0;i<=z&&stack.length<3;i++){
      const image=cache.get([z-i,row>>i,col>>i].join('/'))
      if(!image)continue
      stack.unshift([image,i])
      if(!image.holes)break
    }
    for(const [image,i] of stack){
      const factor=2**i,source=256/factor
      pen.drawImage(image,col%factor*source,row%factor*source,source,source,x,y,dx+.5,dy+.5)
    }
  }
  // Feather the outer edge of the margin so imagery fades into the sea instead of ending in tile corners.
  const ratio=ctx.getTransform().a
  shape.filter='blur('+margin()*ratio/3+'px)'
  shape.fill(mask,'evenodd')
  shape.lineWidth=2*margin()*2/3;shape.lineJoin='round';shape.stroke(mask)
  shape.filter='none'
  pen.globalCompositeOperation='destination-in'
  pen.resetTransform();pen.drawImage(cover,0,0)
  pen.globalCompositeOperation='source-over'
  // Under the margin, lay the selected-land colour wherever imagery exists, so the semi-transparent
  // imagery shows one base on both sides of the generalized outline.
  shape.resetTransform();shape.globalCompositeOperation='copy';shape.drawImage(layer,0,0)
  shape.globalCompositeOperation='source-in';shape.fillStyle=land;shape.fillRect(0,0,cover.width,cover.height)
  shape.setTransform(ctx.getTransform());shape.globalCompositeOperation='destination-out';shape.fill(mask,'evenodd')
  shape.globalCompositeOperation='source-over'
  ctx.save()
  ctx.resetTransform()
  ctx.drawImage(cover,0,0)
  ctx.globalAlpha=Number($('blend').value)/100
  ctx.drawImage(layer,0,0)
  ctx.restore()
}

// EOX answers areas without data, mostly open sea, with white pixels, from a whole tile to a
// sliver. Make them transparent so the map's own water or lower-resolution pixels show through.
const sample=Object.assign(document.createElement('canvas'),{width:256,height:256}).getContext('2d',{willReadFrequently:true})
const white=new Uint8Array(65536),seen=new Uint8Array(65536),queue=new Int32Array(65536)
async function tile(key,signal){
  const url='https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless/default/WGS84/'+key+'.jpg'
  const response=await fetch(url,{signal,referrerPolicy:'no-referrer'})
  if(!response.ok)return
  const image=await createImageBitmap(await response.blob())
  sample.clearRect(0,0,256,256)
  sample.drawImage(image,0,0,256,256)
  image.close()
  const data=sample.getImageData(0,0,256,256),pixels=data.data
  let count=0
  for(let p=0;p<65536;p++){
    const i=p*4
    white[p]=!pixels[i+3]||Math.min(pixels[i],pixels[i+1],pixels[i+2])>=254?1:0
    count+=white[p]
  }
  if(count===65536)return
  if(!count)return createImageBitmap(data)
  // Clear white that reaches the tile edge, as open sea does, in patches of at least 25 pixels.
  // White enclosed by land may be salt or bright sand and stays.
  seen.fill(0)
  for(let k=0;k<1024;k++){
    const side=k>>8,t=k&255,start=[t,65280+t,t*256,t*256+255][side]
    if(!white[start]||seen[start])continue
    let head=0,tail=0
    queue[tail++]=start;seen[start]=1
    while(head<tail){
      const p=queue[head++],x=p&255
      for(const q of [x?p-1:-1,x<255?p+1:-1,p-256,p+256]){
        if(q>=0&&q<65536&&white[q]&&!seen[q]){seen[q]=1;queue[tail++]=q}
      }
    }
    if(tail>=25)for(let j=0;j<tail;j++)pixels[queue[j]*4+3]=0
  }
  // Grow through the rest of the gap and the pale JPEG fringe around it.
  for(let pass=0;pass<5;pass++){
    const clear=[]
    for(let y=0;y<256;y++)for(let x=0;x<256;x++){
      const i=(y*256+x)*4
      if(!pixels[i+3]||Math.min(pixels[i],pixels[i+1],pixels[i+2])<215)continue
      if((x&&!pixels[i-1])||(x<255&&!pixels[i+7])||(y&&!pixels[i-1021])||(y<255&&!pixels[i+1027]))clear.push(i)
    }
    if(!clear.length)break
    for(const i of clear)pixels[i+3]=0
  }
  const holed=await createImageBitmap(data)
  holed.holes=true
  return holed
}

async function load(tiles,id){
  controller?.abort()
  controller=new AbortController()
  const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(12000)])
  const missing=[...new Set(tiles.map(t=>t.key).filter(key=>!cache.has(key)))]
  async function worker(){
    while(missing.length&&revision===id&&!signal.aborted){
      const key=missing.shift()
      const image=await tile(key,signal).catch(()=>null)
      if(!image)continue
      if(id!==revision){image.close();return}
      cache.set(key,image)
      if(cache.size>160){
        const oldest=cache.keys().next().value
        cache.get(oldest).close();cache.delete(oldest)
      }
    }
  }
  await Promise.all(Array.from({length:5},worker))
  if(id!==revision)return
  dirty()
  drawRegion(w,h,true)
  const failed=tiles.some(t=>!cache.has(t.key))
  status.dataset.state=failed?'error':'ready'
  status.textContent=failed?'Some imagery unavailable · toggle to retry':''
}

// Keep ice above satellite tiles even when sharper images arrive asynchronously.
export function regionalIce(ctx){
  for(const offset of [-360,0,360]){
    paintIce(ctx,w/2+(offset-longitude-180)*scale*aspect,h/2+(latitude-90)*scale,360*scale*aspect,180*scale)
  }
}

export function drawRegion(width,height,settled=false){
  const key=[width,height,devicePixelRatio,latitude,longitude,scale,aspect].join()
  if(lastRegion===key)return
  lastRegion=key
  w=width;h=height
  const metres=111320*Math.cos(latitude*Math.PI/180)/(scale*aspect)
  const unit=10**Math.floor(Math.log10(110*metres))
  const length=[5,2,1].find(n=>n*unit<=110*metres)*unit
  $('distance').style.width=length/metres+'px'
  $('distance').textContent=length>=1000?length/1000+' km':length+' m'
  const d=Math.min(devicePixelRatio,2)
  if(canvas.width!==Math.round(w*d)||canvas.height!==Math.round(h*d)){
    canvas.width=Math.round(w*d);canvas.height=Math.round(h*d)
  }
  ctx.setTransform(d,0,0,d,0,0)
  ctx.fillStyle=water;ctx.fillRect(0,0,w,h)
  const mask=new Path2D()
  const sx=aspect*scale,sy=scale
  for(const part of parts){
    if(part.south>latitude+h/2/sy||part.north<latitude-h/2/sy)continue
    for(const offset of [-360,0,360]){
      if(part.west+offset>longitude+w/2/sx||part.east+offset<longitude-w/2/sx)continue
      const matrix=new DOMMatrix([sx,0,0,-sy,w/2+(offset-longitude)*sx,h/2+latitude*sy])
      const path=new Path2D()
      path.addPath(part.path,matrix)
      ctx.fillStyle=selected(part)?land:part.shade
      ctx.fill(path,'evenodd');ctx.lineWidth=.8;ctx.strokeStyle=border;ctx.stroke(path)
      if(selected(part))mask.addPath(path)
    }
  }
  for(const offset of [-360,0,360]){
    shadeMap(ctx,w/2+(offset-longitude-180)*sx,h/2+(latitude-90)*sy,360*sx,180*sy)
  }
  reliefTiles(ctx,canvas,longitude,latitude,sx,sy,w,h,()=>{dirty();refresh()})
  const tiles=toggle.checked&&Number($('blend').value)?tileList(mask):[]
  for(const {key} of tiles){
    const item=cache.get(key)
    if(item){cache.delete(key);cache.set(key,item)}
  }
  paint(mask,tiles)
  for(const offset of [-360,0,360]){
    paintShelf(ctx,w/2+(offset-longitude-180)*sx,h/2+(latitude-90)*sy,360*sx,180*sy)
  }
  if(settled)return
  clearTimeout(timer)
  const id=++revision
  if(!tiles.length){
    status.dataset.state='idle'
    status.textContent=toggle.checked&&Number($('blend').value)?'Pan back to the selected country':''
    return
  }
  if(tiles.every(t=>cache.has(t.key))){
    status.dataset.state='ready';status.textContent=''
    return
  }
  status.dataset.state='loading';status.textContent='Loading terrain…'
  timer=setTimeout(()=>load(tiles,id),140)
}

// Rasterize only the current neighbourhood at close zoom. Keep a margin for panning.
export function localMap(invalidate){
  let patch,image,pen
  return (lat,lon,r,w,h)=>{
    if(!image){
      image=document.createElement('canvas')
      image.width=3072;image.height=2048
      pen=image.getContext('2d')
    }
    const step=2**(Math.floor(2*Math.log2(r*Math.PI/180))/2)
    const sy=Math.min(step*1.35,step*image.height/(2.5*h))
    // Sample for the equatorward edge and never repeat the world in one patch.
    const low=Math.max(0,Math.abs(lat)*Math.PI/180-h/(2*r))
    const sx=Math.max(image.width/360,Math.min(step*1.35,step*image.width/(1.65*w))*Math.cos(low))
    if(patch&&patch.sy===sy&&Math.abs(lat-patch.lat)*sy<image.height*.11&&
       Math.abs(wrap(lon-patch.lon))*patch.sx<image.width*.13&&Math.abs(sx/patch.sx-1)<.25)return patch
    const width=image.width/sx,height=image.height/sy
    // Align the centre to the same pixel grid between adjacent patches.
    lat=Math.round(lat*sy)/sy;lon=Math.round(lon*sx)/sx
    pen.resetTransform()
    pen.fillStyle=water
    pen.fillRect(0,0,image.width,image.height)
    pen.strokeStyle=border;pen.lineWidth=1.1
    for(const offset of [-360,0,360]){
      const west=lon-width/2-offset,north=lat+height/2
      const matrix=new DOMMatrix([sx,0,0,-sy,-west*sx,north*sy])
      for(const part of parts){
        if(part.east<west||part.west>west+width||part.south>north||part.north<north-height)continue
        const path=new Path2D()
        path.addPath(part.path,matrix)
        pen.fillStyle=part.shade;pen.fill(path,'evenodd');pen.stroke(path)
      }
    }
    for(const offset of [-360,0,360]){
      shadeMap(pen,(-180-lon+width/2+offset)*sx,(lat+height/2-90)*sy,360*sx,180*sy)
    }
    reliefTiles(pen,$('earth'),lon,lat,sx,sy,image.width,image.height,()=>{
      patch=null
      invalidate()
    })
    for(const offset of [-360,0,360]){
      highlight(pen,(-180-lon+width/2+offset)*sx,(lat+height/2-90)*sy,360*sx,180*sy)
      paintShelf(pen,(-180-lon+width/2+offset)*sx,(lat+height/2-90)*sy,360*sx,180*sy)
      paintIce(pen,(-180-lon+width/2+offset)*sx,(lat+height/2-90)*sy,360*sx,180*sy)
    }
    return patch={image,lat,lon,width,height,sx,sy}
  }
}

export const camera=()=>[latitude,longitude,scale,aspect,active.name]
export function restoreRegion(names,view){
  selectedCountries.clear()
  for(const name of names)if(parts.some(p=>p.name===name))selectedCountries.add(name)
  changed()
  // A cross-border study can use the regional projection without singling out one country.
  const part=!names.length&&view[4]==='landscape'?{name:view[4],landscape:true}:parts.find(p=>p.name===view[4])
  if(!part)return false
  setView(part)
  latitude=view[0];longitude=view[1];scale=view[2];aspect=view[3]
  invalidate();refresh()
  return true
}
