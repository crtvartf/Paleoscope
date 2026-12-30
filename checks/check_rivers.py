"""Exercise the actual projected paths, evidence, share links and controls."""
from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL, wait_until


def tap(page, lon, lat):
    page.wait_for_timeout(300)
    x,y = page.evaluate("""async coords=>{
      const region=await import('./region.js?v=2')
      const [x,y]=region.project(coords[1],coords[0])
      return [x,y+document.getElementById('earth').getBoundingClientRect().top]
    }""",[lon,lat])
    page.mouse.click(x,y)


def check(p):
    errors=[]
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.route('https://**', lambda r:r.abort())
    p.goto(URL+'/#bp=4400&rivers=1&river=ahramat&markers=0&satellite=0')
    p.wait_for_selector('#riverView:enabled')
    wait_until(p,"document.querySelector('#riverTitle').textContent==='Ahramat branch'")
    assert p.input_value('#sea')=='4400'
    assert 'within context' in p.text_content('#riverText')
    assert p.locator('#riverText a').count()==3
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    tap(p,31.23958,29.71708)
    assert 'Mapped reach' in p.inner_text('#riverText')
    assert p.is_visible('#shareMap')
    p.click('#shareMap')
    link=p.input_value('#viewLink')
    assert 'site=' not in link and 'region=landscape' in link and 'markers=0' in link
    other=p.context.browser.new_page(viewport=p.viewport_size)
    other.route('https://**', lambda r:r.abort())
    other.goto(link)
    other.wait_for_selector('#riverInfo[open]')
    assert 'Mapped reach' in other.inner_text('#riverText')
    assert other.input_value('#sea')=='4400' and other.is_visible('#region')
    other.close()
    p.click('#sharing .close')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    p.locator('#sea').evaluate("e=>{e.value=7500;e.dispatchEvent(new Event('input'))}")
    assert 'outside context' in p.text_content('#riverText')
    p.uncheck('#tracesAll')
    p.select_option('#riverView','howar')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    tap(p,29.07,17.42)
    assert '7,781–7,441' in p.inner_text('#riverText')
    p.locator('#riverText summary').first.click()
    assert 'C14' in p.inner_text('#riverText')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    p.locator('#sea').evaluate("e=>{e.value=8000;e.dispatchEvent(new Event('input'))}")
    tap(p,26.65,18.18)
    assert p.inner_text('#riverTitle')=='Atrun'
    assert '3 samples' in p.inner_text('#riverText') and 'Row 1191' not in p.inner_text('#riverText')
    p.get_by_text('Sample dates',exact=False).first.click()
    assert 'Row 1191' in p.inner_text('#riverText') and '8,344–7,878 BP' in p.inner_text('#riverText')
    p.get_by_text('Other dates here',exact=False).first.click()
    assert p.locator('#riverText button').count()==6
    p.get_by_role('button',name='View 7,450 BP').click()
    assert p.input_value('#sea')=='7450' and p.inner_text('#riverTitle')=='Atrun'
    p.locator('#riverText summary').last.click()
    assert p.is_visible('#riverText a') and p.locator('#riverDock').evaluate('d=>d.scrollWidth<=d.clientWidth')
    p.locator('#sea').evaluate("e=>{e.value=7500;e.dispatchEvent(new Event('input'))}")
    p.select_option('#riverView','kufrah')
    assert p.is_checked('#tracesAll') and p.input_value('#sea')=='7500'
    assert 'Undated' in p.text_content('#riverText')
    p.select_option('#riverView','tamanrasett')
    assert p.input_value('#sea')=='9000'
    p.select_option('#riverView','overview')
    assert p.input_value('#sea')=='7500'
    p.select_option('#riverView','megachad')
    assert 'Mega-Chad' in p.inner_text('#riverTitle')
    p.uncheck('#riverSamples')
    p.uncheck('#riverModern')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    tap(p,16.9,16.4)
    p.locator('#riverText summary').first.click()
    assert p.is_visible('#riverText') and 'Mayo Kebbi' in p.inner_text('#riverText')
    assert 'Modelled extent' in p.inner_text('#riverText')
    p.locator('#sea').evaluate("e=>{e.value=3500;e.dispatchEvent(new Event('input'))}")
    assert 'outside context' in p.text_content('#riverText')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    p.uncheck('#tracesAll')
    for key in ['timbuktu','nubia','faiyum','shati']:
        p.select_option('#riverView',key)
        assert 'Modelled extent' in p.text_content('#riverText')
        assert 'within context' in p.text_content('#riverText')
    p.select_option('#riverView','azawagh')
    assert p.is_checked('#tracesAll') and 'terrain' in p.text_content('#riverText')
    p.uncheck('#tracesAll')
    date=p.input_value('#sea')
    p.select_option('#riverView','richat')
    assert p.is_checked('#tracesAll') and p.input_value('#sea')==date
    assert 'Copernicus' in p.text_content('#riverText') and 'ETOPO' not in p.text_content('#riverText')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    tap(p,-11.42566,21.10261)
    assert 'El Guelb' in p.inner_text('#riverTitle')
    assert 'salt flat' in p.inner_text('#riverText')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    tap(p,-11.415,21.2272)
    assert 'Oued Akerdil' in p.inner_text('#riverTitle')
    assert 'undated' in p.inner_text('#riverText')
    assert p.locator('#riverDock').evaluate('d=>d.scrollWidth<=d.clientWidth')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    tap(p,-11.191,21.135)
    assert 'Touijinit' in p.inner_text('#riverTitle')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    tap(p,-11.3944,21.0831)
    assert 'Main drainage' in p.inner_text('#riverText')
    p.uncheck('#tracesAll')
    p.locator('#sea').evaluate("e=>{e.value=8800;e.dispatchEvent(new Event('input'))}")
    for key,lon,lat,name in [
        ('adrar',-12.362,20.463,'Chinguetti'), ('baten',-12.123,21.122,'Chemchane'),
        ('seguellil',-13.065,20.49,'Seguellil'), ('ouarane',-10.91,21.24,'Tenouarad'),
        ('khatt',-11.442,19.477,'El Khatt')]:
        p.select_option('#riverView',key)
        assert p.is_checked('#tracesAll') and p.input_value('#sea')=='8800'
        assert 'Undated' in p.text_content('#riverText') and 'WorldDEM-90' in p.text_content('#riverText')
        p.locator('#riverInfo').evaluate('d=>d.open=false')
        tap(p,lon,lat)
        assert p.inner_text('#riverTitle')==name, (key,p.inner_text('#riverTitle'))
    p.select_option('#riverView','ouarane')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    tap(p,-10.9662,20.3863)
    assert '≥150 km²' in p.inner_text('#riverText')
    p.locator('#riverInfo').evaluate('d=>d.open=false')
    p.check('#riverSamples')
    tap(p,-10.75,20.35)
    assert '8,991–8,629' in p.inner_text('#riverText')
    p.select_option('#riverView','nile')
    assert p.is_checked('#riverModern')
    p.click('#leaveRivers')
    assert p.is_hidden('#riverDock') and not p.is_checked('#rivers')
    p.click('#display summary')
    p.check('#rivers')
    p.wait_for_selector('#riverView:enabled')
    p.click('#brand')
    assert p.is_hidden('#riverDock')
    assert not errors,errors


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
        for width,ratio in [(1320,1),(390,2)]:
            p=browser.new_page(viewport={'width':width,'height':844},device_scale_factor=ratio)
            check(p)
            p.close()
            print(width,'rivers passed')
