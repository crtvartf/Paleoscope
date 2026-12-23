"""Offline checks for the optional Unpath'd Waters build."""
from pathlib import Path
import tempfile
import unittest

from tools import doggerland as dog


class DoggerlandTest(unittest.TestCase):
    def test_unreviewed_archive_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root)/dog.CHANNELS).write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                dog.build(Path(root))

    def test_core_collection_year_is_not_a_prehistoric_age(self):
        item=dog.borehole({'Core Name':'B12','Date':2017,'Peat':'Yes','OSL':'No','C14':'Yes','Analysis':'No','Notes':''}, [3,54])
        self.assertEqual(item['geometry'],dict(type='Point', coordinates=[3,54]))
        self.assertEqual(item['properties']['kind'],'peat')
        self.assertEqual(item['properties']['evidence_type'],'measured')
        self.assertTrue(item['properties']['radiocarbon'])
        self.assertFalse(item['properties']['osl'])
        self.assertNotIn('period',item['properties'])

    def test_mixed_or_reversed_coordinates_rejected(self):
        for point in [(54,3),(364334,5814616),(0,0)]:
            with self.assertRaises(ValueError):
                dog.coordinate(*point)

    def test_published_subset(self):
        import json
        from collections import Counter

        data=json.loads(Path(__file__).resolve().parent.parent.joinpath('data','doggerland.json').read_text(encoding='utf-8'))
        self.assertEqual(data['license'],'CC-BY-4.0')
        self.assertEqual(data['author'],'University of Bradford')
        self.assertEqual(data['source_url'],'https://doi.org/10.5284/1126107')
        features=data['features']
        self.assertEqual(Counter(r['properties']['kind'] for r in features),
                         dict(channel=222,borehole=84,peat=18))
        self.assertEqual(len({r['id'] for r in features}),len(features))
        core=next(r['properties'] for r in features if r['id']=='core-BB_2019_D2C -1')
        self.assertEqual(core['kind'],'peat')
        self.assertIn('duplicate cores',core['notes'])
        self.assertFalse(core['radiocarbon'] or core['osl'])
        for row in features:
            geometry=row['geometry']
            props=row['properties']
            self.assertTrue(props['source'])
            coords=geometry['coordinates']
            if props['kind']=='channel':
                self.assertEqual(props['evidence_type'],'seismic')
                self.assertEqual(geometry['type'],'Polygon')
                self.assertEqual(len(coords),1)
                points=coords[0]
                self.assertGreaterEqual(len(points),4)
                self.assertEqual(points[0],points[-1])
            else:
                self.assertEqual(props['evidence_type'],'measured')
                self.assertEqual(geometry['type'],'Point')
                self.assertNotIn('period',props)
                points=[coords]
            for point in points:
                self.assertEqual(dog.coordinate(*point),point)
