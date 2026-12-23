// Regional outlines are approximate [latitude, longitude] and come from data/events.json. Never infer damage from inclusion.
const el=id=>document.getElementById(id)
let current,mode,age,marker,catalogue,move,refresh,pattern
const byEvent=new Map()
const stances=[['supports','Supports'],['disputes','Disputes'],['alternative','Alternative']]
export function setupImpacts(getSites,focus,redraw,events=[]){
  catalogue=getSites;move=focus;refresh=redraw
  byEvent.clear()
  for(const e of events){
    byEvent.set(e.id,{...e.map,bp:e.bp,claims:e.claims||[],
      evidence:(e.evidence||[]).map(([lat,lon,label,url])=>({pos:[lat,lon],label,url}))})
  }
  for(const name of ['affected','evidence','claims'])el(name+'View').onclick=()=>view(mode===name?defaultView():name)
}
function defaultView(){return current?.zone?'impact':null}
export function selectImpact(event,button){
  marker=button;current=event?byEvent.get(event.id):null;age=current?.bp
  el('affectedView').hidden=!current?.zone
  el('evidenceView').hidden=!current?.evidence.length
  el('claimsView').hidden=!current?.claims.length
  el('eventViews').hidden=[...el('eventViews').children].every(b=>b.hidden)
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
    if(!url)return label&&row('p',label)   // a missing URL never becomes a link to "undefined"
    const a=row('a',(label||'Source')+' ↗')
    a.href=url;a.target='_blank';a.rel='noopener'
  }
  if(mode==='impact'){
    row('p',current.caption)
    link(current.credit,current.url)
  }else if(mode==='evidence'){
    current.evidence.forEach(({pos,label,url},i)=>{
      const line=row('button',(i+1)+' · '+label)
      line.onclick=()=>move(...pos,7)
      link('Study',url)
    })
  }else if(mode==='claims'){
    for(const [stance,heading] of stances){
      const list=current.claims.filter(c=>c.stance===stance)
      if(!list.length)continue
      row('h3',heading)
      for(const c of list){
        const item=document.createElement('div')
        item.className='claim'
        const topic=document.createElement('b')
        topic.textContent=c.topic
        item.append(topic,' '+c.note)
        // The quote shows as on the site Claims board: the exact words, then the credit and claim id.
        if(c.quote){
          const quote=document.createElement('blockquote')
          quote.textContent=c.quote
          item.append(quote)
        }
        const credit=document.createElement('small')
        const a=document.createElement('a')
        a.textContent=(c.source.credit||c.source.title||'Source')+' ↗'
        a.href=c.source.url;a.target='_blank';a.rel='noopener'
        credit.append(a,' · Claim '+c.id)
        item.append(credit)
        body.append(item)
      }
    }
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
  const target=mode==='evidence'&&current.evidence_view||current.view
  if(target)move(...target)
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
  if(mode==='evidence')current.evidence.forEach((p,i)=>pin(p.pos,i+1))
  ctx.restore()
}
