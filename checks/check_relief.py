"""Integration check for relief at globe and country zoom, without satellite imagery."""
from io import BytesIO
from PIL import Image
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER, wait_until

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1440,'height':900})
    requests=[]
    page.on('request',lambda r:requests.append(r.url))
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    def levels():
        return {int(u.split('/')[-3]) for u in requests if 'elevation-tiles-prod/normal/' in u}
    assert not levels()
    for _ in range(8):page.click('#plus')
    page.wait_for_timeout(400)
    assert levels()
    wait_until(page,"document.querySelector('#earth').dataset.relief==='ready'")
    initial=max(levels())
    page.evaluate("document.querySelector('#satellite').checked=false")
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Portugal')
    for _ in range(5):page.click('#plus')
    page.wait_for_timeout(400)
    wait_until(page,"document.querySelector('#region').dataset.relief==='ready'")
    assert max(levels())>initial and not any('eox.at/' in u for u in requests)
    print('Elevation levels', sorted(levels()))

    page.click('#brand')
    page.set_viewport_size(dict(width=1340,height=850))
    page.evaluate("async ()=>(await import('./globe.js?v=2')).move(85,100,.72)")
    wait_until(page,"document.querySelector('#position').textContent.includes('85.00°N  100.00°E  ·  0.7×')")
    # Northern Siberia should retain distinct coast pixels near the pole.
    if page.evaluate("!!document.querySelector('#earth').getContext('webgl2').getExtension('EXT_texture_filter_anisotropic')"):
        crop=Image.open(BytesIO(page.screenshot(clip=dict(x=621,y=454,width=195,height=131))))
        contrasts=sum(abs(crop.getpixel((x,y))[1]-crop.getpixel((x,y+1))[1])>34
                      for x in range(crop.width) for y in range(crop.height-1))
        assert contrasts>120,contrasts
    # At high latitudes the close-up texture must not waste pixels repeating Earth.
    assert page.evaluate("""async()=>{
      const {localMap}=await import('./region.js?v=2')
      return localMap(()=>{})(85,100,1700,1340,796).width<=360
    }""")
