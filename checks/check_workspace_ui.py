"""Private feedback, gallery and panel checks in disposable browser profiles."""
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
        page.click('#feedback')
        page.fill('#issueText','<test> sample')
        page.click('#saveIssue')
        page.locator('#reports summary',has_text='<test> sample').wait_for()
        page.reload()
        page.click('#feedback')
        page.locator('#reports summary',has_text='<test> sample').wait_for()
        assert not page.locator('#reports test').count()
        page.close()
        print(width,'workspace passed')
