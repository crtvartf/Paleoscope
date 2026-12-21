export function youtube(value){
  try{
    const url=new URL(value)
    if(url.protocol!=='https:'||url.port||url.username||url.password)return
    const host=url.hostname.replace(/^www\./,'')
    const [,path,arg]=url.pathname.split('/')
    const id=host==='youtu.be'?path:['youtube.com','m.youtube.com','youtube-nocookie.com'].includes(host)?
      (path==='watch'?url.searchParams.get('v'):['shorts','embed','live'].includes(path)?arg:''):''
    if(!/^[a-zA-Z0-9_-]{11}$/.test(id))return
    const raw=url.searchParams.get('t')||url.searchParams.get('start')||''
    const parts=raw.match(/^(?:(\d+)h)?(?:(\d+)m)?(\d*)s?$/)
    const start=parts?(+parts[1]||0)*3600+(+parts[2]||0)*60+(+parts[3]||0):0
    return {id,start:start<604800?start:0}
  }catch{}
}

export function stamp(t){
  const n=Math.floor(t)
  const pad=x=>String(x).padStart(2,'0')
  return (n>=3600?Math.floor(n/3600)+':':'')+pad(Math.floor(n/60)%60)+':'+pad(n%60)
}
export const at=(id,t)=>'https://www.youtube.com/watch?v='+id+'&t='+Math.floor(t)+'s'
export const interval=m=>stamp(m.start)+(m.end!=null?' – '+stamp(m.end):'')
export const momentText=m=>[m.visible&&'Visible · '+m.visible,m.narration&&(m.ai?'Narration (AI draft) · ':'Narration · ')+m.narration,
  m.idea&&'Interpretation · '+m.idea,m.quote&&'Transcript'+(m.track?.startsWith('Auto captions')?' (automatic)':'')+' · '+m.quote+(m.truncated?'…':'')].filter(Boolean).join('\n')
const key='paleoscope.video-moments.v1'

export function moments(){
  const data=JSON.parse(localStorage.getItem(key)||'[]')
  if(!Array.isArray(data)||data.some(m=>!m||typeof m.id!=='string'||typeof m.video!=='string'||typeof m.site!=='string'||
      (m.track!=null&&typeof m.track!=='string')||!/^[-\w]{11}$/.test(m.video)||
      !Number.isFinite(m.start)||m.start<0||m.end!=null&&(!Number.isFinite(m.end)||m.end<m.start)))
    throw Error('Cannot read saved moments.')
  return data
}

export function saveMoment(item,previous){
  const data=moments()
  if(previous){
    const i=data.findIndex(m=>m.id===previous.id)
    if(i<0||JSON.stringify(previous)!==JSON.stringify(data[i]))throw Error('Moment changed elsewhere.')
    if(item)data[i]=item
    else data.splice(i,1)
  }else data.unshift(item)
  localStorage.setItem(key,JSON.stringify(data))
}

export function siteMoments(site){
  // Keep the catalogue accessible without overwriting an unreadable notebook.
  let saved
  try{saved=moments()}catch{return []}
  return saved.filter(m=>m.site===site).map(m=>({
    label:interval(m)+' · '+(m.place||m.title),credit:m.title,url:at(m.video,m.start),
    moment:m,note:momentText(m)
  }))
}
