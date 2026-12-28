"""Check historical shorelines in both renderers against a running preview."""
from playwright.sync_api import sync_playwright
from browser_checks import URL, BROWSER, wait_until


def check(page):
    # Simulate one noisy channel in a zero-depth Caspian sample. Without OffscreenCanvas the grids are decoded on
    # the main thread, where the noise can be injected; check_worker covers the worker path.
    page.add_init_script("""(()=>{
      delete window.OffscreenCanvas
      const proto=CanvasRenderingContext2D.prototype,read=proto.getImageData
      proto.getImageData=function(...args){
        const result=read.apply(this,args)
        if(this.canvas.width===1817&&result.height===256){
          result.data[4*(128*1817+1208)]=1
          window.readDepth=true
        }
        return result
      }
    })()""")
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    count=page.inner_text('#counts')
    page.set_default_timeout(10000)
    page.locator('#eventMarks button',has_text='Storegga').click()
    assert 'Storegga' in page.inner_text('#eventCard')
    assert page.input_value('#sea')=='8150'
    assert page.inner_text('#counts')==count
    page.check('#limitAge')
    assert not page.is_visible('#ageFilter')
    before=page.inner_text('#counts')
    page.locator('#eventMarks button').first.click()
    assert page.inner_text('#counts')!=before
    page.locator('#sea').fill('8150')
    assert page.inner_text('#counts')==before
    assert page.inner_text('#counts')!=count
    page.uncheck('#limitAge')
    assert page.inner_text('#counts')==count
    page.click('#reset')
    page.wait_for_selector('#shelf',state='hidden')
    page.locator('#sea').fill('24000')
    assert '130' in page.inner_text('#level')
    page.wait_for_selector('#shelf:not([hidden])')
    assert page.inner_text('#counts')==count
    # At intermediate zoom Rockall Bank and the adjacent deep water used to
    # blend into one pixel. Check the 6 m bank, the partially covered 28 m edge and 213 m deep water.
    wait_until(page,"document.querySelector('#shelf').innerText.includes('Dashed')")
    page.evaluate("""async()=>{
      const {paintShelf}=await import('./coast.js')
      const canvas=document.createElement('canvas')
      canvas.width=360;canvas.height=420
      const ctx=canvas.getContext('2d')
      window.caspian=()=>{
        ctx.clearRect(0,0,360,420)
        paintShelf(ctx,-227*60,-44*60,360*60,180*60)
        return ctx.getImageData(0,0,360,420).data.some((v,i)=>i%4===3&&v>50)
      }
      caspian()
    }""")
    wait_until(page,'window.readDepth')
    assert not page.evaluate('caspian()')
    page.wait_for_selector('#shelf',state='hidden',timeout=4000)
    page.locator('#sea').fill('23500')
    page.wait_for_selector('#shelf:not([hidden])')
    page.locator('#sea').fill('24000')
    for width,height in [(500,400),(3072,2048)]:
        bank,edge,sea=page.evaluate("""async ([width,height])=>{
          const {paintShelf}=await import('./coast.js')
          const canvas=document.createElement('canvas')
          canvas.width=width;canvas.height=height
          const ctx=canvas.getContext('2d')
          // Align grid nodes with pixel centres.
          const x=width/2+.5-2484,y=height/2+.5-466
          paintShelf(ctx,x,y,5400,2700)
          const pixels=ctx.getImageData(width/2-1,height/2,3,1).data
          return [pixels[3],pixels[7],pixels[11]]
        }""",[width,height])
        assert bank>200 and edge>sea+80 and sea<120,(bank,edge,sea)
    # Follow the outer Black Sea shelf from 29°E to 32°E, including the
    # tile join at 30°E. Thin dashes should alternate with clear gaps.
    for width,height in [(4096,2048),(7560,4500)]:
        coverage,thin,runs=page.evaluate("""async ([w,h])=>{
          const {paintShelf}=await import('./coast.js')
          const canvas=document.createElement('canvas')
          canvas.width=Math.floor(3*w/360);canvas.height=Math.ceil(3*h/180)
          const ctx=canvas.getContext('2d')
          ctx.fillStyle='#152733';ctx.fillRect(0,0,canvas.width,canvas.height)
          paintShelf(ctx,-209*w/360,-44.5*h/180,w,h)
          const pixels=ctx.getImageData(0,0,canvas.width,canvas.height).data
          let visible=0,thin=0,runs=0,prev=false
          for(let x=0;x<canvas.width;x++){
            let bright=0
            for(let y=0;y<canvas.height;y++){
              if(pixels[(y*canvas.width+x)*4+1]>110)bright++
            }
            if(bright&&!prev)runs++
            prev=!!bright
            if(bright)visible++
            if(bright>0&&bright<=3)thin++
          }
          return [visible/canvas.width,thin/visible,runs]
        }""",[width,height])
        assert .36<coverage<.85 and thin>.8 and runs>=4,(width,coverage,thin,runs)
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'United Kingdom')
    page.click('#display summary')
    page.check('#relief')
    # A point on Dogger Bank is now submerged but shallower than 120 m.
    # The relief and shelf tiles load asynchronously, so wait for the drawn state, never a fixed delay.
    dogger="""async()=>{
          const region=await import('./region.js?v=2')
          const canvas=document.querySelector('#region')
          const [x,y]=region.project(54.7,2.4)
          return [...canvas.getContext('2d').getImageData(x,y,1,1).data].slice(0,3)
        }"""
    def pixel():
        return page.evaluate(dogger)
    def wait_for_pixel(test):
        try:
            wait_until(page,f"async()=>{{const [red,green,blue]=await ({dogger})();return {test}}}",timeout=10000)
        except AssertionError:
            raise AssertionError((test,pixel()))
    wait_for_pixel('red<blue&&blue<green&&green<110')
    page.uncheck('#coasts')
    wait_for_pixel('green<80')
    assert page.input_value('#sea')=='24000'
    page.check('#coasts')
    page.click('#reset')
    wait_for_pixel('red<green&&green<blue&&green<80')
    page.evaluate("document.getElementById('back').click()")
    page.locator('#sea').fill('21000')
    page.evaluate("async name=>(await import('./region.js?v=2')).select(name)",'Sweden')
    def wait_for_ice(expected):
        wait_until(page,"""async expected=>{
          const {project}=await import('./region.js?v=2')
          const [x,y]=project(61,15)
          const canvas=document.querySelector('#traces')
          const d=canvas.width/canvas.clientWidth
          const alpha=canvas.getContext('2d').getImageData(x*d,y*d,1,1).data[3]
          return expected?alpha>100:alpha===0
        }""",arg=expected)
    wait_for_ice(True)
    page.uncheck('#glaciers')
    wait_for_ice(False)
    page.check('#glaciers')
    page.locator('#eventMarks button').first.click()
    wait_for_ice(True)
    page.click('#reset')
    wait_for_ice(False)
    page.wait_for_timeout(500)
    page.click('#brand')
    assert page.input_value('#sea')=='0'
    # At 1.3× on a wide display a world texel spans more than two pixels.
    page.set_viewport_size(dict(width=1920,height=1080))
    page.locator('#sea').fill('17700')
    page.evaluate("async ()=>(await import('./globe.js?v=2')).move(47,19,1.3)")
    wait_until(page,"document.querySelector('#position').textContent.includes('47.00°N  19.00°E  ·  1.3×')")
    assert page.get_attribute('#earth','data-detail')=='local'
    page.fill('#query','submerged site')
    assert page.locator('.row').count()>=2


