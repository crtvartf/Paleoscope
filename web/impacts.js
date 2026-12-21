// Approximate regional outlines in [latitude, longitude]. Never infer damage from inclusion.
const ash='https://pubs.usgs.gov/of/1986/0342/report.pdf#page=4'
const tsunami='https://www.ngi.no/globalassets/dokumenter/prosjekter/initiator/stg_ngi_numerical_modelling_storegga.pdf#page=15'
const deposits='https://nora.nerc.ac.uk/id/eprint/513298/1/IR_15_043%20%20BGS%20Tsunami%20catalogue%20update.pdf#page=16'
const records={
  7700:{
    origin:[42.94,-122.1],view:[45,-117,1.65],
    zone:[[42,-122.6],[45,-123.3],[48,-123.5],[50,-122.4],[52,-119.5],[53,-116],[53,-113],[51,-110],[48,-108],[44,-107],[41,-107.5],[39,-109],[37,-112],[36,-116],[36.5,-120],[39,-121.7]],
    caption:'Stripes show the approximate minimum extent of ashfall.',
    credit:'USGS · distribution map',url:ash,
    evidence:[[48.62,-113.75,'Sperry Glacier · ash in moraine soils','https://pubs.usgs.gov/bul/1902/report.pdf#page=50'],
      [48.8,-121.4,'Upper Skagit · lake sediment','https://www.usgs.gov/publications/deposition-mount-mazama-tephra-a-landslide-dammed-lake-upper-skagit-river-state']]
  },
  8150:{
    origin:[64,4],view:[60,1,2.4],
    zone:[[64.7,3],[64,6],[62,5],[59,5.5],[57,6],[55,4],[55,-1.5],[56,-3.3],[57.6,-2],[58.5,-3.7],[59.7,-3.8],[61.5,-2.5],[63,0]],
    caption:'Stripes show part of the wave path, not the flood boundary.',
    credit:'NGI · wave modelling',url:tsunami,
    evidence:[[60.45,-1.3,'Sullom Voe · tsunami sand in peat',deposits],[56.05,-3.2,'Firth of Forth · coastal deposits',deposits]]
  },
  12900:{view:[72.58,-38.47,2],evidence:[[72.58,-38.47,'Greenland · GISP2 ice core records rapid cooling','https://www.icecoredata.org/GISP2/contribseries/full/06.html']]},
  14600:{view:[-17.55,-149.5,5],evidence:[[-17.55,-149.5,'Tahiti · coral cores record rising sea level','https://www.nature.com/articles/nature10902']]}
}
const el=id=>document.getElementById(id)
let current,mode,age,marker,catalogue,move,refresh,pattern
export function setupImpacts(getSites,focus,redraw){
  catalogue=getSites;move=focus;refresh=redraw
  for(const name of ['affected','evidence'])el(name+'View').onclick=()=>view(mode===name?defaultView():name)
}
function defaultView(){return current?.zone?'impact':null}
export function selectImpact(year,button){
  age=year;marker=button;current=records[year]
  el('eventViews').hidden=!current
  el('affectedView').hidden=!current?.zone
  view(defaultView())
}
function inside(site,polygon){
  let hit=false
  for(let i=0,j=polygon.length-1;i<polygon.length;j=i++){
    const [a,x]=polygon[i],[b,y]=polygon[j]
    if((a>site.lat)!==(b>site.lat)&&site.lon<x+(y-x)*(site.lat-a)/(b-a))hit=!hit
  }
  return hit
}
function view(next){
  mode=next
  const body=el('eventData')
  body.replaceChildren()
  el('eventBody').scrollTop=0
  body.hidden=!mode;el('eventSummary').hidden=!!mode&&mode!=='impact'
  for(const b of el('eventViews').children)b.setAttribute('aria-pressed',b.id===mode+'View'?'true':'false')
  refresh?.()
  if(!mode)return
  function row(tag,text){
    const node=document.createElement(tag)
    node.textContent=text;body.append(node)
    return node
  }
  function link(label,url){
    const a=row('a',label+' ↗')
    a.href=url;a.target='_blank';a.rel='noopener'
  }
  if(mode==='impact'){
    row('p',current.caption)
    link(current.credit,current.url)
  }else if(mode==='evidence'){
    current.evidence.forEach(([a,b,label,url],i)=>{
      const line=row('button',(i+1)+' · '+label)
      line.onclick=()=>move(a,b,7)
      link('Study',url)
    })
  }else{
    const hits=catalogue().filter(s=>inside(s,current.zone))
    row('p',hits.length?'Within the outline · Impact unconfirmed.':'No catalogue sites inside this outline.')
    for(const s of hits){
      const ranges=s.phases?.length?s.phases:[{young:s.age,old:s.age}]
      const times=ranges.filter(p=>p.old!=null)
      const date=!times.length?'undated':times.some(p=>p.young<=age&&p.old>=age)?'date overlap':
        times.every(p=>p.old<age)?'later than event':'no dated overlap'
      row('button',s.name+' · '+date).onclick=()=>move(s.lat,s.lon,5)
    }
  }
  if(mode==='evidence'&&age===7700)move(46,-117,2.25)
  else move(...current.view)
}
export function drawImpact(ctx,project,w,h){
  if(!mode||!current)return
  ctx.save()
  const color='#ffcf84'
  if(current.zone){
    const points=current.zone.map(p=>project(...p))
    if(points.every(([x,y,z],i)=>z>0&&Math.abs(x-points[(i+1)%points.length][0])<w*2)){
      if(!pattern){
        const tile=document.createElement('canvas')
        tile.width=tile.height=10
        const c=tile.getContext('2d')
        c.strokeStyle='#ffcf8480';c.lineWidth=1.5
        c.beginPath();c.moveTo(0,10);c.lineTo(10,0);c.stroke()
        pattern=ctx.createPattern(tile,'repeat')
      }
      ctx.beginPath()
      for(const [x,y] of points)ctx.lineTo(x,y)
      ctx.closePath();ctx.fillStyle=pattern;ctx.fill()
      ctx.strokeStyle='#ffcf84ae';ctx.lineWidth=1;ctx.stroke()
    }
  }
  function pin(pos,index){
    const [x,y,z]=project(...pos)
    if(z<=0||x<0||y<0||x>w||y>h)return
    ctx.save();ctx.translate(x,y)
    ctx.beginPath();ctx.arc(0,0,index?10:15,0,Math.PI*2)
    ctx.fillStyle='#25211e';ctx.fill()
    ctx.strokeStyle=ctx.fillStyle=index?'#9ae7e4':color;ctx.lineWidth=1.5;ctx.stroke()
    if(index){
      ctx.font='bold 11px Space';ctx.textAlign='center';ctx.textBaseline='middle'
      ctx.fillText(index,0,0)
    }else{
      ctx.scale(.8,.8);ctx.translate(-12,-12);ctx.lineWidth=2;ctx.lineJoin='round'
      ctx.stroke(new Path2D(marker.querySelector('path').getAttribute('d')))
    }
    ctx.restore()
  }
  if(current.origin)pin(current.origin)
  if(mode==='evidence')current.evidence.forEach((p,i)=>pin(p,i+1))
  ctx.restore()
}
