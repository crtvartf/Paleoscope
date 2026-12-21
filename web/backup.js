import {workspaceImages} from './stills.js'

const permitted=k=>/^paleoscope\.(saved|(?:hypotheses|finds|video-moments|sites|eventGlyphs)\.v1|(?:board\.v1|note|links)\..+)$/.test(k)
const records=()=>Object.keys(localStorage).filter(permitted).map(k=>[k,localStorage.getItem(k)])
const encode=s=>new TextEncoder().encode(s)
const magic='PALEO1'

async function keyFor(pass,salt){
  const base=await crypto.subtle.importKey('raw',encode(pass),'PBKDF2',false,['deriveKey'])
  return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},base,
    {name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}

export async function transfer(pass,file){
  const current=records()
  if(!file){
    const salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12))
    const data=encode(JSON.stringify({entries:current,images:await workspaceImages()}))
    const cipher=await crypto.subtle.encrypt({name:'AES-GCM',iv},await keyFor(pass,salt),data)
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([magic,salt,iv,cipher]))
    a.download='Paleoscope-'+new Date().toISOString().slice(0,10)+'.paleo'
    a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),30000)
    return 'Encrypted backup prepared. Keep your passphrase separately.'
  }
  const bytes=new Uint8Array(await file.arrayBuffer())
  const decoder=new TextDecoder()
  if(decoder.decode(bytes.slice(0,6))!==magic)throw Error()
  const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:bytes.slice(22,34)},
    await keyFor(pass,bytes.slice(6,22)),bytes.subarray(34))
  const {entries,images}=JSON.parse(decoder.decode(plain))
  for(const [k,v] of entries){
    if(!permitted(k)||typeof v!=='string')throw Error()
    if(!k.startsWith('paleoscope.note.'))JSON.parse(v)
  }
  for(const [k,v] of images)if(typeof k!=='string'||!v.startsWith('data:image/jpeg;base64,'))throw Error()
  if(!confirm('Replace all Paleoscope research and stills in this browser with this backup? Save a separate backup first. Close other Paleoscope tabs before continuing.'))return 'Restore cancelled.'
  try{
    for(const [k] of current)localStorage.removeItem(k)
    for(const [k,v] of entries)localStorage.setItem(k,v)
    await workspaceImages(images)
  }catch(error){
    for(const [k] of entries)localStorage.removeItem(k)
    for(const [k,v] of current)localStorage.setItem(k,v)
    throw error
  }
  location.reload()
  return 'Restored'
}
