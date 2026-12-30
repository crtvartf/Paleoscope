// The tiled build preserves the source's 15 pixels per degree. Plain builds use the original JPEG.
const config=document.querySelector('meta[name=terrain]')
const earth=document.querySelector('#earth')
const width=5400,height=2700,edge=Number(config?.dataset.edge)
const rad=Math.PI/180
let surface,pen,redraw,delay,lastKey,revision=0,failed=false,dirty=false
const cache=new Map()

async function json(url){
  const response=await fetch(url)
  if(!response.ok)throw Error('Map data unavailable')
  return response.json()
}

export async function borders(){
  if(config)try{
    const data=await json(config.content+'/borders.json')
    for(const parts of Object.values(data))for(const rings of parts){
      for(const [i,coords] of rings.entries()){
        const ring=[]
        let x=0,y=0
        for(let j=0;j<coords.length;j+=2){
          x+=coords[j];y+=coords[j+1]
          ring.push([x/10000,y/10000])
        }
        rings[i]=ring
      }
    }
    return data
  }catch{/* An older tab may have outlived its versioned assets. */}
  return json('assets/countries.json')
}

export function shadeMap(context,x,y,w,h){
  if(!surface)return
  context.save()
  context.globalCompositeOperation='overlay'
  context.globalAlpha=.73*Math.min(1,10000/h)
  context.drawImage(surface,x,y,w,h)
  context.restore()
}

function original(){
  if(failed)return
  failed=true
  revision++
  const image=new Image()
  image.fetchPriority='low'
  image.src='assets/relief.jpg'
  image.decode().then(()=>{
    surface=image
    pen=null
    cache.clear()
    earth.dataset.base=config?'fallback':'ready'
    redraw()
  },()=>{earth.dataset.base='unavailable'})
}

export function loadRelief(invalidate){
  redraw=invalidate
  if(!config)original()
}

// Reject only patches completely outside the projected screen or behind the sphere.
// A spherical patch lies within its angular half-diagonal of its centre, including at a pole.
function globeVisible(a,b,da,db,view,depth=0){
  const {cos,sin,left,top,bottom}=view
  const ca=Math.cos(a),sa=Math.sin(a),z=ca*Math.cos(b)
  const x=Math.abs(ca*Math.sin(b)),y=sa*cos-z*sin,front=z*cos+sa*sin
  const distance=Math.max(x-left,y-top,bottom-y,-front)
  if(distance<=0)return true
  if(distance>Math.hypot(da,db))return false
  if(depth===4)return true
  da/=2;db/=2
  for(const u of [-da,da])for(const v of [-db,db]){
    if(globeVisible(a+u,b+v,da,db,view,depth+1))return true
  }
  return false
}

function visible(view){
  const tiles=[]
  for(let y=0;y<height;y+=edge)for(let x=0;x<width;x+=edge){
    const da=Math.min(edge,height-y)/30,db=Math.min(edge,width-x)/30
    const a=90-y/15-da,b=x/15+db-180
    const delta=Math.abs((b-view.lon+540)%360-180)
    if(view.regional){
      if(Math.abs(a-view.lat)>da+view.halfHeight+1||delta>db+view.halfWidth+1)continue
    }else if(!globeVisible(a*rad,delta*rad,da*rad,db*rad,view))continue
    const id=x/edge+'-'+y/edge
    if(cache.get(id)!==true)tiles.push({x,y,id,distance:Math.hypot(a-view.lat,delta*Math.cos(view.lat*rad))})
  }
  return tiles.sort((a,b)=>a.distance-b.distance)
}

function tile({x,y,id}){
  if(cache.has(id))return cache.get(id)
  const img=new Image()
  img.fetchPriority='low'
  img.src=config.content+'/'+id+'.jpg'
  // A stalled decode may stay pending even after the browser cancels the request.
  const timeout=setTimeout(()=>{
    img.removeAttribute('src')
    original()
  },15000)
  const pending=img.decode().finally(()=>clearTimeout(timeout)).then(()=>{
    if(failed)return
    if(!pen){
      surface=document.createElement('canvas')
      surface.width=width;surface.height=height
      pen=surface.getContext('2d',{willReadFrequently:true})
    }
    if(img.naturalWidth!==Math.min(edge,width-x)||img.naturalHeight!==Math.min(edge,height-y))throw Error('Missing terrain')
    pen.drawImage(img,x,y)
    dirty=true
    cache.set(id,true)
  })
  cache.set(id,pending)
  return pending
}

async function cover(view,id){
  if(failed)return
  const todo=visible(view)
  async function next(){
    while(todo.length&&id===revision)await tile(todo.shift())
  }
  try{
    // Refill each slot immediately. Stop scheduling the old view when a drag moves the camera.
    await Promise.all(Array.from({length:Math.min(8,todo.length)},next))
    if(id!==revision)return
    earth.dataset.base='ready'
    if(dirty){dirty=false;redraw()}
  }catch{original()}
}

export function requestView(view){
  if(!config||!redraw||failed)return
  const key=Object.values(view).join()
  if(key===lastKey)return
  lastKey=key
  earth.dataset.base='loading'
  clearTimeout(delay)
  const id=++revision
  delay=setTimeout(()=>cover(view,id),id===1?0:80)
}
