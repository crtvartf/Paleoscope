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
        page.click('nav #askAI')
        assert page.input_value('#aiSite')=='Giza'
        assert page.input_value('#aiQuestion')==''
        page.click('#aiDesk .close')
        page.click('#detail #askHere')
        assert page.input_value('#aiSite')=='Giza'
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
        # Research panel: preview lists sources, Start is the only paid step, rows show claims/seconds/cost.
        seen=[]
        job=dict(id='job1',phase='idle')
        def api(route):
            body=json.loads(route.request.post_data)
            seen.append(body)
            action=body['action']
            if action=='preview':
                assert body['topic']=='Shaft depth' and not body['offline'],body
                job.update(phase='ready',models=dict(text=dict(host='localhost',model='reader')),items=[dict(site=t['site'],status='Ready',planned_calls=4,
                    sources=[dict(url='https://example.org/a'),dict(url='https://example.org/b')]) for t in body['targets']])
            elif action=='run':
                job.update(phase='done',items=[dict(i,status='Done',claims=3,seconds=12.4,cost=0.0213,path='local/x.json')
                                               for i in job['items']])
            route.fulfill(status=200,content_type='application/json',body=json.dumps(job))
        page.route('**/api/research',api)
        page.click('#detail #askHere')
        page.wait_for_selector('#aiDesk[open]')
        assert not page.locator('#aiFocus,#aiDepth').count()
        assert page.input_value('#aiSite')=='Giza'
        assert page.input_value('#aiQuestion')=='Osiris Shaft'
        assert not [b for b in seen if b['action'] in ('preview','run')]
        page.select_option('#aiSite','Doggerland')
        assert page.input_value('#aiQuestion')==''
        page.select_option('#aiSite','Giza')
        page.fill('#aiQuestion','Shaft depth')
        page.click('#aiPreview')
        page.wait_for_selector('#aiRun:visible')
        text=page.inner_text('#aiReview')
        assert 'example.org' not in text and 'localhost' in text and 'reader' not in text,text
        page.click('#aiCards article summary')
        text=page.inner_text('#aiReview')
        assert 'example.org/a' in text and 'example.org/b' in text and 'About 4 model' in text,text
        assert not [b for b in seen if b['action']=='run']
        page.click('#aiRun')
        page.locator('#aiCards',has_text='3 claims').wait_for()
        text=page.inner_text('#aiReview')
        assert '12 s' in text and '$0.0213' in text and '3 claims added' in text,text
        assert [b['action'] for b in seen if b['action'] in ('preview','run')]==['preview','run']
        page.unroute('**/api/research')
        page.click('#aiDesk .close')
        assert page.is_visible('#brand .beta') and page.is_hidden('#feedback')
        page.click('#detail .close')
        page.click('#askAI')
        assert page.input_value('#aiSite')=='' and page.is_disabled('#aiPreview')
        assert page.input_value('#aiQuestion')==''
        page.select_option('#aiSite','Doggerland')
        assert page.is_enabled('#aiPreview')
        page.close()
        print(width,'workspace passed')
