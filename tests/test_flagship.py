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


class PictureRights(unittest.TestCase):
    """Commons licences are checked in batches and cached; only reusable photos with a named author pass."""

    def setUp(self):
        import json, tempfile
        from pathlib import Path
        from unittest.mock import patch
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.frames = {'a/ab/Stone_%281%29.jpg': 'A carved stone.', 'c/cd/Wall.jpg': 'The wall.',
                       'e/ef/Nobody.jpg': 'Unknown maker.', 'f/f0/Plan.png': 'A plan.'}
        (self.home / 'Site.json').write_text(json.dumps([dict(images=self.frames)]))
        self.calls = []

        def fetch(url):
            self.calls.append(url)
            meta = lambda lic, artist: dict(imageinfo=[dict(extmetadata=dict(
                LicenseShortName=dict(value=lic), Artist=dict(value=artist)))])
            return json.dumps(dict(query=dict(
                normalized=[dict(**{'from': 'File:Stone_(1).jpg', 'to': 'File:Stone (1).jpg'})],
                pages={'1': dict(title='File:Stone (1).jpg', **meta('CC BY-SA 4.0', '<a href="x">Ann Lee</a>')),
                       '2': dict(title='File:Wall.jpg', **meta('All rights reserved', 'Bo')),
                       '3': dict(title='File:Nobody.jpg', **meta('Public domain', 'Unknown author'))}))).encode()
        patch.object(f, 'HOME', self.home).start()
        patch.object(f, 'fetch', fetch).start()
        self.addCleanup(patch.stopall)

    def test_reusable_photo_is_cached_with_credit_and_others_are_refused(self):
        import json, hashlib
        self.assertEqual(f.check_pictures('Site'), 3)
        def cached(frame):
            return json.loads((self.home / 'images' / (hashlib.sha256(frame.encode()).hexdigest() + '.json')).read_text())
        stone = cached('a/ab/Stone_%281%29.jpg')
        self.assertEqual((stone['author'], stone['license'], stone['credit']), ('Ann Lee', 'CC BY-SA 4.0', 'Ann Lee · CC BY-SA 4.0'))
        self.assertEqual(stone['url'], 'https://commons.wikimedia.org/wiki/File:Stone_%281%29.jpg')
        self.assertEqual(stone['thumbnail'], 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Stone_%281%29.jpg/500px-Stone_%281%29.jpg')
        self.assertEqual(stone['caption'], 'A carved stone.')
        self.assertEqual(cached('c/cd/Wall.jpg'), {})
        self.assertEqual(cached('e/ef/Nobody.jpg'), {})
        self.assertFalse((self.home / 'images' / (hashlib.sha256(b'f/f0/Plan.png').hexdigest() + '.json')).exists())
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(self.calls[0].startswith('https://commons.wikimedia.org/w/api.php?'))

    def test_checked_photos_are_not_asked_again(self):
        f.check_pictures('Site')
        self.assertEqual(f.check_pictures('Site'), 0)
        self.assertEqual(len(self.calls), 1)

    def test_unreachable_commons_checks_nothing_and_caches_nothing(self):
        def down(url):
            raise OSError('offline')
        f.fetch = down
        self.assertEqual(f.check_pictures('Site'), 0)
        self.assertFalse((self.home / 'images').exists() and any((self.home / 'images').iterdir()))

    def test_site_without_packet_checks_nothing(self):
        self.assertEqual(f.check_pictures('Elsewhere'), 0)
        self.assertEqual(self.calls, [])


class PictureCleanup(unittest.TestCase):
    def test_author_credit_drops_commons_boilerplate(self):
        self.assertEqual(f._author('No machine-readable author provided. Xauxa assumed (based on copyright claims).'), 'Xauxa')
        self.assertEqual(f._author('<a href="u">Uwe Dedering</a> ( talk )'), 'Uwe Dedering')
        self.assertIsNone(f._author('Unknown author'))

    def test_location_maps_are_not_site_photos(self):
        self.assertTrue(f.MAP_FILE.search('Turkey_location_map.svg.jpg'))
        self.assertTrue(f.MAP_FILE.search('Carte-lepsius-hawara.jpg'))
        self.assertFalse(f.MAP_FILE.search('Hawara-plan-complexe.jpg'))
        self.assertFalse(f.MAP_FILE.search('Planet_rock.jpg'))
