"""Typing a search while the atlas is still loading raises no page error, and the search works once it loads.
The research panel module is held back for a moment so the typing lands inside the loading window."""
from time import sleep
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL


def slow(route):
    sleep(1.5)   # Playwright serves routes on its own thread, so this delays only ai.js
    route.continue_()


with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
    for width in (1380,390):
        page=browser.new_page(viewport={'width':width,'height':845})
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.route('**/ai.js*',slow)
        # Type from inside the page every few milliseconds until the atlas has loaded.
        page.add_init_script("""window.__typed=0
          const timer=setInterval(()=>{
            const query=document.querySelector('#query'),loading=document.querySelector('#loading')
            if(!query||!loading)return
            if(loading.hidden)return clearInterval(timer)
            query.value=query.value==='Giza'?'Giz':'Giza'
            query.dispatchEvent(new Event('input',{bubbles:true}))
            window.__typed++
          },10)""")
        page.goto(URL)
        page.wait_for_selector('#loading',state='hidden',timeout=30000)
        typed=page.evaluate('window.__typed')
        assert typed>20,typed
        assert not errors,errors
        page.fill('#query','Giza')
        page.locator('.row',has_text='Giza').first.click()
        assert page.inner_text('#detail h2')=='Giza'
        assert not errors,errors
        page.close()
    browser.close()
print('early search passed')
