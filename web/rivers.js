import {restoreRegion} from './region.js?v=2'

const el=id=>document.getElementById(id)
const toggle=el('rivers'),all=el('tracesAll'),dock=el('riverDock'),sea=el('sea')
const showSamples=el('riverSamples'),showModern=el('riverModern')
const info=el('riverInfo'),title=el('riverTitle'),body=el('riverText')
const number=n=>n.toLocaleString('en-US')
const within=([young,old])=>young<=+sea.value&&+sea.value<=old
const age=([young,old])=>number(old)+'–'+number(young)+' BP'
const types={F:'River terrace',L:'Lake deposit',P:'Wetland deposit'}
const methods={C14:'Radiocarbon','14C':'Radiocarbon','C14 AMS':'Radiocarbon','14C AMS':'Radiocarbon',OSL:'Optically stimulated luminescence',TL:'Thermoluminescence','U/Th':'Uranium–thorium'}
const etopo=['NOAA · ETOPO 2022','https://doi.org/10.25921/fd45-gt74']
const feature=key=>data.lakes[key]||data.systems[key]
let data,loading,selected,samples=[],hits=[]

function add(parent,tag,text){
  const node=document.createElement(tag)
  node.textContent=text
  parent.append(node)
  return node
}

function section(label,count){
  const panel=add(body,'details','')
  panel.name='waterEvidence'
  const summary=add(panel,'summary',label)
  if(count)add(summary,'span',count)
  return panel
}

function viewDate(parent,bp){
  const label='View '+number(bp)+' BP'
  const button=add(parent,'button',parent===body?label:'View')
  button.title=label
  button.setAttribute('aria-label',label)
  button.onclick=()=>{
    sea.value=bp
    sea.dispatchEvent(new Event('input'))
    title.focus()
    info.scrollIntoView({block:'nearest'})
  }
}

function describeSamples({rows,lon,lat}){
  const kinds=[...new Set(rows.map(r=>r[5]))]
  const names=[...new Set(rows.map(r=>r[0]))]
  title.textContent=names.length===1?names[0]:'Samples at this point'
  const kind=add(body,'strong',kinds.map(k=>types[k]).join(' · '))
  if(kinds.length===1)kind.dataset.kind=kinds[0]
  if(rows.length===1){
    const [,,,young,old,,,material]=rows[0]
    add(body,'p',age([young,old])+(material==='N/A'?'':' · '+material))
  }else{
    add(body,'p',rows.length+' samples match '+number(+sea.value)+' BP (±'+sea.step/2+' years).')
  }
  add(body,'p','These ages cannot tell us how long water stayed here.').className='waterNote'

  // Keep the exact archive ranges. Only the jump target snaps to a timeline step.
  const here=data.samples.filter(r=>r[1]===lon&&r[2]===lat).sort((a,b)=>b[4]-a[4])
  const matches=section(rows.length===1?'Sample details':'Sample dates',rows.length)
  const other=here.length>rows.length?section('Other dates here',here.length-rows.length):null
  if(other)add(other,'small','View moves the timeline to the step nearest the middle of a range.')
  for(const row of here){
    const [name,,,young,old,k,line,material,method]=row
    const current=rows.includes(row)
    const item=add(current?matches:other,'div','')
    item.className='waterRecord'
    if(!current)viewDate(item,Math.round((young+old)/2/sea.step)*sea.step)
    add(item,'b',age([young,old]))
    if(name!==title.textContent)add(item,'div',name)
    const prefix=!current||kinds.length>1?types[k]+' · ':''
    add(item,'div',prefix+(material==='N/A'?'Material unspecified':material))
    if(current)add(item,'small',(methods[method]?methods[method]+' ('+method+')':method)+' · Row '+line)
  }
}

