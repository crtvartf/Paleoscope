import {camera,move} from './globe.js?v=2'
import {selectedCountries,restoreRegion,fitSelection} from './region.js?v=2'
import {names} from './glyphs.js'
import {shareRiver,restoreRiver} from './rivers.js'

const el=id=>document.getElementById(id)
const switches=['coasts','glaciers','rivers','tracesAll','riverModern','riverSamples','labels','markers','limitAge','satellite']
const emit=(id,type='change')=>el(id).dispatchEvent(new Event(type,{bubbles:true}))

export function setupSharing({sites,site,placeCard,selected,place,historyPanel,chosen,render,any}){
  const published=new Map(sites.filter(s=>!s.local).map(s=>[s.name,s]))
  function link(){
    const p=new URLSearchParams({bp:el('sea').value})
    const s=selected()
    if(s&&!s.local)p.set('site',s.name)
    if(s&&!s.local&&place())p.set('place',place().name)
    if(!s?.local){
      const [lat,lon,z,aspect,region]=camera()
      p.set('map',[lat,lon,z,aspect].filter(Number.isFinite).map(n=>+n.toFixed(6)).join(','))
      if(region)p.set('region',region)
      shareRiver(p)
      for(const country of selectedCountries)p.append('country',country)
      // Areas added at runtime from research records stay out of links.
      if(el('areaSelect').value&&!('added' in el('areaSelect').selectedOptions[0].dataset))p.set('area',el('areaSelect').value)
    }
    for(const name of historyPanel.comparison())if(published.has(name))p.append('compare',name)
    for(const key of chosen)p.append('feature',key)
    if(!any())p.set('match','all')
    for(const id of switches)if(el(id).checked!==el(id).defaultChecked)p.set(id,+el(id).checked)
    if(el('blend').value!==el('blend').defaultValue)p.set('blend',el('blend').value)
    if(!el('eventCard').hidden)p.set('event',1)
    return location.origin+location.pathname+'#'+p
  }
  const dialog=el('sharing'),field=el('viewLink'),result=el('shareResult')
  function share(){
    if(selected()?.local)return
    field.value=link()
    el('shareHint').textContent=selected()?.researchOnly?'The link includes the site name and map view. The recipient needs the same local catalogue to open the record.':'Includes map coordinates, date and public selections. Your notes, search and files stay private.'
    result.textContent=''
    dialog.showModal()
  }
  el('shareMap').onclick=share
  el('detail').addEventListener('click',event=>{
    if(event.target.closest('#share'))share()
  })
  const workspace=el('workspace')
  for(const modal of [dialog,workspace])modal.querySelector('.close').onclick=()=>modal.close()
  el('backup').onclick=()=>{el('backupResult').textContent='';workspace.showModal()}
  workspace.onclose=()=>{el('passphrase').value=''}
  el('copyView').onclick=async()=>{
    try{await navigator.clipboard.writeText(field.value);result.textContent='Link copied'}
    catch{field.select();result.textContent='Copy the selected link manually.'}
  }
  el('restoreWorkspace').onclick=()=>el('importWorkspace').click()
  async function backup(file){
    const pass=el('passphrase').value,result=el('backupResult')
    if(pass.length<12){result.textContent='Use at least 12 characters.';return}
    const controls=workspace.querySelectorAll('div button')
    controls.forEach(b=>b.disabled=true)
    result.textContent='Working…'
    try{
      const {transfer}=await import('./backup.js')
      result.textContent=await transfer(pass,file)
    }catch{result.textContent=file?'Restore failed. Check your passphrase, file and available storage.':'Backup failed. Check browser storage and try again.'}
    finally{controls.forEach(b=>b.disabled=false)}
  }
  el('exportResearch').onclick=async()=>{
    const result=el('backupResult')
    try{result.textContent=await (await import('./export.js')).downloadResearch()}
    catch{result.textContent='Export failed. Try again.'}
  }
  el('exportWorkspace').onclick=()=>backup()
  el('importWorkspace').onchange=e=>{
    const file=e.target.files[0]
    e.target.value=''
    if(file)backup(file)
  }
  window.addEventListener('hashchange',()=>{
    if(location.hash.startsWith('#bp='))location.reload()
  })
  if(!location.hash||location.hash.length>16000)return
  const p=new URLSearchParams(location.hash.slice(1))
  const area=p.get('area')
  if(area&&[...el('areaSelect').options].some(o=>o.value===area)){
    el('areaSelect').value=area;emit('areaSelect')
  }
  for(const id of switches)if(p.has(id)){
    el(id).checked=p.get(id)==='1'
    if(id==='satellite')el('relief').checked=!el(id).checked
    emit(id)
  }
  if(p.has('blend')){el('blend').value=p.get('blend');emit('blend','input')}
  if(p.has('bp')){el('sea').value=p.get('bp');emit('sea','input')}
  if(p.get('rivers')==='1'&&(p.has('river')||p.has('sample')))restoreRiver(p)
  if(p.has('event'))for(const b of el('eventMarks').children)if(b.dataset.bp===el('sea').value)b.click()
  for(const k of p.getAll('feature'))if(Object.hasOwn(names,k))chosen.add(k)
  if(p.get('match')==='all')el('allFeatures').click()
  const v=(p.get('map')||'').split(',').map(Number)
  const [lat,lon,z,a]=v
  const valid=Math.abs(lat)<=90&&Math.abs(lon)<=180
  const regional=valid&&z>=2&&z<=120000&&a>=.15&&a<=1
  const countries=p.getAll('country')
  const region=(regional||countries.length)&&restoreRegion(countries,regional?[...v.slice(0,4),p.get('region')]:[])
  const globe=valid&&z>=.48&&z<=9&&v.length===3
  const s=published.get(p.get('site'))
  if(globe)move(lat,lon,z)
  else if(!region&&!s&&selectedCountries.size&&!p.has('area')&&!p.has('river'))fitSelection()
  render()
  const monument=s?.places?.find(m=>m.name===p.get('place'))
  if(monument)placeCard(s,monument)
  else if(s)site(s,!globe&&!region)
  for(const name of p.getAll('compare').slice(0,50).reverse())if(published.has(name))historyPanel.open(published.get(name))
}

