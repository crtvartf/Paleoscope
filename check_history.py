"""Chronology integration checks against the local atlas."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL

def select(p,name):
    p.fill('#query',name)
    p.locator('.row',has_text=name).first.click()

def period(p,old,young):
    p.fill('#older',str(old))
    p.fill('#younger',str(young))
    p.click('#applyPeriod')

def check(p,width):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(URL)
    p.wait_for_selector('.pin:visible')
    p.set_default_timeout(4500)
    select(p,'Yumuktepe')
    p.click('#openHistory')
    assert p.locator('.phaseBar').count()==2
    p.select_option('#compareSite','Stonehenge')
    assert p.locator('.phaseBar').count()==4
    assert p.locator('.trackName .expandPhases').count()==2
    assert p.eval_on_selector('#tracks','e=>e.scrollHeight<=e.clientHeight+1')
    p.locator('.expandPhases').first.click()
    assert p.locator('.trackText').count()==2
    p.locator('.expandPhases').first.click()
    p.click('#era')
    assert 'BCE' in p.inner_text('#axis')
    p.click('#era')
    p.locator('.phaseBar').first.click()
    assert p.is_visible('#phaseInfo a')
    p.click('#phaseInfo button')
    p.click('#zoomHistory')
    p.click('#fitHistory')
    period(p,8000,7100)
    assert p.locator('.pin[aria-label=Yumuktepe]').count()==0
    period(p,7000,6900)
    assert p.locator('.pin[aria-label=Yumuktepe]').count()==1
    assert '6,200' in p.text_content('#results')
    assert p.eval_on_selector('#historyDock','e=>e.scrollWidth<=e.clientWidth+1')
    p.click('#clearPeriod')
    p.click('#closeHistory')
    p.click('#brand')
    select(p,'Karain Cave')
    p.click('#openHistory')
    assert p.is_visible('.phaseBar')
    p.click('.phaseBar')
    assert 'calcite' in p.inner_text('#phaseInfo').lower()
    assert p.input_value('#sea')=='0'
    p.click('#closeHistory')
    p.click('#brand')
    if width<740:p.click('#fold')
    p.click('#chrono summary')
    p.uncheck('#includeProposals')
    p.click('#showHistory')
    period(p,12100,11900)
    assert not p.locator('.pin[aria-label=Giza]').count()
    p.click('#brand')
    assert p.locator('.pin[aria-label=Giza]').count()==1
    assert not errors,errors
    print(width,'history passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
        for width in (1380,390):
            p=browser.new_page(viewport={'width':width,'height':845})
            check(p,width)
            p.close()
