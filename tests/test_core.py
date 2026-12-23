import sqlite3
import unittest

from paleoscope.atlas import database, library_page


class Integrity(unittest.TestCase):
    def setUp(self):
        self.db = database(':memory:')
        self.addCleanup(self.db.close)

    def test_rights(self):
        self.assertIn('core', {r[1] for r in self.db.execute('pragma database_list')})
        self.assertEqual(self.db.execute('pragma foreign_keys').fetchone()[0], 1)
        for key, values in {
            'license': ('CC-BY-NC-4.0','CC-BY-ND-3.0','CC-BY-NC-SA-4.0','CC-BY-4.0-ND','ODbL','',None),
            'author': (' ', '\t', None),
            'source_url': ('javascript:alert(1)','https://','https://bad host','',None),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(sqlite3.IntegrityError):
                    self.db.execute(f'update core.sources set {key}=?', (value,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute('delete from core.sources')
        self.assertEqual(self.db.execute('pragma core.foreign_key_check').fetchall(), [])

    def test_dates(self):
        self.assertEqual(self.db.execute('select count(*) from core.samples where calibrated_range is null').fetchone()[0],2937)
        for assignment in ("source_id='missing'", "evidence_type='measured'", "raw_date='1 AD'", "error=-1",
                           "calibration_curve='IntCal20'", "calibrated_range='[[120,130]]'",
                           "calibration_curve='IntCal20',calibrated_range='[[100,150],[60,50]]'"):
            with self.subTest(assignment=assignment),self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("update core.samples set "+assignment+" where lab='ETH-0315'")
        self.db.execute("""update core.samples set calibration_curve='IntCal20',
            calibrated_range='[[4600,4650],[4780,4810]]' where lab='ETH-0315'""")
        item=library_page(self.db,'Giza','Radiocarbon','ETH-0315')['items'][0]['sample']
        self.assertEqual(item['raw_date'],4235)
        self.assertEqual(item['license'],'CC0-1.0')
        self.assertEqual(item['evidence_type'],'radiocarbon')

    def test_scans_are_references(self):
        scans=library_page(self.db,'Giza','3D scans')['items']
        self.assertEqual({i['license'] for i in scans},{'CC-BY-4.0','CC-BY-NC-SA-4.0'})
        for row in scans:
            self.assertTrue(row['author'] and row['link_only'])
            self.assertFalse('frame' in row or 'thumbnail' in row)

    def test_doggerland(self):
        from paleoscope import core
        from collections import Counter
        data=core.doggerland(self.db)
        self.assertEqual(data['license'],'CC-BY-4.0')
        self.assertEqual(Counter(f['properties']['kind'] for f in data['features']),
                         {'channel':222,'peat':18,'borehole':84})
        for column,value in [('evidence_type','guess'),('source_id','invalid'),('geometry','{}')]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute('update core.landscape set '+column+'=?',(value,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("""insert into core.sources values
                ('bad','CC-BY-ND-4.0','A','https://example.org','1')""")

    def test_find_monument_samples(self):
        page=library_page(self.db,'Giza','Radiocarbon','Pyramid of Khafre')
        self.assertEqual(page['total'],3)
        self.assertEqual(len(page['items']),3)
        self.assertIn('ETH-0315',[item['label'] for item in page['items']])

    def test_repeat_and_rejected_import(self):
        from paleoscope import core
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'atlas.sqlite'
            db=database(path)
            with db:
                db.execute("update sites set note='Local work' where name='Giza'")
                db.execute("""update core.samples set calibration_curve='IntCal20',
                    calibrated_range='[[4600,4650],[4780,4810]]' where lab='ETH-0315'""")
            db.close()
            db=database(path)
            self.addCleanup(db.close)
            self.assertEqual(db.execute("select note from sites where name='Giza'").fetchone()[0],'Local work')
            self.assertEqual(db.execute('select count(*) from core.landscape').fetchone()[0],324)
            self.assertEqual(db.execute('select count(*) from core.samples').fetchone()[0],2937)
            item=library_page(db,'Giza','Radiocarbon','ETH-0315')['items'][0]['sample']
            self.assertEqual(item['calibrated_range'],[[4600,4650],[4780,4810]])
            fake=Path(folder)/'substitution.json'
            fake.write_text('{}')
            with patch.object(core,'DOG_FILE',fake),self.assertRaisesRegex(ValueError,'review'),db:
                core.seed(db)
            self.assertEqual(db.execute('select count(*) from core.landscape').fetchone()[0],324)

    def test_invalid_assignments(self):
        for clause in ("calibration_curve='IntCal20',calibrated_range='[[45,1e999]]'",
                       "calibration_curve=char(9),calibrated_range='[[1,2]]'"):
            with self.subTest(clause=clause),self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("update core.samples set "+clause+" where lab='ETH-0315'")

    def test_private_scan_citation_without_rights(self):
        self.db.execute("""insert into library(site,kind,label,url)
            values ('Giza','3D scans','Local reference','https://example.org/ref')""")
        item=library_page(self.db,'Giza','3D scans','Local reference')['items'][0]
        self.assertTrue(item['link_only'])
        self.assertNotIn('license',item)
        self.assertNotIn('thumbnail',item)
