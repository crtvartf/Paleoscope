// Keep image data out of the synchronous notebook and read full-size shots on demand.
let opening
function database(){
  opening??=new Promise((resolve,reject)=>{
    const req=indexedDB.open('paleoscope.stills',1)
    req.onupgradeneeded=()=>req.result.createObjectStore('images')
    req.onsuccess=()=>resolve(req.result)
    req.onerror=()=>reject(req.error)
  })
  return opening
}
function store(key,value,thumb){
  return database().then(db=>new Promise((resolve,reject)=>{
    const tx=db.transaction('images',value===undefined?'readonly':'readwrite')
    const images=tx.objectStore('images')
    const request=value===undefined?images.get(key):value===null?images.delete(key):images.put(value,key)
    if(value===null)images.delete('thumb:'+key)
    else if(thumb)images.put(thumb,'thumb:'+key)
    tx.oncomplete=()=>resolve(request.result)
    tx.onabort=()=>reject(tx.error)
  }))
}

export function jpeg(source,maxWidth,maxHeight){
  const w=source.videoWidth||source.naturalWidth||source.width,h=source.videoHeight||source.naturalHeight||source.height
  const factor=Math.min(1,maxWidth/w,maxHeight/h)
  const canvas=document.createElement('canvas')
  canvas.width=Math.round(w*factor);canvas.height=Math.round(h*factor)
  if(!canvas.width||!canvas.height)throw Error('No image')
  canvas.getContext('2d').drawImage(source,0,0,canvas.width,canvas.height)
  return canvas.toDataURL('image/jpeg',.87)
}

export async function localFrame(file,time){
  const url=URL.createObjectURL(file)
  const sample=document.createElement('video')
  sample.muted=true
  try{
    await new Promise((resolve,reject)=>{
      const timer=setTimeout(reject,10000)
      sample.onerror=()=>{clearTimeout(timer);reject()}
      sample.onloadedmetadata=()=>{
        if(time>=sample.duration){clearTimeout(timer);reject();return}
        sample.currentTime=time
      }
      sample.onseeked=()=>{clearTimeout(timer);resolve()}
      sample.src=url
    })
    return jpeg(sample,1280,720)
  }finally{sample.removeAttribute('src');sample.load();URL.revokeObjectURL(url)}
}

export const thumbnail=id=>store('thumb:'+id)
export const original=id=>store(id)
export async function putStill(id,src){
  const image=new Image()
  image.src=src
  await image.decode()
  const thumb=jpeg(image,288,162)
  await store(id,src.startsWith('data:image/jpeg;')?src:jpeg(image,1280,720),thumb)
  return thumb
}
export const removeStill=id=>store(id,null)

export async function workspaceImages(entries){
  const db=await database()
  return new Promise((resolve,reject)=>{
    const tx=db.transaction('images',entries?'readwrite':'readonly')
    const images=tx.objectStore('images')
    tx.onabort=()=>reject(tx.error)
    if(entries){
      images.clear()
      for(const [key,value] of entries)images.put(value,key)
      tx.oncomplete=()=>resolve()
    }else{
      const keys=images.getAllKeys(),values=images.getAll()
      tx.oncomplete=()=>resolve(keys.result.map((key,i)=>[key,values.result[i]]))
    }
  })
}
