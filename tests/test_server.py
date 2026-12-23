"""Local preview boundaries, tested on an ephemeral loopback port."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from paleoscope import atlas, dataset, server as preview

from paleoscope.server import Handler


class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.port=server.server_port
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()

    def request(self,path,method='GET',host='127.0.0.1'):
        conn=HTTPConnection('127.0.0.1',self.port,timeout=3)
        self.addCleanup(conn.close)
        conn.request(method,path,headers={'Host':f'{host}:{self.port}'})
        response=conn.getresponse()
        response.read()
        return response

    def test_local_preview(self):
        page=self.request('/',host='localhost')
        self.assertEqual(page.status,200)
        self.assertEqual(page.getheader('Referrer-Policy'),'no-referrer')
        self.assertIn("frame-ancestors 'none'",page.getheader('Content-Security-Policy',''))
        self.assertEqual(self.request('/assets/').status,404)
        self.assertEqual(self.request('/.env').status,404)
        self.assertEqual(self.request('/assets/relief.jpg','HEAD').status,200)

    def test_atlas_includes_dataset_research(self):
        c=dict(id='x-1',kind='observation',note='A hall lies under the hill.',place='',part='',glyphs=[],
               young=-1,old=-1,quote='A hall lies under the hill.',author='researcher',
               source={'url':'https://example.org/x','title':'T','credit':'C','class':'curated'})
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)/'data'
            dataset.write(data/'zz.json',dict(site='Zzyzx Hall',claims=[c],
                record=dict(country='Nowhere',lat=10.0,lon=20.0,summary='A test lead.')))
            # A fresh clone has no paleoscope.sqlite: build a temporary catalogue, never the owner's.
            db=Path(tmp)/'paleoscope.sqlite'
            atlas.database(db).close()
            with patch.object(dataset,'DATA',data),patch.object(dataset,'LOCAL',Path(tmp)/'local'),\
                    patch.object(preview,'DB',db):
                conn=HTTPConnection('127.0.0.1',self.port,timeout=10)
                self.addCleanup(conn.close)
                conn.request('GET','/api/atlas',headers={'Host':f'127.0.0.1:{self.port}'})
                payload=json.loads(conn.getresponse().read())
                sites=payload['sites']
        self.assertEqual([e['bp'] for e in payload['events']],[14600,12900,11300,8150,7700,4750])
        site=next(s for s in sites if s['name']=='Zzyzx Hall')
        self.assertTrue(site['researchOnly'])
        self.assertEqual([r['id'] for r in site['research']],['x-1'])

    def test_research_export_is_private(self):
        def get(headers):
            conn=HTTPConnection('127.0.0.1',self.port,timeout=3)
            self.addCleanup(conn.close)
            conn.request('GET','/api/research-export',headers=headers)
            r=conn.getresponse()
            return r.status,r.read()
        host=f'127.0.0.1:{self.port}'
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(dataset,'LOCAL',Path(tmp)):
                self.assertEqual(get({'Host':host})[0],403)
                self.assertEqual(get({'Host':f'evil.example:{self.port}','X-Paleoscope':'research'})[0],403)
                status,body=get({'Host':host,'X-Paleoscope':'research'})
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body),{'format':'paleoscope-research/1','sites':[]})

    def test_host(self):
        for method in ('GET','HEAD'):
            self.assertEqual(self.request('/',method,'other.invalid').status,403)


class Port(unittest.TestCase):
    def test_port_defaults_to_8765_and_takes_flag_or_env(self):
        self.assertEqual(preview.port([], {}), 8765)
        self.assertEqual(preview.port([], {'PORT': '8800'}), 8800)
        self.assertEqual(preview.port(['--port', '8801'], {'PORT': '8800'}), 8801)
        self.assertEqual(preview.port(['--port=8802'], {}), 8802)

    def test_bad_port_is_refused(self):
        for argv, env in ((['--port', 'abc'], {}), ([], {'PORT': '70000'}), (['--port'], {})):
            with self.assertRaises(SystemExit):
                preview.port(argv, env)

    def test_main_serves_and_prints_the_chosen_port(self):
        seen = {}

        class Server:
            def __init__(self, address, handler):
                seen['address'] = address
                self.server_port = address[1]
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def serve_forever(self): seen['served'] = True

        class Player:
            def __enter__(self): return 'player'
            def __exit__(self, *a): return False

        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(preview, 'database', return_value=atlas.database(Path(tmp) / 'p.sqlite')), \
                patch.object(preview, 'ThreadingHTTPServer', Server), \
                patch('paleoscope.video_study.player_server', lambda port: seen.setdefault('player', port) and Player()), \
                patch('builtins.print') as out:
            preview.main(['--port', '8803'])
        self.assertEqual((seen['address'], seen['player'], seen['served']), (('127.0.0.1', 8803), 8803, True))
        out.assert_called_once_with('Paleoscope at http://127.0.0.1:8803', flush=True)
