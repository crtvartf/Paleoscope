"""North Sea survey loads on request, supports inspection and clears on reset."""
from browser_checks import URL,BROWSER,wait_until
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    for mode,width in [('--disable-webgl',1360),('--enable-unsafe-swiftshader',390)]:
        browser=pw.chromium.launch(executable_path=BROWSER,args=[mode])
        page=browser.new_page(viewport=dict(width=width,height=860))
        calls=[]; errors=[]
        page.on('request',lambda r:calls.append(r.url) if '/api/doggerland' in r.url else None)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('**/api/research',lambda route:route.continue_() if route.request.post_data_json['action']=='area'
                   else route.fulfill(json={'provider':'server','phase':'idle','candidates':[],'warnings':[]}))
        page.goto(URL)
        page.wait_for_selector('.pin:visible')
        page.set_default_timeout(5000)
        page.click('#countries > summary')
        page.click('#areasTab')
        assert not calls and not page.locator('#display #dog').count()
        page.select_option('#areaSelect','doggerland')
        page.wait_for_selector('#dogKey',state='attached')
        page.click('#askAI')
        page.wait_for_selector('#aiTargets button')
        assert 'Doggerland' in page.inner_text('#aiTargets')
        page.click('#aiDesk .close')
        wait_until(page,"document.querySelector('#dogSource').hasAttribute('href')")
        assert len(calls)==1
        assert 'University of Bradford' in page.text_content('#dogKey')
        assert page.input_value('#sea')=='0'
        page.locator('#sea').fill('12000')
        # Locate a visible peat marker on the actual overlay, independent of screen size.
        page.wait_for_timeout(1200)
        page.evaluate("""() => {window.peat=()=>{
          const c=document.querySelector('#traces'),ctx=c.getContext('2d')
          const {width:w,height:h}=c,data=ctx.getImageData(0,0,w,h).data
          for(let y=70;y<h-150;y++)for(let x=w>740?325:24;x<w-30;x++){
            const i=(y*w+x)*4
            if(data[i]===255&&data[i+1]===184&&data[i+2]===95&&data[i+3]===255)
              return {x:x*c.clientWidth/w,y:y*c.clientHeight/h}
          }
        }}""")
        wait_until(page,'!!peat()',timeout=5000)
        page.locator('#earth').click(position=page.evaluate('peat()'))
        assert 'Peat' in page.text_content('#dogInfo')
        assert 'wetland' in page.inner_text('#dogInfo')
        assert '10 km' in page.inner_text('#dogComparison')
        assert not page.is_visible('#dogRecord')
        page.click('#dogInfo summary')
        assert 'measured' in page.inner_text('#dogInfo').lower()
        page.click('#dogNearby')
        page.wait_for_selector('#aiMatches:visible')
        assert '150 km' in page.inner_text('#aiTargets')
        page.click('#aiArea')
        assert page.is_visible('#aiDraw') and page.is_visible('#layers')
        page.keyboard.press('Escape')
        page.click('#aiDesk .close')
        page.click('#dogClose')
        if width<740:page.click('#countries > summary')
        page.uncheck('#dogLegend input[value=peat]')
        wait_until(page,'!peat()')
        page.check('#dogLegend input[value=peat]')
        wait_until(page,'!!peat()')
        page.select_option('#areaSelect','azores')
        assert not page.is_visible('#dogKey')
        if width<740:page.click('#countries > summary')
        assert page.inner_text('#regionName')=='Azores'
        page.click('#areaNearby')
        page.wait_for_selector('#aiMatches:visible')
        assert page.inner_text('#regionName')=='Azores' and '300 km' in page.inner_text('#aiTargets')
        page.click('#aiDesk .close')
        page.select_option('#areaSelect','doggerland')
        if width<740:page.click('#countries > summary')
        page.click('#countriesTab')
        page.get_by_label('Egypt',exact=True).check()
        assert page.input_value('#areaSelect')==''
        assert page.inner_text('#regionName')=='Egypt'
        assert len(calls)==1 and not errors,errors
        print(width, 'passed')
        browser.close()
