"""Review a mixed area result on the map without a login, network search or inference."""
import json
from browser_checks import URL,BROWSER
from playwright.sync_api import sync_playwright

url='https://example.org/study'
fixture=dict(phase='done',topic='Where are the Bronze Age settlements?',models=dict(text=dict(model='reader',host='example.org')),
    items=[dict(site='Empty',lat=32,lon=35,lead='one',sources=[],status='No readable sources',failed=True),
           dict(site='West',lat=32.01,lon=35,lead='two',claims=0,status='Done',path='/home/private/report.json',
                sources=[dict(url=url,title='West survey',sent=True,processed=True),dict(url=url+'2',title='West II',processed=False)],
                review=dict(processed=1,stop='max sources',calls=1,responses=1,tokens=123,reportedModels=['reader-v2']),
                findings=[dict(url=url,title='West was occupied in the Bronze Age.',quote='Bronze Age occupation at West',direct=True)])])
fixture['items'].append(dict(fixture['items'][1],lat=32.11,lon=34.85,site='Second',lead='three'))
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
        for s in ['2 of 3','West was occupied','246 tokens','reader-v2','1 of 2 sources']:
            assert s in text,text
        assert 'private/report' not in text and 'complete' not in text.lower(),text
        assert page.is_hidden('#aiRun')
        page.click('#aiMap')
        marker=page.locator('.researchResult:visible')
        marker.first.wait_for()
        assert marker.count()==2
        for button in marker.all():
            assert button.evaluate('(b)=>{let r=b.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===b}')
        marker.first.click()
        assert page.locator('#aiCards article.active').count()==1
        page.locator('#aiCards article.active button',has_text='Locate').click()
        marker.first.click()
        page.locator('#aiCards article.active summary',has_text='Evidence').click()
        assert 'Bronze Age occupation at West' in page.inner_text('#aiCards article.active')
        with page.expect_download() as downloaded:
            page.click('#aiSaveReport')
        saved=json.loads(downloaded.value.path().read_text())
        assert 'path' not in saved['items'][1] and saved['items'][1]['findings']==fixture['items'][1]['findings']
        page.click('#aiDesk .close')
        page.wait_for_selector('.researchResult',state='detached')
        assert not errors and not set(actions)&{'run','preview','survey'},(errors,actions)
        page.close()
        print(width,'result review passed')
