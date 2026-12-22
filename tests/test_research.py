from io import BytesIO
import json
import unittest
from unittest.mock import patch
from paleoscope.atlas import database, index_library, library_page
from paleoscope import research as r


def observation(quote='A test statement'):
    return dict(category='observation',claim='A test statement',quote=quote,test='')


def completion(claims):
    return {'choices':[{'message':{'content':json.dumps({'claims':claims})}}]}


def answers(count=1,**override):
    values={'site':.98}
    for cid in range(1,count+1):
        for k in ('support','conflict','grounding','attribution'):
            values[f'{k}_{cid}']=.01 if k=='conflict' else .94
    values.update(override)
    return {'answers':{k:dict(type='noul',noul=v) for k,v in values.items()}}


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
        api.return_value=completion([observation('A made-up quotation')])
        with self.assertRaises(ValueError):
            r.extract(self.db,self.src,'venice')
        api.return_value=completion([observation()])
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
            api.return_value=answers(support_1=bad)
            with self.assertRaises(ValueError):
                r.check(self.db,self.src)
        api.return_value=answers(support_1=.92)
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

    @patch.dict('os.environ',{},clear=True)
    @patch.object(r,'urlopen')
    def test_local_keys(self,send):
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder, patch.object(r,'ENV',Path(folder)/'.env'):
            r.ENV.write_text('# local\nVENICE_API_KEY="test-value"\nOPENROUTER_API_KEY=\nIGNORE=other\n')
            send.return_value=BytesIO(b'{}')
            r.request('https://api.venice.ai/api/v1/chat/completions',{},'VENICE_API_KEY')
            self.assertEqual(send.call_args.args[0].get_header('Authorization'),'Bearer test-value')
            self.assertFalse(os.environ)
            with self.assertRaisesRegex(ValueError,'OPENROUTER_API_KEY'):
                r.api_key('OPENROUTER_API_KEY')
            os.environ['VENICE_API_KEY']='override'
            self.assertEqual(r.api_key('VENICE_API_KEY'),'override')
            del os.environ['VENICE_API_KEY']
            r.ENV.write_text('VENICE_API_KEY=bad key\n')
            with self.assertRaises(ValueError) as err:
                r.api_key('VENICE_API_KEY')
            self.assertNotIn('bad key',str(err.exception))

    @patch.object(r,'request')
    def test_long_report(self,api):
        body='abc '*9000
        args=(*self.args[:3],body)
        ids=r.stage(self.db,*args,split=True,kind='report',credit='Survey team',locator='p. 7',weight='direct')
        self.assertEqual(len(ids),2)
        self.assertEqual(r.stage(self.db,*args,split=True,kind='report',credit='Survey team',locator='p. 7',weight='direct'),ids)
        self.assertEqual(''.join(r.source(self.db,i)[1] for i in ids).replace(' ',''),body.replace(' ',''))
        for i in ids:
            api.return_value=completion([dict(observation('abc'),claim='Observation '+str(i))])
            r.extract(self.db,i)
            cid=self.db.execute('select id from claims where source_id=?',(i,)).fetchone()[0]
            api.return_value=answers(cid)
            r.check(self.db,i)
            r.review(self.db,cid,'approved')
        index_library(self.db)
        page=library_page(self.db,'Giza','Research','Survey team')
        self.assertEqual(page['total'],1)
        self.assertIn('p. 7',page['items'][0]['label'])
        self.assertEqual(page['items'][0]['credit'].count('Survey team'),1)
        self.assertNotIn('abc ',str(page))

    @patch.object(r,'request')
    def test_run_preview(self,request):
        plan=r.run(self.db,[self.src,self.src],'venice')
        self.assertEqual(plan['passages'],1)
        self.assertEqual(plan['characters'],len(self.args[-1]))
        request.assert_not_called()

    @patch.object(r,'request')
    def test_video_draft(self,request):
        request.return_value={'choices':[{'message':{'content':'[{"second":2,"note":"A block"}]'}}]}
        result=r.video_notes(b'clip','Giza',30,5,'model')
        self.assertEqual(result,[[32,'A block']])
        body=request.call_args.args[1]
        video=body['messages'][-1]['content'][-1]
        self.assertTrue(video['video_url']['url'].startswith('data:video/mp4;base64,'))
        with self.assertRaises(ValueError):
            r.video_notes(b'clip','Giza',30,2,'model')

    @patch.dict('os.environ',{'VENICE_API_KEY':'fake','OPENROUTER_API_KEY':'fake'})
    @patch.object(r,'request')
    def test_batch_resumes_before_judgment(self,request):
        request.side_effect=[completion([observation()]),OSError('offline'),answers()]
        with self.assertRaises(OSError):
            r.run(self.db,[self.src],'venice',send=True)
        self.assertEqual(r.run(self.db,[self.src],'venice',send=True)['extractions'],0)
        self.assertEqual(r.run(self.db,[self.src],'venice',send=True)['max_checks'],0)
        self.assertEqual(request.call_count,3)
        self.assertEqual(library_page(self.db,'Giza','Research')['total'],0)

    @patch.object(r,'request')
    @patch.object(r,'api_key',side_effect=ValueError('missing'))
    def test_preflight(self,key,request):
        with self.assertRaises(ValueError):
            r.run(self.db,[self.src],'venice',send=True)
        request.assert_not_called()

    def test_report_bounds(self):
        for size,split in [(32001,False),(320001,True)]:
            with self.assertRaises(ValueError):
                r.stage(self.db,*self.args[:3],'a'*size,split=split)
        self.assertEqual(self.db.execute('select count(*) from research_sources').fetchone()[0],1)

    def test_usage_is_optional_and_redacted(self):
        from io import StringIO
        with patch.object(r.sys,'stderr',new_callable=StringIO) as log:
            r.usage({'usage':{'prompt_tokens':240,'cost':0.003,'provider_info':'private'}})
            r.usage({})
            self.assertIn('0.003',log.getvalue())
            self.assertNotIn('private',log.getvalue())

    @patch.dict('os.environ',{'VENICE_API_KEY':'fake','OPENROUTER_API_KEY':'fake'})
    @patch.object(r,'request')
    def test_skeptical_pipeline(self,api):
        passage='At Giza, a wall was repaired. At Saqqara, investigators found a seal.'
        sid=r.add(self.db,*self.args[:3],passage)
        claims=[dict(category='observation',claim='A wall was repaired at Giza.',quote=passage.split('.')[0],test=''),
                dict(category='hypothesis',claim='The wall could predate the repair.',quote=passage.split('.')[0],
                     test='Look for a continuous joint across both courses.'),
                dict(category='observation',claim='A seal was found at Giza.',quote='investigators found a seal',test=''),
                dict(category='hypothesis',claim='Unknown builders used magic.',quote='a wall was repaired',
                     test='No possible test')]
        api.side_effect=[completion(claims),answers(4,attribution_3=.05,grounding_4=.02)]
        result=r.run(self.db,[sid],send=True)
        self.assertEqual(api.call_count,2)
        url,worker,key=api.call_args_list[0].args
        self.assertEqual((url,worker['model'],key),('https://api.venice.ai/api/v1/chat/completions',
                         'deepseek-v4-1-flash-uncensored','VENICE_API_KEY'))
        url,review,key=api.call_args_list[1].args
        self.assertEqual((url,review['model'],key),('https://openrouter.ai/api/v1/decisions',
                         'google/gemini-decision-2','OPENROUTER_API_KEY'))
        self.assertEqual(review['state']['passage'],passage)
        self.assertIn('Khafre',str(review['state']['target']))
        self.assertEqual(review['state']['claims']['2']['test'],claims[1]['test'])
        self.assertEqual(set(review['questions']),set(answers(4)['answers']))
        self.assertEqual(result['screening'],{'eligible':2,'wrong_or_uncertain_site':1,'weak_evidence':1})
        for i in [3,4]:
            with self.assertRaises(ValueError):
                r.review(self.db,i,'approved')
        r.review(self.db,2,'approved')
        self.db.execute("update claims set status='approved' where id=3")
        index_library(self.db)
        public=library_page(self.db,'Giza','Research')
        self.assertIn('Hypothesis',public['items'][0]['label'])
        for hidden in ('magic','seal','continuous joint','support','grounding','judge','attribution',passage):
            self.assertNotIn(hidden,str(public))
        r.run(self.db,[sid],send=True)
        self.assertEqual(api.call_count,2)

    @patch.object(r,'request')
    def test_source_only_and_empty_extraction(self,api):
        api.side_effect=[completion([]),answers(0,site=.07)]
        r.extract(self.db,self.src)
        r.check(self.db,self.src)
        self.assertEqual(list(api.call_args.args[1]['questions']),['site'])
        self.assertEqual(self.db.execute('select site_score from research_sources').fetchone()[0],.07)
        self.assertEqual(r.run(self.db,[self.src])['max_checks'],0)
        r.check(self.db,self.src)
        self.assertEqual(api.call_count,2)

    @patch.object(r,'request')
    def test_approval_gates(self,api):
        for key,bad in [('site',.2),('support_1',.3),('conflict_1',.8),('grounding_1',.1),('attribution_1',.4)]:
            with self.subTest(key=key):
                self.db.execute('delete from claims')
                self.db.execute('update research_sources set worker=null,site_score=null,site_judge=null')
                api.side_effect=[completion([observation()]),answers(1,**{key:bad})]
                r.extract(self.db,self.src)
                r.check(self.db,self.src)
                with self.assertRaises(ValueError):
                    r.review(self.db,1,'approved')
                r.review(self.db,1,'rejected')
                self.assertEqual(library_page(self.db,'Giza','Research')['total'],0)

    @patch.object(r,'request')
    def test_incomplete_check_is_retryable(self,api):
        bad=answers(1)
        bad['answers']['grounding_1']={'type':'refusal'}
        incomplete=answers(1)
        del incomplete['answers']['site']
        api.side_effect=[completion([observation()]),bad,incomplete,answers(1)]
        r.extract(self.db,self.src)
        for _ in range(2):
            with self.assertRaises(ValueError):
                r.check(self.db,self.src)
            self.assertIsNone(self.db.execute('select site_score from research_sources').fetchone()[0])
            self.assertIsNone(self.db.execute('select judge from claims').fetchone()[0])
        r.check(self.db,self.src)
        r.review(self.db,1,'approved')

    @patch.object(r,'request')
    def test_hypothesis_needs_test(self,api):
        api.return_value=completion([dict(observation(),category='hypothesis')])
        with self.assertRaises(ValueError):
            r.extract(self.db,self.src)
        self.assertIsNone(r.source(self.db,self.src)[2])

    @patch.object(r,'request')
    def test_legacy_approval_needs_new_check_and_review(self,api):
        import sqlite3
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            path=Path(folder)/'legacy.sqlite'
            old=sqlite3.connect(path)
            old.executescript("""
                create table research_sources(id integer primary key,site text,url text,title text,body text,worker text);
                create table claims(id integer primary key,source_id integer,claim text,quote text,origin text,
                    judge text,support real,conflict real,status text default 'pending');
                insert into claims values(7,1,'A test statement','A test statement','worker','old',1,0,'approved');
            """)
            old.execute("insert into research_sources values(1,?,?,?,?,'old')",self.args)
            old.commit()
            old.close()
            db=database(path)
            self.addCleanup(db.close)
            self.assertEqual(library_page(db,'Giza','Research')['total'],0)
            self.assertEqual(r.run(db,[1])['extractions'],0)
            api.return_value=answers(7)
            r.check(db,1)
            index_library(db)
            self.assertEqual(library_page(db,'Giza','Research')['total'],0)
            r.review(db,7,'approved')
            self.assertEqual(library_page(db,'Giza','Research')['total'],1)

    @patch.object(r,'request')
    def test_openalex_ranks_and_deduplicates_before_staging(self,api):
        def work(title,body,**values):
            index={}
            for i,word in enumerate(body.split()):
                index.setdefault(word,[]).append(i)
            return dict(title=title,id='https://openalex.org/W123',abstract_inverted_index=index,
                        publication_year=2022,authorships=[{'author':{'display_name':'E. Kaya'}}],**values)
        passage='At Asikli Hoyuk the excavated stone tools and stone houses date to the Neolithic. '*3
        first=work('Aşıklı Höyük excavations',passage,doi='https://doi.org/10.000/example')
        api.return_value={'results':[
            work('Aşıklı Höyük',passage,is_retracted=True),
            work('Aşıklı Höyük',passage.replace('Asikli','Boncuklu')),
            work('Aşıklı Höyük',passage.replace('Neolithic','Medicine').replace('excavated','tested').replace('stone tools','cats')),
            work('A study',passage+'Another report'),first,dict(first,id='https://openalex.org/W999')]}
        ids=r.search(self.db,'Aşıklı Höyük',None,3,'openalex')
        self.assertIn('api.openalex.org/works',api.call_args.args[0])
        self.assertEqual(len(ids),2)
        row=self.db.execute('select body,url,credit from research_sources where id=?',(ids[0],)).fetchone()
        self.assertEqual(row,(passage.strip(),first['doi'],'E. Kaya · 2022'))

    def test_site_matching(self):
        for site,yes,no in [('Körtik Tepe','Körtiktepe','Kortik'),
                             ('Hacılar Höyük','Hacilar','Hacılar Büyük Höyük'),
                             ('Boncuklu Höyük','Boncuklu','Boncuklu Tarla'),
                             ('Boncuklu Tarla','Boncuklu Tarla','Boncuklu Höyük'),
                             ('Troy','Troy','Troyes')]:
            match=r.site_pattern(site)
            self.assertRegex(r.folded(yes),match)
            self.assertNotRegex(r.folded(no),match)

    @patch.object(r,'request')
    def test_bad_quote_does_not_discard_valid_candidates(self,api):
        api.return_value=completion([observation(),dict(observation('invented'),claim='Bad')])
        r.extract(self.db,self.src)
        self.assertEqual(self.db.execute('select claim from claims').fetchall(),[('A test statement',)])

    @patch.object(r,'request')
    def test_namesake_cannot_be_approved_even_with_high_scores(self,api):
        passage='The pottery stopper at Hacilar Buyuk Hoyuk belongs to the Early Bronze Age.'
        sid=r.add(self.db,'Hacılar Höyük',self.args[1],'Study',passage)
        api.side_effect=[completion([dict(observation('pottery stopper'),claim='A stopper was found.')]),answers()]
        r.extract(self.db,sid)
        r.check(self.db,sid)
        with self.assertRaises(ValueError):
            r.review(self.db,1,'approved')
