"""Hostile text in atlas data renders as text: a site name, form, place name and glyph key that carry markup
never become elements. An event map without a source URL shows its credit without a link to "undefined".
The atlas response is rewritten in the browser; no file is changed."""
import json
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL

NAME='Pwn <img src=x id=pwn1>'
PLACE='Hall <img src=x id=pwn4>'
FORM='<img src=x id=pwn3>'
KEY='"><img src=x id=pwn2>'


def hostile(route):
    data=route.fetch().json()
    base=data['sites'][0]
    site=dict(base,name=NAME,form=FORM,lat=base['lat']+0.5,lon=base['lon']+0.5,rank=None,
              evidence=[{'keys':['tell',KEY],'note':'Hostile key test.','url':'https://example.org/test'}],
              places=[{'site':NAME,'name':PLACE,'lat':base['lat']+0.5,'lon':base['lon']+0.5,'summary':'A hall.',
                       'source':'https://example.org/test','phase_aliases':[],
                       'evidence':[{'keys':[KEY,'tell'],'note':'Hostile key test.','url':'https://example.org/test'}],
                       'parts':[],'media':[]}],
              phases=[],research=[])
    data['sites'].append(site)
    for event in data.get('events',[]):
        if event['id']=='mount-mazama-eruption':
            event['map'].pop('url',None)
    route.fulfill(status=200,body=json.dumps(data),headers={'content-type':'application/json'})


def injected(page):
    return page.evaluate("document.querySelectorAll('#pwn1,#pwn2,#pwn3,#pwn4,[data-find*=\"<\"],[data-find*=\"&quot;\"]').length")


with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    page=browser.new_page(viewport={'width':1380,'height':845})
    page.set_default_timeout(8000)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.route('**/api/atlas',hostile)
    page.goto(URL)
    page.wait_for_selector('#loading',state='hidden')   # the atlas has loaded and every site has its glyphs
    page.fill('#query','Pwn')
    page.locator('.row',has_text='Pwn').click()
    assert page.inner_text('#detail h2')==NAME,page.inner_text('#detail h2')
    assert FORM in page.inner_text('#detail .siteMeta')
    # The unknown glyph key is not drawn; the known one is.
    assert page.locator('#detail .siteGlyphs [data-find]').evaluate_all('els=>els.map(e=>e.dataset.find)')==['tell']
    assert injected(page)==0
    page.get_by_role('tab',name='Monuments').click()
    page.locator('.placeLink',has_text='Hall').click()
    assert page.inner_text('#detail h2')==PLACE
    assert page.inner_text('#parentSite')=='← '+NAME
    assert NAME in page.inner_text('#explorePlaces')
    assert injected(page)==0
    # The Mazama event map has a credit but, here, no URL.
    page.locator('#eventMarks button',has_text='Mazama').click()
    page.wait_for_selector('#eventData:visible')
    assert 'undefined' not in page.inner_text('#eventBody')
    assert not page.locator('#eventBody a[href*=undefined]').count()
    assert not errors,errors
    browser.close()
print('escaping ok')
