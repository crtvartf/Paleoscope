"""Verify close but distinct Taş Tepeler pins can all display their names."""
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    page=browser.new_page(viewport={'width':1280,'height':800})
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    page.evaluate("document.querySelector('#satellite').checked=false")
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Türkiye')
    page.evaluate("""async()=>{
      await document.fonts.ready
      const r=await import('./region.js?v=2')
      r.focusSite({country:'Türkiye',lat:37.15,lon:39.08})
      r.magnify(1200/6400)
    }""")
    page.wait_for_timeout(400)
    names=['Sayburç','Çakmaktepe','Yoğunburç','Göbekli Tepe','Karahan Tepe','Sefer Tepe']
    boxes=[]
    for name in names:
        pin=page.locator(f'.pin[aria-label="{name}"]')
        for node in [pin,pin.locator('span')]:
            box=node.bounding_box()
            assert box,name
            for b in boxes:
                assert (box['x']>=b['x']+b['width'] or b['x']>=box['x']+box['width']
                        or box['y']>=b['y']+b['height'] or b['y']>=box['y']+box['height']),name
            boxes.append(box)
    browser.close()
