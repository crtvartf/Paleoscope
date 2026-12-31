"""Verify site markers, glyph citations and research selection against the running atlas."""
from playwright.sync_api import sync_playwright
from browser_checks import URL,BROWSER

names="""Aşıklı Höyük|Çayönü Tepesi|Nevalı Çori|Boncuklu Höyük|Boncuklu Tarla|Körtik Tepe|Hallan Çemi|Karain Cave|Üçağızlı Cave|Hacılar Höyük|Çukuriçi Höyük|Ulucak Höyük|Barcın Höyük|Aktopraklık Höyük|Arslantepe|Kültepe|Alaca Höyük|Troy|Beycesultan|Yumuktepe""".split('|')

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    for width in [1380,390]:
        p=browser.new_page(viewport={'width':width,'height':845})
        errors=[]
        p.on('pageerror',lambda exc:errors.append(str(exc)))
        p.set_default_timeout(7500)
        p.goto(URL)
        p.wait_for_selector('.pin:visible')
        catalogue={s['name']:s for s in p.request.get(URL+'/api/atlas').json()['sites']}
        p.fill('#query','Turkey')
        matches=p.locator('.row span').evaluate_all("spans=>spans.map(s=>s.firstChild.textContent)")
        assert {name for name,s in catalogue.items() if s['country']=='Türkiye'}<=set(matches)
        count=0
        for name in names:
            s=catalogue[name]
            expected={k for row in s['evidence'] for k in row['keys']}
            p.fill('#query',name)
            rows=p.locator('.row')
            i=rows.evaluate_all("(rows,name)=>rows.findIndex(x=>x.querySelector('span').firstChild.textContent===name)",name)
            assert i>=0,name
            rows.nth(i).click()
            assert p.inner_text('#detail h2')==name
            p.wait_for_selector('.pin.chosen.engraved:visible')
            assert p.get_attribute('.pin.chosen','aria-label')==name
            buttons=p.locator('#detail .siteGlyphs [data-find]')
            keys=buttons.evaluate_all("""list=>list.filter(el=>el.querySelector('svg path')?.getAttribute('d')?.startsWith('M')
                &&el.ariaLabel&&el.ariaLabel!=='undefined').map(el=>el.dataset.find)""")
            assert set(keys)==expected and len(keys)==len(expected),(name,keys,expected)
            for k in keys:
                p.click(f'#detail [data-find="{k}"]')
                links=p.locator('#myFinds a').evaluate_all("list=>list.map(x=>x.getAttribute('href'))")
                expected_urls=[r['url'] for r in s['evidence'] if k in r['keys']]
                assert set(p.evaluate('urls=>urls.map(u=>new URL(u).href)',expected_urls))<=set(links),(name,k,links)
                p.keyboard.press('Escape')
            count+=len(keys)
        assert not p.locator('#openAI').count()
        p.click('#countries > summary')
        p.click('#areasTab')
        p.click('#areaNearby')
        p.wait_for_selector('#aiSignIn')
        assert not p.locator('#aiSite').count() and p.is_visible('#layers')
        assert not errors,errors
        print(width,len(names),'sites',count,'cited glyphs')
        p.close()
