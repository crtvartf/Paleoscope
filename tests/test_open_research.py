import json
import os
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from paleoscope import curiosity as c, curiosity_v3 as v, research as r


class Models(unittest.TestCase):
    def setUp(self):
        for p in (patch.dict(os.environ, PALEOSCOPE_TEXT_MODEL='reader',
                             PALEOSCOPE_TEXT_BASE_URL='http://127.0.0.1:8080/v1'),
                  patch.object(r, 'ENV', Path('/nonexistent'))):
            p.start()
            self.addCleanup(p.stop)

    def test_text_without_paid_fallback(self):
        with patch.object(r, 'request', return_value={'choices':[{'message':{'content':'{"claims":[]}'}}]}) as post:
            c.request_model('Giza', {'text':'a passage'})
            url, body, key = post.call_args.args
            self.assertEqual((url, body['model'], key), ('http://127.0.0.1:8080/v1/chat/completions','reader',None))
            self.assertNotIn('venice_parameters', body)
            self.assertNotIn('reasoning_effort', body)
            self.assertIsNone(r.model_config('vision'))
            with patch.object(v, 'urlopen') as get:
                self.assertEqual(v.inspect_images('Giza',[dict(url='https://example.org/a.jpg')],send=True),[])
                get.assert_not_called()
            self.assertEqual(post.call_count,1)

    @patch.dict(os.environ, PALEOSCOPE_VISION_MODEL='eyes', PALEOSCOPE_VISION_API_KEY='private',
                PALEOSCOPE_VISION_BASE_URL='https://photos.example/v1')
    def test_image_routing_and_bounds(self):
        image = BytesIO(b'png')
        image.headers={'Content-Type':'image/png'}
        answer=dict(choices=[dict(message=dict(content=json.dumps(dict(visible=['step']*8,hasFeature=False))))])
        with patch.object(v, 'urlopen', return_value=image), patch.object(r, 'request', return_value=answer) as post:
            leads=v.inspect_images('Giza',[dict(url='https://example.org/a.png')], send=True)
        url,body,key=post.call_args.args
        self.assertEqual((url,body['model'],key),('https://photos.example/v1/chat/completions','eyes','PALEOSCOPE_VISION_API_KEY'))
        self.assertIn('data:image/png;',str(body))
        self.assertEqual((len(leads[0]['visible']),leads[0]['status']),(5,'unverified_visual_lead'))
        self.assertNotIn('private',str(r.model_summary()))

    def test_custom_destinations_require_explicit_config(self):
        for base in ('http://example.org','https://user:pass@host','https://host?key=k',''):
            with patch.dict(os.environ, PALEOSCOPE_TEXT_BASE_URL=base), self.assertRaises(ValueError):
                r.model_config('text')
        with patch.dict(os.environ, PALEOSCOPE_TEXT_BASE_URL='https://host/v1',VENICE_API_KEY='private'):
            with self.assertRaisesRegex(ValueError,'PALEOSCOPE_TEXT_API_KEY'):
                r.model_summary(check=True)


    def test_loopback_servers_keep_roles_and_tokens_separate(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from threading import Thread
        seen = []
        class Stub(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                seen.append((self.server.server_port,self.path,self.headers.get('Authorization'),data))
                value = dict(visible=['Steps'],hasFeature=True) if data['model']=='eyes' else dict(claims=[])
                result = dict(choices=[dict(message=dict(content=json.dumps(value)))],usage=dict(total_tokens=5))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(result).encode())
        def server():
            httpd=HTTPServer(('127.0.0.1',0), Stub)
            self.addCleanup(httpd.server_close)
            self.addCleanup(httpd.shutdown)
            Thread(target=httpd.serve_forever,args=(.01,),daemon=True).start()
            return httpd.server_port
        reader,eyes=server(),server()
        img=BytesIO(b'photo')
        img.headers={'Content-Type':'image/jpeg'}
        with patch.dict(os.environ, PALEOSCOPE_TEXT_BASE_URL=f'http://127.0.0.1:{reader}/v1',
                        PALEOSCOPE_TEXT_FORMAT='json', PALEOSCOPE_VISION_MODEL='eyes',
                        PALEOSCOPE_VISION_BASE_URL=f'http://127.0.0.1:{eyes}/v1',
                        PALEOSCOPE_VISION_API_KEY='test-vision'), patch.object(v,'urlopen',return_value=img):
            report=v.run('Giza',send=True,vision=True,packet_photos=[dict(url='https://example.org/a.jpg')],
                         docs=[dict(url='https://example.org/report',title='Giza survey',body=
                                    'The Giza survey recorded a rock-cut chamber with steps and two stone doors.')])
        self.assertEqual(len(seen),2)
        self.assertEqual([row[:3] for row in seen],[(reader,'/v1/chat/completions',None),
                                                   (eyes,'/v1/chat/completions','Bearer test-vision')])
        self.assertEqual(seen[0][3]['response_format']['type'],'json_object')
        self.assertNotIn('base64',str(seen[0][3]))
        self.assertNotIn('chamber',str(seen[1][3]))
        self.assertEqual(report['tokens']['total_tokens'],10)
        self.assertEqual(report['visionLeads'][0]['visible'],['Steps'])
        self.assertNotIn('test-vision',str(report))

    def test_invalid_model_answer_counts_as_a_failure(self):
        with patch.object(r,'request',return_value={'choices':[]}):
            with self.assertRaises(ValueError):
                c.request_model('Giza',{'text':'Passage'})


class Sources(unittest.TestCase):
    def setUp(self):
        from paleoscope import open_sources
        self.s = open_sources
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home=Path(folder.name)
        self.xml=b'''<article><front><article-meta>
          <article-id pub-id-type="doi">10.1234/river</article-id>
          <permissions><license>https://creativecommons.org/licenses/by/4.0/</license></permissions>
          <title-group><article-title>Ancient waterways</article-title></title-group>
          <contrib-group><contrib><name><surname>Author</surname></name></contrib></contrib-group>
          </article-meta></front><body><sec><title>Results</title>
          <p>Unrelated excavation in Spain.</p><p>The survey of Doggerland revealed a channel beneath the former settlement.</p>
          <fig id="f2"><label>Fig 2</label><caption>Doggerland channel survey.</caption></fig>
          </sec></body></article>'''

    def fetch(self,url):
        if 'crossref' in url:
            return dict(message=dict(items=[dict(DOI='10.1333/lead',title=['Doggerland survey'])]))
        if 'datacite' in url:
            def data(num,rel,other):
                return dict(attributes=dict(doi='10.1111/'+num,titles=[dict(title='Doggerland data')],
                    types=dict(resourceTypeGeneral='Dataset'),
                    relatedIdentifiers=[dict(relationType=rel,relatedIdentifier='10.1111/'+other)]))
            return dict(data=[data('1','HasVersion','2'),data('2','IsVersionOf','1')])
        return dict(resultList=dict(result=[dict(pmcid='PMC123',doi='10.1234/river',title='Ancient waterways',isOpenAccess='Y')]))

    def test_free_and_cached(self):
        with patch.object(self.s,'search',side_effect=self.fetch) as get, patch.object(self.s,'xml',return_value=self.xml):
            packet=self.s.gather('Doggerland',home=self.home)
        self.assertEqual(get.call_count,3)
        doc,=packet['docs']
        self.assertNotIn('Spain',doc['body'])
        self.assertIn('Fig 2',doc['locator'])
        self.assertIn('Results',doc['locator'])
        self.assertIn('PMC123.1',doc['locator'])
        self.assertIn('CC BY',doc['credit'])
        self.assertEqual({row['url'] for row in packet['leads']},{'https://doi.org/10.1333/lead','https://doi.org/10.1111/2'})
        with patch.object(self.s,'search',side_effect=AssertionError), patch.object(self.s,'xml',side_effect=AssertionError):
            self.assertEqual(self.s.gather('Doggerland',home=self.home,offline=True)['docs'],packet['docs'])
            self.assertEqual(self.s.gather('Doggerland','other',home=self.home,offline=True)['docs'],[])

    def test_projection_preserves_the_matching_paragraph(self):
        from paleoscope import explore as e
        doc=self.s.article('Doggerland',self.xml,'PMC123.1','https://doi.org/10.1234/river')
        quote=doc['body'].splitlines()[0]
        row=dict(doc=0,quote=quote,claim=quote,kind='observation',place='Doggerland')
        accepted,_=v.project('Doggerland',dict(accepted=[row]),[doc],[])
        claim,=e.to_dataset('Doggerland',dict(accepted=accepted,sourceDocuments=[doc]))
        self.assertIn('PMC123.1 · Results ¶2',claim['source']['title'])
        self.assertNotIn('Fig 2',claim['source']['title'])

    def test_one_way_version_links_work_in_both_orders(self):
        rows=self.fetch('datacite')['data']
        rows[1]['attributes']['relatedIdentifiers']=[]
        for records in (rows,rows[::-1]):
            item,=self.s.datasets(records)
            self.assertEqual(item['url'],'https://doi.org/10.1111/2')

    def test_refuse_unusable_full_text(self):
        for bad in (self.xml.replace(b'/by/',b'/by-nc/'),self.xml.replace(b'/river',b'/wrong'),
                    self.xml.replace(b'Doggerland',b'Troy')):
            with self.assertRaises(ValueError):
                self.s.article('Doggerland',bad,'PMC123.1','https://doi.org/10.1234/river')

    def test_outage_and_partial_retry(self):
        def outage(url):
            if 'crossref' in url: raise TimeoutError
            return self.fetch(url)
        with patch.object(self.s,'search',side_effect=outage),patch.object(self.s,'xml',side_effect=OSError):
            packet=self.s.gather('Doggerland',home=self.home)
        self.assertIn('Crossref',packet['unavailable'])
        self.assertEqual(packet['docs'],[])
        with patch.object(self.s,'search',side_effect=self.fetch) as get,patch.object(self.s,'xml',return_value=self.xml):
            self.assertEqual(len(self.s.gather('Doggerland',home=self.home)['docs']),1)
        self.assertEqual(get.call_count,1)

    def test_preview_freezes_inputs_offline_and_cites_exact_location(self):
        from paleoscope import explore as e
        file=self.home/'field.json'
        row=dict(site='Giza',url='https://example.org/report',credit='Author',title='Giza report',
                 locator='Table 2 · row 3',body='The Giza survey recorded a rock-cut chamber with steps and two stone doors.')
        file.write_text(json.dumps([row]))
        with patch.object(e.flagship,'HOME',self.home),patch.object(self.s,'search',side_effect=AssertionError), \
                patch.object(e.flagship,'fetch',side_effect=AssertionError),patch.object(r,'request',side_effect=AssertionError):
            preview=e.explore_site('Giza',sources='offline',evidence=file)
            self.assertEqual(preview['sources'],[row['url']])
            self.assertGreater(preview['planned_calls'],0)
            self.assertNotIn('vision',preview['models'])
            file.unlink()
            with patch.object(r,'api_key',return_value='dummy'),patch.object(c,'request_model',return_value=[]),patch.object(e,'_keep') as save, \
                    patch.object(v,'db_import'),patch.object(e.ds,'LOCAL',self.home/'out'):
                e.explore_site('Giza',sources='offline',packet=preview['packet'],send=True)
            report=save.call_args.args[1]
            self.assertEqual(report['sourceDocuments'][0]['locator'],row['locator'])
            self.assertEqual(report['sourceDocuments'][0]['body'],row['body'])
            with self.assertRaises(ValueError):
                e.explore_site('Unknown site abc', sources='offline')

    def test_wrong_site_in_supplied_report_is_rejected(self):
        from paleoscope import explore as e
        file=self.home/'field.json'
        file.write_text(json.dumps([dict(site='Luxor',credit='A',url='https://a.org',title='T',body='B',locator='p. 2')]))
        with self.assertRaises(ValueError):
            e.explore_site('Giza',sources='offline',evidence=file)
