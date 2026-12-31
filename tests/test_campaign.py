import unittest
from unittest.mock import patch
from paleoscope import atlas
from paleoscope import campaign as c
from .test_research import answers, completion, observation


class Campaign(unittest.TestCase):
    def setUp(self):
        self.db=atlas.database(':memory:')
        self.addCleanup(self.db.close)
        c.setup(self.db)
        self.paper=dict(url='https://doi.org/10.000/example',title='Giza survey',
            body='A test statement about a Giza pyramid.',kind='abstract',credit='Team',weight='lead')

    def discover(self):
        with patch.object(c,'papers',return_value=[self.paper,self.paper]) as search:
            for _ in range(2):
                c.discover(self.db,'Giza',{'Khufu':'Khufu','Plateau':'plateau'})
            self.assertEqual(search.call_count,2)
        self.assertEqual(len(c.queue(self.db,'Giza')),1)

    def test_resume(self):
        self.discover()
        with patch.object(c.r,'request',side_effect=[completion([observation()]),answers()]) as api:
            c.run(self.db,'Giza',1,1)
            self.assertEqual(api.call_count,1)
            c.run(self.db,'Giza',1,3)
            c.run(self.db,'Giza',1,3)
            self.assertEqual(api.call_count,2)
        self.assertEqual(len(c.report(self.db,'Giza')['findings']),1)
        self.assertEqual(self.db.execute('select status from claims').fetchone()[0],'pending')

    def test_failed_checks_stay_pending(self):
        self.discover()
        with patch.object(c.r,'request',side_effect=[completion([observation()]),OSError()]):
            c.run(self.db,'Giza',1,3)
        self.assertFalse(c.report(self.db,'Giza')['findings'])
        self.assertTrue(c.queue(self.db,'Giza'))

    def test_private_excluded(self):
        c.r.add(self.db,'Giza','https://example.org','private','not public')
        self.assertFalse(c.queue(self.db,'Giza'))

    def test_coverage_counts_documents_not_passages(self):
        self.discover()
        with patch.object(c.r,'request',side_effect=[completion([observation()]),answers()]):
            c.run(self.db,'Giza',10,3)
        info=c.coverage(self.db,'Giza')
        self.assertEqual(info['cited'],1)
        self.assertEqual(info['coverage']['Khufu · chambers'],0)
        self.assertEqual(info['coverage']['Other'],1)
        self.assertEqual(info['usage']['verify']['calls'],1)

    def test_comparison_keeps_distinct_numbers(self):
        items=[dict(claim=f'The pyramid chamber contains stone blocks measuring {v} cm.') for v in (30,50)]
        for item in items:
            c.classify('Giza',item)
        self.assertEqual(next(c.pairs(items))['reason'],'Compare measurements')

    def test_paper_rights_and_context(self):
        import xml.etree.ElementTree as ET
        xml="""<article><front><article-meta>
          <permissions><license>https://creativecommons.org/licenses/by-nc/4.0/</license></permissions>
          <title-group><article-title>Giza survey</article-title></title-group>
          <contrib-group><contrib><name><surname>Author</surname></name></contrib></contrib-group>
          </article-meta></front><body><sec><title>Results</title><p>%s</p></sec></body></article>"""%('The sample was measured. '*10)
        def stage(text):
            return c.sections(self.db,'Giza',ET.fromstring(text),'Giza','https://example.org/study')
        with self.assertRaises(ValueError):
            stage(xml)
        good=xml.replace('by-nc','by')
        with self.assertRaises(ValueError):
            stage(good.replace('Giza survey','Luxor survey'))
        related=good.replace('Giza survey','Regional survey').replace('The sample','The Giza sample')
        self.assertEqual(len(stage(related)),1)
        ids=stage(good)
        self.assertEqual(ids,stage(good))
        with patch.object(c.r,'request',return_value=completion([observation('Giza survey')])):
            with self.assertRaises(ValueError):
                c.r.extract(self.db,ids[0])

    def test_pair_verdict_is_cached_and_preserves_citations(self):
        self.discover()
        sid=c.queue(self.db,'Giza')[0][0]
        self.db.execute("update research_sources set worker='w',site_judge='j',site_score=1 where id=?",(sid,))
        for v in (30,50):
            self.db.execute("""insert into claims(source_id,claim,quote,origin,judge,attribution,support,conflict,grounding)
              values(?,?,?,'worker','j',1,1,0,1)""",(sid,f'Giza chamber contains stone blocks measuring {v} cm.','Giza'))
        self.db.commit()
        verdict={'answers':{'same':dict(type='noul',noul=.01),'opposed':dict(type='noul',noul=.95)}}
        with patch.object(c.r,'request',return_value=verdict) as api:
            for _ in range(2):
                c.run(self.db,'Giza',2,1)
            self.assertEqual(api.call_count,1)
        data=c.coverage(self.db,'Giza')
        self.assertEqual(data['comparisons'][0]['reason'],'Possible contradiction')
        self.assertEqual(len(data['findings']),2)

    def test_advice_is_visible_and_can_be_overridden(self):
        self.discover()
        with patch.object(c.r,'request',side_effect=[completion([observation()]),answers(grounding_1=.07)]):
            c.run(self.db,'Giza',10,3)
        info=c.report(self.db,'Giza')
        self.assertEqual(info['flagged'][0]['screen'],'weak_evidence')
        c.r.review(self.db,1,'approved',reason='Checked the inventory entry against the cited text.')
        self.db.execute("update claims set quote='invented' where id=1")
        with self.assertRaises(ValueError):
            c.r.review(self.db,1,'approved',reason='Manual check')
        atlas.index_library(self.db)
        self.assertEqual(atlas.library_page(self.db,'Giza','Research')['total'],0)

    def test_dating_context(self):
        for association,quote in [('surface','Surface pottery dates to 900 CE.'),
                                  ('adjacent','Pottery beside the wall dates to 900 CE.'),
                                  ('sealed_below','Pottery was in a sealed deposit beneath the wall.')]:
            sid=c.r.add(self.db,'Giza','https://example.org/study','Study',quote)
            row=dict(observation(quote),claim='The wall was built after 900 CE.',dated_object='pottery',association=association)
            with patch.object(c.r,'request',side_effect=[completion([row]),answers(3)]):
                c.r.extract(self.db,sid)
                c.r.check(self.db,sid)
            advice=self.db.execute('select screen from screened_claims where source_id=?',(sid,)).fetchone()[0]
            self.assertEqual(advice,'check_sequence')
        self.assertNotIn('predates',c.r.context_note('adjacent'))
        self.assertIn('deposit',c.r.context_note('sealed_below'))

    def test_catalogue_date(self):
        values=self.db.execute("select subject,evidence from phases where site='Sacsayhuamán'").fetchall()
        self.assertEqual(values,[('Surface pottery','Surface pottery points to activity around 900 CE.')])

    def test_inference_cannot_hide_behind_missing_association(self):
        quote='Surface pottery points to activity around 900 CE. Large walls stand nearby.'
        sid=c.r.add(self.db,'Giza','https://example.org/study','Study',quote)
        row=dict(observation(quote),claim='Possibly the walls stood around 900 CE.',
                 category='hypothesis',test='Excavate the foundation.',association='none')
        with patch.object(c.r,'request',side_effect=[completion([row]),answers()]):
            c.r.extract(self.db,sid)
            c.r.check(self.db,sid)
        self.assertEqual(self.db.execute('select screen from screened_claims').fetchone()[0],'check_sequence')

    def test_explicit_adjacency_corrects_mislabeled_surface(self):
        quote='Pottery dating to 900 CE was found beside a megalithic wall.'
        self.assertEqual(c.r.dating_context(quote,quote,'surface'),'adjacent')
        self.assertEqual(c.r.dating_context(quote,quote,'sealed_below'),'uncertain')
