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
                assert p.input_value('#sea')==p.input_value('#events')==age
                assert b.get_attribute('aria-pressed')=='true'
                assert p.is_visible('#eventCard')
                card=p.locator('#eventCard').bounding_box()
                timeline=p.locator('#time').bounding_box()
                assert card['x']>=0 and card['y']>=0
                if width>=1280:assert card['x']+card['width']<timeline['x']
                else:assert card['y']+card['height']<=timeline['y']
            p.click('#eventClose')
            assert not p.locator('#eventMarks [aria-pressed=true]').count()
            p.select_option('#events','8150')
            assert buttons.nth(2).get_attribute('aria-pressed')=='true'
            p.locator('#sea').fill('1000')
            assert not p.locator('#eventMarks [aria-pressed=true]').count()
            buttons.first.focus()
            p.keyboard.press('Enter')
            assert p.input_value('#sea')=='14600'
            p.click('#eventClose')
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
    assert buttons.first.locator('svg path').get_attribute('d')==alternatives[0]
    assert not errors,errors
    print('Four event glyphs, six widths, pointer, keyboard, menu and scrub passed')
