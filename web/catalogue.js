export const published=document.documentElement.hasAttribute('data-public')
let index

export async function atlas(){
  const data=await fetch(published?'atlas.json':'/api/atlas').then(r=>r.json())
  if(published)index=new Map(data.sites.map((s,i)=>[s.name,i]))
  return data
}

export async function library(params,{signal}){
  if(!published)return fetch('/api/library?'+params,{signal})
  const id=index.get(params.get('site'))
  const groups=id===undefined?{}:await fetch('sources/'+id+'.json',{signal}).then(r=>r.json())
  const counts=Object.fromEntries(Object.entries(groups).map(([k,v])=>[k,v.length]))
  const q=(params.get('q')||'').toLowerCase()
  const rows=(groups[params.get('kind')]||[]).filter(row=>!q||JSON.stringify(row).toLowerCase().includes(q))
  const size=12,offset=((Number(params.get('page'))||1)-1)*size
  return Response.json({counts,total:rows.length,size,items:rows.slice(offset,offset+size)})
}
