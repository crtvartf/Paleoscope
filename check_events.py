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
    assert not p.locator('#events,#chrono,#chooseEvents,#impactView').count()
    assert buttons.count()==4
    paths=buttons.locator('svg path').evaluate_all("list=>list.map(x=>x.getAttribute('d'))")
    assert len(set(paths))==4
    for width in [1920,1280,961,740,390,320]:
        p.set_viewport_size(dict(width=width,height=820))
        wait_until(p,"""() => {
          const strip=document.querySelector('#eventMarks').getBoundingClientRect()
          const rects=[...document.querySelectorAll('#eventMarks button')].map(e=>e.getBoundingClientRect())
          return rects.every((r,i)=>r.bottom<=document.querySelector('#sea').getBoundingClientRect().top+1&&r.top>=document.querySelector('#curve').getBoundingClientRect().top
            &&r.left>=strip.left-1&&r.right<=strip.right+1&&(!i||r.left>=rects[i-1].right-.1))
        }""",timeout=2500)
        if width>=1280:
            strip=p.locator('#eventMarks').bounding_box()
            icons=[buttons.nth(i).locator('svg').bounding_box() for i in range(4)]
            assert max(b['y']+b['height']/2 for b in icons)-min(b['y']+b['height']/2 for b in icons)<1
            assert 0<icons[3]['x']-icons[2]['x']-icons[2]['width']<6
            for i,age in enumerate([14600,12900,8150,7700]):
                icon=buttons.nth(i).locator('svg').bounding_box()
                assert abs(icon['x']+icon['width']/2-strip['x']-strip['width']*(1-age/24000))<(6 if i>=2 else 1)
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
                    assert abs(card['y']+card['height']-timeline['y']-timeline['height'])<=1
                    assert card['y']+card['height']<p.locator('#position').bounding_box()['y']
                else:
                    assert card['y']+card['height']<=timeline['y']
                    assert abs(card['x']+card['width']-timeline['x']-timeline['width'])<=2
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
    assert p.is_visible('#eventSummary') and p.is_visible('#eventData')
    assert 'ash' in p.inner_text('#eventBody')
    p.click('#affectedView')
    assert 'Head-Smashed-In' in p.inner_text('#eventBody')
    assert 'later' in p.inner_text('#eventBody')
    p.click('#evidenceView')
    assert p.locator('#eventBody a').count()>0
    p.click('#evidenceView')
    assert p.is_visible('#eventSummary') and 'ash' in p.inner_text('#eventData')
    buttons.nth(1).click()
    assert not p.is_visible('#affectedView')
    p.click('#evidenceView')
    assert 'Greenland' in p.inner_text('#eventBody')
    buttons.last.click()
    p.fill('#query','Giza')
    p.locator('.row',has_text='Giza').first.click()
    card=p.locator('#eventCard').bounding_box()
    t=p.locator('#time').bounding_box()
    detail=p.locator('#detail').bounding_box()
    assert card['x']>t['x']+t['width'] and card['x']+card['width']<=1280
    assert card['y']>detail['y']+detail['height'] or card['x']+card['width']<detail['x']
    p.click('#brand')
    p.goto(URL+'/#event-glyphs')
    p.wait_for_selector('#eventPicker[open]')
    choices=p.locator('#eventOptions fieldset')
    assert choices.count()==6
    assert p.locator('[data-type=shipwreck] button,[data-type=comet] button').count()==6
    for i in range(4):
        assert choices.nth(i).locator('button').count()==3
        choices.nth(i).locator('button').nth(i%2+1).click()
    alternatives=choices.locator('[aria-pressed=true] .largeIcon path').evaluate_all("list=>list.slice(0,4).map(x=>x.getAttribute('d'))")
    assert len(set(paths+alternatives))==8
    choices.nth(4).locator('button').nth(1).click()
    p.click('#useGlyphs')
    assert p.locator('[data-glyph=shipwreck] svg.water path').get_attribute('d').startswith('M2 8l8')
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
        rows=''.join(f"[{year},'Test {year}','Test','https://example.org','cold']," for year in range(16000,15000,-25))
        route.fulfill(response=response,body=response.text().replace('const events=[','const events=['+rows))
    p.route('**/coast.js*',crowded)
    p.reload()
    p.wait_for_selector('#eventMarks button')
    assert buttons.count()==44
    assert buttons.last.locator('svg').bounding_box()['width']<=5
    buttons.last.click()
    assert buttons.last.locator('svg').bounding_box()['width']>=14
    assert p.input_value('#sea')=='7700'
    assert not errors,errors
    print('Right-side card, six widths, 44-event overflow, keyboard, glyph picker and scrub passed')
