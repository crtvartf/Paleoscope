"""Offline, gallery and panel checks in disposable browser profiles."""
import json
from playwright.sync_api import sync_playwright
from browser_checks import URL,BROWSER

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    for width in (1380,390):
        page=browser.new_page(viewport=dict(width=width,height=845))
        page.set_default_timeout(6000)
        page.goto(URL+'/#site=Giza')
        page.wait_for_selector('#openBoard')
        assert not page.locator('#fold,#form,#siteStatus,[data-tab=index],header #share').count()
        assert page.is_visible('#options') and page.is_visible('#detail #share')
        page.hover('#detail [data-find=hole]')
        tip=page.locator('[role=tooltip]:visible')
        box=tip.bounding_box()
        assert box['x']>=0 and box['x']+box['width']<=width
        assert tip.evaluate("t=>t.matches(':popover-open')")
        seen=[]
        candidates=[dict(site=f'Site {i}',kind='ruins',lead=f'map-{i}',lat=30+i*.1,lon=31,
                         references=[dict(title='Map',url=f'https://example.org/{i}')]) for i in range(5)]
        group=False
        job=dict(id='job1',phase='idle')
        def api(route):
            body=json.loads(route.request.post_data)
            seen.append(body)
            action=body['action']
            response=job
            if action=='connection':
                response=dict(provider='openai') if body.get('session')=='local' else {}
            elif action=='connect':
                assert body['provider']=='openai' and body['key']=='test-value'
                response=dict(session='local',provider='openai')
            elif action=='area':
                response=dict(sites=[],leads=[])
            elif action=='survey' and group:
                response=dict(candidates=candidates,warnings=[])
            elif action=='preview' and group:
                job.update(id='group',phase='ready',items=[dict(c,status='Ready',planned_calls=i+1,sources=[])
                                                          for i,c in enumerate(candidates)])
            elif action=='run' and group:
                selected=body['indices'] or range(len(job['items']))
                job.update(phase='done',items=[dict(item,status='Done' if i in selected else 'Not selected',skipped=i not in selected)
                                               for i,item in enumerate(job['items'])])
            elif action=='survey':
                response=dict(candidates=[dict(site='New archaeological find',kind='tomb',lead='map-1',lat=30,lon=31,
                                              references=[dict(title='Wikidata',url='https://www.wikidata.org/wiki/Q1')])],
                              warnings=['OpenStreetMap unavailable'])
            elif action=='discover':
                assert body['view']['projection']=='globe'
                response=dict(sites=[dict(site=name) for name in ['Giza','Saqqara','Abu Rawash','Abusir','Dahshur','Meidum']],
                              indexed=True,leads=[dict(site='Example lead',country='Egypt',lab='ID-1',lead='sample')])
            elif action=='preview' and len(body['targets'])>1:
                response=dict(id='job3',phase='empty',items=[dict(site='New archaeological find',unavailable=['Crossref'],sources=[],status='No readable sources')])
            elif action=='preview':
                assert body['topic']=='Shaft depth' and not body.get('offline'),body
                assert body['session']=='local' and body['targets']==[{'site':'Giza'}]
                job.update(phase='ready',models=dict(text=dict(host='localhost',model='reader')),items=[dict(
                    site='Giza',status='Ready',planned_calls=4,
                    indexes={'OpenAlex':'searched','Semantic Scholar':'rate limited'},
                    sources=[dict(url='https://example.org/a',kind='abstract'),dict(url='https://example.org/b')],
                    leads=[dict(url='https://example.org/A',kind='paper'),dict(url='https://example.org/c',kind='paper'),
                           dict(url='https://example.org/d',kind='dataset')])])
            elif action=='run':
                job.update(phase='done',items=[dict(i,status='Done',claims=3,seconds=12.4,cost=0.0213,path='local/x.json')
                                               for i in job['items']])
            route.fulfill(status=200,content_type='application/json',body=json.dumps(response))
        page.route('**/api/research',api)
        assert page.inner_text('nav #askAI')=='AI'
        page.click('nav #askAI')
        page.wait_for_selector('#aiChatGPT:visible')
        if width>740:assert page.locator('#aiDesk').bounding_box()['width']>=410
        assert page.is_visible('#aiSignIn') and page.is_hidden('#aiSetup')
        page.click('#aiKeys summary')
        page.select_option('#aiProvider','openai')
        page.fill('#aiKey','test-value')
        page.click('#aiSaveKey')
        page.wait_for_selector('#aiArea')
        assert page.input_value('#aiKey')==''
        assert 'Giza' in page.inner_text('#aiTargets') and not page.input_value('#aiQuestion')
        assert not page.locator('#aiSite,#aiSingle,#aiRadius').count()
        page.click('#aiDesk .close')
        page.click('#detail #askHere')
        page.wait_for_selector('#aiTargets button')
        assert 'Giza' in page.inner_text('#aiTargets')
        page.click('#aiDesk .close')
        page.click('#siteTab1')
        page.locator('.placeLink',has_text='Osiris Shaft').click()
        from pathlib import Path
        if (Path(__file__).resolve().parent.parent/'web/media/osiris-fig5.jpg').is_file():
            assert page.locator('#photoStrip img').count()==2
            page.click('#photoStrip button')
            assert page.locator('#sourceRows img').count()==2
            for img in page.locator('#sourceRows img').all():
                img.evaluate('image=>image.decode()')
            page.click('#library .close')
        page.click('#detail #askHere')
        page.wait_for_selector('#aiTargets button')
        assert 'Giza' in page.inner_text('#aiTargets')
        assert page.input_value('#aiQuestion')=='Osiris Shaft'
        assert not [b for b in seen if b['action'] in ('preview','run')]
        page.fill('#aiQuestion','Shaft depth')
        page.click('#aiPreview')
        page.wait_for_selector('#aiRun:visible')
        text=page.inner_text('#aiReview')
        assert '2 papers found' in text and '1 with text' in text and '1 link' in text,text
        assert 'Process with AI' in text
        assert 'example.org' not in text and 'localhost' in text and 'reader' not in text,text
        assert 'Research indexes' not in text and 'OpenAlex' not in text,text
        page.click('#aiCards article summary')
        text=page.inner_text('#aiReview')
        assert 'example.org/a' in text and 'example.org/b' in text and 'Up to 4 model' in text,text
        assert not [b for b in seen if b['action']=='run']
        page.click('#aiRun')
        page.locator('#aiProgress',has_text='3 claims').wait_for()
        text=page.inner_text('#aiReview')
        assert '12 s' not in text and '$0.0213' not in text and '3 claims added' in text,text
        assert [b['action'] for b in seen if b['action'] in ('preview','run')]==['preview','run']
        page.click('#aiReset')
        page.click('#aiTargets button')
        assert page.is_disabled('#aiPreview') and not page.locator('#aiTargets button').count()
        page.click('#aiArea')
        assert page.is_visible('#layers') and page.is_visible('#pins .pin.chosen')
        visible=page.locator('#pins .pin:visible').count()
        rect=page.locator('#pins .pin.chosen').bounding_box()
        x,y=rect['x']+rect['width']/2,rect['y']+rect['height']/2
        page.mouse.move(x+12,y+12)
        page.mouse.down()
        page.mouse.move(x-12,y-12,steps=6)
        assert page.is_visible('#aiDraw div')
        page.mouse.up()
        page.wait_for_selector('#aiMatches:visible')
        page.wait_for_selector('#aiNames a')
        assert 'New archaeological find' in page.inner_text('#aiNames')
        assert page.locator('#aiNames a').first.get_attribute('href')=='https://www.wikidata.org/wiki/Q1'
        assert 'OpenStreetMap unavailable' in page.inner_text('#aiDesk')
        assert not page.locator('#aiLocal,#aiNew,#aiBatch').count()
        assert page.locator('#aiNames .aiCandidate').count()==8
        assert '8 sites' in page.inner_text('#aiPreview')
        assert 'Giza' in page.inner_text('#aiNames') and 'Example lead' in page.inner_text('#aiNames')
        assert seen[-1]['action']=='survey' and not seen[-1].get('offline')
        page.click('#aiPreview')
        page.locator('#aiProgress',has_text='Paper search incomplete').wait_for()
        assert len(seen[-1]['targets'])==8
        for target in [dict(lead='map-1'),dict(lead='sample'),dict(site='Giza'),dict(site='Meidum')]:
            assert target in seen[-1]['targets']
        assert page.is_hidden('#aiRun')
        page.click('#aiReset')
        assert 'Meidum' in page.inner_text('#aiNames')
        assert page.locator('#pins .pin:visible').count()==visible
        assert not page.locator('#aiFold,#aiOffline').count()
        if width<=740:
            # Pan a pin out from behind the bottom sheet before selecting it.
            page.mouse.move(70,340)
            page.mouse.down()
            page.mouse.move(70,195,steps=10)
            page.mouse.up()
            page.wait_for_timeout(500)
        page.locator('#pins .pin[aria-label="Petra"]').click()
        assert page.is_visible('#aiSetup')
        assert page.locator('#aiTargets button').count()==2
        assert page.is_enabled('#aiPreview')
        # Locating a covered point can change the camera and the set of visible pins.
        page.locator('.aiCandidate .aiNumber').first.click()
        assert page.locator('.aiCandidate.active').count()==1
        page.click('#aiArea')
        page.keyboard.press('Escape')
        assert page.is_hidden('#aiDraw') and page.is_visible('#aiDesk')
        page.click('#aiDesk .close')
        page.wait_for_selector('#askAI[aria-expanded=false]')
        assert page.is_visible('#brand .beta') and page.is_hidden('#feedback')
        assert page.is_visible('#detail') and not page.locator('.researchSelected').count()
        group=True
        page.evaluate("document.dispatchEvent(new CustomEvent('researcharea',{detail:{name:'Group',radius:25}}))")
        page.wait_for_selector('#aiNames .aiCandidate')
        page.locator('#aiNames input[type=checkbox]').nth(1).check()
        assert '1 of 5 selected for AI' in page.inner_text('#aiPrompt')
        assert page.locator('.researchResult.picked').all_text_contents()==['2']
        assert '5 sites' in page.inner_text('#aiPreview')
        page.click('#aiPreview')
        page.wait_for_selector('#aiRun:visible')
        assert len(seen[-1]['targets'])==5
        choices=page.locator('#aiCards input[type=checkbox]')
        assert choices.count()==5 and choices.nth(1).is_checked()
        assert 'Up to 2 model' in page.inner_text('#aiLimit')
        choices.nth(1).uncheck()
        assert 'All 5' in page.inner_text('#aiRun') and 'Up to 15 model' in page.inner_text('#aiLimit')
        page.locator('#aiCards label').nth(3).click()
        choices.nth(1).check()
        page.locator('#aiCards .aiNumber').first.click()
        assert '2 sites' in page.inner_text('#aiRun') and 'Up to 6 model' in page.inner_text('#aiLimit')
        page.click('#aiRun')
        page.wait_for_selector('#aiSaveReport:visible')
        assert seen[-1]['indices']==[1,3],seen[-1]
        assert page.locator('#aiCards article').count()==2
        assert page.locator('#aiCards .aiNumber').all_text_contents()==['2','4']
        assert page.locator('.researchResult').all_text_contents()==['2','4']
        assert 'Not selected' not in page.inner_text('#aiCards')
        page.click('#aiReset')
        assert page.locator('#aiNames .aiCandidate').count()==5
        assert page.locator('#aiNames input:checked').count()==2
        page.click('#aiPreview')
        page.wait_for_selector('#aiRun:visible')
        assert page.locator('#aiCards input:checked').count()==2
        for i in (1,3):choices.nth(i).uncheck()
        page.click('#aiRun')
        page.wait_for_selector('#aiSaveReport:visible')
        assert seen[-1]['indices']==[] and 'Not selected' not in page.inner_text('#aiCards')
        candidates.extend(dict(candidates[0],lat=30+i*.1,site=f'Site {i}',lead=f'map-{i}') for i in range(5,16))
        page.evaluate("document.dispatchEvent(new CustomEvent('researcharea',{detail:{name:'Large area',radius:150}}))")
        page.wait_for_selector('#aiNames .aiCandidate:nth-child(16)')
        page.locator('#aiNames .aiNumber').last.click()
        marker=page.locator('.researchResult.active')
        assert marker.inner_text()=='16'
        assert marker.evaluate('b=>parseFloat(getComputedStyle(b).fontSize)>=11')
        page.wait_for_function('''()=>{const b=document.querySelector('.researchResult.active')
          const r=b.getBoundingClientRect()
          return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===b}''')
        page.close()
        print(width,'workspace passed')
