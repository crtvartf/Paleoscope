"""Chronology integration checks against the local atlas."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL

def select(p,name):
    p.fill('#query',name)
    p.locator('.row',has_text=name).first.click()

def check(p,width):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(URL)
    p.wait_for_selector('.pin:visible')
    p.set_default_timeout(4500)
    select(p,'Yumuktepe')
    p.click('#openHistory')
    assert p.locator('.phaseBar').count()==2
    assert not p.locator('#rangeMode,#periodForm,#era,#chrono').count()
    assert p.is_visible('#historyCurve polyline')
    fitted=p.inner_text('#axis')
    slider=p.locator('#earthCursor')
    rail=p.locator('#earthRail').bounding_box()
    for edge,limit,direction in [(0,'max',1),(1,'min',-1)]:
        before=int(slider.get_attribute(limit))
        y=rail['y']+rail['height']/2
        p.mouse.move(rail['x']+rail['width']/2,y)
        p.mouse.down()
        p.mouse.move(rail['x']+rail['width']*edge-direction*25,y,steps=4)
        p.wait_for_timeout(450)
        p.mouse.up()
        age=int(p.input_value('#sea'))
        assert (age-before)*direction>0,(age,before)
        p.wait_for_timeout(150)
        assert int(p.input_value('#sea'))==age
        p.click('#fitHistory')
    assert not p.locator('#zoomHistoryIn,#zoomHistoryOut').count()
    p.click('#fitHistory')
    assert p.inner_text('#axis')==fitted
    dock=p.locator('#historyDock').bounding_box()
    if width==1380:
        assert abs(dock['x']+dock['width']/2-width/2)<65
        assert dock['x']+dock['width']<p.locator('#detail').bounding_box()['x']
    if width>2000:
        assert abs(2*dock['x']+dock['width']-width)<3
        assert dock['height']<210 and 820<dock['width']<950
    assert p.locator('#axis').bounding_box()['width']==p.locator('#historyCurve').bounding_box()['width']
    p.fill('#compareSite','stoneh')
    assert p.locator('#compareResults button').count()==1
    p.press('#compareSite','Enter')
    assert p.locator('.phaseBar').count()==4
    assert p.locator('.trackName .expandPhases').count()==2
    assert p.eval_on_selector('#tracks','e=>e.scrollHeight<=e.clientHeight+1')
    p.locator('.expandPhases').first.click()
    assert p.locator('.trackText').count()==2
    p.locator('.expandPhases').first.click()
    assert 'BP' in p.inner_text('#axis')
    p.locator('.phaseBar').first.click()
    assert p.is_visible('#phaseInfo a')
    dock=p.locator('#historyDock').bounding_box()
    info=p.locator('#phaseInfo').bounding_box()
    p.hover('#closeHistory')
    assert p.eval_on_selector('#closeHistory',"e=>getComputedStyle(e).backgroundColor.startsWith('rgb(')")
    assert abs(info['y']+info['height']-dock['y'])<=2
    assert abs(info['x']+info['width']-dock['x']-dock['width'])<=2
    p.click('#phaseInfo button')
    p.fill('#compareSite','karahan')
    p.locator('#compareResults button').first.click()
    assert p.locator('.phaseBar.instant').count()>=1
    assert p.locator('.phaseBar:not(.instant)').count()>=1
    p.fill('#compareSite','Gobekli')
    p.press('#compareSite','Enter')
    assert 'Göbekli Tepe' in p.inner_text('#tracks')
    assert p.eval_on_selector('#historyDock','e=>e.scrollWidth<=e.clientWidth+1')
    p.click('#closeHistory')
    p.click('#brand')
    select(p,'Giza')
    closed_width=p.locator('#time').bounding_box()['width']
    p.click('#openHistory')
    assert p.locator('.phaseTrack').count()==1
    assert '11 phases' in p.inner_text('.trackMeta')
    assert abs(p.locator('#historyDock').bounding_box()['width']-closed_width)<1
    p.locator('.phaseBar.combined').first.click()
    assert p.locator('#phaseChoice option').count()>=4
    assert 'Great Pyramid' in p.inner_text('#phaseInfo strong')
    p.select_option('#phaseChoice','1')
    assert 'Great Sphinx' in p.inner_text('#phaseInfo strong')
    p.click('#zoomPhase')
    assert p.locator('.phaseTrack').count()==1
    assert p.locator('.phaseBar').count()>=2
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
    assert not errors,errors
    print(width,'history passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
        for width in (2400,1380,390):
            p=browser.new_page(viewport={'width':width,'height':845})
            check(p,width)
            p.close()
