import {setupDoggerland,showSurvey} from './doggerland.js'

const el=id=>document.getElementById(id)
const areas={
  angkor:[13.41,103.87,14,50],
  doggerland:[54.5,3,9,300],
  sundaland:[2,109,1.8,500],
  azores:[38.5,-28,6,300],
  rapanui:[-27.12,-109.35,3,500]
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
  function locate(){
    const [lat,lon,zoom]=areas[picker.value]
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
    intro.hidden=key==='doggerland'
    intro.textContent=key?'Map view only · Explore the coastline over time or search around the centre of this area.':prompt
    showSurvey(key==='doggerland')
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
    const [lat,lon,,radius]=areas[picker.value]||[]
    const detail=radius?{centre:[lat,lon],radius,name:picker.selectedOptions[0].textContent}:{name:'Map centre'}
    document.dispatchEvent(new CustomEvent('researcharea',{detail}))
  }
}
