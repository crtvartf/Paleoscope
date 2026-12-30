"""Serve a --fast-start build at PALEOSCOPE_URL. No external tile services required."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL, wait_until


def check(browser,width):
    page=browser.new_page(viewport=dict(width=width,height=844))
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.route('https://**',lambda r:r.continue_() if r.request.url.startswith(URL+'/') else r.abort())
    pending=[]
    page.route('**/assets/terrain/*/*.jpg',lambda r:pending.append(r))
    page.goto(URL,wait_until='domcontentloaded')
    page.wait_for_selector('.pin:visible')
    assert page.locator('meta[name=terrain]').count()
    page.fill('#query','Giza')
    page.locator('.row',has_text='Giza').first.wait_for()
    page.fill('#query','')
    page.keyboard.press('Escape')
    for _ in range(40):
        if pending:break
        page.wait_for_timeout(50)
    assert pending
    page.unroute('**/assets/terrain/*/*.jpg')
    for route in pending:route.continue_()
    ready="document.querySelector('#earth').dataset.base==='ready'"
    wait_until(page,ready,timeout=12000)
    resources=page.evaluate("performance.getEntriesByType('resource').map(e=>e.name)")
    assert not any(u.endswith(('relief.jpg','countries.json')) for u in resources)
    assert sum(u.endswith('atlas.json') for u in resources)==1
    assert sum(u.endswith('borders.json') for u in resources)==1
    count=sum('/terrain/' in u and u.endswith('.jpg') for u in resources)
    assert 0<count<(32 if width<600 else 50),count
    assert not any(u.endswith('calibration.json') for u in resources)
    page.focus('#sea')
    wait_until(page,"performance.getEntriesByType('resource').some(e=>e.name.endsWith('calibration.json'))")
    print(width,count,'opening tiles')
    for lat,lon in [(84,179),(-62,-179),(36,23)]:
        page.evaluate("async ([a,b])=>(await import('./globe.js?v=2')).move(a,b,1)",[lat,lon])
        page.wait_for_timeout(900)
        wait_until(page,ready,timeout=12000)
    tiles=page.evaluate("performance.getEntriesByType('resource').map(e=>e.name).filter(u=>u.includes('/terrain/')&&u.endsWith('.jpg'))")
    assert len(tiles)>count and len(set(tiles))==len(tiles)
    assert not errors,errors
    page.close()


def shared(browser):
    page=browser.new_page()
    requested=[]
    page.on('request',lambda r:requested.append(r.url) if r.url.endswith('.jpg') else None)
    page.goto(URL+'/#bp=0&map=-12,-75,2.4',wait_until='domcontentloaded')
    page.wait_for_selector('.pin:visible')
    wait_until(page,"document.querySelector('#earth').dataset.base==='ready'")
    # The first tile should cover Peru, even on a slow renderer.
    assert requested[0].endswith('/4-4.jpg'),requested
    page.close()


def stalled(browser):
    page=browser.new_page()
    pending=[]
    page.route('**/assets/terrain/*/*.jpg',lambda r:pending.append(r))
    page.goto(URL,wait_until='domcontentloaded')
    page.wait_for_selector('.pin:visible')
    wait_until(page,"document.querySelector('#earth').dataset.base==='fallback'",timeout=22000)
    assert pending
    for route in pending:route.abort()
    page.close()


def fallback(browser):
    page=browser.new_page()
    page.route('**/assets/terrain/**',lambda r:r.abort())
    page.goto(URL+'/#bp=0&country=Peru&satellite=0',wait_until='domcontentloaded')
    page.wait_for_selector('#region:visible')
    page.wait_for_selector('.pin:visible')
    wait_until(page,"document.querySelector('#earth').dataset.base==='fallback'",timeout=10000)
    assert page.inner_text('#regionName')=='Peru'
    page.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for mode,width in [('--disable-webgl',390),('--enable-unsafe-swiftshader',1440)]:
            browser=pw.chromium.launch(executable_path=BROWSER,args=[mode])
            check(browser,width)
            shared(browser)
            fallback(browser)
            if width==390:stalled(browser)
            browser.close()
            print(mode,'passed')
