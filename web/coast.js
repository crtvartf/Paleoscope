import {selectImpact} from './impacts.js'
import {eventPicker} from './event-glyphs.js'
import {readGrid} from './grid.js'
// Spratt & Lisiecki (2016), short stack, rounded metres below modern sea level.
const depths=[0,4,6,9,16,25,36,51,66,77,87,98,107,113,117,118,120,126,129,130]
const control=document.querySelector('#sea')
const legend=document.querySelector('#shelf')
let loading,overview,seaGrid,calibration,active=0,refresh,timer,legendTimer
function notice(text){
  clearTimeout(legendTimer)
  legend.hidden=!text
  legend.textContent=text
}
function shorelineNotice(limit,error){
  notice(error||(limit?'Dashed line · estimated shoreline':''))
  if(limit&&!error)legendTimer=setTimeout(()=>notice(''),2750)
}
const tiles=new Map()

// Grids decode in a worker where the browser allows it, and on the page otherwise.
let worker,jobs=0
const waiting=new Map()
async function decode(url){
  const image=new Image()
  image.src=url
  await image.decode()
  return readGrid(image,document.createElement('canvas'))
}
function start(){
  const w=new Worker(new URL('./grid-worker.js',import.meta.url),{type:'module'})
  w.onmessage=({data})=>{
    const job=waiting.get(data.id)
    if(!job)return
    waiting.delete(data.id)
    if(data.error)decode(job.url).then(job.resolve,job.reject)
    else job.resolve(data)
  }
  w.onerror=()=>{
    // A worker that cannot start sends every pending and later grid to the page instead.
    worker=null
    for(const [id,job] of waiting){waiting.delete(id);decode(job.url).then(job.resolve,job.reject)}
  }
  return w
}
function load(file){
  const url=new URL('assets/'+file+'.png',location.href).href
  if(worker===null||typeof OffscreenCanvas==='undefined')return decode(url)
  try{worker??=start()}
  catch{worker=null;return decode(url)}
  return new Promise((resolve,reject)=>{
    const id=++jobs
    waiting.set(id,{resolve,reject,url})
    worker.postMessage({id,url})
  })
}

// Marching squares. Begin at each unvisited deep-to-shallow crossing,
// keeping shallow water on the same side through ambiguous saddles.
function contour({data,width,height},level,simplify=false){
  const path=new Path2D(),visited=new Set()
  const dx=[0,1,0,-1],dy=[-1,0,1,0]
  for(let start=1;start<width*(height-1);start++){
    if(data[start]>level||data[start-1]<=level||visited.has(start))continue
    let x=start%width-1,y=Math.floor(start/width),side=0
    const points=[]
    do{
      const i=y*width+x
      if(side===0)visited.add(i+1)
      const z=[data[i],data[i+1],data[i+width+1],data[i+width]]
      const f=(level-z[side])/(z[(side+1)%4]-z[side])
      points.push([x+[f,1,1-f,0][side],y+[0,f,1,1-f][side]])
      let exit=(side+1)%4
      while(z[(exit+1)%4]<=level)exit=(exit+1)%4
      x+=dx[exit];y+=dy[exit];side=(exit+2)%4
    }while(side!==0||y*width+x+1!==start)
    if(simplify&&points.length>24){
      // Reduce oversampling on the 4′ grid before fitting quadratic arcs.
      let n=1
      for(let j=1;j<points.length;j++){
        const [u,v]=points[j],prev=points[n-1]
        if((u-prev[0])**2+(v-prev[1])**2>=2.25)points[n++]=points[j]
      }
      points.length=n
    }
    const [a,b]=points.at(-1)
    path.moveTo((a+points[0][0])/2,(b+points[0][1])/2)
    for(let j=0;j<points.length;j++){
      const [u,v]=points[j],[p,q]=points[(j+1)%points.length]
      path.quadraticCurveTo(u,v,(u+p)/2,(v+q)/2)
    }
    path.closePath()
  }
  return path
}

// Each quarter-degree cell has a relative water height, including the ice load
// and sea-level signal. Interpolate heights before tracing one continuous edge.
function shelfData(){
  return loading??=Promise.all([load('shelf'),load('relative-sea'),
    fetch('assets/calibration.json').then(r=>r.json())]).then(([base,sea,regions])=>{
    calibration=Object.entries(regions)
    if(sea.width!==2882||sea.height!==7933)throw Error('Invalid sea grid')
    seaGrid=sea
    return base
  })
}
const heights=new Float32Array(1442*721)
function interpolateSea(age){
  const k=age/2500,t=Math.floor(k),f=k-t
  const {width,data}=seaGrid,step=721*width
  for(let y=0;y<=720;y++){
    const row=y*1442
    for(let x=0;x<1440;x++){
      const i=(1+y)*width+1+x+t*step
      const a=data[i]*256+data[i+1440],b=data[i+step]*256+data[i+step+1440]
      heights[row+x+1]=(a+(b-a)*f-32768)/10
    }
    heights[row]=heights[row+1440]
    heights[row+1441]=heights[row+1]
  }
}

