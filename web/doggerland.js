import {published} from './catalogue.js'
// Survey observations span periods. Never assign the slider's date to them.
const el=id=>document.getElementById(id)
const disabled=new Set(),info=el('dogInfo')
let data,loading,selected,redraw
const paths=new Map()
function close(){
  selected=null
  info.hidden=true
  redraw()
}
export function setupDoggerland(refresh){
  redraw=refresh
  el('dogClose').onclick=close
  el('dogLegend').onchange=e=>{
    const {value,checked}=e.target
    if(checked)disabled.delete(value)
    else disabled.add(value)
    if(selected?.properties.kind===value)close()
    else redraw()
  }
}
export async function showSurvey(visible){
  const key=el('dogKey'),status=el('dogStatus')
  key.hidden=!visible
  paths.clear()
  close()
  if(!visible||data||loading)return
  loading=true
  status.textContent='Loading survey…'
  try{
    const response=await fetch(published?'doggerland.json':'/api/doggerland')
    if(!response.ok)throw Error()
    data=await response.json()
    el('dogSource').textContent=data.author+' · ADS ↗'
    el('dogSource').href=info.querySelector('a').href=data.source_url
    status.textContent=''
    el('dogLegend').hidden=false
    redraw()
  }catch{
    status.textContent='Survey unavailable. '
    const retry=document.createElement('button')
    retry.textContent='Retry'
    retry.onclick=()=>showSurvey(true)
    status.append(retry)
  }finally{loading=false}
}

export function drawDoggerland(ctx,project,w,h){
  if(el('dogKey').hidden||!data)return
  paths.clear()
  const [x,y,z]=project(54.5,3),[right]=project(54.5,6)
  const scale=Math.abs(right-x)
  if(z<-.1||x < -2*scale||x>w+2*scale||y < -3*scale||y>h+3*scale)return
  ctx.save()
  ctx.setLineDash([])
  ctx.lineJoin='round'
  for(const row of data.features){
    const path=new Path2D()
    const {coordinates}=row.geometry
    const {kind}=row.properties
    if(disabled.has(kind))continue
    const active=row===selected
    if(kind==='channel'){
      let visible=true
      for(const [lon,lat] of coordinates[0]){
        const [u,v,depth]=project(lat,lon)
        if(depth<=0||Math.abs(u-x)>w*2){visible=false;break}
        path.lineTo(u,v)
      }
      if(!visible)continue
      path.closePath()
      ctx.fillStyle=active?'#ffe9a7aa':'#65d5e051'
      ctx.strokeStyle=active?'#fff5ce':'#77e4ecc9'
      ctx.lineWidth=active?2:1.1
    }else{
      const [u,v,depth]=project(coordinates[1],coordinates[0])
      if(depth<=0||u<0||u>w||v<0||v>h||scale<45&&!active)continue
      path.arc(u,v,active?6:kind==='peat'?4:2.5,0,Math.PI*2)
      ctx.fillStyle=kind==='peat'?'#ffb85f':'#dfebe9'
      ctx.strokeStyle=active?'#fff':'#10202d'
      ctx.lineWidth=1.2
    }
    ctx.fill(path)
    ctx.stroke(path)
    paths.set(row,path)
  }
  ctx.restore()
}

function compareCores(hit,lat,lon){
  const rad=Math.PI/180
  const nearby=data.features.filter(row=>{
    if(row===hit||row.properties.kind==='channel')return false
    const [x,y]=row.geometry.coordinates
    const a=Math.sin((y-lat)*rad/2)**2+Math.cos(lat*rad)*Math.cos(y*rad)*Math.sin((x-lon)*rad/2)**2
    return 12742*Math.asin(Math.sqrt(a))<=10
  })
  const peat=nearby.filter(row=>row.properties.kind==='peat').length
  if(!nearby.length)return 'No other survey cores within 10 km.'
  return 'Peat in other cores within 10 km · '+peat+' of '+nearby.length
}

export function inspectSurvey(ctx,x,y,location){
  if(el('dogKey').hidden||!paths.size)return false
  ctx.save()
  ctx.resetTransform()
  ctx.lineWidth=8
  let hit,exact=false
  for(const [row,path] of paths){
    // A neighbouring point's touch margin must never steal a direct hit.
    if(ctx.isPointInPath(path,x,y)){hit=row;exact=true}
    else if(!exact&&ctx.isPointInStroke(path,x,y))hit=row
  }
  ctx.restore()
  if(!hit){close();return false}
  selected=hit
  const p=hit.properties
  const channel=p.kind==='channel'
  const peat=p.kind==='peat'
  const point=channel?hit.geometry.coordinates[0][0]:hit.geometry.coordinates
  const [lat,lon]=channel&&location?location:[point[1],point[0]]
  info.querySelector('strong').textContent=channel?'Buried river channel':peat?'Peat beneath the sea':'Seabed sediment core'
  el('dogFinding').textContent=channel?
    'Researchers traced a former watercourse in seismic images of the seabed. Follow the outline to see where water once flowed.':
    peat?'This core contains peat, plant material that builds up in waterlogged ground. It’s a clue to a former wetland.':
    'Researchers sampled layers of sediment here. They recorded no peat in this core. A single sample can miss a nearby wetland.'
  const methods=[p.radiocarbon&&'radiocarbon',p.osl&&'luminescence (OSL)'].filter(Boolean)
  const duplicate=p.notes?.includes('duplicate cores')
  const analysis=p.analysis?.includes('Pollen')?'Researchers examined microfossils, pollen, diatoms and sediment DNA.':
    p.analysis?.includes('Rapid Assessment')?'Researchers checked for tiny fossil shells that can help reconstruct water conditions.':
    duplicate?'The Flanders Marine Institute analysed duplicate cores.':''
  el('dogContext').textContent=channel?
    (p.period==='Unknown'?'Age unresolved.':'Estimated period · '+p.period+'.')+' The selected shoreline may be from another time.':
    [analysis,methods.length?'The survey lists '+methods.join(' and ')+' testing but gives no age here.':'This record gives no age for the sediment.'].filter(Boolean).join(' ')
  el('dogComparison').textContent=channel?'':compareCores(hit,lat,lon)
  info.querySelector('details').open=false
  info.querySelector('summary').textContent=p.name+' · Record'
  el('dogRecord').textContent=channel?p.source+' · Seismic interpretation · Simplified outline':
    [p.source+' · Measured location',lat.toFixed(4)+'°N '+Math.abs(lon).toFixed(4)+'°'+(lon<0?'W':'E'),
     'Collected in '+p.survey_year,duplicate?'':p.notes,analysis&&!duplicate?p.analysis:''].filter(Boolean).join(' · ')
  el('dogNearby').textContent=channel?'Research sites near this point ↗':'Research nearby sites ↗'
  el('dogNearby').onclick=()=>document.dispatchEvent(new CustomEvent('researcharea',{
    detail:{centre:[lat,lon],name:p.name,radius:150}
  }))
  info.hidden=false
  redraw()
  return true
}