function describe(){
  body.replaceChildren()
  info.hidden=!selected
  el('riverStatus').textContent=selected?'':'Tap a river, lake or sample to see the evidence.'
  if(!selected)return
  let sources
  if(selected.rows){
    describeSamples(selected)
    sources=[data.archive,['Original sample rows · text','https://www.ncei.noaa.gov/pub/data/paleo/paleolimnology/africa/sahara-sahel2011hydro.txt'],
      ['Lézine et al. · study','https://doi.org/10.1016/j.quascirev.2011.07.006']]
  }else{
    const {name,window,detail,extra,area,modern,model,dating,credit,places,thresholds}=feature(selected.key)
    title.textContent=selected.place?.name||name
    const reach=selected.part==='mapped'?'Mapped reach':'Inferred course'
    const kind=modern?'Modern comparison':area?'Modelled lake':model?'Terrain model':selected.part?reach:'River course'
    add(body,'strong',selected.place?'Named location · channels undated':kind+(window?' · '+age(window):modern?'':' · Undated'))
    if(area)add(body,'div','Modelled extent ≈ '+number(Math.round(area/10)*10)+' km²')
    if(places&&selected.part){
      const [small,medium,large]=thresholds
      const size={inferred:'Main drainage · ≥'+large+' km²',tributaries:'Tributary · '+medium+'–'+large+' km²',
        gullies:'Small branch · '+small+'–'+medium+' km²'}
      add(body,'div',size[selected.part]+' upstream at the start of the segment')
    }
    const text=selected.place?.detail||detail
    const [lead,...rest]=text.split(/(?<=\.) /)
    add(body,'p',lead)
    if(window&&!within(window)){
      add(body,'p','The selected year falls outside this study period.').className='waterNote'
      viewDate(body,data.views[selected.key][4])
    }
    const evidence=section('Evidence & limits')
    if(window)add(evidence,'p',number(+sea.value)+' BP · '+(within(window)?'within context':'outside context')+'. This period does not establish continuous water cover.')
    if(rest.length)add(evidence,'p',rest.join(' '))
    if(!selected.place&&extra)add(evidence,'p',extra)
    if(dating)add(evidence,'p',dating)
    if(model)add(evidence,'p','Present terrain suggests possible drainage paths. Individual reaches are unverified.')
    if(area)add(evidence,'p','Shading shows a possible high-water footprint. The exact shoreline at the selected date is unknown.')
    sources=[...feature(selected.key).sources]
    if(!credit&&(area||model))sources.push(etopo)
  }
  const links=section('Sources',sources.length)
  for(const [label,url] of sources){
    const a=add(links,'a',label+' ↗')
    a.href=url;a.rel='noopener';a.target='_blank'
  }
  if(selected.key&&feature(selected.key).credit)add(links,'small',feature(selected.key).credit)
}

function update(){
  if(!toggle.checked||!data)return
  const points=new Map()
  for(const row of data.samples){
    const [,lon,lat,young,old]=row
    if(young>+sea.value+sea.step/2||old<+sea.value-sea.step/2)continue
    const id=lon+','+lat
    if(!points.has(id))points.set(id,{lon,lat,rows:[]})
    points.get(id).rows.push(row)
  }
  samples=[...points.values()]
  const count=Object.values(data.systems).filter(s=>s.window&&within(s.window)).length
  const lakes=Object.values(data.lakes).filter(s=>within(s.window)).length
  el('riverCounts').textContent='Across the layer at '+number(+sea.value)+' BP · '+count+(count===1?' river':' rivers')+' · '+lakes+(lakes===1?' lake':' lakes')+' · '+samples.length+(samples.length===1?' site':' sites')
  if(selected?.rows)selected=samples.find(p=>p.lon===selected.lon&&p.lat===selected.lat)
  describe()
}

export function shareRiver(p){
  if(!toggle.checked||!selected)return
  if(selected.rows)p.set('sample',selected.lon+','+selected.lat)
  else{
    p.set('river',selected.key)
    if(selected.part)p.set('reach',selected.part)
    if(selected.place)p.set('waterPlace',selected.place.name)
  }
  if(info.open)p.set('waterInfo',1)
}

