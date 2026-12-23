import json
import unittest
from pathlib import Path
from paleoscope.atlas import database, catalogue, library_page
from paleoscope.video import read_sources


def atlas_sources():
    from paleoscope import atlas
    return atlas.SOURCES

class Videos(unittest.TestCase):
    def setUp(self):
        import tempfile
        from unittest.mock import patch
        from paleoscope import atlas
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.private = Path(folder.name)
        patcher = patch.object(atlas, 'PRIVATE_SOURCES', self.private)   # never read this device's private layer
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_public_record_has_no_stills_and_private_record_replaces_it(self):
        public = {v['id']: v for v in read_sources(atlas_sources())}
        self.assertEqual(public['xwK3XIxTvzU']['photos'], [])
        mine = dict(public['xwK3XIxTvzU'], photos=[[3210, 'My still.']])
        (self.private / 'xwK3XIxTvzU.json').write_text(json.dumps(mine))
        merged = {v['id']: v for v in read_sources()}
        self.assertEqual(merged['xwK3XIxTvzU']['photos'], [[3210, 'My still.']])
        with database(':memory:') as db:
            images = library_page(db, 'Hawara', 'Images')['items']
            self.assertIn('My still.', [i['label'] for i in images])

    def test_hawara(self):
        with database(':memory:') as db:
            sites = {s['name']:s for s in catalogue(db)}
            self.assertNotIn('videos',sites['Hawara'])
            video=library_page(db,'Hawara','Videos')['items'][0]
            self.assertIn('xwK3XIxTvzU',video['url'])
            self.assertIn('Unverified',video['moments'][-1][1])
            images=library_page(db,'Hawara','Images')
            self.assertGreaterEqual(len(images['items']),6)
            self.assertEqual(len(library_page(db,'Giza','Chronology','Schoch')['items']),2)
            self.assertEqual([v['url'] for v in library_page(db,'Giza','Videos')['items']],
                             ['https://www.youtube.com/watch?v=rKROhuLpwGM&t=4222s'])

    def test_paging(self):
        with database(':memory:') as db:
            db.execute("delete from library where site='Giza' and kind='Images'")
            db.executemany("insert into library(site,kind,label,url) values('Giza','Images',?,?)",
                           [(f'angle {i}',f'https://example.org/{i}') for i in range(15)])
            first=library_page(db,'Giza','Images')
            second=library_page(db,'Giza','Images',page=2)
            self.assertEqual(first['total'],15)
            self.assertEqual(len(first['items']),12)
            self.assertEqual(second['items'][0]['label'],'angle 12')
            self.assertEqual(library_page(db,'Giza','Images','angle 13')['total'],1)

    def test_invalid_source(self):
        from pathlib import Path
        import tempfile, json
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bad.json'
            path.write_text(json.dumps({'id':'../bad'}))
            with self.assertRaises(ValueError):
                list(read_sources(Path(folder)))
