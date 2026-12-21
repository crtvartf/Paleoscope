import unittest
import flagship as f

class Gates(unittest.TestCase):
    def test_evidence(self):
        docs=[dict(body='The trench contained pottery and glass beads.')]
        row=dict(doc=0,quote=docs[0]['body'],note='Pottery occurred in the trench.',glyph='ceramic',place='',part='Trench',kind='observation',young=-1,old=-1)
        self.assertTrue(f.valid(row,docs))
        for change in [dict(doc=-1),dict(quote='invented words here'),dict(glyph='fake'),dict(place='<img>'),dict(old=2500),dict(note='<svg/onload=bad>'),dict(note='Draft · Observation · Pottery in the trench.')]:
            self.assertFalse(f.valid(dict(row,**change),docs))

    def test_local_overlay(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp,patch.object(f,'HOME',Path(tmp)):
            site='Baalbek'
            body='The trench contained pottery and glass beads.'
            source=dict(title='Survey',credit='Author',url=f.wiki(site),body=body,coords='-13; -71')
            f.write(f.HOME/'Baalbek.json',[source])
            c=dict(doc=0,quote=body,note='Pottery occurred in the trench.',glyph='ceramic',
                   place='Court',part='Trench',kind='observation',young=-1,old=-1)
            f.write(f.HOME/'Baalbek.0.result',dict(claims=[c,dict(c,kind='interpretation',
                    note='The authors suggest a different use.'),dict(c,note='Also an invented claim.',quote='No match for this text.')],photos=[]))
            sites=[]
            f.attach(sites)
            self.assertTrue(sites[0]['researchOnly'])
            p=sites[0]['places'][0]
            self.assertTrue(p['unmapped'])
            self.assertEqual(len(p['evidence']),1)
            self.assertEqual(p['evidence'][0]['url'],source['url'])
            self.assertEqual(len(f.report(site,dict(findings=[]))['findings']),2)
            payload=dict(size=2,total=1,items=[{}],counts={})
            f.extra_library(payload,site,'Features','',1)
            self.assertEqual((payload['total'],len(payload['items'])),(3,2))
            (f.HOME/'paused').touch()
            self.assertEqual(f.records(site),([],[]))
