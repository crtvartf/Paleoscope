"""Loopback sign-in and research. Simulate the provider and keep all results disposable."""
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
import tempfile
from threading import Thread
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from browser_checks import BROWSER
from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from paleoscope import ai_connection as auth, explore, research, server, workspace


def authorize(route):
    query=parse_qs(urlsplit(route.request.url).query)
    callback=query['callback_url'][0]
    assert callback.startswith(f'http://localhost:{httpd.server_port}/ai/return/')
    route.fulfill(status=302,headers={'Location':callback+'?code=mock-grant'})


def chatgpt_authorize(route):
    query=parse_qs(urlsplit(route.request.url).query)
    callback=query['redirect_uri'][0]
    assert callback==f'http://127.0.0.1:{httpd.server_port}/auth/callback'
    route.fulfill(status=302,headers={'Location':callback+'?code=fake-code&client_id=app-1&state='+query['state'][0]})


def chatgpt_request(url,**kwargs):
    if url.endswith('/token'):
        assert kwargs['form']['client_id']=='app-1'
        return dict(access_token='access-secret',refresh_token='refresh-secret',expires_in=3600,
                    id_token='id-secret',scope='resource.invoke chatgpt.tokens.use.direct')
    if url.endswith('/models'):
        return dict(models=[dict(visibility='list',slug='initial'),dict(visibility='list',slug='reader')])
    if url.endswith('/responses'):
        body=kwargs['body']
        assert kwargs['bearer']=='access-secret' and body['model']=='reader'
        assert json.loads(body['input'][0]['content'])['researchQuestion']=='How many doors?'
        assert body['text']['format']['type']=='json_schema'
        assert 'answersQuestion' in body['text']['format']['schema']['properties']['claims']['items']['required']
        return dict(model='reader-2026',usage=dict(total_tokens=321),choices=[dict(message=dict(content='{"claims":[]}'))])
    assert url.endswith('/revoke')


def model(url,body,key):
    assert research.api_key(key)=='test-provider-secret'
    assert url==research.ROUTER+'/chat/completions'
    return dict(choices=[dict(message=dict(content='{"claims":[]}'))])


def packet(site,topic,offline,evidence,index_home):
    assert not offline
    if site!='Giza':return dict(site=site,docs=[],photos=[],leads=[],unavailable=[])
    doc=dict(title='Giza survey',url='https://doi.org/10.0000/example',kind='abstract',
             body='The Giza survey recorded a rock-cut chamber with steps and two stone doors.')
    return dict(site=site,docs=[doc],photos=[],leads=[],unavailable=[])


with tempfile.TemporaryDirectory() as folder, ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as httpd, \
        patch.object(auth,'exchange',return_value='test-provider-secret') as exchange, \
        patch.object(research,'request',side_effect=model) as calls, \
        patch.object(workspace,'workspace',workspace.Workspace(home=Path(folder))), \
        patch.object(workspace.Workspace,'survey',return_value=dict(candidates=[],warnings=[])), \
        patch.object(explore,'_open_packet',side_effect=packet), \
        patch.object(explore,'REPORTS',Path(folder)),patch.object(explore.ds,'LOCAL',Path(folder)/'findings'), \
        patch.object(explore.curiosity_v3,'db_import'),sync_playwright() as pw:
    Thread(target=httpd.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    context=browser.new_context()
    context.route('https://openrouter.ai/**',authorize)
    page=context.new_page()
    page.set_default_timeout(10000)
    page.goto(f'http://127.0.0.1:{httpd.server_port}/#site=Giza')
    page.click('#askHere')
    page.click('#aiSignIn')
    page.wait_for_selector('#aiArea')
    assert exchange.call_args.args[0]=='mock-grant'
    # Draw with every pin hidden. Only Giza has text in this disposable study.
    page.wait_for_timeout(800)
    pin=page.locator('.pin.chosen').bounding_box()
    x,y=pin['x']+pin['width']/2,pin['y']+pin['height']/2
    page.evaluate("document.getElementById('markers').click()")
    page.wait_for_selector('#pins .pin:visible',state='hidden')
    def drag(size):
        page.click('#aiArea')
        page.mouse.move(x-size,y-size)
        page.mouse.down()
        page.mouse.move(x+size,y+size,steps=4)
        page.mouse.up()
        page.wait_for_selector('#aiMatches:visible')
    drag(100)
    assert page.locator('#aiNames .aiCandidate').count()>5 and 'Giza' in page.inner_text('#aiNames')
    assert not page.is_checked('#markers')
    drag(12)
    assert 'Giza' in page.inner_text('#aiNames')
    expected=page.locator('#aiNames .aiCandidate').count()
    calls.assert_not_called()
    page.click('#aiPreview')
    page.wait_for_selector('#aiRun')
    assert len(workspace.workspace.state()['items'])==expected
    assert '1 paper found' in page.inner_text('#aiProgress')
    calls.assert_not_called()
    page.click('#aiRun')
    page.locator('#aiProgress',has_text='added').wait_for()
    assert calls.call_count==1 and 'Failed text' not in page.inner_text('#aiCards')
    assert 'test-provider-secret' not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
    assert 'test-provider-secret' not in json.dumps(workspace.workspace.state())
    page.click('#aiReset')
    page.click('#aiAccount')
    page.wait_for_selector('#aiSignIn')
    assert not page.evaluate("sessionStorage.getItem('researchSession')")
    page.click('#aiDesk .close')
    with patch.object(auth.chatgpt,'REGISTRY',Path(folder)/'accounts.json'), \
            patch.object(auth.chatgpt,'identity',return_value=dict(sub='person')), \
            patch.object(auth.chatgpt,'request',side_effect=chatgpt_request) as chat:
        context.route('https://auth.openai.com/**',chatgpt_authorize)
        page.click('#askHere')
        page.click('#aiChatGPT')
        page.wait_for_selector('#aiModel')
        page.select_option('#aiModel','reader')
        page.fill('#aiQuestion','How many doors?')
        page.click('#aiPreview')
        page.wait_for_selector('#aiRun')
        assert 'ChatGPT plan' in page.inner_text('#aiLimit') and chat.call_count==2
        page.click('#aiRun')
        page.locator('#aiProgress',has_text='added').wait_for()
        assert chat.call_count==3 and calls.call_count==1
        review=page.inner_text('#aiReview')
        assert '321 tokens' not in review and 'reader-2026' not in review and '1 response' not in review,review
        usage=workspace.workspace.state()['items'][0]['review']
        assert usage['tokens']==321 and usage['reportedModels']==['reader-2026']
        assert 'secret' not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
        assert 'secret' not in json.dumps(workspace.workspace.state())
        page.reload()
        page.click('#askAI')
        page.wait_for_selector('#aiModel')
        assert page.input_value('#aiModel')=='reader'
        page.close()
        auth.connections.sessions.clear()  # Simulate restarting the preview server.
        page=context.new_page()
        page.set_default_timeout(10000)
        page.goto(f'http://127.0.0.1:{httpd.server_port}/#site=Giza')
        page.click('#askHere')
        page.wait_for_selector('#aiModel')
        assert page.input_value('#aiModel')=='reader' and chat.call_count==3
        page.click('#aiPreview')
        page.wait_for_selector('#aiRun')
        assert chat.call_count==3
        page.click('#aiReset')
        page.click('#aiAccount')
        page.wait_for_selector('#aiAccounts')
        assert not page.evaluate("localStorage.getItem('researchSession')")
        assert chat.call_args.args[0].endswith('/revoke')
    browser.close()
    httpd.shutdown()
    print('Sign-in, discovery, explicit processing and disconnect passed')
