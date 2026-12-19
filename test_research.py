from io import BytesIO
import json
import unittest
from unittest.mock import patch
from atlas import database, index_library, library_page
import research as r


class Review(unittest.TestCase):
    def setUp(self):
        self.db=database(':memory:')
        self.addCleanup(self.db.close)
        self.args=('Giza','https://example.org/study','Study','A test statement about a site at Giza.')
        self.src=r.add(self.db,*self.args)

    @patch.dict('os.environ',TEST_HEADER='sample')
    @patch.object(r,'urlopen')
    def test_auth_stays_on_original_request(self,send):
        send.return_value=BytesIO(b'{}')
        r.request('https://example.org/',{'test':1},'TEST_HEADER')
        req=send.call_args.args[0]
        self.assertEqual(req.get_header('Authorization'),'Bearer sample')
        self.assertNotIn('Authorization',req.headers)

    def test_source(self):
        self.assertEqual(self.src,r.add(self.db,*self.args))
        for url in ('file:///secret','https://user:pass@example.org','javascript:alert(1)'):
            with self.assertRaises(ValueError):
                r.add(self.db,'Giza',url,'Study','Text')
        with self.assertRaises(ValueError):
            r.add(self.db,'Atlantis',*self.args[1:])
        with patch.object(r,'request',return_value={'resultList':{'result':[
            dict(source='MED',id='7',title='Study',abstractText='<b>Text</b>'),
            dict(source='MED',id='8',title='No abstract')]}}):
            self.assertEqual(len(r.search(self.db,'Giza','Giza',2)),1)

    @patch.object(r,'request')
    def test_review(self,api):
        def worker(quote):
            content=json.dumps({'claims':[dict(claim='A test statement',quote=quote)]})
            return {'choices':[{'message':{'content':content}}]}
        api.return_value=worker('A made-up quotation')
        with self.assertRaises(ValueError):
            r.extract(self.db,self.src,'venice')
        api.return_value=worker('A test statement')
        r.extract(self.db,self.src,'venice')
        self.assertIn('api.venice.ai',api.call_args.args[0])
        api.reset_mock()
        r.extract(self.db,self.src,'venice')
        api.assert_not_called()
        def public():
            index_library(self.db)
            return library_page(self.db,'Giza','Research')
        self.assertEqual(public()['total'],0)
        with self.assertRaises(ValueError):
            r.review(self.db,1,'approved')
        for bad in (None,True,1.1,'yes',float('nan')):
            api.return_value={'answers':{'support_1':dict(type='noul',noul=bad),'conflict_1':dict(type='noul',noul=0)}}
            with self.assertRaises(ValueError):
                r.check(self.db,self.src)
        api.return_value={'answers':{'support_1':dict(type='noul',noul=.92),'conflict_1':dict(type='noul',noul=.02)}}
        r.check(self.db,self.src)
        self.assertTrue(api.call_args.args[0].endswith('/decisions'))
        self.assertEqual(api.call_args.args[1]['model'],'google/gemini-decision-2')
        self.assertEqual(public()['total'],0)
        r.review(self.db,1,'approved')
        self.assertEqual(public()['items'][0]['url'],self.args[1])
        self.assertNotIn('about a site',str(public()))
        r.review(self.db,1,'rejected')
        self.assertEqual(public()['total'],0)

    @patch.object(r,'request')
    def test_audit(self,api):
        api.return_value={'choices':[{'message':{'content':'{"claims":[]}'}}]}
        r.extract(self.db,self.src,'openrouter')
        self.assertIn('openrouter.ai',api.call_args.args[0])
        def decisions(url,body,key):
            self.assertIn('Sphinx',str(body['state']))
            return {'answers':{k:dict(type='noul',noul=.1) for k in body['questions']}}
        api.side_effect=decisions
        r.check(self.db,self.src,audit=True)
        self.assertTrue(self.db.execute("select count(*) from claims where origin='catalogue' and support=.1").fetchone()[0])
        with self.assertRaises(ValueError):
            r.review(self.db,1,'approved')
