import json
import unittest
from unittest.mock import patch
from paleoscope import explore, research as r, describe, dataset as ds

class CandidateCards(unittest.TestCase):
    def test_description_uses_strict_checker_and_links_only_observations(self):
        claims=[dict(id='west',kind='observation',note='Two stone columns flank a door.',quote='Two stone columns flank a door.'),
                dict(id='east',kind='interpretation',note='A tower may have stood here.')]
        def response(text):
            data=dict(text=text,features=[dict(glyph='column',claim=0),dict(glyph='tower',claim=1),
                                          dict(glyph='tower',claim=99),dict(glyph='invented',claim=0),dict(glyph='',label='door',claim=0)])
            return dict(choices=[dict(message=dict(content=json.dumps(data)))])
        with patch.object(r,'chat',side_effect=[response('The archaeologists found two columns.'),
                                               response('Two stone columns flank a door.')]) as chat:
            result=describe.draft('West',claims=claims,send=True,link_features=True)
        self.assertEqual(chat.call_count,2)
        self.assertEqual(result['text'],'Two stone columns flank a door.')
        self.assertEqual(result['parts'],{'west':'door'})
        self.assertEqual(result['links'],{'west':['column']})

    def test_map_only_candidate_gets_a_pass_without_fabricated_papers(self):
        item=dict(site='West',country='Turkey',lat=39,lon=42,lead='map-test',kind='rock-cut tomb',
                  references=[dict(title='Wikidata',url='https://www.wikidata.org/wiki/Q1')])
        def study(send,packet=None):
            return explore.explore_lead(item,topic='',offline=True,packet=packet,send=send)
        answer=json.dumps(dict(text='A chamber cuts into the rock.',features=[]))
        with patch.object(explore.open_sources,'gather',return_value=dict(docs=[],leads=[],unavailable=[])), \
                patch.object(explore,'_keep'), patch.object(r,'api_key',return_value='dummy'), \
                patch.object(r,'chat',return_value=dict(choices=[dict(message=dict(content=answer))])) as model:
            plan=study(False)
            model.assert_not_called()
            self.assertGreater(plan['planned_calls'],0)
            self.assertFalse(plan['sources'])
            data=study(True,plan['packet'])
        self.assertTrue(model.called)
        self.assertEqual(data['description'],'A chamber cuts into the rock.')
        self.assertFalse(data['research'])

    def test_linked_sources_and_licensed_images_only(self):
        from paleoscope import candidate_sources as sources
        item=dict(site='West',qid='Q42',references=[])
        def fetch(url):
            if 'wikidata.org' in url:
                return dict(entities={'Q42':dict(sitelinks=dict(enwiki=dict(title='West')),claims={})})
            if 'en.wikipedia.org' in url:
                page=dict(title='West',extract='Two columns flank the entrance.',pageprops=dict(wikibase_item='Q42'),pageimage='West.jpg')
                return dict(query=dict(pages={'1':page}))
            def photo(file,lic):
                return dict(title='File:'+file,imageinfo=[dict(thumburl='https://thumb.wikimedia.org/wikipedia/commons/thumb/a/aa/'+file+'/500px-'+file,
                        extmetadata=dict(Artist=dict(value='Photographer'),LicenseShortName=dict(value=lic)))])
            return dict(query=dict(pages={'1':photo('West.jpg','CC BY-SA 4.0'),'2':photo('East.jpg','All rights reserved')}))
        docs,images=sources.collect(item,fetch)
        self.assertIn('Two columns',docs[0]['body'])
        self.assertEqual(len(images),1)
        self.assertIsNone(ds.validate_image(images[0]))
        self.assertIn('Photographer',images[0]['credit'])

    def test_exact_record_description_and_no_unrelated_article(self):
        from paleoscope import candidate_sources as sources
        item=dict(site='West',references=[dict(url='https://www.wikidata.org/wiki/Q42')])
        def fetch(url):
            if 'wikidata.org' in url:
                entity=dict(sitelinks=dict(enwiki=dict(title='West')),labels=dict(en=dict(value='West')),
                            descriptions=dict(en=dict(value='A group of rock-cut chambers by the shore.')))
                return dict(entities={'Q42':entity})
            return dict(query=dict(pages={'8':dict(title='West',extract='Other site',pageprops=dict(wikibase_item='Q100'))}))
        docs,images=sources.collect(item,fetch)
        self.assertIn('rock-cut chambers',docs[0]['body'])
        self.assertEqual(len(docs),1)
        self.assertFalse(images)

    def test_candidate_passage_becomes_a_cited_feature(self):
        item=dict(site='West Landing',country='Turkey',lat=39,lon=42,lead='map-1',kind='site',
                  references=[dict(title='Map',url='https://example.org/map')])
        note='Two stone columns flank the west entrance.'
        doc=dict(title=item['site'],body=note,kind='article',url='https://example.org/study')
        def chat(role,payload,**kwargs):
            if payload['response_format']['json_schema']['name']=='description':
                facts=json.loads(payload['messages'][1]['content'])['claims']
                self.assertEqual(facts[0]['note'],note)
                content=dict(text=note,features=[dict(glyph='column',claim=0,label='')])
            else:
                content=dict(claims=[dict(claim=note,quote=note,kind='observation',place='',young=-1,old=-1)])
            result=dict(model='reader',usage=dict(total_tokens=5),choices=[dict(message=dict(content=json.dumps(content)))])
            r.usage(result)
            return result
        with patch.object(explore,'_papers',return_value=dict(docs=[doc],leads=[],unavailable=[])), \
                patch.object(explore,'_keep'), patch.object(r,'api_key',return_value='dummy'),patch.object(r,'chat',side_effect=chat):
            plan=explore.explore_lead(item,topic='',offline=True,packet=None,send=False)
            result=explore.explore_lead(item,topic='',offline=True,packet=plan['packet'],send=True)
        self.assertEqual(result['description'],note)
        self.assertEqual(result['review']['tokens'],10)
        self.assertEqual(result['review']['responses'],2)
        claim=result['research'][0]
        self.assertIsNone(ds.validate_claim(claim))
        self.assertEqual(claim['glyphs'],['column'])
        self.assertEqual(claim['source']['url'],doc['url'])
