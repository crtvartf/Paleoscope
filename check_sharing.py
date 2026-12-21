"""Public view links and private workspace round trip in clean browser contexts."""
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL

with sync_playwright() as pw, TemporaryDirectory() as tmp:
    browser = pw.chromium.launch(executable_path=BROWSER, args=['--disable-webgl'])
    page = browser.new_page()
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    page.fill('#query','Giza')
    page.locator('.row',has_text='Giza').first.click()
    page.evaluate("""() => {
        localStorage.setItem('paleoscope.note.Giza','private draft')
        localStorage.setItem('other','unrelated')
        const sea=document.querySelector('#sea')
        sea.value=12500
        sea.dispatchEvent(new Event('input'))
    }""")
    page.evaluate('''async () => {
        const {putStill,jpeg}=await import('./stills.js')
        await putStill('shot',jpeg(document.createElement('canvas'),300,150))
    }''')
    page.click('#share')
    link = page.input_value('#viewLink')
    assert 'Giza' in link and '12500' in link and 'private' not in link
    other = browser.new_page(viewport={'width':390,'height':844})
    other.goto(link)
    other.wait_for_selector('#detail h2')
    assert other.inner_text('#detail h2')=='Giza' and other.input_value('#sea')=='12500'
    assert not page.locator('#sharing #passphrase').count()
    page.click('#sharing .close')
    page.click('#backup')
    page.fill('#passphrase','long test passphrase')
    with page.expect_download() as download:
        page.click('#exportWorkspace')
    path=Path(tmp)/'test.paleo'
    download.value.save_as(path)
    assert b'private draft' not in path.read_bytes()
    other.click('#openLibrary')
    other.wait_for_selector('#sourceRows a')
    other.click('#library .close')
    other.click('#backup')
    other.fill('#passphrase','wrong passphrase')
    other.set_input_files('#importWorkspace',path)
    other.locator('#backupResult',has_text='Restore failed').wait_for()
    assert other.evaluate("localStorage.length")==0
    other.fill('#passphrase','long test passphrase')
    other.on('dialog',lambda dialog: dialog.accept())
    with other.expect_navigation():
        other.set_input_files('#importWorkspace',path)
    assert other.evaluate("localStorage.getItem('paleoscope.note.Giza')")=='private draft'
    assert other.evaluate("localStorage.getItem('other')") is None
    assert other.evaluate('''async () => (await (await import('./stills.js')).original('shot')).startsWith('data:image/jpeg')''')
    browser.close()
