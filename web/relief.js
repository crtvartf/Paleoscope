// Tilezen normal maps encode slope direction in red and green. Lighting is from the NW.
const cache=new Map()
const rad=Math.PI/180
const mercator=lat=>(1-Math.asinh(Math.tan(Math.max(-85.0511,Math.min(85.0511,lat))*rad))/Math.PI)/2
const latitude=y=>Math.atan(Math.sinh(Math.PI*(1-2*y)))/rad
let timer,controller,revision=0

async function fetchTile(key,signal){
  const res=await fetch('https://s3.amazonaws.com/elevation-tiles-prod/normal/'+key+'.png',{signal,referrerPolicy:'no-referrer'})
  if(!res.ok)throw Error(res.status)
  const image=await createImageBitmap(await res.blob())
  const tile=document.createElement('canvas')
  tile.width=tile.height=256
  const pen=tile.getContext('2d',{willReadFrequently:true})
  pen.drawImage(image,0,0)
  image.close()
  const pixels=pen.getImageData(0,0,256,256),data=pixels.data
  for(let i=0;i<data.length;i+=4){
    const light=128+106*Math.tanh((data[i+1]-data[i])/24)
    data[i]=data[i+1]=data[i+2]=light
    data[i+3]=255
  }
  pen.putImageData(pixels,0,0)
  return tile
}

export function cancelRelief(){
  controller?.abort()
  revision++
  clearTimeout(timer)
}

export function reliefTiles(ctx,canvas,lon,lat,sx,sy,width,height,redraw){
  cancelRelief()
  const west=lon-width/2/sx,north=lat+height/2/sy
  let zoom=Math.max(0,Math.min(14,Math.round(Math.log2(sx*360/256))))
  // A complete visible level must fit in cache even at high latitude.
  const span=mercator(north-height/sy)-mercator(north)
  const budget=n=>(Math.ceil(width*n/(360*sx))+1)*(Math.ceil(span*n)+1)
  while(zoom>4&&budget(2**zoom)>110)zoom--
  if(zoom<5){canvas.dataset.relief='local';return}
  const n=2**zoom,dx=sx*360/n,left=(west+180)*n/360
  const start=Math.floor(mercator(north)*n),end=Math.ceil(mercator(north-height/sy)*n)
  const missing=new Set()
  let failed=false
  ctx.save()
  ctx.globalCompositeOperation='overlay'
  ctx.globalAlpha=.88
  for(let row=start;row<end;row++){
    for(let col=Math.floor(left);col<Math.ceil(left+width/dx);col++){
      const key=[zoom,((col%n)+n)%n,row].join('/')
      let tile=cache.get(key)
      if(!tile){
        if(cache.has(key))failed=true
        else missing.add(key)
        // Reuse a cached parent while the finer level is arriving.
        const parent=[zoom-1,((col%n)+n)%n>>1,row>>1].join('/')
        tile=cache.get(parent)
        if(!tile)continue
      }
      const factor=cache.get(key)?1:2
      const u=(col&1)*(factor-1)*128,v=(row&1)*(factor-1)*128
      if(factor===1){cache.delete(key);cache.set(key,tile)}
      // Reproject Mercator strips to the linear latitude grid used by both views.
      const x=Math.round((col-left)*dx)
      const y=i=>Math.round((north-latitude((row+i/256)/n))*sy)
      for(let i=0;i<256;i+=32){
        const top=y(i)
        ctx.drawImage(tile,u,v+i/factor,256/factor,32/factor,x,top,Math.round((col+1-left)*dx)-x,y(i+32)-top)
      }
    }
  }
  ctx.restore()
  canvas.dataset.relief=missing.size?'loading':failed?'partial':'ready'
  if(!missing.size)return
  const id=revision
  const current=controller=new AbortController()
  const queue=[...missing]
  async function worker(){
    while(queue.length&&revision===id){
      const key=queue.shift()
      try{cache.set(key,await fetchTile(key,AbortSignal.any([current.signal,AbortSignal.timeout(12000)])))}
      catch{
        if(current.signal.aborted)return
        cache.set(key,null)
        setTimeout(()=>cache.delete(key),60000)
      }
      // 128 decoded 256px RGBA tiles fit in 32 MiB.
      if(cache.size>128){
        const oldest=cache.keys().next().value,tile=cache.get(oldest)
        if(tile)tile.width=0
        cache.delete(oldest)
      }
    }
  }
  timer=setTimeout(async()=>{
    await Promise.all(Array.from({length:6},worker))
    if(revision===id)redraw()
  },180)
}
