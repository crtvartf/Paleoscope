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
    assert buttons.count()==5
    paths=buttons.locator('svg path').evaluate_all("list=>list.map(x=>x.getAttribute('d'))")
    assert len(set(paths))==4   # both meltwater pulses share the melt glyph
    for width in [1920,1280,961,740,390,320]:
        p.set_viewport_size(dict(width=width,height=820))
        p.evaluate('document.fonts.ready')
        # Scrubbing across sign and digit changes must not move the control under the pointer.
        geometry=p.evaluate("""() => [0,12900,21000,0].map(bp=>{
          const sea=document.querySelector('#sea')
          sea.value=bp
          sea.dispatchEvent(new Event('input'))
          return ['#sea','#eventMarks','#reset'].map(id=>{
            const {x,y,width,height}=document.querySelector(id).getBoundingClientRect()
            return [x,y,width,height]
          })
        })""")
        assert all(g==geometry[0] for g in geometry), (width,geometry)
        wait_until(p,"""() => {
          const strip=document.querySelector('#eventMarks').getBoundingClientRect()
          const rects=[...document.querySelectorAll('#eventMarks button')].map(e=>e.getBoundingClientRect())
          return rects.every((r,i)=>r.bottom<=document.querySelector('#sea').getBoundingClientRect().top+1&&r.top>=document.querySelector('#curve').getBoundingClientRect().top
            &&r.left>=strip.left-1&&r.right<=strip.right+1&&(!i||r.left>=rects[i-1].right-.1))
        }""",timeout=2500)
        if width>=1280:
            strip=p.locator('#eventMarks').bounding_box()
            icons=[buttons.nth(i).locator('svg').bounding_box() for i in range(5)]
            assert max(b['y']+b['height']/2 for b in icons)-min(b['y']+b['height']/2 for b in icons)<1
            assert 0<icons[4]['x']-icons[3]['x']-icons[3]['width']<6
            for i,age in enumerate([14600,12900,11300,8150,7700]):
                icon=buttons.nth(i).locator('svg').bounding_box()
                assert abs(icon['x']+icon['width']/2-strip['x']-strip['width']*(1-age/24000))<(6 if age in (8150,7700) else 1)
        if width in (1280,390):
            for i,age in enumerate(['14600','12900','11300','8150','7700']):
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
                    assert card['x']+card['width']<timeline['x']
                    assert abs(card['y']+card['height']-timeline['y']-timeline['height'])<=1
                else:
                    assert card['y']+card['height']<=timeline['y']
                    assert abs(card['x']-timeline['x'])<=2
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
    idle=buttons.nth(4).locator('svg')
    assert idle.bounding_box()['width']<=14
    assert float(idle.evaluate('el=>getComputedStyle(el).opacity'))<=.5
    buttons.nth(4).click()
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
    # The Younger Dryas has no affected catalogue sites but carries researched claims, its debated causes among them.
    assert not p.is_visible('#affectedView') and p.is_visible('#claimsView')
    p.click('#claimsView')
    assert 'comet' in p.inner_text('#eventBody')
    p.click('#claimsView')
    p.click('#evidenceView')
    assert 'Greenland' in p.inner_text('#eventBody')
    buttons.nth(4).click()
    p.fill('#query','Giza')
    p.locator('.row',has_text='Giza').first.click()
    card=p.locator('#eventCard').bounding_box()
    t=p.locator('#time').bounding_box()
    detail=p.locator('#detail').bounding_box()
    assert card['x']>=0 and (card['x']+card['width']<t['x'] or card['y']+card['height']<=t['y'])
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
    # Events sharing a glyph share one row: both meltwater pulses, so six rows for six glyph types.
    assert 'Meltwater pulse 1B' in choices.first.locator('legend').inner_text()
    p.locator('#eventOptions fieldset[data-type=shipwreck] button').nth(1).click()
    p.click('#useGlyphs')
    assert p.locator('[data-glyph=shipwreck] svg.water path').get_attribute('d').startswith('M2 2.5l8')
    p.goto(URL)
    p.reload()
    p.wait_for_selector('.pin:visible')
    assert buttons.locator('svg path').evaluate_all("list=>list.map(x=>x.getAttribute('d'))")==[alternatives[0],alternatives[1],alternatives[0],alternatives[2],alternatives[3]]
    p.evaluate("location.hash='event-glyphs'")
    p.wait_for_selector('#eventPicker[open]')
    choices.first.locator('button').first.click()
    p.keyboard.press('Escape')
    wait_until(p,"location.hash===''")
    assert buttons.first.locator('svg path').get_attribute('d')==alternatives[0]
    # Events come from /api/atlas, so test data is injected there; nothing is written to the dataset.
    def served(change):
        def handler(route):
            response=route.fetch()
            data=response.json()
            change(data)
            route.fulfill(response=response,json=data)
        p.unroute('**/api/atlas*')
        p.route('**/api/atlas*',handler)
        p.reload()
        p.wait_for_selector('#eventMarks button')
    source=lambda credit:dict(url='https://example.org/paper',title='Paper title',credit=credit,**{'class':'independent'})
    def claim(i,topic,stance,note,credit):
        return dict(id=f'c{i}',topic=topic,stance=stance,note=note,quote=f'Exact source words {i}.',author='researcher',source=source(credit))
    def add_claims(data):
        mazama=next(e for e in data['events'] if e['bp']==7700)
        mazama['claims']=[claim(1,'extent','alternative','Ash reached further east.','Credit Three'),
            claim(2,'date','supports','The date is well fixed.','Credit One'),
            claim(3,'cause','disputes','Not a single eruption.','Credit Two'),
            claim(4,'effect','supports','Ash fell on lakes.','Credit Four')]
        data['events'].append(dict(id='claims-only',bp=5000,title='Claims only',scope='regional',glyph='cold',
            summary='No geometry yet.',source='https://example.org/event',
            claims=[claim(5,'cause','supports','Argued cause.','Credit Five')]))
        data['events'].append(dict(id='bare',bp=4000,title='Bare',scope='global',glyph='melt',
            summary='Nothing else.',source='https://example.org/bare',claims=[]))
    served(add_claims)
    assert buttons.count()==7
    buttons.nth(4).click()
    assert p.is_visible('#claimsView') and p.is_visible('#affectedView') and p.is_visible('#evidenceView')
    p.click('#claimsView')
    assert p.locator('#claimsView').get_attribute('aria-pressed')=='true'
    assert p.locator('#eventData h3').evaluate_all('l=>l.map(x=>x.textContent)')==['Supports','Disputes','Alternative']
    text=p.inner_text('#eventData')
    assert text.index('The date is well fixed')<text.index('Ash fell on lakes')<text.index('Not a single eruption')<text.index('Ash reached further east')
    assert 'cause' in text and 'date' in text and 'extent' in text
    link=p.locator('#eventData .claim a').first
    assert 'Credit One ↗' in p.inner_text('#eventData')
    assert p.locator('#eventData .claim a[href="https://example.org/paper"]').count()==4
    # Each claim shows its quote the way the site Claims board does, with the credit beneath and no claim id.
    quotes=p.locator('#eventData .claim blockquote').evaluate_all('l=>l.map(x=>x.textContent)')
    assert quotes==['Exact source words 2.','Exact source words 4.','Exact source words 3.','Exact source words 1.'],quotes
    assert 'Claim c2' not in p.locator('#eventData .claim').first.inner_text()
    p.click('#claimsView')
    assert p.is_visible('#eventSummary') and p.locator('#eventData h3').count()==0
    # An event without map geometry opens with its summary and Claims only.
    buttons.nth(5).click()
    assert p.is_visible('#eventCard') and 'No geometry yet' in p.inner_text('#eventSummary')
    assert p.is_visible('#eventViews') and p.is_visible('#claimsView')
    assert not p.is_visible('#affectedView') and not p.is_visible('#evidenceView')
    p.click('#claimsView')
    assert 'Argued cause' in p.inner_text('#eventData') and p.locator('#eventData h3').evaluate_all('l=>l.map(x=>x.textContent)')==['Supports']
    # An event with neither map nor claims shows just its summary.
    buttons.nth(6).click()
    assert not p.is_visible('#eventViews') and 'Nothing else' in p.inner_text('#eventSummary')
    # Every catalogue event now carries researched claims, so each offers its Claims view beside the evidence.
    buttons.nth(0).click()
    assert p.is_visible('#claimsView') and p.is_visible('#evidenceView')
    # Exercise overflow without adding fictional events to the catalogue.
    def crowd(data):
        data['events']+=[dict(id=f'test-{year}',bp=year,title=f'Test {year}',scope='global',glyph='cold',
            summary='Test',source='https://example.org',claims=[]) for year in range(16000,15000,-25)]
    served(crowd)
    assert buttons.count()==45
    assert buttons.last.locator('svg').bounding_box()['width']<=5
    buttons.last.click()
    assert buttons.last.locator('svg').bounding_box()['width']>=14
    assert p.input_value('#sea')=='7700'
    assert not errors,errors
    print('Right-side card, six widths, Claims view, map-less events, 45-event overflow, keyboard, glyph picker and scrub passed')
