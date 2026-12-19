const editor=document.querySelector('#linkEditor')
const form=editor.querySelector('form')
const key=site=>'paleoscope.links.'+site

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

export function editSource(site,original){
  const {label,url,type,note}=form.elements
  label.value=original?.label||''
  type.value=original?.type||'Article'
  url.value=original?.url||''
  note.value=original?.note||''
  const remove=editor.querySelector('#removeLink')
  remove.hidden=!original
  editor.querySelector('h2').textContent=original?'Edit source':'Add source'
  editor.querySelector('small').textContent=site+' · This browser'
  const error=form.querySelector('output')
  error.textContent=''
  function save(deleting){
    const target=citation(url.value)
    if(!deleting&&!target){error.textContent='Use an HTTPS link without login details.';return}
    if(!deleting&&!label.value.trim()){error.textContent='Give the source a title.';return}
    try{
      const data=links(site).filter(item=>item.url!==original?.url)
      if(!deleting){
        if(data.some(item=>item.url===target.href)){error.textContent='This link is already in your notebook.';return}
        data.unshift({label:label.value.trim(),url:target.href,type:type.value,note:note.value.trim()})
      }
      localStorage.setItem(key(site),JSON.stringify(data))
    }catch{error.textContent='Could not save changes in this browser.';return}
    editor.close()
    document.dispatchEvent(new CustomEvent('sourceschange',{detail:site}))
  }
  remove.onclick=()=>{if(confirm('Remove this source from your notebook?'))save(true)}
  form.onsubmit=e=>{e.preventDefault();save(false)}
  editor.showModal()
  label.focus()
}
editor.querySelector('.close').onclick=()=>editor.close()