let scratch
function shoreline(grid,row,col,simplify,span){
  const {data,width,height}=grid,scale=span*4/(width-17)
  if(!scratch||scratch.length<data.length)scratch=new Float32Array(data.length)
  const field=scratch.subarray(0,data.length)
  field.fill(2048)
  for(let y=1;y<height-1;y++){
    const v=Math.max(0,Math.min(720,row*120+(y-8)*scale))
    const y0=Math.min(719,Math.floor(v)),fy=v-y0
    for(let x=1,i=y*width+1;x<width-1;x++,i++){
      const sample=data[i]
      if(sample===0){field[i]=-2048;continue}
      const u=1+(1440+col*120+(x-8)*scale)%1440,x0=Math.floor(u),fx=u-x0
      const j=y0*1442+x0
      const a=heights[j]*(1-fx)+heights[j+1]*fx
      const b=heights[j+1442]*(1-fx)+heights[j+1443]*fx
      const depth=sample>=32?sample-56:-24-(32-sample)**2
      field[i]=depth+a*(1-fy)+b*fy
    }
  }
  return contour({data:field,width,height},.5,simplify)
}

function draw(ctx,tile,x,y,w,h,row,col,span=30){
  if(tile.level!==active){
    const grid=tile.data?tile:overviewGrid(tile)
    tile.land??=contour(grid,56.5,!tile.data)
    tile.edge=shoreline(grid,row,col,!tile.data,span)
    tile.level=active
  }
  const sx=w/(tile.width-17),sy=h/(tile.height-17)
  const matrix=new DOMMatrix([sx,0,0,sy,x-8*sx,y-8*sy])
  const land=new Path2D(),line=new Path2D()
  line.addPath(tile.edge,matrix)
  land.addPath(tile.land,matrix)
  ctx.save()
  // Snap shared clip boundaries to device pixels to avoid translucent seams.
  const {a,d}=ctx.getTransform()
  const l=Math.round(x*a)/a,t=Math.round(y*d)/d
  ctx.beginPath();ctx.rect(l,t,Math.round((x+w)*a)/a-l,Math.round((y+h)*d)/d-t);ctx.clip()
  const change=new Path2D(land)
  change.addPath(line)
  ctx.fillStyle='#395a54'
  ctx.fill(change,'evenodd')
  ctx.save()
  ctx.clip(land,'evenodd')
  ctx.fillStyle='#152733'
  ctx.fill(change,'evenodd')
  ctx.restore()
  ctx.strokeStyle='#94decacc'
  ctx.lineJoin='round'
  ctx.lineWidth=1.1
  ctx.setLineDash([3,3])
  ctx.stroke(line)
  ctx.restore()
}

function detail(key){
  let entry=tiles.get(key)
  if(!entry){
    entry={}
    load('shelf/'+key).then(tile=>{
      entry.tile=tile
      clearTimeout(timer)
      if(active)timer=setTimeout(refresh,60)
    }).catch(()=>{if(active)notice('Shelf · overview only')})
  }
  tiles.delete(key)
  tiles.set(key,entry)
  if(tiles.size>24)tiles.delete(tiles.keys().next().value)
  return entry.tile
}

// Keep contours in grid coordinates until the same projection pass as
// modern land. Leave eight samples of overlap around each 30° tile.
const margins=new Map()
function overviewTile(row,col){
  const key=row*12+col
  if(!margins.has(key))margins.set(key,{row,col,width:450+17,height:450+17})
  return margins.get(key)
}

// Trace one tile at a time so the cached paths share a single scratch grid.
function overviewGrid({row,col,width,height}){
  const data=overview.buffer??=new Uint8Array(width*height).fill(255)
  for(let y=1;y<height-1;y++){
    const i=(row*450+y)*overview.width+col*450+1
    data.set(overview.data.subarray(i,i+width-2),y*width+1)
  }
  return {data,width,height}
}

