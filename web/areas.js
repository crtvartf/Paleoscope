import {setupDoggerland,showSurvey} from './doggerland.js'

const el=id=>document.getElementById(id)
const RECORD_ZOOM=14,RECORD_RADIUS=50
// Map areas come from data/areas.json with the atlas. An area-only site record opens at its own coordinates.
const areas={}

export function addAreas(list){
  const picker=el('areaSelect')
  for(const a of list||[]){
    if(areas[a.key])continue
    areas[a.key]=a
    picker.add(new Option(a.name,a.key))
  }
}

export function setupAreas(move,refresh){
  setupDoggerland(refresh)
  const picker=el('areaSelect'),intro=el('areaIntro'),prompt=intro.textContent
  function tab(areasOpen){
    el('countryChoices').hidden=areasOpen
    el('areaChoices').hidden=!areasOpen
    el('countriesTab').setAttribute('aria-pressed',!areasOpen)
    el('areasTab').setAttribute('aria-pressed',areasOpen)
  }
  el('countriesTab').onclick=()=>tab(false)
  el('areasTab').onclick=()=>tab(true)
  function view(){
    const option=picker.selectedOptions[0]
    const area=areas[picker.value]
    if(area)return [area.lat,area.lon,area.zoom,area.radius]
    if(option?.dataset.lat)return [+option.dataset.lat,+option.dataset.lon,RECORD_ZOOM,RECORD_RADIUS]
    return []
  }
  function locate(){
    const [lat,lon,zoom]=view()
    if(innerWidth<=740)el('countries').open=false
    move(lat,lon,innerWidth<=740?zoom*.56:zoom)
  }
  function display(key){
    picker.value=key
    const name=picker.selectedOptions[0].textContent
    if(key)el('regionName').textContent=name
    else if(el('back').disabled)el('regionName').textContent='World'
    el('areaActions').hidden=!key
    if(el('areaRecord'))el('areaRecord').hidden=!picker.selectedOptions[0].dataset.record
    el('areaNearby').textContent=key?'Research nearby sites ↗':'Research near map centre ↗'
    // An area with its own survey layer shows that layer's key in place of the intro.
    const survey=areas[key]?.layer==='survey'
    intro.hidden=survey
    intro.textContent=key?'Map view only · Explore the coastline over time or search around the centre of this area.':prompt
    showSurvey(survey)
  }
  picker.onchange=()=>{
    const key=picker.value
    if(key)el('back').click()
    tab(true)
    display(key)
    if(key)locate()
  }
  el('areaClear').onclick=()=>display('')
  el('areaLocate').onclick=locate
  el('country').addEventListener('selection',()=>{
    if(picker.value)display('')
    if(!el('back').disabled)tab(false)
  })
  el('brand').addEventListener('click',()=>{display('');tab(false)})
  el('areaNearby').onclick=()=>{
    const [lat,lon,,radius]=view()
    const detail=radius?{centre:[lat,lon],radius,name:picker.selectedOptions[0].textContent}:{name:'Map centre'}
    document.dispatchEvent(new CustomEvent('researcharea',{detail}))
  }
}
