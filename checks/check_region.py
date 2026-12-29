"""Browser regression check for country selection and on-demand tile loading."""
from base64 import b64decode
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER, wait_until


def check(page):
    requests = []
    page.on('request',lambda r: requests.append(r.url))
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    assert not any('earth.jpg' in url or 'eox.at/' in url for url in requests)
    assert page.locator('.pin:visible').first.evaluate("""pin=>!pin.dispatchEvent(
        new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:0}))""")
    page.mouse.click(575,540)
    assert page.inner_text('#regionName')=='Libya'
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Portugal')
    page.wait_for_selector('#region:not([hidden])')
    wait_until(page,"document.querySelector('#tiles').dataset.state==='ready'")
    def levels():
        return [int(url.split('/')[-3]) for url in requests if 'WGS84/' in url]
    initial=max(levels())
    for _ in range(4):
        page.click('#plus')
    wait_until(page,"document.querySelector('#tiles').dataset.state==='ready'")
    assert max(levels())>initial
    page.click('#display summary')
    page.check('#relief')
    count=len(levels())
    page.click('#plus')
    page.wait_for_timeout(500)
    assert len(levels())==count
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Russia')
    assert page.evaluate("""async()=>{
        const {project}=await import('./region.js?v=2')
        const [x,y]=project(60,90),[east,south]=project(59,91)
        return (east-x)/(south-y)>.7 && project(66,-170)[0]<innerWidth
    }""")
    # A successful but blank response must leave the relief visible.
    blank=page.evaluate("""()=>{
        const c=document.createElement('canvas'),ctx=c.getContext('2d')
        ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height)
        return c.toDataURL().split(',')[1]
    }""")
    page.route('https://tiles.maps.eox.at/**',lambda route:route.fulfill(
        content_type='image/png',headers={'Access-Control-Allow-Origin':'*'},body=b64decode(blank)))
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Saudi Arabia')
    page.check('#satellite')
    wait_until(page,"document.querySelector('#tiles').dataset.state==='error'",timeout=5000)
    page.check('#relief')
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Egypt')
    page.mouse.move(640,420)
    assert page.inner_text('#sample')=='Egypt'
    page.wait_for_selector('#sample',state='hidden',timeout=4000)
    page.mouse.move(650,430)
    assert not page.is_visible('#sample')
    def hover_country(lon):
        page.evaluate("""async lon=>{
          const {project}=await import('./region.js?v=2')
          const earth=document.querySelector('#earth')
          const [x,y]=project(26,lon)
          earth.dispatchEvent(new PointerEvent('pointermove',{clientX:x,clientY:y+earth.getBoundingClientRect().top}))
        }""",lon)
    hover_country(24)
    assert page.is_visible('#sample') and page.inner_text('#sample')=='Libya'
    hover_country(29)
    assert page.is_visible('#sample') and page.inner_text('#sample')=='Egypt'
    page.mouse.wheel(0,-120)
    page.wait_for_timeout(300)
    assert not page.is_visible('#sample')
    pin=page.locator('.pin[aria-label=Giza]:visible,.cluster[title*="Giza"]:visible')
    pin.hover(timeout=3000)
    def span():
        return page.evaluate("""async()=>{
            const {project}=await import('./region.js?v=2')
            return project(29,31)[1]-project(30,31)[1]
        }""")
    before=span()
    page.mouse.wheel(0,-120)
    page.wait_for_timeout(300)
    assert span()>before
    page.mouse.move(640,420)
    for _ in range(10):
        page.mouse.wheel(0,150)
    page.wait_for_selector('#region',state='hidden',timeout=3000)
    # Zooming out with the cursor near a corner must not carry the view to another continent.
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Egypt')
    page.wait_for_selector('#region:not([hidden])')
    page.mouse.move(1240,90)
    for _ in range(40):
        page.mouse.wheel(0,120)
        page.wait_for_timeout(20)
        if page.is_hidden('#region'):
            break
    page.wait_for_selector('#region',state='hidden',timeout=3000)
    lat,lon,_=page.evaluate("async()=>(await import('./globe.js?v=2')).camera()")
    assert abs(lat-26.8)<25 and abs(lon-30.8)<25,(lat,lon)
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Egypt')
    page.mouse.click(640,420,button='right')
    assert page.inner_text('#regionName')=='World'
    sites=page.request.get(URL+'/api/atlas').json()['sites']
    assert page.inner_text('#counts')==f'{len(sites)} sites'
    assert not page.is_visible('#region')
    # Imagery reaches past the generalized outline: Orongo lies outside Easter Island's six-point polygon.
    magenta=page.evaluate("""()=>{
        const c=document.createElement('canvas'),ctx=c.getContext('2d')
        c.width=c.height=256;ctx.fillStyle='#ff00ff';ctx.fillRect(0,0,256,256)
        return c.toDataURL().split(',')[1]
    }""")
    page.unroute('https://tiles.maps.eox.at/**')
    page.route('https://tiles.maps.eox.at/**',lambda route:route.fulfill(
        content_type='image/png',headers={'Access-Control-Allow-Origin':'*'},body=b64decode(magenta)))
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Chile')
    page.fill('#query','Orongo')
    page.keyboard.press('Enter')
    page.check('#satellite')
    wait_until(page,"document.querySelector('#tiles').dataset.state==='ready'",timeout=8000)
    red,green,blue=page.evaluate("""async()=>{
        const {project}=await import('./region.js?v=2')
        const canvas=document.querySelector('#region'),box=canvas.getBoundingClientRect()
        const [x,y]=project(-27.1894,-109.4425),d=canvas.width/box.width
        return [...canvas.getContext('2d').getImageData(Math.round(x*d),Math.round(y*d),1,1).data].slice(0,3)
    }""")
    assert red>150 and blue>150 and green<120,(red,green,blue)
    page.keyboard.press('Escape')
    page.set_viewport_size(dict(width=390,height=820))
    page.reload()
    page.click('#countries summary')
    page.get_by_label('Malta',exact=True).check()
    page.wait_for_selector('#region')
    assert page.inner_text('#regionName')=='Malta'
    page.click('#clearMap')
    assert page.is_hidden('#clearMap')
    assert not page.is_visible('#region')
    print('Tile levels:', sorted(set(levels())))


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--enable-unsafe-swiftshader'])
        check(browser.new_page(viewport={'width':1280,'height':800}))
        browser.close()