export function paintShelf(ctx,x,y,w,h){
  if(!active)return
  const {a,d}=ctx.getTransform(),right=ctx.canvas.width/a,bottom=ctx.canvas.height/d
  if(x>=right||y>=bottom||x+w<=0||y+h<=0)return
  const tw=w/12,th=h/6
  const visible=[]
  for(let row=0;row<6;row++)for(let col=0;col<12;col++){
    const l=x+col*tw,t=y+row*th
    if(l<right&&t<bottom&&l+tw>0&&t+th>0)visible.push({row,col,l,t})
  }
  if(h>5400&&tw>=right/5&&th>=bottom/3){
    for(const v of visible)v.tile=detail(v.row+'-'+v.col)
  }
  const ready=visible.every(v=>v.tile)
  // At close zoom replace the corresponding rectangle, never overdraw a second coast.
  const patches=[]
  if(ready&&h>10800){
    for(const [name,[west,south,east,north]] of calibration){
      const row=(90-north)/30,col=(180+west)/30
      const l=x+col*tw,t=y+row*th,pw=tw*(east-west)/30,ph=th*(north-south)/30
      if(l>=right||t>=bottom||l+pw<=0||t+ph<=0)continue
      const tile=detail(name)
      if(tile)patches.push({tile,l,t,pw,ph,row,col,span:east-west})
    }
  }
  ctx.save()
  if(patches.length){
    ctx.beginPath()
    ctx.rect(x,y,w,h)
    for(const {l,t,pw,ph} of patches){
      const left=Math.round(l*a)/a,top=Math.round(t*d)/d
      ctx.rect(left,top,Math.round((l+pw)*a)/a-left,Math.round((t+ph)*d)/d-top)
    }
    ctx.clip('evenodd')
  }
  for(const {row,col,l,t,tile} of visible)
    draw(ctx,ready?tile:overviewTile(row,col),l,t,tw,th,row,col)
  ctx.restore()
  for(const {tile,l,t,pw,ph,row,col,span} of patches)
    draw(ctx,tile,l,t,pw,ph,row,col,span)
}

// PaleoMIST 1.0 margins. Interpolate signed distances between 2,500-year snapshots.
let icePath,iceAge,iceField
const frames=new Map()
function frame(index){
  const pending=frames.get(index)??load('glaciers/'+index)
  frames.delete(index)
  frames.set(index,pending)
  if(frames.size>2)frames.delete(frames.keys().next().value)
  return pending
}
async function iceAt(age){
  if(age===null)return null
  const step=age/2500,index=Math.floor(step),mix=step-index
  const [a,b]=await Promise.all([frame(index),mix?frame(index+1):null])
  if(!b)return contour(a,127.5)
  const field=iceField??=new Float32Array(a.data.length)
  for(let i=0;i<field.length;i++)field[i]=a.data[i]*(1-mix)+b.data[i]*mix
  return contour({data:field,width:a.width,height:a.height},127.5)
}

export function paintIce(ctx,x,y,w,h){
  if(!icePath)return
  const sx=w/1440,sy=h/720
  const path=new Path2D()
  path.addPath(icePath,new DOMMatrix([sx,0,0,sy,x-sx,y-sy]))
  ctx.save()
  ctx.beginPath();ctx.rect(x,y,w,h);ctx.clip()
  ctx.fillStyle='#b7def0ad'
  ctx.fill(path,'evenodd')
  ctx.strokeStyle='#e2f7ff'
  ctx.lineWidth=1.3
  ctx.stroke(path)
  ctx.restore()
}

const $=id=>document.getElementById(id)
export function depth(age){
  const k=Math.max(0,age/1000-5),i=Math.floor(k)
  return Math.round(depths[i]+(k-i)*((depths[i+1]??depths[i])-depths[i]))
}