// Feedback stays outside the workspace archive and the share URL.
function setupFeedback(){
  const dialog=el('issues'),reports=el('reports'),field=el('issueText'),status=el('issueResult')
  dialog.querySelector('.close').onclick=()=>dialog.close()
  let db
  function history(){
    const request=db.transaction('reports').objectStore('reports').openCursor(null,'prev')
    reports.replaceChildren()
    request.onsuccess=()=>{
      const cursor=request.result
      if(!cursor||reports.childElementCount>=20)return
      const row=document.createElement('details')
      const summary=document.createElement('summary')
      const body=document.createElement('p')
      summary.textContent=new Date(cursor.value.created).toLocaleString()+' · '+cursor.value.text.slice(0,40)
      body.textContent=cursor.value.text
      row.append(summary,body)
      reports.append(row)
      cursor.continue()
    }
  }
  function failed(){
    status.textContent='Browser storage unavailable. Copy your report before closing.'
    el('saveIssue').disabled=true
    db?.close()
    db=null
  }
  el('feedback').onclick=()=>{
    dialog.showModal()
    status.textContent=''
    if(db){history();return}
    el('saveIssue').disabled=true
    try{
      const request=indexedDB.open('paleoscope.feedback',1)
      request.onupgradeneeded=()=>request.result.createObjectStore('reports',{autoIncrement:true})
      request.onerror=failed
      request.onsuccess=()=>{
        db=request.result
        db.onversionchange=failed
        el('saveIssue').disabled=false
        history()
      }
    }catch{failed()}
  }
  if(navigator.share){
    const share=el('shareIssue')
    share.hidden=false
    share.onclick=async()=>{
      const text=field.value.trim()
      if(!text){field.reportValidity();field.focus();return}
      status.textContent=''
      try{await navigator.share({title:'Paleoscope feedback',text})}
      catch(error){
        if(error.name!=='AbortError')status.textContent='Sharing unavailable. Copy your feedback instead.'
      }
    }
  }
  el('copyIssue').onclick=async()=>{
    if(!field.value.trim()){field.reportValidity();field.focus();return}
    try{
      await navigator.clipboard.writeText(field.value.trim())
      status.textContent='Copied. Paste it into a message or a GitHub issue.'
    }catch{
      field.focus()
      field.select()
      status.textContent='Copy the selected text manually.'
    }
  }
  el('issueForm').onsubmit=e=>{
    e.preventDefault()
    const text=field.value.trim()
    if(!text){status.textContent='Describe the issue first.';return}
    try{
      const tx=db.transaction('reports','readwrite')
      tx.objectStore('reports').add({created:Date.now(),text})
      el('saveIssue').disabled=true
      tx.onabort=failed
      tx.oncomplete=()=>{
        if(field.value.trim()===text)field.value=''
        status.textContent='Saved on this device.'
        el('saveIssue').disabled=false
        history()
      }
    }catch{failed()}
  }
}

setupFeedback()
