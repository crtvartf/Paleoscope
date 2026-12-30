"""Public build only. Point PALEOSCOPE_URL at a served static snapshot."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL, wait_until


def check(browser,width):
    page=browser.new_page(viewport=dict(width=width,height=844))
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('console',lambda m: errors.append(m.text) if 'Expected moveto' in m.text else None)
    page.add_init_script('''
        Object.defineProperty(navigator,'share',{value:innerWidth<600?async data=>window.sent=data:undefined})
        Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>window.copied=text}})
    ''')
    pending=[]
    page.route('**/assets/relief.jpg',lambda route:pending.append(route))
    page.goto(URL+'/#bp=0&country=Peru&feature=masonry&satellite=0',wait_until='domcontentloaded')
    assert page.locator('html[data-public]').count()==1
    page.wait_for_selector('#loading',state='hidden')
    page.wait_for_selector('.pin:visible')
    assert page.inner_text('#regionName')=='Peru' and page.is_visible('#region')
    assert pending
    page.evaluate("window.beforeRelief=document.querySelector('#region').toDataURL()")
    pending[0].continue_()
    wait_until(page,"performance.getEntriesByType('resource').some(r=>r.name.endsWith('relief.jpg'))")
    wait_until(page,"document.querySelector('#region').toDataURL()!==window.beforeRelief",timeout=6000)
    assert page.locator('#dogNearby').evaluate("e=>getComputedStyle(e).display==='none'")
    assert not errors,errors
    page.click('#feedback')
    page.fill('#issueText','Test feedback only')
    if width<600:
        page.click('#shareIssue')
        assert page.evaluate('window.sent.text')=='Test feedback only'
    else:
        assert page.is_hidden('#shareIssue')
    page.click('#copyIssue')
    assert page.evaluate('window.copied')=='Test feedback only'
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
