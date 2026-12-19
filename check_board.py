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
    p.fill('#claimSearch','sphinx')
    p.locator('#claimList .placeClaim').first.click()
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
    assert '<b>test</b>' in cards.last.text_content()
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
    p.click('#addNote')
    p.fill('#claimText','Remember the quarry')
    p.click('#saveClaim')
    assert cards.count()==3
    p.click('#undoBoard')
    assert cards.count()==2
    p.click('#redoBoard')
    assert cards.count()==3
    p.keyboard.press('Escape')
    board('Yumuktepe')
    assert cards.count()==0
    board('Giza')
    assert cards.count()==3
    assert p.locator('#edges path').count()==1
    assert p.locator('.clusterBox').count()==1
    assert p.eval_on_selector('#board','e=>e.scrollWidth<=e.clientWidth+1')
    assert not errors,errors
    print(width,'board passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
        for width in (1380,390):
            p=browser.new_page(viewport={'width':width,'height':845})
            check(p,width)
            p.close()