// Restore the evidence without letting a preset overwrite the shared camera or date.
export async function restoreRiver(p){
  if(!loading)return
  try{await loading}catch{return}
  if(!toggle.checked||!data)return
  const key=p.get('river'),part=p.get('reach')
  if(!p.has('map')){
    if(!p.has('site')&&Object.hasOwn(data.views,key))showView(key,!p.has('bp'))
    return
  }
  if(p.has('sample'))selected=samples.find(s=>s.lon+','+s.lat===p.get('sample'))
  else if(Object.hasOwn(data.systems,key)||Object.hasOwn(data.lakes,key)){
    const item=feature(key)
    selected={key,place:item.places?.find(place=>place.name===p.get('waterPlace'))}
    if(['mapped','inferred','tributaries','gullies'].includes(part)&&item[part])selected.part=part
  }
  if(selected){
    describe()
    info.open=p.get('waterInfo')==='1'
  }
}

export function setupRivers(refresh){
  const picker=el('riverView')
  dock.addEventListener('toggle',({target})=>{
    if(target.open)target.scrollIntoView({block:'nearest'})
  },true)
  toggle.onchange=async()=>{
    dock.hidden=!toggle.checked
    selected=null;info.open=false;info.hidden=true;el('riverKey').open=false
    hits=[]
    refresh()
    if(!toggle.checked)return
    el('display').open=false
    picker.disabled=true
    el('riverStatus').textContent='Loading evidence…'
    try{
      loading??=fetch('assets/rivers.json').then(r=>r.json())
      data=await loading
    }catch{
      loading=null
      el('riverStatus').textContent='River data unavailable. Toggle the layer to retry.'
      return
    }
    picker.disabled=false
    update();refresh()
  }
  el('leaveRivers').onclick=()=>{toggle.checked=false;toggle.onchange()}
  all.onchange=showSamples.onchange=showModern.onchange=refresh
  sea.addEventListener('input',()=>{
    if(toggle.checked){update();refresh()}
  })
  picker.onchange=()=>{
    const key=picker.value
    if(!key)return
    picker.value=''
    showView(key,true)
  }
}

function showView(key,useDate){
  const [lat,lon,width,height,bp]=data.views[key]
  const map=el('earth'),mobile=innerWidth<=740
  el('riverKey').open=false
  selected=key==='overview'?null:{key}
  info.open=!!selected&&!mobile
  if(selected&&feature(key).modern)showModern.checked=true
  else if(selected&&!bp)all.checked=true
  if(bp&&useDate){
    sea.value=bp
    sea.dispatchEvent(new Event('input'))
  }else update()
  const aspect=Math.cos(lat*Math.PI/180)
  const scale=Math.max(2,Math.min((map.clientWidth-(mobile?24:320))/width/aspect,
    Math.max(130,map.clientHeight-(mobile?505:185))/height))
  // Centre the study area in the gap between the controls and timeline.
  restoreRegion([],[lat+(mobile?42:-22)/scale,lon-(mobile?0:112)/(scale*aspect),scale,aspect,'landscape'])
}

