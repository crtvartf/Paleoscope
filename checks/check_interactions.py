"""Pointer, keyboard, storage and isolation checks for the two workspaces."""
from playwright.sync_api import sync_playwright
from browser_checks import URL,BROWSER
from check_history import select

KEY='paleoscope.board.v1.Giza'

def drag(p,selector,dx,dy,cancel=False):
    box=p.locator(selector).first.bounding_box()
    x,y=box['x']+box['width']/2,box['y']+box['height']/2
    p.mouse.move(x,y)
    p.mouse.down()
    p.mouse.move(x+dx,y+dy,steps=6)
    if cancel:p.dispatch_event('#surface','pointercancel',{'pointerId':1})
    p.mouse.up()

def state(p):
    return p.evaluate('k=>JSON.parse(localStorage.getItem(k))',KEY)

def draw(p):
    p.click('#openBoard')
    p.wait_for_selector('#board[open]')

def add(p,s):
    p.click('#addNote')
    p.fill('#noteInput',s)
    p.keyboard.press('Enter')

def check(p):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(URL)
    p.wait_for_selector('.pin:visible')
    select(p,'Giza')
    draw(p)
    p.dblclick('#surface')
    p.fill('#noteInput','A')
    p.keyboard.press('Enter')
    add(p,'B')
    nodes=p.locator('.paper')
    assert nodes.count()==2
    drag(p,'.paper',-55,45)
    a=state(p)
    drag(p,'.paper',30,20,True)
    assert a==state(p)
    p.click('#linkCards')
    nodes.first.click()
    nodes.last.click()
    shades=set()
    for kind in ('Related','Supports','Challenges'):
        p.select_option('.edgeLabel select',kind)
        shades.add(p.eval_on_selector('#edges path','el=>getComputedStyle(el).stroke'))
    assert len(shades)==3
    assert state(p)['edges'][0]['type']=='Challenges'
    p.click('#groupCards')
    nodes.first.click()
    nodes.last.click()
    p.click('#groupCards')
    drag(p,'.paper',55,-32)
    b=state(p)
    assert all(n['x']>m['x'] and n['y']<m['y'] for m,n in zip(a['nodes'],b['nodes']))
    p.click('.clusterBox button')
    assert not p.locator('.clusterBox').count()
    nodes.first.click()
    p.click('#removePicked')
    assert nodes.count()==1 and not state(p)['edges']
    p.keyboard.press('Control+z')
    assert nodes.count()==2 and state(p)['edges']
    nodes.first.dblclick()
    p.fill('#noteInput','Changed')
    p.keyboard.press('Enter')
    assert 'Changed' in nodes.first.text_content()
    p.click('.edgeLabel button')
    assert not state(p)['edges']
    p.click('#leaveBoard')
    for _ in range(3):
        draw(p)
        p.keyboard.press('Escape')
        p.wait_for_selector('#board',state='hidden')
    draw(p)
    p.click('#newClaim')
    p.fill('#claimText','New claim')
    p.click('#saveClaim')
    assert nodes.count()==3
    p.locator('#claimList button',has_text='Edit').first.click()
    p.fill('#claimText','Revised claim')
    p.click('#saveClaim')
    nodes.last.click()
    assert 'Revised claim' in p.inner_text('#claimPreview')
    assert state(p)['claims'][0]['text']=='Revised claim'
    p.once('dialog',lambda d:d.accept())
    p.locator('#claimList button',has_text='Edit').first.click()
    p.click('#deleteClaim')
    assert nodes.count()==2 and not state(p)['claims']
    prior=state(p)
    p.evaluate("""() => {
      window.orig=Storage.prototype.setItem
      Storage.prototype.setItem=()=>{throw new DOMException('full','QuotaExceededError')}
    }""")
    add(p,'Do not lose this')
    assert p.is_visible('#noteInput') and 'Storage full' in p.inner_text('#boardSaved')
    assert state(p)==prior
    p.evaluate('() => {Storage.prototype.setItem=window.orig}')
    p.press('#noteInput','Enter')
    assert nodes.count()==3
    p.evaluate('k=>localStorage.removeItem(k)',KEY)
    p.click('#undoBoard')
    assert 'elsewhere' in p.inner_text('#boardSaved') and not state(p)
    p.click('#leaveBoard')
    p.evaluate("k=>localStorage.setItem(k,'{bad')",KEY)
    draw(p)
    assert 'preserved' in p.inner_text('#boardSaved')
    p.click('#leaveBoard')
    assert p.evaluate("k=>localStorage.getItem(k)",KEY)=='{bad'
    p.click('#openHistory')
    before=p.inner_text('#axis')
    drag(p,'#axis',80,0)
    assert before!=p.inner_text('#axis')
    p.click('#fitHistory')
    # Schoch's 12,000 BP proposal and the modern 0 BP records are points; the rest are periods.
    assert p.locator('.phaseBar.instant').count()==2
    assert p.locator('.phaseBar:not(.instant)').count()==4
    p.locator('#earthCursor').fill('12000')
    assert p.input_value('#sea')=='12000'
    p.locator('.phaseBar').last.click()
    p.click('#zoomPhase')
    assert before!=p.inner_text('#axis')
    assert not errors,errors
    print('Board and history interaction checks passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
        p=browser.new_page(viewport={'width':1380,'height':845})
        p.set_default_timeout(6500)
        check(p)
