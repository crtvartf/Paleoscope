"""Check the per-site canvas without using paid models or a real user's storage."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER,URL
from check_history import select

def check(p,width):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    def board(name):
        p.goto(URL)
        p.wait_for_selector('.pin:visible')
        select(p,name)
        p.click('#openBoard')
        p.wait_for_selector('#board[open]')
    p.set_default_timeout(5000)
    board('Giza')
    assert p.locator('#claimList article').count()>5
    assert p.locator('#claimList article .claimGlyph svg').count()>=p.locator('#claimList article').count()
    assert not p.locator('#claimList [title="Show more claims"]').count()
    listing=p.locator('#claimList').text_content()
    assert 'Site overview' not in listing and 'Counterpoint' not in listing
    for name in ['Great Pyramid of Khufu','Pyramid of Khafre','Pyramid of Menkaure','Human remains']:
        assert name in listing,name
    assert not p.locator('#claimList a').count()
    if width>740:
        assert p.locator('#claimShelf').bounding_box()['x']>p.locator('#surface').bounding_box()['x']
    assert p.locator('#surface').bounding_box()['height']>p.locator('#board').bounding_box()['height']*.94
    if width<=740:p.click('#toggleClaims')
    p.fill('#claimSearch','Human remains')
    row=p.locator('#claimList article').first
    assert row.locator('.claimTitle').inner_text()=='Human remains · Osiris Shaft'
    row.locator('.claimTitle').click()
    assert row.locator('.claimTitle').get_attribute('aria-expanded')=='true'
    row.locator('.sources').click()
    assert 'Osiris Shaft' in p.inner_text('#boardSourceTitle')
    for _ in range(2):
        p.fill('#boardSourceURL','https://example.net/human-remains')
        p.click('#appendSource')
        assert p.locator('#boardSources a').count()==2
    p.keyboard.press('Escape')
    p.fill('#claimSearch','sphinx')
    assert not p.locator('#claimList .placeClaim').count()
    p.locator('#claimList article').first.press('Enter')
    assert p.locator('.paper').count()==1
    p.click('#newClaim')
    p.fill('#claimText','A <b>test</b> claim')
    p.fill('#claimURL','javascript:alert(1)')
    p.click('#saveClaim')
    assert p.is_visible('#claimText')
    p.fill('#claimURL','https://example.org/study')
    p.click('#saveClaim')
    cards=p.locator('.paper')
    assert cards.count()==2
    assert cards.last.bounding_box()['width']<75
    assert cards.first.locator('.nodeName').inner_text()==cards.first.get_attribute('aria-label')
    assert cards.first.locator('.nodeName').bounding_box()['y']<cards.first.bounding_box()['y']
    assert not p.is_visible('#claimPreview')
    cards.last.click()
    assert '<b>test</b>' in p.inner_text('#claimPreview')
    assert not p.locator('#claimPreview b').count()
    p.click('#claimPreview .sources')
    assert p.locator('#boardSources a').count()==1
    p.fill('#boardSourceURL','javascript:alert(1)')
    p.click('#appendSource')
    assert p.locator('#boardSources a').count()==1
    p.fill('#boardSourceURL','https://example.net/another')
    p.click('#appendSource')
    assert p.locator('#boardSources a').count()==2
    p.keyboard.press('Escape')
    p.click('#fitBoard')
    p.click('#linkCards')
    cards.first.click()
    cards.last.click()
    assert p.locator('#edges path').count()==1
    p.click('#groupCards')
    cards.first.click()
    cards.last.click()
    p.click('#groupCards')
    assert p.locator('.clusterBox').count()==1
    title=p.locator('.groupName')
    title.dblclick()
    p.fill('.clusterBox input','Sphinx evidence')
    p.keyboard.press('Enter')
    assert title.inner_text()=='Sphinx evidence'
    p.click('#undoBoard')
    assert 'Group' in title.inner_text()
    p.click('#redoBoard')
    title.dblclick()
    p.fill('.clusterBox input','Discard')
    p.keyboard.press('Escape')
    assert title.inner_text()=='Sphinx evidence'
    p.click('#addNote')
    p.fill('#noteInput','Remember the quarry')
    p.keyboard.press('Enter')
    assert p.locator('.writing button:not(.port)').count()==0
    assert cards.count()==3
    p.click('#undoBoard')
    assert cards.count()==2
    p.click('#redoBoard')
    assert cards.count()==3
    p.keyboard.press('Escape')
    board('Yumuktepe')
    assert cards.count()==0
    board('Giza')
    assert title.inner_text()=='Sphinx evidence'
    assert cards.count()==3
    cards.nth(1).click()
    p.click('#claimPreview .sources')
    assert p.locator('#boardSources a').count()==2
    p.keyboard.press('Escape')
    if width<=740:p.click('#toggleClaims')
    p.fill('#claimSearch','example.net/human-remains')
    assert p.locator('#claimList article').count()==1
    assert 'Human remains · Osiris Shaft' in p.inner_text('#claimList'),p.inner_text('#claimList')
    assert p.locator('#edges path').count()==1
    assert p.locator('.clusterBox').count()==1
    assert p.eval_on_selector('#board','e=>e.scrollWidth<=e.clientWidth+1')
    p.keyboard.press('Escape')
    board('Baalbek')
    if width<=740:p.click('#toggleClaims')
    assert int(p.inner_text('#claimCount'))>=97,p.inner_text('#claimCount')
    # Every claim is listed at once; the shelf scrolls.
    assert p.locator('#claimList article').count()==int(p.inner_text('#claimCount'))
    assert not p.evaluate("()=>/unreviewed|needs review|research draft/i.test(document.body.innerText)")
    # Curated sources are the default and go unlabelled; only an independent voice is named.
    assert not p.locator('#claimList article small',has_text='Curated source').count()
    p.fill('#claimSearch','Pregnant Woman')
    assert p.locator('#claimList article').count()>=1
    p.keyboard.press('Escape')
    board('Derinkuyu')
    if width<=740:p.click('#toggleClaims')
    p.fill('#claimSearch','proximal')
    p.locator('#claimList article').first.locator('.sources').click()
    # The note restates its quote, so the dialog shows the quote once.
    assert p.locator('#claimEvidence blockquote').count()==1
    assert p.locator('#sourceObservation').is_hidden()
    assert not errors,errors
    print(width,'board passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
        for width in (1380,390):
            p=browser.new_page(viewport={'width':width,'height':845})
            check(p,width)
            p.close()
