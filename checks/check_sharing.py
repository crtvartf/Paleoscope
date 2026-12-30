"""Public view links and private workspace round trip in clean browser contexts."""
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL

with sync_playwright() as pw, TemporaryDirectory() as tmp:
    browser = pw.chromium.launch(executable_path=BROWSER, args=['--disable-webgl'])
    phone = browser.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True)
    phone.set_default_timeout(4500)
    phone.goto(URL+'/#bp=4500&rivers=1&site=Giza')
    phone.wait_for_selector('#riverView:enabled',state='attached')
    phone.tap('#share')
    assert 'site=Giza' in phone.input_value('#viewLink')
    phone.tap('#sharing .close')
    phone.tap('#detail .close')
    assert phone.is_visible('#riverDock') and phone.is_checked('#rivers')
    phone.close()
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
    # A monument card has its own Share and Save: the link reopens that monument, and a saved
    # monument is listed under Saved without saving its whole site.
    page.click('#siteTab1')
    page.locator('#sitePane1 button',has_text='Pyramid of Khafre').click()
    page.wait_for_selector('#detail h2:text-is("Pyramid of Khafre")')
    page.click('#detail .save')
    assert page.get_attribute('#detail .save','aria-pressed')=='true'
    page.click('#share')
    monument = page.input_value('#viewLink')
    assert 'site=Giza' in monument and 'place=Pyramid+of+Khafre' in monument
    page.click('#sharing .close')
    other.goto(monument)
    other.reload()
    other.wait_for_selector('#detail h2:text-is("Pyramid of Khafre")')
    page.click('nav [data-tab=saved]')
    assert page.locator('#results .row').all_inner_texts()==['Pyramid of Khafre\nGiza · Egypt'],page.locator('#results .row').all_inner_texts()
    page.locator('#results .row').click()
    page.wait_for_selector('#detail h2:text-is("Pyramid of Khafre")')
    page.click('#detail .save')
    page.click('nav [data-tab=atlas]')
    # Every pin is drawn alike: no dashed ring marks undated or filtered sites.
    assert not page.locator('.pin.uncertain').count()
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
    # The three workspace buttons wrap on a phone instead of pushing the dialog sideways.
    assert other.eval_on_selector('#workspace','d=>d.scrollWidth<=d.clientWidth+1')
    # With nothing to export, the button explains why and downloads no empty file.
    downloads=[]
    other.on('download',downloads.append)
    other.click('#exportResearch')
    other.locator('#backupResult',has_text='Nothing to export yet').wait_for()
    other.wait_for_timeout(300)
    assert not downloads,downloads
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
    # Export my research: personal claim with a source, linked to a feature, plus a link to a dataset claim.
    page.evaluate("""() => {
        localStorage.setItem('paleoscope.board.v1.Giza',JSON.stringify({nodes:[],edges:[],
          claims:[{id:'c1',name:'Mine',text:'A narrow shaft meets the lower chamber.',url:'https://example.org/shaft',symbol:'shaft',label:'Personal'},
                  {id:'c2',name:'Unsourced',text:'No source yet.',url:'',symbol:'shaft',label:'Personal'}]}))
        localStorage.setItem('paleoscope.finds.v1',JSON.stringify({Giza:[
          {key:'tool',note:'A narrow shaft meets the lower chamber.',url:'https://example.org/shaft',claim:'c1'},
          {key:'bead',note:'Beads were found.',url:'https://example.org/beads',claim:'giza-0123abcd'}]}))
        // Personal sites: a dated one exports as a phase, an undated one as an observation without dates.
        localStorage.setItem('paleoscope.sites.v1',JSON.stringify([
          {name:'Test Mound',country:'Nowhere',lat:1,lon:2,summary:'A dated mound.',age:5200,source:'https://example.org/mound',feature:'tell'},
          {name:'Test Ridge',country:'Nowhere',lat:3,lon:4,summary:'An undated ridge.',age:null,source:'https://example.org/ridge',feature:''}]))
    }""")
    with page.expect_download() as research:
        page.click('#exportResearch')
    out = Path(tmp)/'research.json'
    research.value.save_as(out)
    import json
    doc = json.loads(out.read_text())
    assert doc['format'] == 'paleoscope-research/1'
    claims = {c['note']: c for s in doc['sites'] if s['site'] == 'Giza' for c in s['claims']}
    mine = claims['A narrow shaft meets the lower chamber.']
    assert mine['glyphs'] == ['shaft', 'tool'] and mine['author'] == 'person'
    assert mine['source']['url'] == 'https://example.org/shaft' and mine['id'].startswith('giza-')
    assert claims['Beads were found.']['id'] == 'giza-0123abcd' and claims['Beads were found.']['glyphs'] == ['bead']
    assert 'No source yet.' not in claims and 'private draft' not in out.read_text()
    personal = {s['site']: s['claims'][0] for s in doc['sites'] if s['site'] in ('Test Mound', 'Test Ridge')}
    dated, undated = personal['Test Mound'], personal['Test Ridge']
    assert (dated['kind'], dated['young'], dated['old'], dated['glyphs']) == ('phase', 5200, 5200, ['tell']), dated
    assert dated['part']
    assert (undated['kind'], undated['young'], undated['old']) == ('observation', -1, -1), undated
    page.locator('#backupResult', has_text='Exported 4 claims').wait_for()
    browser.close()