export function drawRivers(ctx,project,w,h,pins,taken){
  hits=[]
  if(!toggle.checked||!data)return
  ctx.save()
  ctx.lineJoin=ctx.lineCap='round'
  const labels=[],placeHits=[]
  for(const key of Object.keys(data.systems).reverse()){
    const s=data.systems[key],modern=s.modern,current=s.window&&within(s.window)
    if(modern?!showModern.checked:!current&&!all.checked)continue
    const color=modern?'#7bbaff':current?'#63f4dd':'#d7d4cb'
    let visible=false
    // The local and regional grids reveal detail at different zoom levels.
    let scale=0
    if(s.places){
      const [lat,lon,width,height]=data.views[key]
      const [x,y,z]=project(lat,lon)
      scale=Math.abs(y-project(lat+1,lon)[1])
      const margin=Math.max(width,height)*scale
      if(z<=0||x< -margin||x>w+margin||y< -margin||y>h+margin)continue
      // At regional scale keep the ring location visible without its fine drainage.
      scale*=s.detailScale||1
      if(scale<120){
        if(!s.detailScale&&scale>=32&&x>0&&x<w&&y>0&&y<h){
          labels.push({key,x,y:y-6,color,name:s.name})
          placeHits.push({key,box:[x-8,y-8,x+8,y+8]})
          ctx.beginPath();ctx.arc(x,y,5,0,Math.PI*2)
          ctx.lineWidth=2;ctx.strokeStyle='#182a33';ctx.stroke()
          ctx.fillStyle=color;ctx.fill()
        }
        continue
      }
    }
    for(const part of ['gullies','tributaries','inferred','mapped']){
      if(!s[part]?.length||part==='gullies'&&scale<1900||part==='tributaries'&&scale<460)continue
      const path=new Path2D()
      let drawn=false
      for(const line of s[part]){
        let prev
        for(const [lon,lat] of line){
          const [x,y,z]=project(lat,lon)
          if(z<=0){prev=null;continue}
          // Break at the wrapped map edge, including when zoomed far into the opposite hemisphere.
          if(prev&&(x-prev.x)*(lon-prev.lon)<0&&Math.abs(x-prev.x)>w/2){
            prev=null
          }
          if(prev&&Math.max(x,prev.x)>=-5&&Math.min(x,prev.x)<w+5&&Math.max(y,prev.y)>=-5&&Math.min(y,prev.y)<h+5){
            if(!prev.connected)path.moveTo(prev.x,prev.y)
            path.lineTo(x,y)
            visible=drawn=true
            prev={x,y,lon,connected:true}
          }else prev={x,y,lon}
        }
      }
      if(!drawn)continue
      const fine=part==='gullies'||part==='tributaries'
      ctx.setLineDash(part==='mapped'?[]:fine?[3,4]:scale?[7,5]:[6,6])
      ctx.globalAlpha=fine ? .72 : modern||current||s.detailScale ? 1 : .78
      const width=scale?({gullies:0.8,tributaries:1.1,inferred:2.2})[part]:s.model?1.5:current?2.9:1.9
      ctx.lineWidth=width+(s.detailScale&&!fine?2.2:s.model?1.5:2.4)
      ctx.strokeStyle='#082332c9';ctx.stroke(path)
      ctx.lineWidth=width
      ctx.strokeStyle=color;ctx.stroke(path)
      hits.push({key,part,path})
    }
    if(scale>=250){
      ctx.globalAlpha=1;ctx.setLineDash([])
      for(const place of s.places){
        if(s.detailScale&&scale<650&&place!==s.places[0])continue
        const [x,y,z]=project(place.lat,place.lon)
        if(z<=0||x<0||x>w||y<0||y>h)continue
        ctx.fillStyle=selected?.place===place?'#8ff5e3':'#fff5dc'
        ctx.strokeStyle='#112430';ctx.lineWidth=2
        ctx.beginPath();ctx.rect(x-3.5,y-3.5,7,7);ctx.fill();ctx.stroke()
        placeHits.push({key,place,x,y})
        const name=scale<750&&place.short?place.short:place.name
        labels.push({key,place,x,y:y-3,color:ctx.fillStyle,name})
      }
    }else if(visible&&s.label){
      const [x,y,z]=project(s.label[1],s.label[0])
      if(z>0&&x>0&&x<w&&y>0&&y<h)labels.push({key,x,y:y-11,color,name:s.name})
    }
  }
  ctx.globalAlpha=1;ctx.setLineDash([])
  for(const [key,lake] of Object.entries(data.lakes)){
    const current=within(lake.window)
    if(!current&&!all.checked)continue
    const path=new Path2D()
    let exterior
    for(const ring of lake.rings){
      const points=ring.map(([lon,lat])=>project(lat,lon))
      // Drop rings crossing the back of the globe or the regional map seam.
      if(points.some(([x,y,z],i)=>z<=0||i&&Math.abs(x-points[i-1][0])>w/2&&
        (x-points[i-1][0])*(ring[i][0]-ring[i-1][0])<0))break
      if(points.every(([x])=>x<0)||points.every(([x])=>x>w)||
         points.every(([,y])=>y<0)||points.every(([,y])=>y>h)){
        if(!exterior)break
        continue
      }
      path.moveTo(points[0][0],points[0][1])
      for(const [x,y] of points)path.lineTo(x,y)
      path.closePath()
      exterior??=new Path2D(path)
    }
    if(!exterior)continue
    if(current){
      ctx.fillStyle='#007789a6'
      ctx.fill(path,'evenodd')
    }
    ctx.lineWidth=current?1.6:1
    ctx.strokeStyle=current?'#95f4ef':'#e0dbd39c'
    ctx.stroke(exterior)
    hits.unshift({key,path:exterior,fill:current?path:null})
    const [x,y]=project(lake.label[1],lake.label[0])
    labels.push({key,x,y,name:lake.name,color:current?'#b8ffff':'#e0dbd3'})
  }
  ctx.font='500 12px Space, sans-serif';ctx.textAlign='left'
  // Give the chosen area first pick of label space when neighbouring views overlap.
  labels.reverse().sort((a,b)=>Number(b.key===selected?.key)-Number(a.key===selected?.key))
  for(const {key,x,y,color,name,place} of labels){
    if(w<600&&!data.lakes[key]&&labels.length>8&&key!==selected?.key&&!feature(key).window&&!feature(key).places)continue
    const width=ctx.measureText(name).width
    const left=[x+9,x-width-9].find(l=>l>2&&l+width<w-2&&
      !taken.some(([a,b,c,d])=>a<l+width&&c>l&&b<y+5&&d>y-15)&&
      !pins.some(p=>p.x+15>l&&p.x-15<l+width&&Math.abs(p.y-y+5)<22))
    if(left===undefined)continue
    const box=[left-4,y-15,left+width+4,y+5]
    taken.push(box)
    if(place)hits.push({key,place,box})
    else hits.unshift({key,box})
    ctx.lineWidth=3.5;ctx.strokeStyle='#112430eb';ctx.strokeText(name,left,y)
    ctx.fillStyle=color;ctx.fillText(name,left,y)
  }
  // Label boxes can overlap neighbouring squares on narrow screens.
  hits.push(...placeHits)
  if(showSamples.checked)for(const sample of samples){
    const [x,y,z]=project(sample.lat,sample.lon)
    if(z<=0||x<0||x>w||y<0||y>h)continue
    const terrace=sample.rows.some(s=>s[5]==='F')
    const lake=!terrace&&sample.rows.some(s=>s[5]==='L')
    ctx.beginPath()
    if(terrace||lake)ctx.arc(x,y,terrace?4:3,0,Math.PI*2)
    else{ctx.moveTo(x,y-4);ctx.lineTo(x+3.5,y);ctx.lineTo(x,y+4);ctx.lineTo(x-3.5,y);ctx.closePath()}
    ctx.fillStyle=terrace?'#ffcf79':lake?'#13404f':'#bdedac'
    ctx.fill()
    ctx.strokeStyle=lake?'#bbfaff':'#372a1e';ctx.lineWidth=1.4;ctx.stroke()
    hits.push({sample,x,y})
  }
  ctx.restore()
}

export function inspectRiver(ctx,x,y){
  if(!hits.length)return false
  ctx.save()
  ctx.resetTransform();ctx.lineWidth=13;ctx.setLineDash([])
  const hit=hits.findLast(h=>{
    if(h.sample)return Math.hypot(x-h.x,y-h.y)<10
    if(h.box)return h.box[0]<=x&&x<=h.box[2]&&h.box[1]<=y&&y<=h.box[3]
    if(h.place)return Math.hypot(x-h.x,y-h.y)<12
    if(h.fill&&ctx.isPointInPath(h.fill,x,y,'evenodd'))return true
    return ctx.isPointInStroke(h.path,x,y)
  })
  ctx.restore()
  if(!hit)return false
  el('riverKey').open=false
  selected=hit.sample||hit
  for(const panel of document.querySelectorAll('#options details[open]'))panel.open=false
  describe();info.open=true
  info.scrollIntoView({block:'nearest'})
  return true
}
