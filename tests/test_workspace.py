import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from paleoscope import atlas
from paleoscope.server import Handler
from paleoscope import workspace as w
from paleoscope.lead_index import build_index
from paleoscope import explore
from paleoscope import research as r


class Research(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home=Path(folder.name)
        self.w=w.Workspace(home/'catalogue.sqlite',home)
        atlas.database(self.w.db).close()
        csv=home/'samples.csv'
        csv.write_text('SiteName,Country,Lat,Long,Age,LabID,Material\n'
            'Asikli Hoyuk,Turkey,38.349,34.23,8400,A-1,bone\n'
            'West,Turkey,38.38,34.23,7600,A-2,seed\n'
            'West,Turkey,38.38,34.23,7500,A-3,seed\n'
            'West,Turkey,38.38,34.23,7500,A-3,seed\n'
            'North,Turkey,39.2,34.23,4000,A-4,seed\n'
            'Young,Turkey,38.4,34.23,12,A-5,seed\n'
            'Unknown,Turkey,nan,34.23,5000,B-2,seed\n')
        build_index(csv,home)
        self.site={'site':'Aşıklı Höyük'}

    def test_model_and_source_scope_stay_in_preview(self):
        import os
        with patch.dict(os.environ, PALEOSCOPE_TEXT_MODEL='reader', PALEOSCOPE_TEXT_BASE_URL='http://localhost:8801/v1'), \
                patch.object(explore, 'explore_site',side_effect=self.fake([])) as run, \
                patch.object(r,'api_key',side_effect=AssertionError):
            self.w.preview([self.site],topic='wall',offline=True)
            plan=self.wait()
            self.assertEqual(list(plan['models']),['text'])
            self.assertEqual(run.call_args.kwargs['topic'],'wall')
            self.assertEqual(run.call_args.kwargs['sources'],'offline')
            with patch.dict(os.environ,PALEOSCOPE_TEXT_MODEL='another'), self.assertRaises(ValueError):
                self.w.start(plan['id'])
            self.w.start(plan['id'])
            self.assertEqual(self.wait()['phase'],'done')
            self.assertEqual(run.call_args.kwargs['sources'],'offline')
        for topic in (123,'a'*241):
            with self.assertRaises(ValueError):self.w.preview([self.site],topic=topic)

    def test_area_record_keeps_its_identity(self):
        target=self.w.resolve({'site':'Doggerland'})
        self.assertEqual(target['site'],'Doggerland')
        self.assertIsInstance(target['lat'],float)

    def test_radius(self):
        area=self.w.area(38.349,34.23,25)
        self.assertIn('Aşıklı Höyük',[s['site'] for s in area['sites']])
        self.assertEqual([x['site'] for x in area['leads']],['West'])
        self.assertEqual(area['leads'][0]['samples'],2)
        self.assertLess(w.km(0,179.9,0,-179.9),25)
        for args in [(95,10,25),(0,0,-7),(0,0,50000),(None,2,25)]:
            with self.assertRaises(ValueError):self.w.area(*args)

    def test_drawn_area_finds_sites_monuments_and_sample_leads(self):
        def region(lat,lon,span):
            return self.w.discover(dict(projection='region',lat=lat,lon=lon,box=[-span,-span,span,span]))
        result=region(38.36,34.23,.03)
        self.assertIn(self.site['site'],[s['site'] for s in result['sites']])
        self.assertEqual([s['site'] for s in result['leads']],['West'])
        self.assertEqual([s['site'] for s in region(29.9725,31.1283,.0001)['sites']],['Giza'])
        self.assertGreater(len(region(30,31,2)['sites']),5)
        self.assertFalse(region(0,0,.01)['sites'])
        self.assertFalse(region(0,0,.01)['leads'])
        (self.w.home/'index.sqlite').unlink()
        self.assertFalse(region(30,31,1)['indexed'])

    def test_globe_selection_uses_visible_hemisphere_and_wraps(self):
        with atlas.open_queue(self.w.db) as db:
            db.executemany("insert into sites(name,country,lat,lon,source) values(?,'',0,?,'')",
                           [('Across',-179.9),('Behind',0),('Outside',175)])
        view=dict(projection='globe',lat=0,lon=179.9,box=[-.01,-.01,.01,.01])
        for projection in ('globe','region'):
            area=self.w.discover(dict(view,projection=projection,box=[-.5,-.5,.5,.5] if projection=='region' else view['box']))
            self.assertEqual([s['site'] for s in area['sites']],['Across'])
        for bad in (None,{},dict(view,box=[1,1,1,2]),dict(view,lat=91),dict(view,box=[0,0,1,float('nan')])):
            with self.assertRaises(ValueError):self.w.discover(bad)

    def test_lead_papers_use_index_identity_and_never_promote_to_site(self):
        lead=self.w.area(38.349,34.23,25)['leads'][0]
        with patch.object(explore.open_sources,'gather',return_value=dict(docs=[],leads=[],unavailable=[])) as gather:
            self.w.preview([{'lead':lead['lead']}],topic='burials',offline=True)
            data=self.wait()
            self.assertEqual(data['phase'],'empty')
            self.assertEqual(data['items'][0]['site'],'West')
            gather.assert_called_once_with('West','Turkey archaeology burials',offline=True)
        with self.assertRaises(ValueError):self.w.resolve({'site':'West'})

    def test_sample_processing_keeps_preview_separate_from_catalogue(self):
        lead=self.w.area(38.349,34.23,25)['leads'][0]
        doc=dict(title='West survey',url='https://doi.org/10.0000/example',kind='abstract',
                 body='The West survey recorded a rock-cut chamber with steps and two stone doors.')
        with patch.object(explore.open_sources,'gather',return_value=dict(docs=[doc],leads=[],unavailable=[])) as gather, \
                patch.object(explore,'_save_site') as save,patch.object(explore,'REPORTS',self.w.home), \
                patch.object(r,'api_key',return_value='dummy'),patch.object(r,'request',return_value=dict(
                    choices=[dict(message=dict(content='{"claims":[]}'))])) as model:
            self.w.preview([{'lead':lead['lead']}],offline=True)
            data=self.wait()
            self.assertEqual(data['phase'],'ready',data)
            model.assert_not_called()
            self.w.start(data['id'])
            item=self.wait()['items'][0]
            self.assertEqual(item['status'],'Done',item)
            self.assertEqual(json.loads(Path(item['path']).read_text())['sample']['lab'],lead['lab'])
            self.assertEqual(item['claims'],0)
            self.assertEqual(item['review']['calls'],1)
            self.assertEqual(item['review']['processed'],1)
            self.assertTrue(item['sources'][0]['sent'])
            gather.assert_called_once()
            save.assert_not_called()
            model.assert_called()

    def test_photo_only_review_has_no_screened_text(self):
        report=explore.curiosity_v3.run('West',docs=[],send=False,packet_photos=[])
        review=explore.review_details('West',report)['review']
        self.assertEqual(review['processed'],0)
        self.assertEqual(review['calls'],0)

    def test_period_question_ranks_period_before_material(self):
        words=explore.curiosity_v3.focus_words('Find ruins here from the Bronze Age')
        self.assertIn('bronze age',words)
        self.assertNotIn('bronze',words)
        passages,_=explore.curiosity.select_passages('West',[dict(title='West',url='https://example.org',
            body='Bronze weapons were found in the ruins of a stone chamber with doors. The town of West was occupied during the Bronze Age.')],focus=words)
        self.assertIn('Bronze Age',passages[0]['text'])

    def test_limits(self):
        for targets in ([],[self.site]*501,[{'site':'Unknown'}],[{'lead':'abcdefabcdefabcdefab'}],[{'site':'x','extra':1}]):
            with self.assertRaises(ValueError):self.w.preview(targets)

    def wait(self):
        for _ in range(250):
            data=self.w.state()
            if data['phase'] not in ('searching','running','stopping'):return data
            time.sleep(.025)
        self.fail('Job did not finish')

    def fake(self,calls,block=None):
        def run(name,*,send=False,**kw):
            calls.append((name,send))
            if block:block()
            if not send:return dict(site=name,wikipedia=None,sources=['https://example.org/'+name],planned_calls=3)
            return dict(site=name,claims_added=2,sources=['https://example.org/'+name],seconds=1.5,cost=0.02,
                        path='/x/'+name+'.json',report='/x/r.json')
        return run

    @patch.object(r,'api_key',return_value='dummy')
    def test_start_runs_explore_per_site(self,key):
        calls=[]
        sites=['Aşıklı Höyük','Caral']
        with atlas.open_queue(self.w.db) as db:
            db.execute("insert or ignore into sites(name,country,lat,lon,source) values('Caral','Peru',-10.9,-77.5,'')")
        with patch.object(explore,'explore_site',side_effect=self.fake(calls)):
            plan=self.w.preview([{'site':n} for n in sites])
            plan=self.wait()
            self.assertEqual(plan['phase'],'ready',plan)
            self.assertEqual(sorted(calls),sorted((n,False) for n in sites))
            self.assertEqual(plan['items'][0]['sources'],[dict(url='https://example.org/'+sites[0])])
            self.assertEqual(plan['items'][0]['planned_calls'],3)
            calls.clear()
            with self.assertRaises(ValueError):self.w.start('other')
            self.w.start(plan['id'])
            with self.assertRaises(ValueError):self.w.start(plan['id'])
            done=self.wait()
        self.assertEqual(done['phase'],'done')
        self.assertEqual(sorted(calls),sorted((n,True) for n in sites))
        for item in done['items']:
            self.assertEqual((item['claims'],item['seconds'],item['cost']),(2,1.5,0.02))
            self.assertEqual(item['path'],'/x/'+item['site']+'.json')
            self.assertFalse(item.get('failed'))
        self.assertEqual(w.Workspace(self.w.db,self.w.home).state()['phase'],'done')

    @patch.object(r,'api_key',return_value='dummy')
    def test_only_chosen_previews_reach_the_model(self,key):
        from paleoscope import ai_connection as ai
        self.w.candidates={f'map-{i}':dict(lead=f'map-{i}',site='Same name') for i in range(8)}
        targets=[dict(lead=k) for k in self.w.candidates]
        calls=[]
        def study(item,send=False):
            if not send:
                return dict(sources=['https://example.org'],planned_calls=2,packet={})
            calls.append(item['lead'])
            return dict(claims_added=0,seconds=1,cost=None,path=None)
        with patch.object(self.w,'study',side_effect=study),patch.object(ai.connections,'use'):
            for indices in ([7],[1,6],[]):
                self.w.preview(targets)
                plan=self.wait()
                self.w.owner='test'
                run=dict(action='run',session='test',id=plan['id'])
                for invalid in ([8],[-1],[True],[1,1],['0'],None,''):
                    with self.assertRaises(ValueError):
                        ai.handle(self.w,dict(run,indices=invalid),8765)
                self.assertEqual(self.w.state()['phase'],'ready')
                self.assertFalse(calls)
                ai.handle(self.w,dict(run,indices=indices),8765)
                items=self.wait()['items']
                self.assertEqual(sorted(calls),[f'map-{i}' for i in indices or range(8)])
                self.assertEqual([i['lead'] for i in items],list(self.w.candidates))
                self.assertTrue(all(i['sources'] for i in items))
                self.assertEqual([i['lead'] for i in items if i['status']=='Not selected'],
                                 [lead for lead in self.w.candidates if lead not in calls])
                calls.clear()

    @patch.object(r,'api_key',side_effect=ValueError('Set VENICE_API_KEY'))
    def test_start_needs_provider_keys_and_preview_spends_nothing(self,key):
        calls=[]
        with patch.object(explore,'explore_site',side_effect=self.fake(calls)):
            self.w.preview([self.site])
            plan=self.wait()
            self.assertEqual(calls,[(self.site['site'],False)])
            with self.assertRaises(ValueError):self.w.start(plan['id'])
        self.assertEqual(calls,[(self.site['site'],False)])
        self.assertEqual(self.w.state()['phase'],'ready')

    def test_provider_rejection_preserves_the_paper_preview(self):
        from urllib.error import HTTPError
        packet=dict(site=self.site['site'],leads=[],unavailable=[],photos=[],docs=[
            dict(kind='abstract',title=self.site['site'],url='https://example.org/study',
                 body='The excavation at Aşıklı Höyük revealed several buildings made of stone.')])
        with patch.object(explore,'_open_packet',return_value=packet),patch.object(r,'api_key',return_value='dummy'), \
                patch.object(r,'chat',side_effect=HTTPError('',401,'',{},None)) as model:
            self.w.preview([self.site])
            preview=self.wait()
            model.assert_not_called()
            self.w.start(preview['id'])
            item,=self.wait()['items']
            self.assertEqual(item['sources'],preview['items'][0]['sources'])
            self.assertEqual(item['status'],'Check provider credentials.')
            self.assertTrue(item['failed'])
            model.assert_called_once()

    def test_failed_site_is_reported_not_raised(self):
        def boom(name,**kw):raise ValueError('no Wikipedia article found for '+repr(name))
        with patch.object(explore,'explore_site',side_effect=boom):
            self.w.preview([self.site])
            data=self.wait()
        self.assertEqual(data['phase'],'empty')
        self.assertTrue(data['items'][0]['failed'])
        self.assertIn('no Wikipedia article',data['items'][0]['status'])

    @patch.object(r,'api_key',return_value='dummy')
    def test_start_marks_sites_whose_preview_failed(self,key):
        calls=[]
        ok=self.fake(calls)
        def run(name,**kw):
            if name=='Caral':raise ValueError('no Wikipedia article found')
            return ok(name,**kw)
        with atlas.open_queue(self.w.db) as db:
            db.execute("insert or ignore into sites(name,country,lat,lon,source) values('Caral','Peru',-10.9,-77.5,'')")
        with patch.object(explore,'explore_site',side_effect=run):
            self.w.preview([self.site,{'site':'Caral'}])
            plan=self.wait()
            with self.assertRaises(ValueError):self.w.start(plan['id'],[1])
            self.assertEqual(self.w.state()['phase'],'ready')
            self.w.start(plan['id'])
            done=self.wait()
        caral=next(i for i in done['items'] if i['site']=='Caral')
        self.assertTrue(caral['failed'])
        self.assertEqual(caral['status'],'Not researched · preview failed: no Wikipedia article found')
        self.assertNotIn(('Caral',True),calls)

    def test_cancel_during_preview(self):
        release,entered,calls=threading.Event(),threading.Event(),[]
        def block():
            entered.set()
            release.wait(3)
        with patch.object(explore,'explore_site',side_effect=self.fake(calls,block)):
            plan=self.w.preview([self.site])
            self.assertTrue(entered.wait(2))
            self.w.cancel(plan['id'])
            release.set()
            self.assertEqual(self.wait()['phase'],'cancelled')
        self.assertEqual(calls,[(self.site['site'],False)])

    def test_browser_permissions(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        port=server.server_port
        def post(origin,marker=True,action='status'):
            conn=HTTPConnection('127.0.0.1',port,timeout=3)
            self.addCleanup(conn.close)
            headers={'Content-Type':'application/json','Origin':origin}
            if marker:headers['X-Paleoscope']='research'
            conn.request('POST','/api/research',json.dumps({'action':action}),headers)
            return conn.getresponse().status
        origin=f'http://127.0.0.1:{port}'
        self.assertEqual(post('https://unrelated.example'),403)
        self.assertEqual(post(origin,False),403)
        self.assertEqual(post(origin),200)
        self.assertEqual(post(origin,action='site-claims'),400)  # review tiers are gone

class Discovery(unittest.TestCase):
    def test_candidate_uses_public_index_and_widens_overly_specific_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            from paleoscope import source_index
            source_index.store(Path(tmp),'OpenAlex','page',[
                dict(url='https://doi.org/10.0000/test',title='Archaeology of Abusir',
                     body='The excavations at Abusir revealed a tomb with a large stone door. The entrance was sealed during a later phase.',
                     kind='abstract',credit='Author')])
            item=dict(site='Archaeological site of Abusir',country='Egypt',lat=29.9,lon=31.2,lead='map-one',references=[],kind='site')
            def search(name,query,**kw):
                self.assertEqual(name,'Abusir')
                return dict(docs=[],leads=[],unavailable=['DataCite'])
            with patch.object(explore.open_sources,'gather',side_effect=search),patch.object(r,'chat') as model, \
                    patch.object(source_index,'fetch',return_value=[]):
                info=explore.explore_lead(item,topic='When was the door found?',offline=False,
                                          packet=None,send=False,index_home=Path(tmp))
                self.assertGreater(info['planned_calls'],0)
                self.assertEqual(info['sources'],['https://doi.org/10.0000/test'])
                model.assert_not_called()
            with patch.object(explore.open_sources,'gather',side_effect=[
                    dict(docs=[],leads=[],unavailable=[]),
                    dict(docs=[],leads=[dict(title='Excavations at Abusir',kind='paper',url='https://example.org/a')],unavailable=[])
            ]) as gather:
                info=explore.explore_lead(item,topic='When was the door found?',offline=False,packet=None,send=False)
                self.assertEqual(gather.call_args.args,('Abusir',''))
                self.assertEqual(len(info['leads']),1)
