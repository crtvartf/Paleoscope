"""Chronology integration checks against the local atlas."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL


def phases_of(p,name):
    """How many dated phases the atlas serves for a site: the rows its chronology can show."""
    return p.evaluate("""async name=>{const d=await (await fetch('/api/atlas')).json()
      return (d.sites||[]).find(s=>s.name===name).phases.length}""",name)


def select(p,name):
    p.fill('#query',name)
    p.locator('.row',has_text=name).first.click()

def check(p,width):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(URL)
    p.wait_for_selector('.pin:visible')
    p.set_default_timeout(4500)
    assert p.locator('.pin.areaMarker[aria-label*="Cádiz"]').count()==1
    select(p,'Yumuktepe')
    p.click('#openHistory')
    assert p.locator('.phaseBar').count()==2
    assert not p.locator('#rangeMode,#periodForm,#era,#chrono').count()
    assert p.is_visible('#historyCurve polyline')
    assert p.locator('#axis span').last.inner_text()=='Today'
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
        assert age>before if direction>0 else age==before==0
        assert p.locator('#axis span').last.inner_text()=='Today'
        # The window widens on the dragged side instead of sliding, so the fitted phases stay on screen.
        track=p.locator('#tracks').bounding_box()
        for bar in p.locator('.phaseBar').all():
            b=bar.bounding_box()
            assert b and b['x']>=track['x']-1 and b['x']+b['width']<=track['x']+track['width']+1,(b,track)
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
    # Counts come from the data, so new research claims do not break the check.
    total=phases_of(p,'Stonehenge')
    assert total>8
    assert 2<p.locator('.phaseBar').count()<=2+total
    assert p.locator('.trackName .expandPhases').count()==2
    assert p.eval_on_selector('#tracks','e=>e.scrollHeight<=e.clientHeight+1')
    p.locator('.expandPhases').first.click()
    # One cap for every site: the first rows, then a button for the rest.
    assert p.locator('.trackText:not(.trackMore)').count()==8
    assert p.inner_text('.trackMore')==f'Show {total-8} more phases'
    p.click('.trackMore')
    assert p.locator('.trackText').count()==total and not p.locator('.trackMore').count()
    p.locator('.expandPhases').first.click()
    p.locator('.expandPhases').first.click()
    assert p.locator('.trackText:not(.trackMore)').count()==8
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
    select(p,'Stonehenge')
    p.click('#match')
    assert p.locator('#chronology .phase:visible').count()==8
    p.click('#chronology .showMore')
    assert p.locator('#chronology .phase:visible').count()==phases_of(p,'Stonehenge') and not p.is_visible('#chronology .showMore')
    p.click('#dating .close')
    p.click('#brand')
    select(p,'Giza')
    closed_width=p.locator('#time').bounding_box()['width']
    p.click('#openHistory')
    assert p.locator('.phaseTrack').count()==1
    assert '17 phases' in p.inner_text('.trackMeta')
    assert abs(p.locator('#historyDock').bounding_box()['width']-closed_width)<1
    p.locator('.phaseBar.combined').first.click()
    assert p.locator('#phaseChoice option').count()>=4
    # The oldest phase in the group leads: Khufu's queens' pyramid G1-a, then the Great Pyramid itself.
    assert "Queen's pyramid G1-a" in p.inner_text('#phaseInfo strong')
    assert 'Great Pyramid' in p.inner_text('#phaseChoice')
    p.select_option('#phaseChoice',p.eval_on_selector('#phaseChoice','s=>[...s.options].find(o=>o.text.startsWith("Great Sphinx")).value'))
    assert 'Great Sphinx' in p.inner_text('#phaseInfo strong')
    p.click('#zoomPhase')
    assert p.locator('#axis span').last.inner_text()=='Today'
    assert p.locator('.phaseTrack').count()==1
    assert p.locator('.phaseBar').count()>=1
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
