"""Site card, personal observations and nested landmarks in the running atlas."""
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER, wait_until

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    for width in [1320,390]:
        p=browser.new_page(viewport={'width':width,'height':845})
        p.set_default_timeout(6000)
        p.goto(URL)
        p.wait_for_selector('.pin:visible')
        p.fill('#query','Göbekli Tepe')
        p.click('.row')
        wait_until(p,"""()=>{const imgs=[...document.querySelectorAll('#photoStrip img')];return imgs.length===3 && imgs.every(i=>i.naturalWidth)}""")
        assert 'Monument building' not in p.inner_text('#detail')
        for label in ['Human remains','Notable chemicals','Sculpture or figurine']:
            assert p.is_visible(f'#detail [aria-label="{label}"]'),label
        p.click('#detail [aria-label="Notable chemicals"]')
        assert 'dainst.org' in p.locator('#myFinds a').first.get_attribute('href')
        p.click('#finds .close')
        p.hover('#detail [aria-label="Human remains"]')
        tips=p.locator('#detail [role=tooltip]:visible')
        assert tips.all_text_contents()==['Human remains'],tips.all_text_contents()
        p.mouse.move(0,0)
        assert not tips.count()
        p.click('#detail [aria-label="Notable chemicals"]')
        p.keyboard.press('Escape')
        p.mouse.move(0,0)
        assert not tips.count()
        p.keyboard.press('Tab')
        assert tips.count()==1
        p.click('#addFind')
        p.select_option('#findType','ceramic')
        p.fill('#findNote','Test sherd <personal>')
        p.click('#findForm button[type=submit]')
        assert p.is_visible('#findForm')
        p.fill('#findSource','javascript:alert(1)')
        p.click('#findForm button[type=submit]')
        assert p.is_visible('#findForm')
        p.fill('#findSource','https://example.org/first')
        p.click('#findForm button[type=submit]')
        p.wait_for_selector('#detail [aria-label=Ceramics]')
        p.click('#detail [aria-label=Ceramics]')
        p.fill('#findNote','Second observation')
        p.fill('#findSource','https://example.org/first')
        p.click('#findForm button[type=submit]')
        assert 'Already cited' in p.eval_on_selector('#findSource','el=>el.validationMessage')
        p.fill('#findSource','https://example.org/second')
        p.click('#findForm button[type=submit]')
        p.reload()
        p.wait_for_selector('.pin:visible')
        p.fill('#query','Test sherd')
        p.click('.row')
        p.click('#detail [aria-label=Ceramics]')
        assert p.locator('#myFinds a').count()==2
        p.get_by_role('button',name='Retract',exact=True).last.click()
        p.click('#detail [aria-label=Ceramics]')
        assert p.locator('#myFinds .retracted').count()==1
        p.get_by_role('button',name='Retract',exact=True).click()
        assert not p.is_visible('#detail [aria-label=Ceramics]')
        p.fill('#query','Göbekli Tepe')
        p.click('.row')
        p.click('#addFind')
        p.get_by_role('button',name='Restore',exact=True).first.click()
        assert p.is_visible('#detail [aria-label=Ceramics]')
        p.evaluate('''localStorage.setItem("paleoscope.finds.v1",JSON.stringify({
          "Göbekli Tepe":[{key:"waste",note:"Legacy draft",url:""}]}))''')
        p.reload()
        p.wait_for_selector('.pin:visible')
        p.fill('#query','Göbekli Tepe')
        p.click('.row')
        assert not p.is_visible('#detail [data-find=midden]')
        p.click('#addFind')
        p.click('#myFinds button')
        assert p.input_value('#findType')=='midden'
        assert p.input_value('#findNote')=='Legacy draft'
        p.fill('#findSource','https://example.org/repaired')
        p.click('#findForm button[type=submit]')
        assert p.is_visible('#detail [data-find=midden]')
        p.fill('#query','Osiris Shaft')
        p.click('.row')
        assert p.inner_text('#detail h2')=='Giza'
        assert p.locator('#detail [data-find=pyramid]').count()==1
        p.click('#detail [data-find=megablock]',timeout=1500)
        assert p.locator('#myFinds article').count()>=5
        assert 'Upper Temple' in p.text_content('#myFinds')
        p.click('#finds .close')
        assert not p.is_visible('.pin[aria-label="Great Sphinx"]')
        p.get_by_role('tab',name='Monuments').click()
        p.click('#explorePlaces')
        p.wait_for_selector('.pin[aria-label="Great Sphinx"]:visible')
        assert p.locator('.pin:visible').count()==7
        assert p.locator('.pin.landmark span:visible').count()==7
        for pin in p.locator('.pin:visible').all():
            pin.click(trial=True,timeout=1600)
        p.click('.pin[aria-label="Osiris Shaft"]')
        assert 'causeway' in p.inner_text('#detail')
        p.click('#addFind')
        p.select_option('#findType','jewel')
        p.fill('#findNote','Personal shaft test')
        p.fill('#findSource','https://example.org/shaft')
        p.click('#findForm button[type=submit]')
        p.wait_for_selector('#detail [aria-label=Jewelry]')
        p.click('#parentSite')
        p.click('#detail [aria-label=Jewelry]')
        assert 'Osiris Shaft' in p.text_content('#myFinds')
        assert p.get_attribute('#myFinds a','href')=='https://example.org/shaft'
        p.click('#finds .close')
        assert p.inner_text('#detail h2')=='Giza'
        p.click('#detail .close')
        for _ in range(6):
            p.click('#minus')
        p.wait_for_selector('.pin[aria-label=Giza]:visible')
        assert p.locator('.pin:visible').count()==1
        print(width,'passed')
        p.close()
    browser.close()
