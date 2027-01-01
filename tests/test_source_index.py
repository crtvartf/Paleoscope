import gzip
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from paleoscope import source_index as ix, explore, research as r

TEXT='The excavation at Abusir uncovered a large stone wall and a series of rock-cut chambers. The cemetery was surveyed in three seasons.'
URL='https://doi.org/10.0000/example'


class ExternalIndex(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.enterContext(patch.object(ix,'COOLDOWN',{}))

    def test_existing_site_can_use_verified_excerpts_during_an_outage(self):
        with patch.object(ix,'fetch',side_effect=TimeoutError),patch.object(explore.open_sources,'gather',
                return_value=dict(docs=[],leads=[],unavailable=['Crossref'])),patch.object(r,'chat') as model:
            data=explore.explore_site('Tilköy',sources='free',index_home=self.home,vision=False,
                                      topic='Find details about the underground city',sites=[dict(name='Tilköy')])
        self.assertIn('Crossref',data['unavailable'])
        self.assertEqual(len([s for s in data['citations'] if s['kind']=='article']),2)
        self.assertEqual(len([s for s in data['citations'] if s['origin']=='Catalogue']),1)
        self.assertGreaterEqual(data['selected'],2)
        self.assertGreater(data['planned_calls'],0)
        model.assert_not_called()

    def test_catalogue_excerpts_use_only_attributed_public_quotes_and_respect_withdrawals(self):
        source=dict(url=URL,title='A sample site survey',credit='Author',**{'class':'curated'})
        claims=[dict(source=source,quote=TEXT,note='Do not send this summary.'),
                dict(source=source,quote=TEXT),dict(source=dict(source,credit=''),quote='Uncredited')]
        with patch.object(explore.ds,'load',return_value={'Abusir':dict(claims=claims)}) as load,patch.object(
                explore.open_sources,'gather',return_value=dict(docs=[],leads=[],unavailable=[])):
            doc=explore._open_packet('Abusir','',True,None,self.home)['docs']
            load.assert_called_once_with(local=False)
            self.assertEqual([d['body'] for d in doc],[TEXT])
            self.assertEqual(doc[0]['kind'],'excerpt')
            ix.store(self.home,'OpenAlex','withdrawal',[dict(title='Abusir survey',url=URL,kind='retracted')])
            self.assertFalse(explore._open_packet('Abusir','',True,None,self.home)['docs'])

    def test_underground_settlements_in_index_are_archaeological_context(self):
        for text in ('Underground cities of the plateau','Yeraltı şehirleri'):
            self.assertRegex(ix.atlas.folded(text),r.PAPER_CONTEXT)

    def test_qualified_alias_finds_and_grounds_an_indexed_regional_paper(self):
        text='The Til Underground City has a rock-cut chamber. This survey compares underground cities in the surrounding region.'
        ix.store(self.home,'Crossref','page',[dict(url=URL,title='A regional survey',kind='abstract',credit='Author',body=text),
            dict(url=URL+'2',title='Another underground city',kind='abstract',credit='Author',body=text.replace('Til Underground City','Til'))])
        docs=ix.find('Tilköy',self.home,offline=True)['docs']
        self.assertEqual([d['url'] for d in docs],[URL])
        passages,docs=explore.curiosity.select_passages('Tilköy',docs)
        claim=dict(doc=0,claim='A chamber was cut into the rock.',kind='observation',quote='Til Underground City has a rock-cut chamber')
        self.assertTrue(passages)
        self.assertEqual(explore.curiosity.validate_claim(claim,docs,'Tilköy'),(True,[]))

    def test_bulk_metadata_is_searchable_without_asking_a_model(self):
        xml=b'<urlset><url><loc>https://core.tdar.org/document/123/abusir-site-survey</loc></url><url><loc>https://core.tdar.org/browse/111/abusir</loc></url></urlset>'
        ix.store(self.home,'tDAR','page',ix.sitemap(gzip.compress(xml)))
        ix.store(self.home,'JOAD','journal',ix.journal({'message':{'items':[
            {'title':['Excavations at Abusir'],'DOI':'10.0000/example'}]}}))
        with patch.object(ix,'fetch',side_effect=AssertionError),patch.object(r,'chat',side_effect=AssertionError):
            data=ix.find('Abusir',self.home,offline=True)
        self.assertEqual(len(data['leads']),2)
        self.assertFalse(data['docs'])
        self.assertEqual({row['kind'] for row in data['leads']},{'paper','archive'})
        self.assertFalse(ix.find('Abus',self.home,offline=True)['leads'])

    def test_all_indexes_before_supplementary_search_and_deduplication(self):
        seen=[]
        def fetch(name,site):
            seen.append(name)
            if name=='CORE':raise TimeoutError
            if name in ('OpenAlex','Semantic Scholar'):
                return [dict(url=URL,title='Abusir excavations',credit='Author',body=TEXT,kind='abstract')]
            return []
        def supplement(*a,**kw):
            self.assertIn('OpenAlex',seen)
            self.assertIn('Semantic Scholar',seen)
            return dict(docs=[],leads=[dict(url=URL.upper(),title='Abusir excavations',kind='paper')],unavailable=[])
        with patch.object(ix,'fetch',side_effect=fetch),patch.object(explore.open_sources,'gather',side_effect=supplement), \
                patch.object(r,'chat',side_effect=AssertionError),patch.object(explore.curiosity,'load_flagship_site',side_effect=AssertionError):
            data=explore._papers('Abusir','Where are the doors?',False,self.home,catalogue=True)
            self.assertEqual(len(data['docs']),1)
            self.assertFalse(data['leads'])
            self.assertIn('CORE',data['unavailable'])
            self.assertTrue({'OpenAlex','CORE','Semantic Scholar','ADS','tDAR','Open Context','JOAD','Dataverse','arXiv'}<=set(seen))
            seen.clear()
            data=ix.find('Abusir',self.home,offline=False)
            self.assertEqual(seen,[])
            self.assertIn('CORE',data['unavailable'])
            ix.COOLDOWN.clear()
            ix.find('Abusir',self.home,offline=False)
            self.assertEqual(seen,['CORE'])
            self.assertEqual(data['docs'][0]['body'],TEXT)

    def test_reports_datasets_and_unrelated_works(self):
        attrs=dict(doi='10.5284/123',titles=[dict(title='Abusir survey')],descriptions=[dict(description=TEXT,descriptionType='Abstract')],
                   types=dict(resourceTypeGeneral='Text',resourceType='Report'),creators=[dict(name='A. Author')])
        dataset=dict(attrs,doi='10.5284/456',types=dict(resourceTypeGeneral='Dataset'))
        ix.store(self.home,'ADS','first',ix.datacite({'data':[dict(attributes=a) for a in (attrs,dataset)]}))
        ix.store(self.home,'CORE','other',[dict(url=URL,title='Abusir dentistry',kind='paper')])
        result=ix.find('Abusir',self.home,offline=True)
        self.assertEqual([row['kind'] for row in result['docs']],['report'])
        self.assertEqual([row['kind'] for row in result['leads']],['dataset'])

    def test_retracted_paper_suppresses_duplicate(self):
        ix.store(self.home,'CORE','query',[dict(title='Abusir survey',body=TEXT,credit='Author',url=URL,kind='abstract')])
        ix.store(self.home,'OpenAlex','query',[dict(title='Abusir survey',url=URL,kind='retracted')])
        result=ix.find('Abusir',self.home,offline=True)
        self.assertFalse(result['docs'] or result['leads'])

    def test_bulk_build_reuses_pages_and_keeps_archival_items_out_of_papers(self):
        from paleoscope import index_sources
        data=dict(results=[dict(id='https://openalex.org/W1',doi=URL,title='Abusir archaeological record',
                                type='dataset',abstract_inverted_index={'Abusir':[0]})])
        with patch.object(ix,'download',return_value=json.dumps(data).encode()) as get:
            index_sources.build(self.home,'OpenAlex',1)
            index_sources.build(self.home,'OpenAlex',1)
            get.assert_called_once()
        ix.store(self.home,'CORE','page',[ix.record('https://core.ac.uk/works/1','Abusir archaeology',
                body='Photograph of '+TEXT,authors=['Photographer'])])
        result=ix.find('Abusir',self.home,offline=True)
        self.assertFalse(result['docs'])
        self.assertEqual({row['kind'] for row in result['leads']},{'dataset','archive'})

    def test_slow_provider_cannot_hold_up_indexed_results(self):
        ix.store(self.home,'ADS','bulk',[ix.record(URL,'Abusir archaeology','report',TEXT,['Author'])])
        gate=threading.Event()
        def fetch(name,site):
            if name=='CORE':
                gate.wait(2)
                raise TimeoutError
            return []
        try:
            with patch.object(ix,'fetch',side_effect=fetch):
                data=ix.find('Abusir',self.home,timeout=.25)
                self.assertEqual(data['indexes']['CORE'],'timed out')
                self.assertIn('CORE',data['unavailable'])
                self.assertEqual([doc['url'] for doc in data['docs']],[URL])
        finally:
            gate.set()

    def test_ambiguous_area_name_requires_geographic_support_to_read(self):
        rows=[ix.record(URL+str(i),title,body=TEXT,authors=['Author']) for i,title in enumerate(
            ('Archaeology of Abusir (Egypt)','Excavations at Abusir, Spain','Survey of Abusir (Cáceres)'))]
        packet=dict(docs=rows,leads=[])
        explore.check_location(packet,'Abusir','Egypt')
        self.assertEqual([d['url'] for d in packet['docs']],[URL+'0'])
        self.assertEqual([d['kind'] for d in packet['leads']],['check location']*2)
        self.assertNotIn('body',packet['leads'][0])

    def test_incomplete_datacite_cursor_uses_numbered_pages(self):
        from paleoscope import index_sources
        page=json.dumps({'data':[], 'meta':{'totalPages':149}, 'links':{}}).encode()
        with patch.object(ix,'download',return_value=page) as get:
            index_sources.build(self.home,'ADS',3)
            self.assertEqual(get.call_count,3)
            self.assertIn('page%5Bnumber%5D=2',get.call_args.args[0])
            index_sources.build(self.home,'ADS',3)
            self.assertEqual(get.call_count,3)
