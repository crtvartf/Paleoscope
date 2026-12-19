"""Run against the local preview with Playwright and Brave installed."""
from io import BytesIO
from PIL import Image
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER, wait_until


def check(browser, gpu):
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.goto(URL)
    page.wait_for_selector(".pin:visible")
    assert page.evaluate("!!document.querySelector('#earth').getContext('webgl2')") == gpu
    width = page.locator("#earth").evaluate("el => el.width")
    page.mouse.move(640, 500)
    page.mouse.down()
    page.mouse.move(685, 505, steps=5)
    moving = page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => resolve(document.querySelector('#earth').width)))")
    page.mouse.up()
    page.wait_for_timeout(250)
    print("Canvas widths", width, moving, page.locator("#earth").evaluate("el => el.width"))
    assert moving == width == page.locator("#earth").evaluate("el => el.width")
    assert not page.locator('#carbon,#scope,#key').count()
    assert page.inner_text("#counts") == "46 sites"
    page.click('#featurePicker')
    page.select_option('#form','*')
    assert page.locator('.pin:not(.cluster)').count()==17
    page.select_option('#form','Dolmen')
    page.click('#doneFeatures')
    assert page.locator('.pin:not(.cluster)').count()==2
    page.click('[data-tab=index]')
    assert 'Menga' in page.inner_text('#results')
    assert 'Poulnabrone' in page.inner_text('#results')
    page.click('#brand')
    assert page.locator('.pin:not(.cluster)').count()==46
    def wait_for_home():
        wait_until(page,"""() => document.querySelector('#position').textContent.includes('36.00°N  23.00°E  ·  1.0×')""")
    wait_for_home()
    group=page.locator('.cluster:visible').filter(has_text='Giza')
    assert group.count()==1
    group.click()
    assert 'Hawara' in page.inner_text('#results')
    assert 'Giza' in page.inner_text('#results')
    page.locator('.row',has_text='Hawara').click()
    assert page.inner_text('#detail h2')=='Hawara'
    page.wait_for_timeout(850)
    # Force the selected marker under a timeline control, as when panning south.
    assert page.evaluate('''() => {
      const pin=document.querySelector('.pin.chosen'), box=document.querySelector('#sea').getBoundingClientRect()
      const x=box.left+box.width/2,y=box.top+box.height/2
      pin.style.left=x+'px'
      pin.style.top=y-pin.parentElement.getBoundingClientRect().top+'px'
      return !!document.elementFromPoint(x,y).closest('#time')
    }''')
    page.click('#detail .close')
    for _ in range(3):
        page.click('#plus')
    page.wait_for_timeout(350)
    assert page.locator('#earth').get_attribute('data-detail')=='local'
    assert page.locator('.pin[aria-label=Hawara]').is_visible()
    assert page.locator('.pin[aria-label=Giza]').is_visible()
    page.click('#brand')
    wait_for_home()
    names = page.locator(".pin:not(.cluster):visible").evaluate_all("els => els.map(el => el.ariaLabel)")
    assert names
    for name in names:
        page.get_by_role("button", name=name, exact=True).click()
        assert page.inner_text("#detail h2") == name
        page.click("#brand")
        wait_for_home()

    if gpu:
        # Put the rear meridian inside a fragment pair. Its two pixels should
        # stay as bright as adjacent ice on both sides of the longitude wrap.
        page.set_viewport_size(dict(width=1282,height=800))
        page.locator('#sea').fill('21000')
        page.wait_for_selector('#shelf:not([hidden])')
        for lat,y in [(85,265),(-85,501)]:
            page.evaluate("async a=>(await import('./globe.js?v=2')).move(a,92,.48)",lat)
            wait_until(page,'''pole => document.querySelector('#position').textContent
              .includes('85.00°'+pole+'  92.00°E  ·  0.5×')''',arg='N' if lat>0 else 'S')
            strip=Image.open(BytesIO(page.screenshot(clip=dict(x=638,y=y,width=6,height=1))))
            greens=[strip.getpixel((x,0))[1] for x in range(6)]
            assert min(greens)>140 and max(greens)-min(greens)<35,greens


if __name__ == "__main__":
    with sync_playwright() as pw:
        for flags in (["--enable-unsafe-swiftshader"], ["--disable-webgl"]):
            browser = pw.chromium.launch(executable_path=BROWSER, args=flags)
            check(browser, "--disable-webgl" not in flags)
            browser.close()
