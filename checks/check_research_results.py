"""Review a mixed area result on the map without a login, network search or inference."""
import json
from browser_checks import URL,BROWSER
from playwright.sync_api import sync_playwright

url='https://example.org/study'
fixture=dict(phase='done',topic='Where are the Bronze Age settlements?',models=dict(text=dict(model='reader',host='example.org')),
    items=[dict(site='Empty',lat=32.29,lon=35.28,lead='one',sources=[],status='No readable sources',failed=True),
           dict(site='West Landing',lat=32.01,lon=35,lead='two',claims=0,status='Done',path='/home/private/report.json',
                sources=[dict(url=url,title='West survey',sent=True,processed=True),dict(url=url+'2',title='West II',processed=False)],
                review=dict(processed=1,stop='max sources',calls=1,responses=1,tokens=123,reportedModels=['reader-v2']),
                findings=[dict(url=url,title='West was occupied in the Bronze Age.',quote='Bronze Age occupation at West',direct=True)])])
note='Two stone columns flank a door.'
fixture['items'][1].update(description=note,research=[dict(id='west',note=note,kind='observation',quote='Two columns',glyphs=['column','fake'],
    source=dict(url=url,title='West survey',credit='Survey',**{'class':'curated'}))],
    photos=[dict(url='https://commons.wikimedia.org/wiki/File:West.jpg',label='West door',credit='Artist · CC BY 4.0',license='CC BY 4.0',
            author='Artist',thumbnail='https://upload.wikimedia.org/wikipedia/commons/a/aa/West.jpg'),
            dict(url=url,thumbnail='https://example.org/tracker')])
photos=fixture['items'][1]['photos']
photos.append(dict(photos[0],url=url+'/copy',label='Copy',
                   thumbnail='https://upload.wikimedia.org/wikipedia/commons/thumb/a/aa/West.jpg/350px-West.jpg'))
for site,lat,lon in [('East',32.011,35.001),('South',31.82,35.13),('North',32.33,34.9)]:
    fixture['items'].append(dict(site=site,lat=lat,lon=lon,lead=True,status='Done',sources=[]))
for i,item in enumerate(fixture['items']):
    item.update(references=[dict(title='Map',url=url+str(i))],indexes={'Example':'searched'})
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    for width in (1380,390):
        page=browser.new_page(viewport=dict(width=width,height=845))
        page.set_default_timeout(6000)
        errors=[];actions=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.on('request',lambda r:actions.append(r.post_data_json['action']) if r.url.endswith('/api/research') else None)
        page.goto(URL)
        pending=[]
        page.route('**/api/research',lambda route:pending.append(route))
        with page.expect_request('**/api/research'):
            page.click('#askAI')
        assert page.is_hidden('#aiOpenReport')
        pending[0].fulfill(json={})
        page.wait_for_selector('#aiConnect:visible')
        assert page.is_visible('#aiOpenReport')
        page.set_input_files('#aiFile',dict(name='report.json',mimeType='application/json',buffer=json.dumps(fixture).encode()))
        page.wait_for_selector('#aiReview:visible')
        text=page.inner_text('#aiReview')
        for s in ['5 sites',note,'Empty','North','Add to map','Features · 1','Claims · 1']:
            assert s in text,text
        for s in ['private/report','Research indexes','Private ·','tokens','reader-v2','responses','Not reviewed']:
            assert s not in text,text
        assert page.locator('#aiCards article').count()==5
        assert page.locator('#aiCards button',has_text='Add to map').count()==5
        assert page.locator('#aiCards summary',has_text='Photos · 1').count()==1
        assert page.is_hidden('#aiRun')
        page.click('#aiMap')
        marker=page.locator('.researchResult:visible')
        marker.first.wait_for()
        assert marker.count()==5
        positions=[m.bounding_box() for m in marker.all()]
        assert all((a['x']-b['x'])**2+(a['y']-b['y'])**2>=31**2
                   for i,a in enumerate(positions) for b in positions[i+1:]),positions
        for button in marker.all():
            assert button.evaluate('(b)=>{let r=b.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===b}')
        marker.nth(1).click()
        card=page.locator('#aiCards article.active')
        assert card.count()==1 and 'West Landing' in card.inner_text()
        card.get_by_role('button',name='Locate West Landing').click()
        assert marker.count()==5 and page.locator('#aiCards article').count()==5
        card.locator('summary',has_text='Features').click()
        assert note in card.locator('details[open]').inner_text()
        glyph=card.locator('details[open] svg').bounding_box()
        assert 14<=glyph['width']<=24 and glyph['height']<=24,glyph
        assert page.locator('#aiCards').evaluate('n=>n.scrollWidth<=n.clientWidth')
        card.locator('summary',has_text='Claims').click()
        assert 'Two columns' in card.inner_text()
        card.locator('button',has_text='Add to map').click()
        assert card.locator('button',has_text='On map').is_disabled()
        assert page.locator('#aiCards article').count()==5
        sites=page.evaluate("JSON.parse(localStorage.getItem('paleoscope.sites.v1'))")
        assert len(sites)==1 and sites[0]['research'][0]['glyphs']==['column']
        assert len(sites[0]['images'])==1 and 'path' not in sites[0]
        with page.expect_download() as downloaded:
            page.click('#aiSaveReport')
        saved=json.loads(downloaded.value.path().read_text())
        assert 'path' not in saved['items'][1] and saved['items'][1]['findings']==fixture['items'][1]['findings']
        page.click('#aiDesk .close')
        page.wait_for_selector('.researchResult',state='detached')
        page.reload()
        page.wait_for_selector('.pin:visible')
        page.fill('#query','West Landing')
        page.locator('.row',has_text='West Landing').first.click()
        page.wait_for_selector('#detail [data-find=column]')
        assert note in page.inner_text('#detail')
        page.click('#photoStrip button')
        page.wait_for_selector('#sourceRows a[href*="West.jpg"]')
        assert 'Images · 1' in page.inner_text('#categories')
        assert 'Features · 1' in page.inner_text('#categories')
        page.keyboard.press('Escape')
        page.click('#openBoard')
        page.locator('dialog[open]',has_text=note).first.wait_for()
        assert not errors and not set(actions)&{'run','preview','survey'},(errors,actions)
        page.close()
        print(width,'result review passed')
