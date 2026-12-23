import unittest
from paleoscope import flagship as f

class Gates(unittest.TestCase):
    def test_evidence(self):
        docs=[dict(body='The trench contained pottery and glass beads.')]
        row=dict(doc=0,quote=docs[0]['body'],note='Pottery occurred in the trench.',glyph='ceramic',place='',part='Trench',kind='observation',young=-1,old=-1)
        self.assertTrue(f.valid(row,docs))
        for change in [dict(doc=-1),dict(quote='invented words here'),dict(glyph='fake'),dict(place='<img>'),dict(old=2500),dict(note='<svg/onload=bad>'),dict(note='Draft · Observation · Pottery in the trench.')]:
            self.assertFalse(f.valid(dict(row,**change),docs))

    def test_local_overlay_paused_marker_hides_records(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp,patch.object(f,'HOME',Path(tmp)):
            site='Baalbek'
            body='The trench contained pottery and glass beads.'
            f.write(f.HOME/'Baalbek.json',[dict(title='Survey',credit='Author',url=f.wiki(site),body=body,coords='-13; -71')])
            c=dict(doc=0,quote=body,note='Pottery occurred in the trench.',glyph='ceramic',
                   place='Court',part='Trench',kind='observation',young=-1,old=-1)
            f.write(f.HOME/'Baalbek.0.result',dict(claims=[c,dict(c,kind='interpretation',
                    note='The authors suggest a different use.'),dict(c,note='Also an invented claim.',quote='No match for this text.')],photos=[]))
            self.assertEqual(len(f.records(site)[0]),2)
            (f.HOME/'paused').touch()
            self.assertEqual(f.records(site),([],[]))

class V3Overlay(unittest.TestCase):
    def test_v3_result_takes_precedence_and_keeps_v1_file(self):
        import json, tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp, patch.object(f, 'HOME', Path(tmp)):
            home = Path(tmp)
            body = 'The underground city contains a ventilation shaft measuring 3 m by 2.8 m.'
            packet = [dict(title='Survey', credit='Author', url=f.wiki('Derinkuyu'), body=body, coords='38; 34')]
            f.write(home / 'Derinkuyu.json', packet)
            old = dict(doc=0, quote=body, note='The city has a measured ventilation shaft.',
                       glyph='shaft', place='Shafts', part='Ventilation', kind='observation', young=-1, old=-1)
            f.write(home / 'Derinkuyu.0.result', dict(claims=[old], photos=[]))
            report = {
                'site': 'Derinkuyu',
                'sourceDocuments': [dict(url='https://example.org/v3', title='V3 survey', credit='V3 author',
                                         body=body, kind='article')],
                'accepted': [dict(doc=0, quote=body, note='The v3 survey records a measured ventilation shaft.',
                                  glyph='shaft', place='Shafts', part='Ventilation', kind='observation',
                                  young=-1, old=-1, claim='The v3 survey records a measured ventilation shaft.',
                                  flagshipValid=True)],
                'held': [], 'photos': [dict(kind='Images', label='Shafts · Ventilation shaft', place='Shafts',
                                            caption='Ventilation shaft', frame='a/aa/test.jpg', url='https://commons.wikimedia.org/wiki/File:test.jpg',
                                            credit='Author · CC BY-SA 4.0', thumbnail='https://upload.wikimedia.org/test.jpg',
                                            license='CC BY-SA 4.0', author='Author')],
                'merged': {}, 'tokens': {}, 'usage': {}, 'stopReason': 'complete',
            }
            f.write(home / 'Derinkuyu.v3.result', report)
            claims, images = f.records('Derinkuyu')
            self.assertEqual(len(claims), 1)
            self.assertIn('v3 survey', claims[0]['note'])
            self.assertEqual(len(images), 1)
            self.assertEqual(len(json.loads((home / 'Derinkuyu.0.result').read_text())['claims']), 1)
        self.assertTrue(f.valid({k: claims[0][k] for k in f.SCHEMA['properties']['claims']['items']['properties']},
                                [dict(body=body)]))

    def test_paused_marker_disables_v3_overlay(self):
        import json, tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp, patch.object(f, 'HOME', Path(tmp)):
            home = Path(tmp)
            f.write(home / 'Derinkuyu.json', [])
            f.write(home / 'Derinkuyu.v3.result', {'sourceDocuments': [], 'accepted': [], 'photos': []})
            (home / 'paused').touch()
            self.assertEqual(f.records('Derinkuyu'), ([], []))
