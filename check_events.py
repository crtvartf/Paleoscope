"""Verify the planetary event strip at crowded and wide sizes."""
from browser_checks import URL,BROWSER,wait_until
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    p=browser.new_page()
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(URL)
    p.wait_for_selector('.pin:visible')
    p.set_default_timeout(5000)
    buttons=p.locator('#eventMarks button')
    assert not p.locator('#events,#chrono').count()
    assert buttons.count()==4
    paths=buttons.locator('svg path').evaluate_all("list=>list.map(x=>x.getAttribute('d'))")
    assert len(set(paths))==4
    for width in [1920,1280,961,740,390,320]:
        p.set_viewport_size(dict(width=width,height=820))
        wait_until(p,"""() => {
          const strip=document.querySelector('#eventMarks').getBoundingClientRect()
          const rects=[...document.querySelectorAll('#eventMarks button')].map(e=>e.getBoundingClientRect())
          return rects.every((r,i)=>r.top>=document.querySelector('#sea').getBoundingClientRect().bottom
            &&r.left>=strip.left-1&&r.right<=strip.right+1&&(!i||r.left>=rects[i-1].right-.1))
        }""",timeout=2500)
        if width in (1280,390):
            for i,age in enumerate(['14600','12900','8150','7700']):
                b=buttons.nth(i)
                b.hover()
                assert b.locator('span').is_visible()
                b.click()
                assert p.input_value('#sea')==age
                assert b.get_attribute('aria-pressed')=='true'
                assert p.is_visible('#eventCard')
                card=p.locator('#eventCard').bounding_box()
                timeline=p.locator('#time').bounding_box()
                assert card['x']>=0 and card['y']>=0
                assert card['x']+card['width']<=width
                if width>=1280:
                    assert card['x']>timeline['x']+timeline['width']
                    assert card['y']+card['height']<p.locator('#position').bounding_box()['y']
                else:
                    assert card['y']+card['height']<=timeline['y']
                    assert abs(card['x']+card['width']-timeline['x']-timeline['width'])<=2
            p.click('#chooseEvents')
            p.wait_for_selector('#eventPicker[open]')
            p.keyboard.press('Escape')
            p.click('#eventClose')
            assert not p.locator('#eventMarks [aria-pressed=true]').count()
            buttons.nth(2).click()
            assert buttons.nth(2).get_attribute('aria-pressed')=='true'
            p.locator('#sea').fill('1000')
            assert not p.locator('#eventMarks [aria-pressed=true]').count()
            buttons.first.focus()
            p.keyboard.press('Enter')
            assert p.input_value('#sea')=='14600'
            p.click('#eventClose')
    p.mouse.move(0,0)
    p.set_viewport_size(dict(width=1280,height=820))
    idle=buttons.last.locator('svg')
    assert idle.bounding_box()['width']<=14
    assert float(idle.evaluate('el=>getComputedStyle(el).opacity'))<=.5
    buttons.last.click()
    wait_until(p,"getComputedStyle(document.querySelector('#eventMarks [aria-pressed=true] svg')).opacity==='1'")
    p.fill('#query','Giza')
    p.locator('.row',has_text='Giza').first.click()
    card=p.locator('#eventCard').bounding_box()
    t=p.locator('#time').bounding_box()
    assert card['x']+card['width']<p.locator('#detail').bounding_box()['x']
    assert abs(card['x']+card['width']-t['x']-t['width'])<=2
    p.click('#brand')
    p.goto(URL+'/#event-glyphs')
    p.wait_for_selector('#eventPicker[open]')
    choices=p.locator('#eventOptions fieldset')
    assert choices.count()==4
    for i in range(4):
        assert choices.nth(i).locator('button').count()==3
        choices.nth(i).locator('button').nth(i%2+1).click()
    alternatives=choices.locator('[aria-pressed=true] .largeIcon path').evaluate_all("list=>list.map(x=>x.getAttribute('d'))")
    assert len(set(paths+alternatives))==8
    p.click('#useGlyphs')
    p.goto(URL)
    p.reload()
    p.wait_for_selector('.pin:visible')
    assert buttons.locator('svg path').evaluate_all("list=>list.map(x=>x.getAttribute('d'))")==alternatives
    p.evaluate("location.hash='event-glyphs'")
    p.wait_for_selector('#eventPicker[open]')
    choices.first.locator('button').first.click()
    p.keyboard.press('Escape')
    wait_until(p,"location.hash===''")
    assert buttons.first.locator('svg path').get_attribute('d')==alternatives[0]
    # Exercise overflow without adding fictional events to the catalogue.
    def crowded(route):
        response=route.fetch()
        rows=''.join(f"[{year},'Test {year}','Test','https://example.org','cold']," for year in range(16000,15000,-50))
        route.fulfill(response=response,body=response.text().replace('const events=[','const events=['+rows))
    p.route('**/coast.js*',crowded)
    p.reload()
    p.wait_for_selector('#eventMarks button')
    assert buttons.count()==24
    assert buttons.last.locator('svg').bounding_box()['width']<=5
    buttons.last.click()
    assert buttons.last.locator('svg').bounding_box()['width']>=14
    assert p.input_value('#sea')=='7700'
    assert not errors,errors
    print('Right-side card, six widths, 24-event overflow, keyboard, glyph picker and scrub passed')
