"""Private study data, paid action boundaries and local preview isolation."""
from contextlib import closing
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import threading
from paleoscope import atlas
from paleoscope.server import Handler
from paleoscope import video_study as study

class VideoStudy(unittest.TestCase):
    def setUp(self):
        cache=tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        p=patch.object(study,'CACHE',Path(cache.name))
        p.start()
        self.addCleanup(p.stop)

    def test_reference(self):
        key='xwK3XIxTvzU'
        data=dict(url='https://www.youtube.com/watch?v='+key,generated=True,language='en',
                  segments=[dict(start=32.4,duration=2.2,text='An observation')])
        study.cache_track(key,data)
        with patch('subprocess.run',side_effect=AssertionError):
            result=study.handle(dict(action='open',id=key))
        self.assertEqual(result['duration'],7455)
        self.assertEqual(result['track']['cues'],[[32.4,34.6,'An observation']])
        self.assertTrue(result['track']['generated'])
        self.assertNotIn('track',study.handle(dict(action='open',id='abcdefghijk')))
        for bad in ['../bad','--selector--',123,'https://youtube.com/watch?v=xwK3XIxTvzU']:
            with self.assertRaises(ValueError):study.handle(dict(action='captions',id=bad))

    def test_external_playback(self):
        key='-jJURHQZ588'
        meta=dict(id=key,channel='Example',duration=4437,playable_in_embed=False)
        with patch.object(study,'VIDEOS',study.CACHE/'video'),patch('subprocess.run') as run:
            run.return_value.stdout=json.dumps(meta)
            self.assertNotIn('external',study.handle(dict(action='open',id=key)))
            run.assert_not_called()
            self.assertEqual(study.handle(dict(action='metadata',id=key))['duration'],4437)
            cached=study.handle(dict(action='open',id=key))
            self.assertTrue(cached['external'])
            self.assertEqual(cached['duration'],4437)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1],'https://www.youtube.com/watch?v='+key)
            with self.assertRaises(ValueError):study.handle(dict(action='metadata',id='abcdefghijk'))

    def test_public_embed_required(self):
        key='abcdefghijk'
        with patch.object(study,'VIDEOS',study.CACHE/'video'),patch('subprocess.run') as run, \
                patch.object(study,'read_frame') as frame,patch.object(study,'captions') as captions:
            for availability,allowed in [('private',True),('unlisted',True),(None,True),('public',False),('public',None)]:
                run.return_value.stdout=json.dumps(dict(id=key,duration=120,availability=availability,playable_in_embed=allowed))
                for action in ('captions','frame'):
                    with self.assertRaises(ValueError):
                        study.handle(dict(action=action,id=key,second=5))
                self.assertTrue(study.handle(dict(action='open',id=key))['external'])
            frame.assert_not_called()
            captions.assert_not_called()
            (study.CACHE/(key+'.json')).write_text('{}')
            (study.VIDEOS/(key+'-previews.json')).write_text('[]')
            payload=study.handle(dict(action='open',id=key))
            self.assertNotIn('track',payload)
            self.assertNotIn('previews',payload)
            run.return_value.stdout=json.dumps(dict(id=key,duration=120,availability='public',playable_in_embed=True))
            study.handle(dict(action='frame',id=key,second=5))
            frame.assert_called_once_with(key,5)

    def test_cli_rejects_restricted_collection(self):
        from paleoscope import video
        with patch.object(video,'youtube_id',return_value='abcdefghijk'),patch.object(study,'metadata',return_value={'external':True}),patch('subprocess.check_output') as collect:
            with self.assertRaises(ValueError):video.collect('https://youtu.be/abcdefghijk',[])
            collect.assert_not_called()

    def test_frame(self):
        with patch.object(study,'metadata',return_value={'external':False}),patch.object(study,'read_frame',return_value='data:image/jpeg;base64,abc') as fetch:
            for t in (None,False,-1,604800,'1',float('nan'),float('inf')):
                with self.assertRaises(ValueError):
                    study.handle(dict(action='frame',id='abcdefghijk',second=t))
            with self.assertRaises(ValueError):
                study.handle(dict(action='frame',id='../bad',second=1))
            fetch.assert_not_called()
            self.assertIn('image/jpeg',study.handle(dict(action='frame',id='abcdefghijk',second=25.75))['image'])
            fetch.assert_called_once_with('abcdefghijk',25.75)

    def test_ai(self):
        with patch('paleoscope.research.request',return_value={'choices':[{'message':{'content':'The speaker describes stone.'}}]}) as request:
            for text in ['','x'*2001,None]:
                with self.assertRaises(ValueError):study.handle(dict(action='draft',excerpt=text))
            request.assert_not_called()
            result=study.handle(dict(action='draft',excerpt='Stone',notes='private note'))
            self.assertIn('speaker',result['draft'])
            self.assertNotIn('private note',str(request.call_args))

    def test_preview(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        port=server.server_port
        for origin,expected in [('https://example.org',403),(f'http://127.0.0.1:{port}',200)]:
            c=HTTPConnection('127.0.0.1',port,timeout=4)
            self.addCleanup(c.close)
            c.request('POST','/api/video',json.dumps(dict(action='open',id='abcdefghijk')),
                      {'Content-Type':'application/json','Origin':origin,'X-Paleoscope':'video'})
            self.assertEqual(c.getresponse().status,expected)

    def test_isolated_player_only_serves_bridge(self):
        with study.player_server(8765) as origin:
            for path,status in [('/yt-player.html?id=abcdefghijk',200),('/api/atlas',404),
                                ('/index.html',404),('/.env',404)]:
                with closing(HTTPConnection('127.0.0.1',int(origin.rsplit(':',1)[1]),timeout=3)) as c:
                    c.request('GET',path)
                    response=c.getresponse()
                    self.assertEqual(response.status,status)
                    if status==200:
                        self.assertIn('youtube-nocookie.com',response.getheader('Content-Security-Policy'))
                        self.assertEqual(response.getheader('Referrer-Policy'),'strict-origin-when-cross-origin')
