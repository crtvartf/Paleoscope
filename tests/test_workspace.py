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
from paleoscope import research as r
from .test_research import answers, completion, observation


class Research(unittest.TestCase):
    def setUp(self):
        w.discover.cache_clear()
        self.addCleanup(w.discover.cache_clear)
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

    def test_board_includes_only_pending_worker_drafts_for_this_site(self):
        with atlas.open_queue(self.w.db) as db:
            for site in ('Giza','Caral'):
                sid=r.add(db,site,'https://example.org/study','Study','A public observation.')
                for status,origin in [('pending','worker'),('approved','worker'),('rejected','worker'),('pending','catalogue')]:
                    db.execute('insert into claims(source_id,origin,status,claim,quote) values(?,?,?,?,?)',
                               (sid,origin,status,site+' '+status,'A public observation.'))
        report=self.w.site_claims('Caral')
        self.assertEqual([x['claim'] for x in report['flagged']],['Caral pending'])
        self.assertEqual(report['findings'],[])

    def test_radius(self):
        area=self.w.area(38.349,34.23,25)
        self.assertIn('Aşıklı Höyük',[s['site'] for s in area['sites']])
        self.assertEqual([x['site'] for x in area['leads']],['West'])
        self.assertEqual(area['leads'][0]['samples'],2)
        self.assertLess(w.km(0,179.9,0,-179.9),25)
        for args in [(95,10,25),(0,0,-7),(0,0,50000),(None,2,25)]:
            with self.assertRaises(ValueError):self.w.area(*args)

    def test_separate_leads(self):
        lead=self.w.area(38.349,34.23,25)['leads'][0]
        record=self.w.resolve({'lead':lead['lead']})
        self.assertEqual(record['site'],'West')
        with self.w.connection(record) as db:
            r.known_site(db,'West')
            self.assertEqual(db.execute('select count(*) from sites').fetchone()[0],1)
        with atlas.database(self.w.db) as db:
            with self.assertRaises(ValueError):r.known_site(db,'West')

    def test_limits(self):
        for targets in ([],[self.site]*6,[{'site':'Unknown'}],[{'lead':'../abc'}]):
            with self.assertRaises(ValueError):self.w.preview(targets,'overview',2)
        with self.assertRaises(ValueError):self.w.preview([self.site],'overview',10)

    def wait(self):
        for _ in range(250):
            data=self.w.state()
            if data['phase'] not in ('searching','running','stopping'):return data
            time.sleep(.025)
        self.fail('Job did not finish')

    @patch.object(r,'api_key',return_value='dummy')
    @patch.object(r,'request')
    def test_progress_followup_cache_and_no_publication(self,request,key):
        def fake(url,body=None,key=None):
            if 'openalex' in url:
                return {'results':[paper('house'),paper('pottery')]}
            if '/chat/' in url:
                evidence=json.loads(body['messages'][1]['content'])
                if 'house' in evidence['passage']:return completion([])
                return completion([dict(observation('pottery'),claim='Pottery found at Aşıklı Höyük.')])
            return answers(1)
        request.side_effect=fake
        for attempt in range(2):
            self.w.preview([self.site],'overview',2)
            result=self.wait()
            self.assertEqual(result['phase'],'ready',result)
            self.assertEqual(request.call_count,1 if not attempt else calls)
            with self.assertRaises(ValueError): self.w.start('other')
            self.w.start(result['id'])
            with self.assertRaises(ValueError): self.w.start(result['id'])
            result=self.wait()
            self.assertEqual(result['phase'],'done')
            self.assertEqual(result['items'][0]['findings'][0]['claim'],'Pottery found at Aşıklı Höyük.')
            self.assertNotIn('grounding',str(result))
            if attempt:self.assertEqual(request.call_count,calls)
            calls=request.call_count
        with atlas.database(self.w.db) as db:
            self.assertEqual(atlas.library_page(db,self.site['site'],'Research')['total'],0)
        self.assertEqual(w.Workspace(self.w.db,self.w.home).state()['phase'],'done')

    @patch.object(r,'api_key',return_value='dummy')
    @patch.object(r,'request')
    def test_only_previewed_sources(self,api,key):
        def fake(url,body=None,key=None):
            if 'openalex' in url:
                return {'results':[paper('house'),paper('pottery'),paper('dated')]}
            if '/chat/' in url:return completion([])
            return answers(0)
        api.side_effect=fake
        self.w.preview([self.site],'overview',2)
        plan=self.wait()
        self.w.start(plan['id'])
        report=self.wait()
        self.assertEqual(report['items'][0]['sources'],plan['items'][0]['sources'])
        self.assertFalse(report['items'][0].get('failed'))

    @patch.object(r,'request')
    def test_cancel_during_search(self,api):
        release=threading.Event()
        entered=threading.Event()
        def block(*args):
            entered.set()
            release.wait(3)
            return {'results':[paper('tools')]}
        api.side_effect=block
        plan=self.w.preview([self.site],'overview',1)
        self.assertTrue(entered.wait(2))
        self.w.cancel(plan['id'])
        release.set()
        self.assertEqual(self.wait()['phase'],'cancelled')
        self.assertEqual(api.call_count,1)

    def test_browser_permissions(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        port=server.server_port
        def post(origin,marker=True):
            conn=HTTPConnection('127.0.0.1',port,timeout=3)
            self.addCleanup(conn.close)
            headers={'Content-Type':'application/json','Origin':origin}
            if marker:headers['X-Paleoscope']='research'
            conn.request('POST','/api/research',json.dumps({'action':'status'}),headers)
            return conn.getresponse().status
        origin=f'http://127.0.0.1:{port}'
        self.assertEqual(post('https://unrelated.example'),403)
        self.assertEqual(post(origin,False),403)
        self.assertEqual(post(origin),200)


def paper(topic):
    words=('Aşıklı Höyük archaeological excavations in Turkey found '+topic+' in the early Neolithic settlement in layer one.').split()
    index={}
    for i,word in enumerate(words):index.setdefault(word,[]).append(i)
    return dict(title='Aşıklı Höyük '+topic,doi='https://doi.org/10.000/'+topic,abstract_inverted_index=index)