export function coastlines(redraw,all=[]){
  refresh=redraw
  // Oldest first, so crowded marks pool in chronological order; ages outside the timeline are not drawn.
  const events=all.filter(e=>e.bp>=0&&e.bp<=24000).sort((a,b)=>b.bp-a.bp)
  const points=Array.from({length:25},(_,i)=>[i*20,4+depth(24000-i*1000)*.30]).join(' ')
  $('curve').innerHTML='<polygon points="0,48 '+points+' 480,48" fill="#58cfc633"/><polyline points="'+points+'" fill="none" stroke="#6bdece" stroke-width="2" vector-effect="non-scaling-stroke"/>'
  const card=$('eventCard')
  const strip=$('eventMarks')
  const markers=[]
  function close(){
    for(const button of markers)button.setAttribute('aria-pressed','false')
    card.hidden=true
    selectImpact(null)
  }
  function show(event){
    if(!event){close();return}
    const t=event.bp,marker=markers[events.indexOf(event)]
    control.value=t
    control.dispatchEvent(new Event('input'))
    marker.setAttribute('aria-pressed','true')
    card.hidden=false
    card.querySelector('h2').textContent=event.title
    $('eventSummary').textContent='About '+t.toLocaleString('en-US')+' BP. '+event.summary
    $('eventSource').href=event.source
    selectImpact(event,marker)
  }
  for(const event of events){
    const t=event.bp
    const button=document.createElement('button')
    const caption=document.createElement('span')
    caption.textContent=event.title+' · '+t.toLocaleString('en-US')+' BP'
    button.setAttribute('aria-label',caption.textContent)
    button.setAttribute('aria-controls','eventCard')
    button.append(caption)
    button.dataset.bp=String(t)
    button.onclick=()=>show(event)
    strip.append(button)
    markers.push(button)
  }
  eventPicker(events,markers)
  // Pool overlapping targets around their true ages, preserving chronological order.
  new ResizeObserver(()=>{
    const width=strip.getBoundingClientRect().width
    if(!width)return
    const size=Math.min(26,width/events.length)
    const blocks=[]
    for(const [i,{bp:age}] of events.entries()){
      const point=width*(1-age/24000)-i*size
      blocks.push({count:1,center:point})
      while(blocks.length>1&&blocks.at(-2).center>blocks.at(-1).center){
        const b=blocks.pop(),a=blocks.at(-1)
        a.center=(a.center*a.count+b.center*b.count)/(a.count+b.count)
        a.count+=b.count
      }
    }
    let i=0
    for(const {count,center} of blocks){
      const start=Math.max(size/2,Math.min(center,width-(markers.length-.5)*size))
      for(let j=0;j<count;j++,i++){
        const left=start+i*size
        const button=markers[i]
        button.style.width=size+'px'
        button.style.left=left+'px'
        const shift=width*(1-events[i].bp/24000)-left
        button.style.setProperty('--shift',shift+'px')
        // A 17px visual gap keeps adjacent symbols distinct inside 26px hit targets.
        const inset=Math.max(0,(size-17)/2)
        button.style.setProperty('--icon-x',count===2?Math.max(-inset,Math.min(inset,shift))+'px':'0px')
      }
    }
  }).observe(strip)
  const glaciers=$('glaciers')
  let timer,revision=0
  function update(){
    close()
    const age=Number(control.value),limit=depth(age)
    $('years').textContent=age?age.toLocaleString('en-US')+' BP':'Today'
    $('level').textContent='Global sea level '+(limit?'≈ −'+limit:'0')+' m'
    control.setAttribute('aria-valuetext',$('years').textContent+', '+$('level').textContent)
    $('ruler').style.setProperty('--pos',(100-age/240)+'%')
    $('seaHint').textContent=age?'Regional estimate':'Today'
    schedule(age)
  }
  function schedule(age){
    clearTimeout(timer)
    const limit=$('coasts').checked?age:0
    const id=++revision
    const target=glaciers.checked?age:null
    if(limit===active&&target===iceAge){
      shorelineNotice(limit)
      return
    }
    if(limit===active&&target===null)paint(limit,target,id)
    else timer=setTimeout(()=>paint(limit,target,id),100)
  }
  async function paint(limit,target,id){
    let error=''
    if(limit&&!overview){
      notice('Loading shelf…')
      try{overview=await shelfData()}
      catch{
        loading=null
        error='Shelf data unavailable'
      }
    }
    if(id!==revision)return
    let path
    try{path=target===iceAge?icePath:await iceAt(target)}
    catch{
      frames.clear()
      error='Glacier data unavailable'
    }
    if(id!==revision)return
    icePath=path
    iceAge=path===undefined?undefined:target
    const shelfChanged=active!==(overview?limit:0)
    active=overview?limit:0
    if(!active)margins.clear()
    else if(shelfChanged)interpolateSea(active)
    shorelineNotice(limit,error)
    redraw(shelfChanged)
  }
  $('eventClose').onclick=close
  $('reset').onclick=()=>{control.value=0;control.dispatchEvent(new Event('input'))}
  $('coasts').onchange=glaciers.onchange=()=>{
    const age=Number(control.value)
    schedule(age)
  }
  control.oninput=update
  update()
  // Start the historical grids on timeline intent. A dated link loads them directly in paint().
  const warm=()=>{shelfData().catch(()=>{loading=null})}
  $('ruler').addEventListener('pointerenter',warm,{once:true})
  $('ruler').addEventListener('focusin',warm,{once:true})
}
