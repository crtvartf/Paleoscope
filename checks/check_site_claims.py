"""Private research integration on the site board, using fixture data only."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    for width in (1380,390):
        page=browser.new_page(viewport={'width':width,'height':845})
        page.set_default_timeout(8000)
        def reply(route):
            data=route.request.post_data_json
            if data['action']!='site-claims':
                route.continue_()
                return
            assert data['site']=='Giza'
            citation=dict(id=34,title='Survey',credit='Team',locator='Section 3',quote='Original passage',url='https://example.org/study')
            claim=dict(claim='A reported contour.',category='interpretation',topics=['Sphinx'],glyphHints=['statue'],citations=[citation])
            route.fulfill(json={'report':dict(findings=[claim],flagged=[dict(claim,claim='Uncertain object',screen='wrong_or_uncertain_site')],comparisons=[])})
        page.route('**/api/research',reply)
        page.goto(URL+'/#site=Giza')
        page.wait_for_selector('#openBoard')
        assert not page.locator('#openAI').count()
        assert not page.locator('.featureSupport').count()
        page.click('#siteTab1')
        page.locator('.placeLink').first.click()
        assert 'Original entrance' in page.inner_text('#placeParts')
        page.click('#openLibrary')
        page.click('[data-kind=Videos]')
        assert '4222s' in page.get_attribute('#sourceRows a','href')
        page.click('[data-kind=Images]')
        assert 'Khafre' not in page.inner_text('#sourceRows')
        assert page.locator('#sourceRows article').count()==4
        page.click('#library .close')
        page.click('#addFind')
        page.click('#chooseClaim summary')
        page.fill('#claimLookup','Uncertain object')
        page.locator('#claimMatches button',has_text='Uncertain object').first.click()
        assert page.input_value('#findSource')=='https://example.org/study'
        page.click('#finds .close')
        page.click('#parentSite')
        page.click('#openBoard')
        if width<=740:page.click('#toggleClaims')
        page.select_option('#claimFilter','draft')
        assert 'A reported contour' in page.inner_text('#claimList')
        assert 'Uncertain object' not in page.inner_text('#claimList')
        page.click('#claimList [title="Link claim to feature"]')
        assert page.input_value('#findNote')=='A reported contour.'
        page.select_option('#findType','tool')
        page.click('#findForm [type=submit]')
        assert page.locator('#detail [data-find=tool]').count()==1
        page.click('#claimList .sources')
        assert 'Original passage' in page.inner_text('#boardSources')
        page.keyboard.press('Escape')
        assert not page.locator('#claimList .placeClaim').count()
        page.locator('#claimList article').first.press('Enter')
        assert page.locator('.paper').count()==1
        if width<=740:page.click('#toggleClaims')
        page.select_option('#claimFilter','review')
        assert 'Check location' in page.text_content('#claimList'),page.text_content('#claimList')
        page.close()
        print(width,'site claims passed')
