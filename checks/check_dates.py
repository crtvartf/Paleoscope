"""Browser checks for chronology controls against the local atlas."""
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER, wait_until


def cutoff(page, age):
    page.check('#limitAge')
    page.locator('#sea').evaluate("""(el,value)=>{
        el.value=value
        el.dispatchEvent(new Event('input'))
    }""",age)


def check(page):
    page.on('pageerror',lambda error:print(error))
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    page.set_default_timeout(8000)
    page.fill('#query','UnchartedX')
    page.click('.row')
    assert page.inner_text('#detail h2')=='Hawara'
    page.wait_for_selector('#detail h2')
    page.click('#openLibrary')
    page.click('[data-kind=Images]')
    page.wait_for_selector('#library figure')
    assert page.locator('#library figure').count()==6
    page.fill('#sourceQuery','exposed courses')
    wait_until(page,"document.querySelector('#sourceStatus').textContent==='1–1 of 1'")
    assert page.locator('#library figure').count()==1
    page.click('[data-kind=Videos]')
    page.click('.video summary')
    assert 'Unverified claim' in page.inner_text('.video details')
    assert page.locator('.video details a').last.get_attribute('href').endswith('xwK3XIxTvzU&t=6438s')
    page.keyboard.press('Escape')
    page.click('#brand')
    page.fill('#query','Tas Tepeler')
    assert page.locator('.row').count()==4
    page.fill('#query','Turkey')
    assert not page.is_checked('#limitAge')
    assert page.locator('.row').count()==48
    page.click('#featurePicker')
    page.click('[data-glyph=under]')
    page.click('#doneFeatures')
    assert page.locator('.row').count()==3
    assert page.inner_text('#results').count('Undated')==2
    page.locator('.row',has_text='Kaymaklı').click()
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
    assert page.inner_text('#counts')=='13 sites'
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
    assert 'Disputed proposal' in page.text_content('#match')
    page.click('#match')
    assert page.locator('.phase').count()==11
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
    assert 'Range overlaps' in page.inner_text('#results')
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
    assert 'Range overlaps' in page.inner_text('#results')
    print('Chronology passed')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--enable-unsafe-swiftshader'])
        check(browser.new_page(viewport={'width':1280,'height':800}))
        browser.close()
