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
          return data.sites.every(site=>site.researchOnly||tags(site).length>0)
        }""")
        p.click('#featurePicker')
        assert p.locator('#guide [data-glyph]').count()>=38
        assert p.get_attribute('#anyFeature','aria-pressed')=='true'
        assert not p.locator('#unused,#guide .legend').count()
        colors=p.locator('#glyphList section').evaluate_all('''sections=>sections.map(section=>
          getComputedStyle(section.querySelector('svg')).color)''')
        assert len(set(colors))==len(colors)==7
        assert p.locator('section:has([data-glyph=tool]) [data-glyph=carbon]').count()==1
        assert not p.locator('[data-glyph=wedge], #findType option[value=wedge]').count()
        assert 'Circular cuts' in p.inner_text('[data-glyph=arcsaw]')
        assert p.locator('section:has([data-glyph=tpillar]) [data-glyph=column]').count()==1
        p.fill('#glyphQuery','columns')
        assert p.locator('[data-glyph=column] svg[fill=none] path').count()==1
        assert p.locator('[data-glyph=hole] svg[fill-rule=evenodd] path').count()==1
        assert not p.locator('[data-glyph=waste], #findType option[value=waste]').count()
        p.click('[data-glyph=column]')
        p.click('#showEvidence')
        sources=p.inner_text('#featureSources')
        assert 'Giza · Khafre’s Valley Temple' in sources and 'Dholavira' in sources
        assert 'Göbekli Tepe' not in sources
        p.keyboard.press('Escape')
        p.click('#clearFeatures')
        p.click('#guide [data-glyph="submerged"]')
        # Atlit Yam, Bouldnor Cliff, Doggerland, Yonaguni, two Anatolian sites drowned by dam reservoirs, flooded chambers
        # under a Nubian pyramid and stone remains on the seabed off an Indian shore.
        assert p.inner_text('#counts')=='8 sites'
        p.click('#showEvidence')
        assert p.locator('#featureSources a').count()==20
        assert 'Atlit Yam' in p.inner_text('#featureSources')
        p.keyboard.press('Escape')
        p.click('#doneFeatures')
        p.fill('#query','Atlit Yam')
        assert p.locator('.row').count()==1
        p.locator('.row',has_text='Atlit Yam').click()
        symbol=p.locator('#detail [aria-label="Submerged site"]')
        assert symbol.is_visible()
        # The card's photo gallery arrives just after it opens; hover once it is in place.
        p.wait_for_selector('#photoStrip img',timeout=6000)
        symbol.hover()
        p.wait_for_selector('#detail .siteGlyphs [role=tooltip]',state='visible',timeout=2000)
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
        p.click('#featurePicker')
        p.fill('#glyphQuery','circle')
        assert p.locator('#guide [data-glyph]:visible').count()==1
        p.click('[data-glyph="circle"]')
        assert p.inner_text('#counts')=='30 sites'
        p.fill('#glyphQuery','standing')
        p.click('[data-glyph="menhir"]')
        assert int(p.inner_text('#counts').split()[0])>16
        p.click('#allFeatures')
        assert p.inner_text('#counts')=='21 sites'
        p.fill('#glyphQuery','submerged')
        p.click('[data-glyph="submerged"]')
        assert p.inner_text('#counts')=='0 sites'
        p.click('#chosenFeatures [data-remove="menhir"]')
        p.click('#anyFeature')
        assert p.inner_text('#counts')=='38 sites',p.inner_text('#counts')
        p.click('#doneFeatures')
        p.click('#clearGlyph')
        assert p.inner_text('#counts')=='430 sites'
        p.fill('#query','Turkey')
        p.click('#featurePicker')
        assert p.is_enabled('[data-glyph=pyramid]')
        assert p.inner_text('[data-glyph=pyramid] small')=='60',p.inner_text('[data-glyph=pyramid] small')
        p.click('[data-glyph="under"]')
        assert p.locator('.row').count()==30
        p.click('#clearFeatures')
        assert p.locator('.row').count()==85
        p.click('#viewAll')
        assert p.inner_text('#counts')=='430 sites'
        assert p.input_value('#query')==''
        assert not p.locator('#scope,#key').count()
        assert p.evaluate('document.body.scrollWidth<=innerWidth')
        print(width,'passed')
