const key='paleoscope.hypotheses.v1'
const notes=JSON.parse(localStorage.getItem(key)||'{}')
const num=n=>n.toLocaleString('en-US')
const range=p=>p.old==null?"Undated":p.young===p.old?'≈ '+num(p.old):num(p.young)+'–'+num(p.old)
const labels={unknown:'First cutting',reference:'Reference',reuse:'Later use',hypothesis:'Disputed proposal',personal:'Your hypothesis'}

export function phases(site){
  const list=site.phases.length?[...site.phases]:[{
    subject:site.name,status:site.age==null?'unknown':site.debated?'hypothesis':'reference',young:site.age,old:site.age,
    basis:'Catalogue estimate',evidence:site.age==null?'No date for the first cutting is recorded here. Inclusion as a lead implies no particular age.':'Only an approximate age is recorded here. No sourced interval has been entered.',source:site.source
  }]
  if(notes[site.name])list.push(notes[site.name])
  return list
}

// Test each phase separately. A gap between phases is never a continuous age range.
export function visiblePhases(site,filters){
  return phases(site).filter(p=>!filters?.exclude.has(p.status))
}

export function match(site,cutoff,leads,filters){
  const period=filters?.period
  const lead=site.scope==='lead'
  const records=visiblePhases(site,filters)
  const phase=records.find(p=>p.old!=null&&(period?
    p.old>=period.young&&p.young<=period.old:p.status!=='reuse'&&p.old>=cutoff))
  if(!phase){
    if(period||!lead||!leads)return null
    const reference=records.find(p=>p.status==='reference'||p.status==='unknown')
    if(!reference)return null
    return {outside:true,phase:reference,display:range(reference),label:reference.old==null?'Research lead':'Outside age filter'}
  }
  const proposed=['hypothesis','personal'].includes(phase.status)
  const reason=phase.status==='reuse'?labels.reuse:phase.young<cutoff?'Range overlaps':''
  return {phase, proposed, reason, display:range(phase), label:[proposed?labels[phase.status]:'',reason].filter(Boolean).join(' · ')}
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
      <div class="bounds"><label>Younger (years ago)<input name="young" type="number" min="0" max="10000000" required></label>
      <label>Older (years ago)<input name="old" type="number" min="0" max="10000000" required></label></div>
      <p>One personal range per site, saved in this browser. Published dates stay unchanged.</p>
      <button type="submit">Save hypothesis</button>
      ${notes[site.name]?'<button type="button" class="remove">Remove</button>':''}
    </form></details>`
  for(const p of records){
    const row=document.createElement('details')
    row.className='phase '+p.status
    row.open=p.status==='hypothesis'||p.status==='personal'
    row.innerHTML=`<summary><small>${labels[p.status]} · ${range(p)}${p.old==null?'':' yr ago'}</small><strong></strong></summary><p></p>`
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
