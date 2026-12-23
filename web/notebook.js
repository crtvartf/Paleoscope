import {youtube} from './moments.js'
const editor=document.querySelector('#linkEditor')
const form=editor.querySelector('form')
const key=site=>'paleoscope.links.'+site

// Where in a source a quote sits, as readers can use it: a page or a figure. The research pipeline's own
// markers (a search result, a passage, a character range within a stored excerpt) are left out.
export function locator(value){
  return String(value||'').split(' · ').filter(part=>!/^(Search result|Passage|chars \d+–\d+)$/.test(part)).join(' · ')
}
export function citation(value){
  try{
    const url=new URL(value)
    if(url.protocol==='https:'&&url.hostname&&!url.username&&!url.password)return url
  }catch{}
}

export function links(site){
  const data=JSON.parse(localStorage.getItem(key(site))||'[]')
  return data.filter(item=>citation(item.url))
}

function saveLinks(site,data){
  localStorage.setItem(key(site),JSON.stringify(data))
  document.dispatchEvent(new CustomEvent('sourceschange',{detail:site}))
}

export function editSource(site,original){
  const {label,url,type,note}=form.elements
  label.value=original?.label||''
  type.value=original?.type||'Article'
  url.value=original?.url||''
  note.value=original?.note||''
  const submit=form.querySelector('button[type=submit]')
  let preferred=type.value
  function detect(){
    const video=youtube(url.value.trim())
    type.value=video?'Video':preferred
    const isVideo=type.value==='Video'
    document.querySelector('#linkKind').textContent=isVideo?'Video link':'Source link'
    url.placeholder=isVideo?'YouTube or other HTTPS video URL':'https://…'
    label.required=!video
    label.placeholder=video?'Optional · YouTube '+video.id:'Publication, photograph or object name'
    submit.textContent=video&&!original?'Save & study':'Save source'
  }
  url.oninput=detect
  type.onchange=()=>{preferred=type.value;detect()}
  detect()
  const remove=editor.querySelector('#removeLink')
  remove.hidden=!original
  editor.querySelector('h2').textContent=original?'Edit source':'Add source'
  editor.querySelector('small').textContent=site+' · This browser'
  const error=form.querySelector('output')
  error.textContent=''
  function save(deleting){
    const target=citation(url.value)
    if(!deleting&&!target){error.textContent='Use an HTTPS link without login details.';return}
    const video=youtube(url.value.trim())
    const title=label.value.trim()||(video?'YouTube · '+video.id:'')
    const item={label:title,url:target?.href,type:type.value,note:note.value.trim()}
    if(!deleting&&!title){error.textContent='Give the source a title.';return}
    try{
      const data=links(site).filter(item=>item.url!==original?.url)
      if(!deleting){
        if(data.some(item=>item.url===target.href)){error.textContent='This link is already in your notebook.';return}
        data.unshift(item)
      }
      saveLinks(site,data)
    }catch{error.textContent='Could not save changes in this browser.';return}
    editor.close()
    if(video&&!original&&!deleting)document.dispatchEvent(new CustomEvent('studyvideo',{detail:{site,item}}))
  }
  remove.onclick=()=>{if(confirm('Remove this source from your notebook?'))save(true)}
  form.onsubmit=e=>{e.preventDefault();save(false)}
  editor.showModal()
  if(original)label.focus();else url.focus()
}
editor.querySelector('.close').onclick=()=>editor.close()
