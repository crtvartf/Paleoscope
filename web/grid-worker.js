// Decode shelf and glacier grids off the main thread, so the first change of sea level does not freeze the globe.
import {readGrid} from './grid.js'
self.onmessage=async({data:{id,url}})=>{
  try{
    const response=await fetch(url)
    if(!response.ok)throw new Error(url+': HTTP '+response.status)
    const image=await createImageBitmap(await response.blob())
    const grid=readGrid(image,new OffscreenCanvas(1,1))
    image.close()
    self.postMessage({id,...grid},[grid.data.buffer])
  }catch(e){
    self.postMessage({id,error:String(e?.message||e)})
  }
}
