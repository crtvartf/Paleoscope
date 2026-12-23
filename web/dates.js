const key='paleoscope.hypotheses.v1'
const notes=JSON.parse(localStorage.getItem(key)||'{}')
const num=n=>n.toLocaleString('en-US')
const range=p=>p.old==null?"Undated":p.young===p.old?'≈ '+num(p.old):num(p.young)+'–'+num(p.old)
// Rows of dating evidence shown before a "Show more" button: the same for every site.
export const SHOWN=8
export const shown=(p,i)=>i<SHOWN||p.status==='personal'
const labels={unknown:'First cutting',reference:'Reference',reuse:'Later use',hypothesis:'Disputed proposal',personal:'Your hypothesis'}

export function phases(site){
  const list=site.phases.length?[...site.phases]:[{
    subject:site.name,status:site.age==null?'unknown':site.debated?'hypothesis':'reference',young:site.age,old:site.age,
    basis:'Catalogue estimate',evidence:site.age==null?'No date for the first cutting is recorded here. Inclusion as a lead implies no particular age.':'Only an approximate age is recorded here. No sourced interval has been entered.',source:site.source
  }]
  if(notes[site.name])list.push(notes[site.name])
  return list
}

// A site dated only by research claims is shown by the span of all its dated claims, so no single claim
// becomes its age. The same rule holds for every site; catalogue phases always take precedence.
function claimSpan(site,records){
  const own=records.filter(p=>p.status!=='personal')
  const dated=own.filter(p=>p.old!=null&&p.young>=0)
  if(!dated.length||!own.every(p=>p.claim))return null
  return {subject:site.name,status:'reference',basis:'Span of dated research claims',span:true,source:site.source,
    young:Math.min(...dated.map(p=>p.young)),old:Math.max(...dated.map(p=>p.old))}
}
const display=p=>(p.span?'≈ '+range(p).replace(/^≈ /,''):range(p))

export function match(site,cutoff,leads){
  const records=phases(site)
  const span=claimSpan(site,records)
  const phase=(span&&span.old>=cutoff?span:null)||records.find(p=>p.old!=null&&p.status!=='reuse'&&p.old>=cutoff&&!(span&&p.claim))
  if(!phase){
    if(site.scope!=='lead'||!leads)return null
    const reference=span||records.find(p=>p.status==='reference'||p.status==='unknown')
    if(!reference)return null
    return {outside:true,phase:reference,display:display(reference),label:reference.old==null?'Research lead':'Outside age filter'}
  }
  const proposed=['hypothesis','personal'].includes(phase.status)
  const reason=phase.young<cutoff?'Range overlaps':''
  return {phase, proposed, reason, display:display(phase), label:[proposed?labels[phase.status]:'',reason].filter(Boolean).join(' · ')}
}

export function evidenceText(site){
  return phases(site).map(p=>[p.subject,p.basis,p.evidence,p.counter].join(' ')).join(' ')
}

export function chronology(site,host,change){
  const records=phases(site)
  host.innerHTML=`<h3>Dating evidence</h3>
    <div class="phases"></div>
    <details class="editor"><summary>${notes[site.name]?'Edit your hypothesis':'+ Add an age hypothesis'}</summary>
    <form>
      <label>Structure or phase<input name="subject" required maxlength="90" placeholder="e.g. Inner enclosure"></label>
      <label>Basis<select name="basis"><option>Erosion</option><option>Masonry</option><option>Reuse</option><option>Stratigraphy</option><option>Other</option></select></label>
      <label>Observation and interpretation<textarea name="evidence" required maxlength="900" placeholder="What did you observe? What else could explain it?"></textarea></label>
      <div class="bounds"><label>Younger (BP)<input name="young" type="number" min="0" max="10000000" required></label>
      <label>Older (BP)<input name="old" type="number" min="0" max="10000000" required></label></div>
      <p>One personal range per site, saved in this browser. Published dates stay unchanged.</p>
      <button type="submit">Save hypothesis</button>
      ${notes[site.name]?'<button type="button" class="remove">Remove</button>':''}
    </form></details>`
  const rows=[]
  for(const [i,p] of records.entries()){
    const row=document.createElement('details')
    row.className='phase '+p.status
    row.hidden=!shown(p,i)
    rows.push(row)
    row.open=p.status==='hypothesis'||p.status==='personal'
    row.innerHTML=`<summary><small>${labels[p.status]} · ${range(p)}${p.old==null?'':' BP'}</small><strong></strong></summary><p></p>`
    row.querySelector('strong').textContent=p.subject
    row.querySelector('p').textContent=p.basis+' — '+p.evidence
    function source(href,title){
      const a=document.createElement('a')
      a.href=href;a.textContent=title+' ↗';a.target='_blank';a.rel='noopener'
      row.append(a)
    }
    if(p.status!=='personal')source(p.source,'Source')
    if(p.counter){
      const response=document.createElement('p')
      response.textContent=p.counter;row.append(response)
      source(p.response,'Further evidence')
    }
    host.querySelector('.phases').append(row)
  }
  const hidden=rows.filter(row=>row.hidden)
  if(hidden.length){
    const more=document.createElement('button')
    more.type='button'
    more.className='showMore'
    more.textContent='Show '+hidden.length+' more dates'
    more.onclick=()=>{for(const row of hidden)row.hidden=false;more.remove()}
    host.querySelector('.phases').append(more)
  }
  const form=host.querySelector('form')
  const fields=form.elements
  if(notes[site.name]){
    for(const input of fields)if(input.name)input.value=notes[site.name][input.name]
    form.querySelector('.remove').onclick=()=>{delete notes[site.name];save()}
  }
  function save(){
    localStorage.setItem(key,JSON.stringify(notes))
    change()
  }
  form.oninput=()=>fields.old.setCustomValidity('')
  form.onsubmit=e=>{
    e.preventDefault()
    const {subject,basis,evidence,young,old}=fields
    if(old.valueAsNumber<young.valueAsNumber){
      old.setCustomValidity('The older bound must be at least the younger age.')
      old.reportValidity();return
    }
    notes[site.name]={status:'personal',subject:subject.value,basis:basis.value,
      evidence:evidence.value,young:young.valueAsNumber,old:old.valueAsNumber}
    save()
  }
}
