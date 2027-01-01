import {published,atlas} from './catalogue.js'
import {setupSharing} from './sharing.js'
import {setupImpacts} from './impacts.js'
import {setupHistory} from './history.js'
import {setupSites,editSite,cancelPlacement} from './sites.js'
import {applyFinds,symbols,proposals,editFinds,compareSources} from "./finds.js"
import {names,buildKey,glyph,kind} from './glyphs.js'
import {openLibrary,librarySites} from './library.js'
import {match,chronology,evidenceText} from './dates.js'
import {card,gallery,syncLayers,resetLayers} from './panels.js'
import {focusSite,explorePlaces,selectedCountries,countryName,select} from './region.js?v=2'
import {init,update,move,setLabels,refresh} from './globe.js?v=2'
import {addAreas} from './areas.js'
const $=s=>document.querySelector(s)
const icons={
 ask:'M10 3C11 10 12 11 19 12C12 13 11 14 10 21C9 14 8 13 1 12C8 11 9 10 10 3ZM19 2V8M16 5H22',
 share:'M9 10.5l6-4m-6 7 6 4M9 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0M21 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M21 19a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 backup:'M3 4H21V9H3ZM5 9V20H19V9M10 13H14',
 feedback:'M4 4H20V17H10L4 21ZM12 7V11M12 14V14.2',
 type:'M4 8V5h16v3M12 5v14m-4 0h8',
 group:'M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5M8 8h5v5H8zM13 11h3v5h-5v-3',
 link:'M8 16l8-8M8 10l-3 3a4.2 4.2 0 0 0 6 6l3-3M10 8l3-3a4.2 4.2 0 0 1 6 6l-3 3',
 undo:'M9 5 4 10l5 5M4 10h10q6 0 6 6v2',
 trash:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 ai:'M10 3c1 6 2 7 8 8-6 1-7 2-8 8-1-6-2-7-8-8 6-1 7-2 8-8ZM19 2v5m-2.5-2.5h5M19 16v5m-2.5-2.5h5',
 globe:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3q-8 9 0 18 8-9 0-18',
 list:'M8 5h13M8 12h13M8 19h13M3 5h.2M3 12h.2M3 19h.2',
 bookmark:'M6 3h12v18l-6-4-6 4Z',search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0M15 15l6 6',
 info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5M12 8v.1',
 layers:'M2 8l10-5 10 5-10 5ZM2 12l10 5 10-5M2 16l10 5 10-5',
 chevron:'M6 9l6 6 6-6',tag:'M3 3h9l9 9-9 9-9-9ZM8 8h.1',
 plus:'M4 12h16M12 4v16',minus:'M4 12h16',fit:'M9 3H3v6M15 3h6v6M3 15v6h6M21 15v6h-6',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 6v6l4 2',
 reset:'M4 10a8 8 0 1 1 1 7M4 4v6h6',x:'M5 5l14 14M19 5L5 19',arrow:'M6 18L18 6M6 6h12v12'
}
const icon=k=>'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[k]+'"/></svg>'
document.querySelectorAll('i').forEach(el=>el.innerHTML=icon(el.dataset.icon))
const results=$('#results'),detail=$('#detail'),query=$('#query'),limit=$('#limitAge')
let historyPanel,sites=[],filtered=[],tab='atlas',selected,selectedPlace,age=0
// Saved keys are site names, or 'site › monument' for a monument saved on its own.
const storageNotice='Saved sites, notes and personal research stay in this browser on this device. Save a backup in Private workspace before clearing site data or switching devices.'
$('#workspaceTitle').after(Object.assign(document.createElement('p'),{textContent:storageNotice}))
const saved=new Set(JSON.parse(localStorage.getItem('paleoscope.saved')||'[]'))
const placeKey=(s,p)=>s.name+' › '+p.name
const savedPlaces=s=>(s.places||[]).filter(p=>saved.has(placeKey(s,p)))
function saveButton(button,key,noun){
  function caption(){
    button.innerHTML=icon('bookmark')
    button.setAttribute('aria-pressed',String(saved.has(key)))
    button.ariaLabel=button.title=saved.has(key)?'Remove from saved':'Save '+noun
  }
  caption()
  button.onclick=()=>{
    if(saved.has(key))saved.delete(key);else saved.add(key)
    localStorage.setItem('paleoscope.saved',JSON.stringify([...saved]));caption()
  }
}
const num=n=>n.toLocaleString('en-US')
const fold=value=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replaceAll('ı','i').replaceAll('turkiye','turkey').replace(/\s+tepe\b/g,'tepe')
const escapeText=value=>String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;')
const canResearch=s=>!s.local&&(!s.researchOnly||s.research?.some(c=>!c.local))
const askHere=s=>published||!canResearch(s)?'':'<button id="askHere" aria-haspopup="dialog" title="Ask AI about this place" aria-label="Ask AI about this place">'+icon('ask')+'</button>'
const close='<button class="close" aria-label="Close">'+icon('x')+'</button>'
let nearby,matchAny=true
const chosen=new Set()
function switchTab(next,group){
  if(innerWidth<=950&&(next!=='atlas'||group))historyPanel?.close()
  if(innerWidth<=740&&next!=='atlas')closePanels()
  nearby=group
  tab=next;selected=null;detail.hidden=true
  if(tab==='atlas'&&!group){query.value=''}
  document.querySelectorAll('nav [data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===(tab==='search'?'atlas':tab)))
  render()
}
function matchLabel(s){
  const m=s.match
  return (m.proposed&&m.phase.subject!==s.name?m.phase.subject+' · ':'')+m.display+(m.phase.old==null?'':' BP')+(m.label?' · '+m.label:'')
}
$('#dating .close').onclick=()=>$('#dating').close()
function hideTip(){detail.querySelector(':popover-open')?.hidePopover()}
detail.addEventListener('scroll',hideTip,true)
window.addEventListener('resize',hideTip)
function mountFinds(s,p){
  const target=p||s
  const host=$('.siteGlyphs')
  host.innerHTML=symbols(target)+`<button id="addFind" aria-label="Add or manage features" aria-haspopup="dialog">${icon('plus')}</button>`
  for(const button of host.querySelectorAll('[data-find]')){
    const tip=button.querySelector('[role=tooltip]')
    function show(){
      if(button.classList.contains('dismissed')||tip.matches(':popover-open'))return
      host.querySelector(':popover-open')?.hidePopover()
      tip.showPopover()
      const box=button.getBoundingClientRect()
      tip.style.left=Math.max(6,Math.min(innerWidth-tip.offsetWidth-6,box.left+(box.width-tip.offsetWidth)/2))+'px'
      tip.style.top=(box.top>tip.offsetHeight+8?box.top-tip.offsetHeight-6:box.bottom+6)+'px'
    }
    button.onpointerenter=e=>{if(e.pointerType!=='touch')show()}
    button.onfocus=()=>{if(button.matches(':focus-visible'))show()}
    button.onpointerleave=button.onblur=()=>{
      tip.hidePopover()
      if(!$('#finds').open)button.classList.remove('dismissed')
    }
    button.onpointermove=e=>{
      if(e.pointerType!=='touch'&&(e.movementX||e.movementY)){
        button.classList.remove('dismissed')
        show()
      }
    }
  }
  host.onclick=event=>{
    const button=event.target.closest('button')
    if(!button)return
    button.querySelector(':popover-open')?.hidePopover()
    button.classList.add('dismissed')
    editFinds(target,updateFinds,button.dataset.find,s)
  }
  function updateFinds(){
    if(p)applyFinds(s)
    for(const key of chosen)if(!sites.some(site=>site.filterTags.has(key)))chosen.delete(key)
    render()
    if(selected!==s)return
    if(p)placeCard(s,p)
    else mountFinds(s,p)
  }
}
function markMatches(){
  for(const button of detail.querySelectorAll('[data-find]'))button.classList.toggle('matching',chosen.has(button.dataset.find))
}
function placeCard(s,p){
  if(innerWidth<=740)closePanels()
  selected=s;selectedPlace=p;results.hidden=true;detail.hidden=false
  detail.innerHTML=`<div class="top siteHeading"><button id="parentSite">← ${escapeText(s.name)}</button>${askHere(s)}${s.local?'':'<button id="share" title="Share monument" aria-label="Share monument">'+icon('share')+'</button>'}<button class="save"></button>${close}</div>
    <h2>${escapeText(p.name)}</h2><div class="siteGlyphs"></div>
    <div id="photoStrip"></div><p>${escapeText(p.summary)}</p>
    <div id="placeParts"></div>
    <button id="explorePlaces">All places in ${escapeText(s.name)} ${icon('layers')}</button>
    <button id="openLibrary">${icon('layers')} Sources & media ${icon('chevron')}</button>`
  const records=[{kind:'References',label:p.name,url:p.source,parentSite:s.name},...p.media||[]]
  for(const part of p.parts||[]){
    const row=document.createElement('details')
    const title=document.createElement('summary')
    title.textContent=part.name
    const text=document.createElement('p')
    text.textContent=part.note
    row.append(title,text)
    $('#placeParts').append(row)
    records.push({parentSite:s.name,place:p.name,kind:part.url.startsWith('https://www.youtube.com/')?'Videos':'Features',label:part.name+' · '+part.note,url:part.url})
  }
  for(const entry of [...p.support||[],...proposals(p)]){
    records.push({kind:'Features',label:entry.note,url:entry.url})
  }
  const subjects=[p.name,...p.phase_aliases||[]]
  // A whole name, or the name before ' · ': 'Pyramid of Pepi I' must not take 'Pyramid of Pepi II · …'.
  for(const phase of s.phases.filter(x=>subjects.some(name=>x.subject===name||x.subject.startsWith(name+' · ')))){
    if(phase.response)records.push({kind:'Chronology',label:phase.counter,url:phase.response})
    records.push({kind:'Chronology',label:phase.subject+' · '+phase.evidence,url:phase.source})
  }
  const images=records.filter(r=>r.kind==='Images')
  gallery(p.name,images,images.length,records)
  $('#openLibrary').onclick=()=>openLibrary(p.name,'References','',null,records)
  mountFinds(s,p)
  saveButton($('.save'),placeKey(s,p),'monument')
  $('#parentSite').onclick=()=>site(s,false)
  $('#detail .close').onclick=()=>{detail.hidden=true;selected=null;showMap()}
  $('#explorePlaces').onclick=()=>{site(s,false);$('#siteTab1').click()}
  detail.scrollTop=0
}
function explore(s){
  closePanels()
  explorePlaces(s)
  switchTab('atlas')
}
function site(s,focus=true){
  const mapped=s.places?.filter(p=>!p.unmapped).length
  if(innerWidth<=740)closePanels()
  selected=s;selectedPlace=null;results.hidden=true;detail.hidden=false
  detail.innerHTML=`<div class="top siteHeading"><h2>${escapeText(s.name)}</h2>${askHere(s)}${s.local?'':'<button id="share" title="Share site" aria-label="Share site">'+icon('share')+'</button>'}<button class="save"></button>${close}</div>
    <div class="siteMeta"><span>${escapeText(s.country)}${s.form?' · '+escapeText(s.form):''}</span>
      <button id="match" class="meta" aria-haspopup="dialog" title="Dating evidence"></button></div>
    <div role="tablist" aria-label="Site details">
      ${['Overview','Monuments','Finds','Notebook'].map((name,i)=>`<button role="tab" id="siteTab${i}" aria-controls="sitePane${i}">${name}</button>`).join('')}
    </div>
    <div class="siteBody">
      <section id="sitePane0" role="tabpanel" aria-labelledby="siteTab0">
        <div class="siteGlyphs"></div><div id="photoStrip"></div>
        <p>${escapeText(s.summary)}</p>
        ${s.local?'<div class="top"><small>Personal site</small><button id="editSite">Edit site</button></div>':''}
      </section>
      <section id="sitePane1" role="tabpanel" aria-labelledby="siteTab1" hidden>
        <div id="monuments"></div>
        ${mapped?`<button id="explorePlaces">${icon('globe')} Show ${mapped} places on map ${icon('chevron')}</button>`:''}
      </section>
      <section id="sitePane2" role="tabpanel" aria-labelledby="siteTab2" hidden>
        <div id="artifacts"></div><div id="findRecords"></div>
      </section>
      <section id="sitePane3" role="tabpanel" aria-labelledby="siteTab3" class="personalNote" hidden>
        <label>Research notes <small>This browser only</small>
        <textarea aria-label="Your notes" placeholder="Observations, questions or comparisons…" maxlength="12000"></textarea><span aria-live="polite"></span></label>
        <div class="top"><b>My sources</b><button id="addSource">+ Add source</button></div>
        <div id="recentLinks"></div>
      </section>
      <div class="siteActions"><button id="openHistory">${icon('clock')} Chronology</button><button id="openBoard" aria-haspopup="dialog">${icon('layers')} Claims board</button></div>
      <button id="openLibrary" aria-haspopup="dialog">${icon('layers')} Sources & media ${icon('chevron')}</button>
    </div>`
  if(mapped)$('#explorePlaces').onclick=()=>explore(s)
  if(s.local)$('#editSite').onclick=()=>editSite(s)
  $('#openLibrary').onclick=()=>openLibrary(s.name,'References','',s.local?s.source:null)
  $('#openHistory').onclick=()=>historyPanel.open(s)
  $('#openBoard').onclick=async e=>{
    const button=e.currentTarget
    button.disabled=true
    try{
      const {openBoard}=await import('./board.js')
      if(selected===s&&button.isConnected)openBoard(s,item=>editFinds(s,()=>{render();if(selected===s)site(s,false)},item.symbol,s,item))
    }catch(error){button.textContent='Retry claims board';console.error(error)}
    finally{button.disabled=false}
  }
  card(s,p=>placeCard(s,p))
  mountFinds(s)
  $('#match').textContent=matchLabel(s)
  $('#match').onclick=()=>{
    $('#dateTitle').textContent=s.name
    showEvidence()
    $('#dating').showModal()
  }
  const note=$('.personalNote textarea')
  const noteKey='paleoscope.note.'+s.name
  note.value=localStorage.getItem(noteKey)||''
  note.oninput=()=>{
    try{
      if(note.value)localStorage.setItem(noteKey,note.value)
      else localStorage.removeItem(noteKey)
      note.nextElementSibling.textContent=note.value?'Saved on this device':'Note removed'
    }catch{note.nextElementSibling.textContent='Could not save this note. Copy it before closing.'}
  }
  function showEvidence(){
    chronology(s,$('#chronology'),()=>{
      render()
      if(selected===s)showEvidence()
      else $('#dating').close()
    })
  }
  detail.scrollTop=0
  saveButton($('.save'),s.name,'site')
  $('#detail .close').onclick=()=>switchTab(tab)
  showMap()
  if(focus&&!focusSite(s))move(s.lat,s.lon,2.4)
}
function showMap(){
  historyPanel?.refresh(selected)
  $('#counts').textContent=filtered.length+(filtered.length===1?' site':' sites')
  update($('#markers').checked?filtered:[],chosen,$('#labels').checked,selected,site,group=>switchTab(tab,group),placeCard)
}
function render(){
  syncLayers()
  markMatches()
  $('#allSites').hidden=!(chosen.size||selectedCountries.size||limit.checked||query.value||tab==='saved')
  const term=fold(query.value.trim())
  age=limit.checked?Number($('#sea').value):0
  const eligible=sites.filter(s=>{
    s.match=match(s,age,!limit.checked)
    return s.match&&(!selectedCountries.size||selectedCountries.has(countryName(s.country)))&&
      (tab!=='saved'||saved.has(s.name)||savedPlaces(s).length)&&
      (term&&videoMatches.has(s.name)||fold([s.name,s.country,s.finds,s.findText,s.summary,s.form,s.form?"megaliths megalithic":"",evidenceText(s)].join(' ')).includes(term))
  })
  const keys=[...chosen]
  filtered=keys.length?eligible.filter(s=>matchAny?keys.some(k=>s.filterTags.has(k)):keys.every(k=>s.filterTags.has(k))):eligible
  updateFeatures(keys)
  if(selected?.match&&$('#match'))$('#match').textContent=matchLabel(selected)
  if(selected&&!filtered.includes(selected)){selected=null;detail.hidden=true}
  showMap()
  results.hidden=tab==='atlas'&&!nearby||!!selected
  if(results.hidden)return
  const rows=nearby?filtered.filter(s=>nearby.includes(s)):filtered
  // The Saved tab lists saved sites, then each saved monument under its site.
  const entries=rows.flatMap(s=>[...tab!=='saved'||saved.has(s.name)?[{s}]:[],...tab==='saved'?savedPlaces(s).map(p=>({s,p})):[]])
  const row=({s,p})=>p?
    `<button class="row">${p.tags?.length?glyph(p.tags[0]):''}<b class="dot"></b><span>${escapeText(p.name)}<em>${escapeText(s.name+' · '+s.country)}</em></span><time></time></button>`:
    `<button class="row">${s.tags.length?glyph(s.tags[0]):''}<b class="dot"></b><span>${escapeText(s.name)}<em>${escapeText([s.country,kind(s)].filter(Boolean).join(' · '))}</em></span><time>${s.match.display}${s.match.phase.old==null?'':' yr'}${s.match.label?'<em>'+s.match.label+'</em>':''}</time></button>`
  results.innerHTML=`<div class="top"><h2>${nearby?'Nearby sites':tab==='saved'?'Saved':'Search results'} · ${entries.length}</h2>${close}</div>
  ${tab==='saved'?'<p>'+storageNotice+'</p>':''}
  ${entries.map(row).join('')||
  '<p>'+(tab==='saved'&&!saved.size?'Open a site or monument and choose Save to keep it here.':'No matches. Check search, age and map layers.')+'</p>'}`
  $('#results .close').onclick=()=>switchTab(nearby?tab:'atlas')
  results.querySelectorAll('.row').forEach((el,i)=>{
    const {s,p}=entries[i]
    if(p){el.onclick=()=>placeCard(s,p);return}
    if(s.match.proposed&&s.match.phase.subject!==s.name){
      el.querySelector('span em').textContent=s.country+' · '+s.match.phase.subject
    }
    el.onclick=()=>site(s)
  })
}
function closePanels(){
  for(const panel of document.querySelectorAll('#options details[name=panel]'))panel.open=false
}
document.querySelectorAll('nav [data-tab]').forEach(b=>b.onclick=()=>{query.value='';switchTab(b.dataset.tab)})
const guide=$('#guide')
const glyphQuery=$('#glyphQuery')
function updateFeatures(keys){
  $('#featureTotal').textContent=keys.length===1?names[keys[0]]:keys.length+' selected'
  $('#featurePicker').title=keys.length?(matchAny?'Any of ':'All of ')+keys.map(k=>names[k]).join(', '):'Filter by feature'
  $('#clearGlyph').hidden=!keys.length
  $('#clearGlyph').textContent='Clear ×'
  if(!keys.length)$('#featureTotal').textContent='All'
  if(!guide.open)return
  const count=filtered.length
  $('#showEvidence').hidden=!keys.length||!count
  $('#showEvidence').onclick=()=>compareSources(filtered,chosen)
  $('#matchCount').textContent=count+(count===1?' site':' sites')
  $('#clearFeatures').disabled=!keys.length
  $('#allFeatures').setAttribute('aria-pressed',String(!matchAny))
  $('#anyFeature').setAttribute('aria-pressed',String(matchAny))
  $('#chosenFeatures').innerHTML=keys.map(k=>`<button data-remove="${k}" aria-label="Remove ${names[k]}">${glyph(k)}${names[k]} ×</button>`).join('')
  const counts=new Map()
  for(const s of sites)for(const k of s.filterTags)counts.set(k,(counts.get(k)||0)+1)
  for(const button of guide.querySelectorAll('[data-glyph]')){
    const k=button.dataset.glyph
    button.disabled=!counts.has(k)&&!chosen.has(k)
    button.setAttribute('aria-pressed',String(chosen.has(k)))
    button.querySelector('small').textContent=counts.get(k)||0
  }
  searchGlyphs()
}
function searchGlyphs(){
  const q=fold(glyphQuery.value.trim())
  for(const button of guide.querySelectorAll('[data-glyph]')){
    const key=button.dataset.glyph
    button.hidden=!fold(names[key]+(key==='pigment'?' pigments residues mercury':key==='carbon'?' 14c c14 ¹⁴c dating':'')).includes(q)
  }
  for(const section of guide.querySelectorAll('section'))
    section.hidden=!section.querySelector('button:not([hidden])')
  const noGlyphs=$('#noGlyphs')
  noGlyphs.hidden=!!guide.querySelector('section:not([hidden])')
  noGlyphs.textContent='No matching glyphs. Try a different name.'
}
glyphQuery.oninput=searchGlyphs
$('#featurePicker').onclick=()=>{
  glyphQuery.value=''
  guide.showModal()
  updateFeatures([...chosen])
  $('#glyphList').scrollTop=0
}
$('#guide .close').onclick=$('#doneFeatures').onclick=()=>guide.close()
guide.onclose=()=>{if(innerWidth<=740)closePanels()}
$('#glyphList').onclick=e=>{
  const k=e.target.closest('[data-glyph]')?.dataset.glyph
  if(!k)return
  if(chosen.has(k))chosen.delete(k)
  else chosen.add(k)
  render()
}
$('#chosenFeatures').onclick=e=>{
  const k=e.target.closest('[data-remove]')?.dataset.remove
  if(k){chosen.delete(k);render()}
}
$('#allFeatures').onclick=()=>{matchAny=false;render()}
$('#anyFeature').onclick=()=>{matchAny=true;render()}
$('#clearGlyph').onclick=$('#clearFeatures').onclick=()=>{
  chosen.clear();matchAny=true;glyphQuery.value='';render()
}
$('#viewAll').onclick=$('#allSites').onclick=()=>{
  chosen.clear();matchAny=true
  limit.checked=false
  historyPanel.reset()
  guide.close()
  if(selectedCountries.size)select('')
  switchTab('atlas')
}
$('#brand').onclick=()=>{
  if(innerWidth<=740)closePanels()
  $('#countrySearch').value=''
  $('#countrySearch').dispatchEvent(new Event('input'))
  $('#allSites').click()
  $('#reset').click()
  resetLayers()
  move()
}
$('#areaSelect').addEventListener('change',()=>{
  if($('#areaSelect').value)switchTab('atlas')
})
$('#country').addEventListener('selection',()=>{
  nearby=null
  render()
})
$('#countrySearch').addEventListener('keydown',e=>e.stopPropagation())
$('#display').ontoggle=syncLayers
$('#display').onchange=e=>{
  syncLayers()
  if(e.target.id==='labels')setLabels(e.target.checked)
  if(e.target.id==='markers')showMap()
}
limit.onchange=()=>{$('#eventClose').click();render()}
$('#sea').addEventListener('input',()=>{if(limit.checked)render()})

$('#about').onclick=()=>$('#info').showModal()
$('#info .close').onclick=()=>$('#info').close()
let videoMatches=new Set(),videoTimer
query.oninput=()=>{
  videoMatches.clear()
  clearTimeout(videoTimer)
  switchTab(query.value.trim()?'search':'atlas')
  const q=query.value.trim()
  if(q&&!published)videoTimer=setTimeout(async()=>{
    try{
      const response=await fetch('/api/video-search?'+new URLSearchParams({q}))
      const matches=await response.json()
      if(q!==query.value.trim()||!matches.length)return
      videoMatches=new Set(matches)
      render()
    }catch(error){console.warn('Video search unavailable',error)}
  },180)
}
query.onkeydown=e=>{
  if(e.key!=='Enter'||!filtered.length)return
  // A site named by the search beats one whose description only mentions it.
  const term=fold(query.value.trim())
  query.blur()
  site(filtered.find(s=>fold(s.name)===term)||filtered.find(s=>fold(s.name).includes(term))||filtered[0])
}
window.onkeydown=e=>{
  if($('dialog[open]')||e.target.closest('.editor,.personalNote'))return
  if(e.key==='Escape'){if(cancelPlacement()||historyPanel?.escape())return;if(selected)switchTab(tab);else switchTab('atlas');query.blur()}
  if(e.key==='/'&&document.activeElement!==query){e.preventDefault();query.focus()}
}
try{
  const loaded=atlas()
  const [data]=await Promise.all([loaded,init(loaded.then(d=>d.events||[],()=>[]))])
  sites=data.sites
  for(const s of sites)applyFinds(s)   // before any await: a search typed during loading needs glyph tags
  addAreas(data.areas)
  const areas=sites.filter(s=>s.areaOnly)
  if(areas.length){
    const picker=$('#areaSelect'),button=document.createElement('button')
    for(const s of areas){
      const option=[...picker.options].find(o=>o.textContent===s.name)||new Option(s.name,s.name.toLowerCase())
      option.dataset.record=s.name
      if(!option.parentNode){
        Object.assign(option.dataset,{lat:s.lat,lon:s.lon,added:''})
        picker.add(option)
      }
    }
    button.id='areaRecord'
    button.textContent='View evidence'
    button.onclick=()=>{
      const record=areas.find(s=>s.name===picker.selectedOptions[0].dataset.record)
      if(!record)return
      if(!record.match){limit.checked=false;render()}
      if(record.match)site(record,false)
    }
    $('#areaActions').append(button)
  }
  librarySites(sites)
  setupImpacts(()=>sites,move,refresh,data.events||[])
  historyPanel=setupHistory(sites,fold,closePanels,()=>selected)
  const personalSites=setupSites(sites,fold,(s,fromResearch)=>{
    if(fromResearch){applyFinds(s);render();return}
    historyPanel.reset()
    if(s)applyFinds(s)
    $('#markers').checked=true
    if(s&&selectedCountries.size&&!selectedCountries.has(countryName(s.country)))select('')
    chosen.clear();matchAny=true;limit.checked=false
    switchTab('atlas')
    if(s)site(s)
  })
  for(const s of sites)applyFinds(s)   // again, for the personal sites setupSites added
  if(!published){
    const {setupAI}=await import('./ai.js')
    setupAI(sites.filter(canResearch),()=>selected&&canResearch(selected)?{site:selected,place:selectedPlace}: {},icon('ask'),personalSites)
  }
  buildKey()
  $('#back').disabled=$('#fitSelection').disabled=true
  render();$('#loading').hidden=true
}catch(error){$('#loading').textContent='Unable to load the atlas. Reload to try again.';console.error(error)}

if(historyPanel)setupSharing({sites,site,placeCard,selected:()=>selected,place:()=>detail.hidden?null:selectedPlace,historyPanel,chosen,render,any:()=>matchAny})
