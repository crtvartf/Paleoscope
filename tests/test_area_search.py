"""Public discovery must work even when there are no Paleoscope records nearby."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from paleoscope import area_search as search, atlas, workspace, explore


class PublicArea(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.work=workspace.Workspace(self.home/'catalogue.sqlite',self.home)
        atlas.database(self.work.db,seed=False).close()
        self.view=dict(projection='region',lat=0,lon=0,box=[-.15,-.15,.15,.15])
        self.csv=gzip.compress(b'id,title,featureTypes,reprLat,reprLong,geoContext\n17,Test village,settlement,.1,.1,Coast\n18,Stream,river,0,0,\n')

    def fetch(self,url):
        if 'atlantides' in url:return self.csv
        if 'overpass' in url:
            return json.dumps(dict(elements=[
                dict(type='way',id=99,center=dict(lat=.02,lon=.03),tags=dict(name='Test temple',wikidata='Q123',historic='archaeological_site')),
                dict(type='node',id=12,lat=0,lon=.21,tags=dict(name='Outside',historic='ruins')),
                dict(type='node',id=13,lat=.11,lon=.12,tags=dict(name='Test burial',historic='tomb'))
            ])).encode()
        def binding(qid,title):
            return dict(item=dict(value='http://www.wikidata.org/entity/'+qid),itemLabel=dict(value=title),
                        loc=dict(value='Point(0.03 0.02)'))
        return json.dumps(dict(results=dict(bindings=[binding('Q123','Temple alias'),binding('Q456','Test fort')]))).encode()

    def test_external_only_deduplicated_traced_and_researchable(self):
        with patch.object(search,'download',side_effect=self.fetch) as get:
            result=self.work.survey(self.view,False)
            self.assertEqual(get.call_count,3)
            self.assertFalse(result['warnings'])
            self.assertEqual(len(result['candidates']),4,result)
            self.assertEqual({row['site'] for row in result['candidates'] if len(row['references'])==1},
                             {'Test village','Test burial','Test fort'})
            temple=next(row for row in result['candidates'] if len(row['references'])==2)
            self.assertEqual({r['url'] for r in temple['references']},
                             {'https://www.openstreetmap.org/way/99','https://www.wikidata.org/wiki/Q123'})
            cached=self.work.survey(self.view,True)
            self.assertEqual(len(cached['candidates']),4)
            self.assertEqual(get.call_count,3)
        item=self.work.resolve({'lead':temple['lead']})
        with patch.object(explore.open_sources,'gather',return_value=dict(docs=[],leads=[],unavailable=[])) as gather:
            self.work.job.update(sources='offline',topic='')
            preview=self.work.study(item)
            self.assertEqual(gather.call_args.args[0],item['site'])
            self.assertEqual(preview['packet']['candidate']['references'],temple['references'])
        with self.assertRaises(ValueError):self.work.resolve(dict(lead='map-fake'))
        with self.assertRaises(ValueError):self.work.resolve(dict(lead=temple['lead'],site='Injected'))

    def test_nearby_catalogue_location_does_not_reappear_as_a_discovery(self):
        # A gazetteer and the atlas can represent the same complex with different coordinates.
        known=[dict(site='Test village',lat=.12,lon=.1)]
        with patch.object(search,'download',side_effect=self.fetch):
            data=search.search(self.view,workspace.map_distance(self.view),known,self.home,False)
        self.assertNotIn('Test village',[row['site'] for row in data['candidates']])

    def test_outage_and_empty_cache_are_explicit(self):
        with patch.object(search,'download',side_effect=AssertionError):
            data=self.work.survey(self.view,True)
            self.assertFalse(data['candidates'])
            self.assertTrue(data['warnings'])
        def partial(url):
            if 'overpass' in url:raise TimeoutError()
            return self.fetch(url)
        with patch.object(search,'download',side_effect=partial):
            data=self.work.survey(self.view,False)
            self.assertTrue(any('OpenStreetMap' in w for w in data['warnings']))
            self.assertIn('Test village',[row['site'] for row in data['candidates']])

    def test_unnamed_features_are_map_evidence_only(self):
        def unnamed(url):
            if 'overpass' not in url:return self.fetch(url)
            return json.dumps(dict(elements=[
                dict(type='node',id=i,lat=.02,lon=.02+i/1000,tags=dict(historic='ruins')) for i in [3,4]
            ])).encode()
        with patch.object(search,'download',side_effect=unnamed):
            rows=self.work.survey(self.view,False)['candidates']
        self.assertEqual(len([s for s in rows if s.get('unnamed')]),2)
        self.assertTrue(rows[-1]['unnamed'])
        with self.assertRaises(ValueError):self.work.resolve(dict(lead=rows[-1]['lead']))

    def test_region_search_drops_unrelated_paper_titles(self):
        item=dict(site='Zona Arqueológica Cajamarquilla',kind='ruins',country='',lat=-12.0,lon=-76.91,
                  lead='map-test',references=[dict(title='OpenStreetMap',url='https://www.openstreetmap.org/way/1')])
        leads=[dict(title=title,url='https://example.org/'+str(i),kind='paper')
               for i,title in enumerate(['Early settlements in Cajamarquilla','Modern agriculture','COVID-19 in Cajamarquilla clinics'])]
        with patch.object(explore.open_sources,'gather',return_value=dict(docs=[],leads=leads,unavailable=[])) as gather:
            info=explore.explore_lead(item,topic='',offline=False,packet=None,send=False)
            gather.assert_called_once_with('Cajamarquilla','Peru archaeology',offline=False)
            self.assertEqual(info['leads'],leads[:1])

    def test_named_fortress_and_its_short_name_merge_only_at_same_location(self):
        first=search.candidate('OpenStreetMap','https://example.org/1','Ayanıs Kalesi',0,0,'ruins')
        second=search.candidate('Wikidata','https://example.org/2','Ayanis',0,.0001,'site')
        distant=dict(second,lon=.04)
        with patch.object(search,'queries',return_value=[]),patch.object(search,'fetch',return_value=([first,second,distant],[])):
            rows=search.search(self.view,workspace.map_distance(self.view),[],self.home,False)['candidates']
        self.assertEqual(len(rows),2)
        self.assertEqual(len(rows[0]['references']),2)
        self.assertEqual(search.search_name(rows[0]['site']),'Ayanis')

    def test_castle_aliases_merge_nearby_and_keep_identity(self):
        first=search.candidate('Pleiades','https://example.org/1','Kef Kalesi',0,0,'fort-2')
        second=search.candidate('OpenStreetMap','https://example.org/2','Kef Castle',0,.0001,'ruins',qid='Q42')
        distant=dict(second,lon=.04,qid='Q43')
        distinct=dict(second,lon=.0002,qid='Q44')
        with patch.object(search,'queries',return_value=[]),patch.object(search,'fetch',return_value=([first,second,distant,distinct],[])):
            rows=search.search(self.view,workspace.map_distance(self.view),[],self.home,False)['candidates']
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0]['qid'],'Q42')
        self.assertEqual(len(rows[0]['references']),2)
        self.assertEqual(search.search_name(rows[0]['site']),'Kef Kalesi')

    def test_bounds_and_clipping(self):
        for projection in ['region','globe']:
            view=dict(projection=projection,lat=0,lon=179.99,box=[-.1,-.1,.1,.1])
            boxes=search.bounds(view)
            self.assertEqual(len(boxes),2)
            for x in (179.95,-179.95):
                self.assertTrue(any(s<=0<=n and w<=x<=e for s,w,n,e in boxes))
        with patch.object(search,'download',side_effect=self.fetch):
            empty=self.work.survey(dict(projection='globe',lat=0,lon=180,box=[-.1,-.1,.1,.1]),False)
            self.assertFalse(empty['candidates'])
            circle=self.work.survey(dict(centre=[0,0],radius=25),False)
            self.assertIn('Test village',[s['site'] for s in circle['candidates']])
        for bad in [None,dict(radius=20,centre=[0,0]),dict(self.view,lat='abc')]:
            with self.assertRaises(ValueError):self.work.survey(bad,False)
