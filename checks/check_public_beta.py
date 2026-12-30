"""Build with --feedback. Point PALEOSCOPE_URL at a served static snapshot."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL, wait_until


def check(browser,width):
    page=browser.new_page(viewport=dict(width=width,height=844))
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('console',lambda m: errors.append(m.text) if 'Expected moveto' in m.text else None)
    pending=[]
    page.route('**/assets/relief.jpg',lambda route:pending.append(route))
    page.route('**/assets/terrain/*/*.jpg',lambda route:pending.append(route))
    page.goto(URL+'/#bp=0&country=Peru&feature=masonry&satellite=0',wait_until='domcontentloaded')
    assert page.locator('html[data-public]').count()==1
    page.wait_for_selector('#loading',state='hidden')
    page.wait_for_selector('.pin:visible')
    assert page.inner_text('#regionName')=='Peru' and page.is_visible('#region')
    for _ in range(40):
        if pending:break
        page.wait_for_timeout(50)
    assert pending
    page.evaluate("window.beforeRelief=document.querySelector('#region').toDataURL()")
    page.unroute('**/assets/terrain/*/*.jpg')
    for route in pending:route.continue_()
    wait_until(page,"document.querySelector('#earth').dataset.base==='ready'")
    wait_until(page,"document.querySelector('#region').toDataURL()!==window.beforeRelief",timeout=6000)
    assert page.locator('#dogNearby').evaluate("e=>getComputedStyle(e).display==='none'")
    assert not errors,errors
    page.click('#feedback')
    assert page.locator('#issues :is(a,button:not(.close))').count()==1
    send=page.locator('#sendIssue')
    assert send.is_visible() and send.is_disabled() and send.bounding_box()['height']>=44
    message='Ōmori & Perú? #1 + 50%\nSecond line'
    page.fill('#issueText','   ')
    assert send.is_disabled()
    calls=[]
    def feedback(route):
        calls.append((route.request.method,route.request.post_data_json))
        if len(calls)==1:route.fulfill(status=503,json={'ok':False})
        else:route.fulfill(status=200,json={'ok':True})
    page.route('**/api/feedback',feedback)
    page.fill('#issueText',message)
    send.click()
    page.locator('#issueResult',has_text='try again').wait_for()
    assert page.input_value('#issueText')==message and send.is_enabled()
    send.click()
    page.locator('#issueResult',has_text='Thank you').wait_for()
    assert calls==[('POST',{'message':message})]*2
    assert not page.input_value('#issueText') and send.is_disabled()
    page.keyboard.press('Escape')
    page.unroute('**/assets/relief.jpg')
    page.goto('about:blank')
    page.goto(URL+'/#bp=0&country=Peru&map=-12,-75,2.4&feature=masonry',wait_until='domcontentloaded')
    wait_until(page,"document.querySelector('#position').textContent.includes('75.00°W')")
    assert page.is_hidden('#region')
    assert not errors,errors
    page.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for mode,width in [('--disable-webgl',390),('--enable-unsafe-swiftshader',1360)]:
            browser=pw.chromium.launch(executable_path=BROWSER,args=[mode])
            check(browser,width)
            browser.close()
            print(mode,width,'passed')
