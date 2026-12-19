"""Check the visual feature key and its shared map and index filters."""
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--enable-unsafe-swiftshader'])
    for width in [1440,390]:
        p=browser.new_page(viewport={'width':width,'height':844})
        p.goto(URL)
        p.wait_for_selector('.pin:visible')
        p.set_default_timeout(3500)
        assert p.evaluate("""async()=>{
          const {tags}=await import('./glyphs.js')
          const data=await (await fetch('/api/atlas')).json()
          return data.sites.every(site=>tags(site).length>0)
        }""")
        if not p.is_visible('#featurePicker'):p.click('#fold')
        p.click('#featurePicker')
        assert p.locator('#guide [data-glyph]').count()>=38
        assert p.get_attribute('#anyFeature','aria-pressed')=='true'
        assert not p.locator('#unused,#guide .legend').count()
        colors=p.locator('#glyphList section').evaluate_all('''sections=>sections.map(section=>
          getComputedStyle(section.querySelector('svg')).color)''')
        assert len(set(colors))==len(colors)==7
        assert p.locator('section:has([data-glyph=tool]) [data-glyph=carbon]').count()==1
        p.click('#guide [data-glyph="submerged"]')
        assert p.inner_text('#counts')=='2 sites'
        p.click('#showEvidence')
        assert p.locator('#featureSources a').count()==2
        assert 'Atlit Yam' in p.inner_text('#featureSources')
        p.keyboard.press('Escape')
        p.click('#doneFeatures')
        p.click('[data-tab="index"]')
        assert p.locator('.row').count()==2
        p.locator('.row',has_text='Atlit Yam').click()
        symbol=p.locator('#detail [aria-label="Submerged site"]')
        assert symbol.is_visible()
        symbol.hover()
        assert p.is_visible('#detail .siteGlyphs [role=tooltip]')
        p.click('#openLibrary')
        p.wait_for_selector('#library a')
        assert p.evaluate("document.querySelector('#library').scrollWidth<=document.querySelector('#library').clientWidth")
        p.keyboard.press('Escape')
        assert p.is_visible('#detail')
        p.get_by_role('tab',name='Notebook').click()
        p.fill('.personalNote textarea','Compare / 8k')
        p.reload()
        p.wait_for_selector('.pin:visible')
        p.fill('#query','Atlit Yam')
        p.click('.row')
        assert p.input_value('.personalNote textarea')=='Compare / 8k'
        p.click('#brand')
        if width<740:p.click('#fold')
        p.click('#featurePicker')
        p.fill('#glyphQuery','circle')
        assert p.locator('#guide [data-glyph]:visible').count()==1
        p.click('[data-glyph="circle"]')
        assert p.inner_text('#counts')=='4 sites'
        p.fill('#glyphQuery','standing')
        p.click('[data-glyph="menhir"]')
        assert int(p.inner_text('#counts').split()[0])>4
        p.click('#allFeatures')
        assert p.inner_text('#counts')=='2 sites'
        p.fill('#glyphQuery','submerged')
        p.click('[data-glyph="submerged"]')
        assert p.inner_text('#counts')=='0 sites'
        p.click('#chosenFeatures [data-remove="menhir"]')
        p.click('#anyFeature')
        assert p.inner_text('#counts')=='6 sites'
        p.click('#doneFeatures')
        p.click('#clearGlyph')
        assert p.inner_text('#counts')=='46 sites'
        p.fill('#query','Turkey')
        if not p.is_visible('#featurePicker'):p.click('#fold')
        p.click('#featurePicker')
        assert p.is_enabled('[data-glyph=pyramid]')
        assert p.inner_text('[data-glyph=pyramid] small')=='2'
        p.click('[data-glyph="under"]')
        assert p.locator('.row').count()==3
        p.click('#clearFeatures')
        assert p.locator('.row').count()==8
        p.click('#viewAll')
        assert p.inner_text('#counts')=='46 sites'
        assert p.input_value('#query')==''
        assert not p.locator('#scope,#key').count()
        assert p.evaluate('document.body.scrollWidth<=innerWidth')
        print(width,'passed')