def check_worker(page):
    """The default path decodes the shelf in a worker; it must draw the same banks and seas."""
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    assert page.evaluate("typeof OffscreenCanvas!=='undefined'")
    page.locator('#sea').fill('23500')
    page.wait_for_selector('#shelf:not([hidden])',timeout=10000)
    page.locator('#sea').fill('24000')
    # Tiles load on first paint, so paint until Rockall Bank appears.
    paint="""async ()=>{
      const {paintShelf}=await import('./coast.js')
      const canvas=document.createElement('canvas')
      canvas.width=500;canvas.height=400
      const ctx=canvas.getContext('2d')
      paintShelf(ctx,250.5-2484,200.5-466,5400,2700)
      const pixels=ctx.getImageData(249,200,3,1).data
      return [pixels[3],pixels[7],pixels[11]]
    }"""
    try:
        wait_until(page,f"async()=>{{const [bank,edge,sea]=await ({paint})();return bank>200&&edge>sea+80&&sea<120}}",timeout=10000)
    except AssertionError:
        raise AssertionError(page.evaluate(paint))
    bank,edge,sea=page.evaluate(paint)
    assert bank>200 and edge>sea+80 and sea<120,(bank,edge,sea)


def check_regional(page):
    """Regional movement within the last 5 kyr and all four fine terrain grids."""
    # Keep tile requests on the page so Resource Timing can observe them.
    page.add_init_script("delete window.OffscreenCanvas")
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    page.evaluate("""async()=>{
      document.querySelector('#glaciers').click()
      const {paintShelf}=await import('./coast.js')
      const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d')
      canvas.width=250;canvas.height=250
      window.sampleCoast=([lat,lon])=>{
        ctx.clearRect(0,0,250,250)
        paintShelf(ctx,125-(180+lon)*240,125-(90-lat)*240,86400,43200)
        return Array.from(ctx.getImageData(125,125,1,1).data)
      }
    }""")
    # Both ages have the same rounded global reference. Rebound changes the local coast.
    page.fill('#sea','5000')
    wait_until(page,"sampleCoast([59.9,17.4])[3]===255")
    page.fill('#sea','2500')
    wait_until(page,"sampleCoast([59.9,17.4])[3]===0")
    page.fill('#sea','21000')
    for lat,lon,name in [(38.55,-28.55,'azores'),(36.6,-6.4,'cadiz'),(9.1,79.55,'palk'),(54.7,2.4,'northsea')]:
        wait_until(page,"""([lat,lon,name])=>{
          const [red,green,blue,alpha]=sampleCoast([lat,lon])
          return performance.getEntriesByType('resource').some(r=>r.name.endsWith('/shelf/'+name+'.png')) &&
            alpha===255 && red<blue && blue<green
        }""",[lat,lon,name])


if __name__=='__main__':
    with sync_playwright() as pw:
        for flag in ['--enable-unsafe-swiftshader','--disable-webgl']:
            browser=pw.chromium.launch(executable_path=BROWSER,args=[flag])
            check(browser.new_page(viewport={'width':1280,'height':800}))
            check_worker(browser.new_page(viewport={'width':1280,'height':800}))
            check_regional(browser.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True))
            browser.close()
            print(flag,'passed')
