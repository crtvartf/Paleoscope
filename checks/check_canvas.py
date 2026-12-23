"""Direct manipulation on the claims board, using a fresh browser profile."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL
from check_history import select

def middle(locator):
    box=locator.bounding_box()
    return box['x']+box['width']/2,box['y']+box['height']/2

def drag(p,origin,dest,cancel=False):
    p.mouse.move(*middle(origin))
    p.mouse.down()
    p.mouse.move(*dest,steps=8)
    if cancel:p.dispatch_event('#surface','pointercancel',{'pointerId':1})
    p.mouse.up()

def check(p,mobile):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(URL)
    p.wait_for_selector('.pin:visible')
    p.set_default_timeout(6000)
    select(p,'Göbekli Tepe')
    p.click('#openBoard')
    p.click('#largerBoard')
    if mobile:p.click('#toggleClaims')
    p.fill('#claimSearch','boar')
    glyph=p.locator('#claimList .claimGlyph[title="Sculpture or figurine"]')
    glyph.scroll_into_view_if_needed()
    cards=p.locator('.paper')
    if mobile:
        cdp=p.context.new_cdp_session(p)
        x,y=middle(glyph)
        for event,points in [('touchStart',[(x,y)]),('touchMove',[(x-28,y+20)]),
                             ('touchMove',[(65,405)]),('touchEnd',[])]:
            cdp.send('Input.dispatchTouchEvent',{'type':event,'touchPoints':[{'x':a,'y':b} for a,b in points]})
        p.wait_for_selector('.paper')
        assert p.is_hidden('#claimShelf')
    else:
        drag(p,glyph,(120,260))
        assert cards.count()==1
        drag(p,glyph,(162,312))
        assert cards.count()==1
        x,y=middle(cards.first.locator('.claimGlyph'))
        assert abs(x-162)<6 and abs(y-312)<6
        p.fill('#claimSearch','Flint tools')
        drag(p,p.locator('#claimList .claimGlyph').first,(620,250))
        assert cards.count()==2
        a,b=cards.first.locator('.port'),cards.last.locator('.port')
        edges=p.locator('#edges path')
        drag(p,a,middle(b),True)
        drag(p,a,middle(cards.first))
        assert edges.count()==0
        drag(p,a,middle(b))
        drag(p,b,middle(a))
        assert edges.count()==1
        p.dblclick('#surface',position={'x':430,'y':550})
        p.fill('#noteInput','One line')
        p.keyboard.press('Shift+Enter')
        p.keyboard.type('Two lines')
        p.keyboard.press('Enter')
        note=p.locator('.writing')
        assert note.inner_text()=='One line\nTwo lines'
        note.click()
        drag(p,note.locator('.port'),middle(cards.first))
        assert edges.count()==2
        p.mouse.move(20,300)
        cards.first.hover()
        assert 'Sculpture or figurine' in p.inner_text('#claimPreview h3')
        p.mouse.move(20,300)
        assert not p.is_visible('#claimPreview')
        cards.first.click()
        note.click(modifiers=['Shift'])
        assert p.locator('.paper.picked').count()==2
        p.keyboard.press('Delete')
        assert edges.count()==0 and cards.count()==1
        p.click('#undoBoard')
        assert edges.count()==2 and cards.count()==3
    assert cards.first.locator('.claimGlyph').get_attribute('aria-label')=='Sculpture or figurine'
    p.click('#newClaim')
    p.select_option('#claimSymbol','column')
    p.fill('#claimText','A personal observation')
    p.click('#saveClaim')
    p.click('#leaveBoard')
    p.click('#openBoard')
    assert cards.last.locator('.claimGlyph').get_attribute('aria-label')=='Columns'
    assert not errors,errors
    print('Touch' if mobile else 'Mouse','canvas passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
        for mobile in (False,True):
            page=browser.new_page(viewport={'width':390 if mobile else 1440,'height':845},has_touch=mobile)
            check(page,mobile)
            page.close()
