"""Browser checks for chronology controls against the local atlas."""
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER, wait_until


def cutoff(page, age):
    page.check('#limitAge')
    page.locator('#sea').evaluate("""(el,value)=>{
        el.value=value
        el.dispatchEvent(new Event('input'))
    }""",age)


def headline_span(page):
    # Fictional sites: a site dated only by research claims shows the span of every dated claim phase,
    # so no single claim is its age; a catalogue site keeps its catalogue age.
    got=page.evaluate("""async()=>{
      const {match}=await import('./dates.js')
      const claim=(young,old,c)=>({subject:'Zzyzx Hall · event',status:'reference',basis:'Source claim',young,old,claim:c})
      const lead={name:'Zzyzx Hall',scope:'lead',age:null,phases:[claim(193,193,'z-1'),claim(2650,3050,'z-2'),claim(780,780,'z-3')]}
      const one={name:'Qwerty Mound',scope:'lead',age:null,phases:[claim(1200,1200,'q-1'),claim(1200,1200,'q-2')]}
      const known={name:'Plinth Hill',scope:'prehistoric',age:5000,phases:[
        {subject:'First ring',status:'reference',basis:'Catalogue estimate',young:5000,old:5000},claim(100,9000,'p-1')]}
      const m=s=>{const r=match(s,0,true);return [r.display,r.phase.young,r.phase.old]}
      const hidden=match(lead,3000,false),outside=match(lead,3100,false)
      // Research-only with no dated claim phase (modern events are observations): no headline date.
      const none={name:'Nowhere Cairn',scope:'lead',age:null,researchOnly:true,phases:[]}
      const undated=match(none,0,true)
      return {lead:m(lead),one:m(one),known:m(known),filtered:hidden&&hidden.display,outside,
        undated:[undated.display,undated.label,undated.phase.old],undatedFiltered:match(none,0,false)}
    }""")
    assert got['lead']==['≈ 193–3,050',193,3050],got
    assert got['one']==['≈ 1,200',1200,1200],got
    assert got['known']==['≈ 5,000',5000,5000],got
    assert got['filtered']=='≈ 193–3,050' and got['outside'] is None,got
    assert got['undated']==['Undated','',None] and got['undatedFiltered'] is None,got


def check(page):
    page.on('pageerror',lambda error:print(error))
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    page.set_default_timeout(8000)
    headline_span(page)
    page.fill('#query','UnchartedX')
    page.click('.row')
    assert page.inner_text('#detail h2')=='Hawara'
    page.wait_for_selector('#detail h2')
    page.click('#openLibrary')
    page.click('[data-kind=Images]')
    page.wait_for_selector('#library figure')
    # The stills from the UnchartedX video are private, so the first page shows public photos: one figure for
    # each item with a picture (a page holds 12).
    items=page.request.get(URL+'/api/library?site=Hawara&kind=Images').json()['items']
    wait_until(page,f"document.querySelectorAll('#library figure').length==={sum(bool(i.get('thumbnail') or i.get('frame')) for i in items)}")
    page.fill('#sourceQuery','crocodiles')
    wait_until(page,"document.querySelector('#sourceStatus').textContent==='1–1 of 1'")
    assert page.locator('#library figure').count()==1
    page.click('[data-kind=Videos]')
    page.click('.video summary')
    assert 'Unverified claim' in page.inner_text('.video details')
    assert page.locator('.video details a').last.get_attribute('href').endswith('xwK3XIxTvzU&t=6438s')
    page.keyboard.press('Escape')
    page.click('#brand')
    page.fill('#query','Tas Tepeler')
    assert page.locator('.row').count()==8
    page.fill('#query','Turkey')
    assert not page.is_checked('#limitAge')
    sites=page.request.get(URL+'/api/atlas').json()['sites']
    assert page.locator('.row').count()==sum(s['country']=='Türkiye' for s in sites)
    page.click('#featurePicker')
    page.click('[data-glyph=under]')
    page.click('#doneFeatures')
    assert page.locator('.row').count()==30
    assert page.inner_text('#results').count('Undated')==19
    page.locator('.row',has_text='Özkonak').click()
    assert 'Undated' in page.text_content('#match')
    page.click('#brand')
    cutoff(page,4000)
    assert page.locator('.pin[aria-label=Kaymaklı]').count()==0
    assert page.locator('.pin[aria-label=Mycenae]').count()==0
    cutoff(page,3000)
    assert page.locator('.pin[aria-label=Mycenae]').count()==1
    page.click('#brand')
    giza=page.locator('.pin[aria-label=Giza]')
    page.click('#featurePicker')
    page.click('[data-glyph=pyramid]')
    page.click('#doneFeatures')
    assert page.inner_text('#counts')=='60 sites'
    page.fill('#query','Giza')
    assert 'Giza' in page.inner_text('#results')
    assert 'Burial' not in page.inner_text('#results')
    page.click('[data-tab=atlas]')
    page.click('#clearGlyph')
    cutoff(page,10000)
    assert giza.count()==1
    assert not page.locator('#explore').count()
    page.fill('#query','sphinx')
    page.click('.row')
    assert 'Disputed proposal' not in page.text_content('#match')
    page.click('#match')
    assert page.locator('.phase').count()==17
    page.wait_for_timeout(800)
    page.screenshot(path='/tmp/giza-phases.png')
    page.click('.editor summary')
    page.fill('[name=subject]','Test enclosure')
    page.fill('[name=evidence]','Personal comparison / test <angle>')
    page.fill('[name=young]','18000')
    page.fill('[name=old]','15000')
    page.click('.editor button[type=submit]')
    assert not page.locator('[name=old]').evaluate('el=>el.validity.valid')
    page.fill('[name=old]','21000')
    page.click('.editor button[type=submit]')
    page.wait_for_selector('.phase.personal')
    page.reload()
    page.wait_for_selector('.pin:visible')
    cutoff(page,20000)
    page.fill('#query','giza')
    assert 'Your hypothesis' in page.inner_text('#results')
    assert 'Range overlaps' not in page.inner_text('#results')
    cutoff(page,21500)
    assert giza.count()==0
    cutoff(page,21000)
    assert giza.count()==1
    page.click('.row')
    page.click('#match')
    page.click('.editor summary')
    page.click('.editor .remove')
    assert giza.count()==0
    page.click('#brand')
    cutoff(page,5600)
    page.fill('#query','Poulnabrone')
    assert page.locator('.row',has_text='Poulnabrone').count()==1
    assert 'Range overlaps' not in page.inner_text('#results')
    print('Chronology passed')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--enable-unsafe-swiftshader'])
        check(browser.new_page(viewport={'width':1280,'height':800}))
        browser.close()
