"""Explore panel integration checks. Run against the local atlas."""
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    for width in [1320,390]:
        p=browser.new_page(viewport={'width':width,'height':845})
        p.set_default_timeout(6000)
        requests=[]
        p.on('request',lambda r:requests.append(r.url))
        p.goto(URL)
        p.wait_for_selector('.pin:visible')
        assert p.evaluate("document.querySelector('#about').getBoundingClientRect().left-document.querySelector('#searchBox').getBoundingClientRect().right>=10")
        assert not any('/thumbnail?' in u or '/media/' in u for u in requests)
        assert not p.locator('#key,#scope,#carbon').count()
        if width<740:p.click('#fold')
        p.click('#display summary')
        for percent in [0,100,75]:
            p.locator('#blend').fill(str(percent))
            assert p.inner_text('#opacity')==f'Satellite {percent}%'
            assert f'Relief {100-percent}%' in p.inner_text('#blendRow')
        p.check('#relief')
        p.uncheck('#markers')
        assert not p.locator('.pin').count()
        p.check('#markers')
        p.click('#countries summary')
        for country in ['Egypt','Türkiye']:
            p.get_by_label(country,exact=True).check()
        assert p.inner_text('#counts')=='77 sites'
        assert p.locator('#selectedCountries button').count()==2
        p.wait_for_timeout(600)
        p.evaluate('''() => {
          const ctx=document.querySelector('#region').getContext('2d')
          const fill=ctx.fillRect.bind(ctx)
          window.repaints=0
          ctx.fillRect=(...args)=>{window.repaints++;fill(...args)}
        }''')
        p.click('#featurePicker')
        assert p.inner_text('[data-glyph=carbon] small')=='30'
        assert p.is_enabled('[data-glyph=submerged]')
        p.select_option('#siteStatus','debated')
        assert p.inner_text('#counts')!='77 sites'
        p.select_option('#siteStatus','both')
        p.fill('#glyphQuery','Radiocarbon')
        p.click('[data-glyph=carbon]')
        assert p.inner_text('#counts')=='19 sites'
        assert p.evaluate('window.repaints')==0
        p.click('#doneFeatures')
        p.click('[data-tab=index]')
        p.locator('.row',has_text='Giza').click()
        assert 'Documented site' not in p.inner_text('#detail')
        assert p.locator('#detail [role=tab]').all_text_contents()==['Overview','Monuments','Finds','Notebook']
        p.wait_for_selector('#photoStrip img')
        assert p.locator('#photoStrip img').count()==3
        assert p.eval_on_selector('#detail','el=>el.scrollWidth<=el.clientWidth')
        p.get_by_role('tab',name='Monuments').click()
        assert p.locator('#monuments .placeLink').count()==7
        p.locator('.placeLink',has_text='Great Sphinx').click()
        assert p.inner_text('#detail h2')=='Great Sphinx'
        assert p.is_visible('#openLibrary')
        p.click('#parentSite')
        p.get_by_role('tab',name='Finds').click()
        p.wait_for_selector('#artifacts a')
        assert 'JE 10062' in p.inner_text('#artifacts')
        assert p.locator('#artifacts a[href^="https://sketchfab.com/"]').count()==2
        p.locator('#artifacts button',has_text='Khafre’s Valley Temple').click()
        assert p.inner_text('#detail h2')=='Khafre’s Valley Temple'
        p.click('#parentSite')
        p.get_by_role('tab',name='Notebook').click()
        p.click('#addSource')
        p.fill('#linkTitle','<Trial> excavation report')
        p.fill('#linkUrl','javascript:alert(1)')
        p.click('#linkForm button[type=submit]')
        assert p.is_visible('#linkForm')
        p.fill('#linkUrl','https://example.org/research')
        p.click('#linkForm button[type=submit]')
        assert '<Trial>' in p.inner_text('#recentLinks')
        p.click('#openLibrary')
        p.click('[data-kind="My sources"]')
        assert 'excavation report' in p.inner_text('#sourceRows')
        p.click('#sourceRows button')
        p.fill('#linkTitle','Updated excavation report')
        p.click('#linkForm button[type=submit]')
        assert 'Updated excavation report' in p.inner_text('#sourceRows')
        p.click('#libraryAdd')
        p.fill('#linkTitle','Duplicate')
        p.fill('#linkUrl','https://example.org/research')
        p.click('#linkForm button[type=submit]')
        assert 'already' in p.inner_text('#linkForm output')
        p.keyboard.press('Escape')
        p.keyboard.press('Escape')
        p.get_by_role('tab',name='Overview').click()
        p.click('#detail [data-find=carbon]')
        p.locator('#myFinds button',has_text='Inspect samples').last.click()
        p.wait_for_selector('#sourceRows strong')
        assert p.locator('#sourceRows strong').count()==3
        assert 'ETH-0315' in p.inner_text('#sourceRows')
        p.keyboard.press('Escape')
        p.keyboard.press('Escape')
        p.click('#brand')
        assert p.inner_text('#counts')=='200 sites'
        p.fill('#query','Hawara')
        p.click('.row')
        images=p.request.get(URL+'/api/library?site=Hawara&kind=Images').json()['items']
        frames=sum(bool(item.get('frame')) for item in images)
        if frames:
            p.wait_for_selector('#photoStrip img')
            assert p.locator('#photoStrip img').count()==min(frames,3)
        assert p.eval_on_selector('#detail','el=>el.scrollWidth<=el.clientWidth')
        p.get_by_role('tab',name='Notebook').click()
        assert 'excavation report' not in p.inner_text('#recentLinks')
        p.get_by_role('tab',name='Overview').click()
        if frames:
            p.click('#photoStrip button')
        else:
            p.click('#openLibrary')
            p.click('[data-kind=Images]')
            p.wait_for_selector('#sourceRows figcaption:has-text("Video only")')
        p.wait_for_selector('#sourceRows figure')
        assert not any('/media/' in u for u in requests)
        p.reload()
        p.wait_for_selector('.pin:visible')
        p.fill('#query','Giza')
        p.locator('.row',has_text='Giza').first.click()
        p.get_by_role('tab',name='Notebook').click()
        assert 'Updated excavation report' in p.inner_text('#recentLinks')
        p.evaluate('''() => {
          const key='paleoscope.links.Giza'
          const data=JSON.parse(localStorage.getItem(key))
          for(let i=0;i<12;i++)data.push({label:'Paper '+i,url:'https://example.org/'+i,type:'Article',note:''})
          localStorage.setItem(key,JSON.stringify(data))
        }''')
        p.click('#openLibrary')
        p.click('[data-kind="My sources"]')
        assert p.locator('#sourceRows article').count()==12
        p.click('#nextPage')
        assert p.locator('#sourceRows article').count()==1
        p.fill('#sourceQuery','excavation')
        p.wait_for_selector('#sourceRows a:has-text("Updated")')
        assert not any('excavation' in u or 'example.org' in u for u in requests)
        p.click('#sourceRows button')
        p.once('dialog',lambda dialog:dialog.accept())
        p.click('#removeLink')
        assert 'Updated' not in p.inner_text('#sourceRows')
        print(width,'passed')
        p.close()
