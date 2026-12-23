"""Site panel, library and claim-to-feature linking, using the committed dataset only."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    for width in (1380,390):
        page=browser.new_page(viewport={'width':width,'height':845})
        page.set_default_timeout(8000)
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
        page.fill('#claimLookup','Khufu')
        match=page.locator('#claimMatches button').first
        match.click()
        assert page.input_value('#findNote')
        page.click('#finds .close')
        page.click('#parentSite')
        page.click('#openBoard')
        page.wait_for_selector('#board[open]')
        # A research claim shows its verbatim quote, and + Feature prefills the feature form.
        if width<=740:page.click('#toggleClaims')
        page.fill('#claimSearch','Khufu')
        row=page.locator('#claimList article',has=page.locator('small',has_text='Curated source')).first
        row.locator('button',has_text='Sources').click()
        assert page.locator('#claimEvidence blockquote').first.inner_text().strip()
        page.click('#boardSources .close')
        note=row.locator('p').first.inner_text()
        row.locator('button',has_text='+ Feature').click()
        page.wait_for_selector('#finds[open]')
        assert page.input_value('#findNote')==note,(page.input_value('#findNote'),note)
