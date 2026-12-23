"""No paid requests, downloads or personal storage. Exercise a reviewed and a new source."""
import json
from check_history import select
from browser_checks import URL,BROWSER,wait_until
from playwright.sync_api import sync_playwright

def check(p,width):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    drafts=[]
    frames=[]
    jpeg=p.evaluate("document.createElement('canvas').toDataURL('image/jpeg')")
    def video_request(route):
        data=route.request.post_data_json
        if data.get('id')=='-jJURHQZ588' and data['action']=='open':
            result=route.fetch().json()
            route.fulfill(json={'player':result['player'],'duration':4437,'previews':[[3723,'Shaft sketch',jpeg]],
                'track':{'generated':True,'language':'en','cues':[
                    [i*3+.75,i*3+4,'Cue '+str(i)] for i in range(100)]}})
        elif data['action']=='metadata':
            route.fulfill(json={'duration':4437 if data['id']=='-jJURHQZ588' else 500,'external':False})
        elif data['action']=='frame':
            frames.append(data['second'])
            if data['second']==46 and frames.count(46)==1:
                route.fulfill(status=400,json={'error':'No frame'})
            else:route.fulfill(json={'image':jpeg})
        elif data['action']=='draft':
            drafts.append(data)
            route.fulfill(status=200,content_type='application/json',body=json.dumps({'draft':'Speaker describes stone.'}))
        elif data['action']=='captions':
            route.fulfill(status=400,content_type='application/json',body=json.dumps({'error':'Import a track instead.'}))
        else:route.continue_()
    p.route('**/api/video',video_request)
    # Simulate the unstarted player reporting zero before its first real frame.
    p.route('https://www.youtube.com/iframe_api',lambda route:route.fulfill(content_type='application/javascript',body="""
        window.YT={Player:function(_,opts){
          if(opts.videoId==='-jJURHQZ588'){
            setTimeout(()=>opts.events.onError({data:150}),0)
            return
          }
          this.getCurrentTime=()=>state===-1?0:opts.playerVars.start
          let state=-1
          this.getPlayerState=()=>state
          // A delayed pause can still report the time before the seek.
          this.seekTo=()=>setTimeout(()=>opts.events.onStateChange({data:2}),25)
          this.playVideo=()=>{state=1;opts.events.onStateChange({data:1})}
          this.pauseVideo=()=>{state=2;opts.events.onStateChange({data:2})}
          this.getDuration=()=>500
          setTimeout(opts.events.onReady,0)
        }}
        window.onYouTubeIframeAPIReady()
    """))
    p.goto(URL)
    p.wait_for_selector('.pin:visible')
    select(p,'Hawara')
    p.click('#openLibrary')
    p.set_default_timeout(4500)
    assert not p.locator('#addYouTube').count()
    p.click('[data-kind="Videos"]')
    p.locator('.studyVideo').first.click()
    p.wait_for_selector('#study[open]')
    p.wait_for_selector('#cueList button')
    assert not p.locator('#study iframe').count()
    for stamp in p.locator('#vtFrames .reviewed').evaluate_all("bs=>bs.map(b=>b.dataset.time)"):
        assert p.locator('#vtMarks .reviewed[data-time="'+stamp+'"]').count()==1
    assert p.eval_on_selector('#study','e=>e.scrollWidth<=e.clientWidth+1')
    p.locator('#cueList button').first.click()
    p.locator('#vtSeek').fill('3200')
    p.click('#markIn')
    p.locator('#vtSeek').fill('3210')
    p.click('#markOut')
    assert '53:20' in p.inner_text('#shotTime') and '53:30' in p.inner_text('#shotTime')
    p.fill('#shotVisible','A <b>visible</b> course.')
    p.fill('#shotIdea','Check later use.')
    p.select_option('#shotGlyph','masonry')
    p.click('#saveShot')
    p.wait_for_selector('.myShot')
    assert not p.locator('.myShot b').count()
    p.wait_for_selector('#vtFrames .saved img')
    assert frames==[3200]
    assert 'visible' in p.locator('#vtFrames .saved').first.get_attribute('title')
    times=p.locator('#vtFrames button').evaluate_all("bs=>bs.map(b=>+b.dataset.time)")
    assert times==sorted(times) and 3200 in times
    p.locator('#vtFrames .saved').first.click()
    assert p.input_value('#vtSeek')=='3200'
    # A slow capture can finish after the user has left and reopened the workspace.
    p.evaluate("""()=>{
      const fetch=window.fetch
      const delay=new Promise(resolve=>window.releaseFrame=resolve)
      window.fetch=async (url,options)=>{
        const result=await fetch(url,options)
        if(url==='/api/video'&&JSON.parse(options.body).second===3300)await delay
        return result
      }
    }""")
    p.locator('#vtSeek').fill('3300')
    p.click('#markPoint')
    p.fill('#shotVisible','Second point')
    p.click('#saveShot')
    assert p.locator('.myShot').count()==2
    p.click('#exitStudy')
    p.click('#library .close')
    p.click('#openBoard')
    if width<=740:p.click('#toggleClaims')
    p.fill('#claimSearch','Check later use')
    assert p.locator('#claimList .symbol').count()==1
    p.click('#leaveBoard')
    p.click('#openLibrary')
    p.click('[data-kind="My moments"]')
    p.locator('.studyVideo').first.click()
    p.wait_for_selector('#study[open] .myShot')
    p.wait_for_selector('#vtFrames .saved img')
    p.evaluate('window.releaseFrame()')
    wait_until(p,"document.querySelectorAll('#vtFrames .saved img').length===2",timeout=3000)
    assert p.locator('.myShot').count()==2
    p.click('#exitStudy')
    p.click('#libraryAdd')
    p.fill('#linkUrl','https://youtube.com.invalid/watch?v=abcdefghijk')
    assert p.input_value('#linkForm select')!='Video'
    p.fill('#linkUrl','https://youtu.be/abcdefghijk?t=42')
    assert p.input_value('#linkForm select')=='Video'
    p.click('#linkForm button[type=submit]')
    p.wait_for_selector('#study[open]')
    assert '00:42' in p.inner_text('#vtNow')
    p.click('#vtPlay')
    p.wait_for_selector('#vtPlay:has-text("Pause")')
    p.click('#vtPlay')
    p.wait_for_selector('#vtPlay:has-text("Play")')
    p.wait_for_selector('#vtTotal:has-text("08:20")')
    assert p.input_value('#vtSeek')=='42'
    p.click('#showTranscript')
    p.click('#fetchCaptions')
    p.wait_for_selector('#vtLang:has-text("Import a track instead.")')
    assert p.is_visible('#vtTranscript #vtSubs')
    p.set_input_files('#subFile',{'name':'demo.srt','mimeType':'text/plain','buffer':b'1\n00:00:40,000 --> 00:00:46,000\nA red stone\n\n2\n00:00:46,000 --> 00:00:52,000\nA tower'})
    p.wait_for_selector('#transcriptSearch:visible')
    p.fill('#transcriptSearch','tower')
    p.locator('#transcriptRows button').first.click()
    p.wait_for_timeout(120)
    assert '00:46' in p.inner_text('#vtNow')
    p.click('#markPoint')
    p.click('#quoteDetails summary')
    assert 'tower' in p.inner_text('#shotQuote')
    p.fill('#shotVisible','Private observation')
    p.once('dialog',lambda d:d.dismiss())
    p.click('#draftShot')
    assert not drafts
    p.once('dialog',lambda d:d.accept())
    p.click('#draftShot')
    p.wait_for_selector('#draftStatus:has-text("AI draft")')
    assert drafts==[{'action':'draft','excerpt':p.inner_text('#shotQuote')}]
    assert p.input_value('#shotNarration')=='Speaker describes stone.'
    p.select_option('#shotSite','Giza')
    p.select_option('#shotPlace','Osiris Shaft')
    p.click('#saveShot')
    p.get_by_role('button',name='Retry frame').click()
    p.wait_for_selector('#vtFrames .saved img')
    shot=p.locator('.myShot').first
    assert 'Private observation' in shot.inner_text()
    assert 'A tower' not in shot.inner_text()
    shot.locator('summary').click()
    assert 'A tower' in shot.inner_text()
    shot.get_by_text('Edit').click()
    assert p.input_value('#shotPlace')=='Osiris Shaft'
    p.once('dialog',lambda d:d.accept())
    p.click('#deleteShot')
    assert not p.locator('.myShot').count()
    assert not p.locator('#vtFrames .saved').count()
    p.click('#exitStudy')
    p.click('#libraryAdd')
    p.fill('#linkUrl','https://www.youtube.com/watch?v=-jJURHQZ588')
    p.click('#linkForm button[type=submit]')
    p.wait_for_selector('#vtFrames .reviewed')
    p.locator('#vtSeek').fill('135')
    p.click('#showTranscript')
    line=p.locator('#transcriptRows [data-index="47"]')
    line.scroll_into_view_if_needed()
    y=line.bounding_box()['y']
    line.click()
    assert p.locator('#transcriptRows .current').get_attribute('data-index')=='47'
    assert abs(line.bounding_box()['y']-y)<1
    assert p.input_value('#vtSeek')=='141'
    assert not p.locator('#vtBack,#vtNext,#vtZoomIn,#vtZoomOut,.vtFiles #vtSubs').count()
    p.keyboard.press('ArrowRight')
    assert p.input_value('#vtSeek')=='142'
    p.keyboard.press('ArrowLeft')
    assert p.input_value('#vtSeek')=='141'
    p.dispatch_event('#vtRail','wheel',{'ctrlKey':True,'deltaY':-1})
    assert int(p.get_attribute('#vtSeek','max'))<4437
    p.click('#vtFit')
    p.locator('#vtMarks .reviewed').click()
    assert p.input_value('#vtSeek')=='3723'
    assert 'Shaft sketch' in p.inner_text('.stillCaption')
    p.locator('#vtSeek').fill('2050')
    assert p.get_attribute('#watchAt','href').endswith('v=-jJURHQZ588&t=2050s')
    def paste(value):
        p.evaluate("""value=>{
            const data=new DataTransfer()
            data.setData('text/plain',value)
            document.querySelector('#study').dispatchEvent(new ClipboardEvent('paste',{clipboardData:data}))
        }""",value)
    paste('https://youtu.be/abcdefghijk?t=14')
    assert p.input_value('#vtSeek')=='2050'
    paste('https://youtu.be/-jJURHQZ588?t=1h2m3s')
    assert p.input_value('#vtSeek')=='3723'
    p.click('#markPoint')
    p.fill('#shotVisible','Shaft sketch')
    p.click('#saveShot')
    p.wait_for_selector('#vtFrames .saved img')
    assert 3723 not in frames
    p.locator('#vtFrames .saved').first.click()
    assert p.is_visible('#vtTranscript')
    p.fill('#transcriptSearch','Cue 1')
    p.locator('#vtFrames .reviewed').first.click()
    assert p.input_value('#transcriptSearch')==''
    assert p.locator('#transcriptRows .current').get_attribute('data-index')=='99'
    assert p.eval_on_selector('#transcriptRows .current','e=>e.offsetTop>=e.parentElement.scrollTop && e.offsetTop<e.parentElement.scrollTop+e.parentElement.clientHeight')
    p.click('#vtPlay')
    p.wait_for_selector('#vtPlay:has-text("Watch")')
    p.wait_for_selector('#vtTotal:has-text("1:13:57")')
    assert not p.locator('#screen iframe').count()
    assert not p.locator('#vtFrames .reviewed').count()
    assert not p.is_visible('#fetchCaptions')
    assert not p.locator('#transcriptRows button').count()
    p.locator('#vtSeek').fill('1340')
    p.click('#markPoint')
    p.fill('#shotVisible','Manual evidence')
    p.click('#saveShot')
    import base64
    with p.expect_file_chooser() as picker:
        p.get_by_role('button',name='Add screenshot').first.click()
    picker.value.set_files({'name':'test.jpg','mimeType':'image/jpeg','buffer':base64.b64decode(jpeg.split(',')[1])})
    wait_until(p,"document.querySelectorAll('#vtFrames .saved').length===2")
    assert 1340 not in frames
    manual=p.locator('.myShot',has_text='Manual evidence')
    before=p.locator('#vtFrames .saved[data-time="1340"] img').get_attribute('src')
    with p.expect_file_chooser(timeout=6000) as replace:
        manual.get_by_role('button',name='Replace screenshot').click()
    red=p.evaluate('''()=>{
      const c=document.createElement('canvas'),ctx=c.getContext('2d')
      ctx.fillStyle='red';ctx.fillRect(0,0,c.width,c.height)
      return c.toDataURL('image/jpeg')
    }''')
    replace.value.set_files({'name':'replacement.jpg','mimeType':'image/jpeg','buffer':base64.b64decode(red.split(',')[1])})
    wait_until(p,'''previous=>document.querySelector('#vtFrames .saved[data-time="1340"] img').src!==previous''',before)
    assert p.locator('#vtFrames .saved').count()==2
    assert 'Manual evidence' in manual.inner_text()
    # Mark after a cut within one second, then change shots before submitting.
    import io
    from PIL import Image
    p.evaluate('''async()=>{
      const c=document.createElement('canvas'), ctx=c.getContext('2d')
      c.width=160;c.height=90
      const stream=c.captureStream(25),rec=new MediaRecorder(stream,{mimeType:'video/webm'})
      const chunks=[]
      rec.ondataavailable=e=>chunks.push(e.data)
      const done=new Promise(resolve=>rec.onstop=resolve)
      rec.start()
      for(let i=0;i<30;i++){
        ctx.fillStyle=i<10?'red':'blue'
        ctx.fillRect(0,0,160,90)
        await new Promise(resolve=>setTimeout(resolve,40))
      }
      rec.stop();await done;stream.getTracks().forEach(t=>t.stop())
      const files=new DataTransfer()
      files.items.add(new File(chunks,'cut.webm',{type:'video/webm'}))
      const input=document.querySelector('#localVideo')
      input.files=files.files;input.dispatchEvent(new Event('change'))
    }''')
    p.wait_for_selector('#screen video')
    p.eval_on_selector('#screen video','''async v=>{
      if(v.readyState<1)await new Promise(r=>v.addEventListener('loadedmetadata',r,{once:true}))
      v.currentTime=.85
    }''')
    wait_until(p,"document.querySelector('#screen video').readyState>=2 && !document.querySelector('#screen video').seeking")
    p.click('#markPoint')
    p.fill('#shotVisible','Blue cut')
    p.locator('#vtSeek').fill('0')
    p.click('#saveShot')
    saved=p.locator('#vtFrames .saved[title*="Blue cut"]')
    saved.wait_for()
    assert abs(float(saved.get_attribute('data-time'))-.85)<.02
    image=Image.open(io.BytesIO(base64.b64decode(saved.locator('img').get_attribute('src').split(',')[1])))
    assert image.getpixel((5,5))[2]>200
    p.click('#exitStudy')
    p.click('#library .close')
    p.evaluate("localStorage.setItem('paleoscope.video-moments.v1', '{')")
    p.click('#openLibrary')
    p.wait_for_selector('[data-kind="Videos"]')
    assert not errors,errors
    print(width,'study passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=BROWSER,args=['--disable-webgl'])
        for width in (1380,390):
            p=browser.new_page(viewport={'width':width,'height':845})
            check(p,width)
            p.close()
