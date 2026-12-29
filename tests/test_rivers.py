import json
from pathlib import Path
import unittest

from paleoscope import eras, explore, publish


class RiverTests(unittest.TestCase):
    def test_calendar_on_earth_axis(self):
        phases = [
            dict(young=4566, old=4589, evidence='Reign of Khufu, 2589–2566 BCE.'),
            dict(young=12000, old=12000, evidence='Around 10,000 BCE.'),
            dict(young=830, old=830, evidence='In 1170 CE.'),
            dict(young=8150, old=8150, evidence='8150 cal BP.'),
            dict(young=8400, old=8400, evidence='8400 ± 80 BP.'),
            dict(young=7000, old=7000, evidence='Estimate.'),
            dict(young=4516, old=4539, evidence='2589–2566 BCE.'),
        ]
        claim = dict(kind='phase', young=4566, old=4589, quote='2589–2566 BCE', id='abc')
        phases.append(dict(young=4566, old=4589, claim='abc'))
        sites = [dict(phases=phases, research=[claim])]
        eras.align_sites(sites)
        self.assertEqual([(p['young'], p['old']) for p in phases], [
            (4516,4539), (11950,11950), (780,780), (8150,8150), (8400,8400),
            (7000,7000), (4516,4539), (4516,4539)])
        self.assertEqual(claim['old'], 4539)

    def test_published_bp_and_calendar_bounds(self):
        def project(young, old, evidence):
            return eras.earth_bounds(dict(young=young, old=old, evidence=evidence), catalogue=True)
        self.assertEqual(project(3016, 3198, '3,148 to 2,966 cal BP'), (2966,3148))
        self.assertEqual(project(4500, 5200, '4500 years ago to 3200 BC'), (4500,5150))
        self.assertEqual(project(4532, 4558, 'A reign-based interval'), (4482,4508))
        self.assertEqual(project(9500, 10300, '10,300–9,500 years ago'), (9500,10300))

    def test_event_preserves_cal_bp(self):
        row = dict(kind='phase', flagshipValid=True, young=8150, old=8150, quote='8,150 cal BP')
        self.assertEqual(explore.new_event_bp({'accepted':[row]}, None), 8150)

    def test_published_geometry_and_evidence(self):
        self.assertIn('rivers', publish.MODULES)
        self.assertIn('rivers.json', publish.ASSETS)
        data = json.loads((Path(__file__).parents[1]/'web/assets/rivers.json').read_text())
        self.assertGreater(len(data['samples']), 150)
        for name, lon, lat, young, old, kind, line, material, method in data['samples']:
            self.assertTrue(material and method)
            self.assertTrue(-18 <= lon <= 40 and 10 <= lat <= 28 and 0 <= young <= old)
            self.assertIn(kind, ['F','P','L'])
        self.assertIsNone(data['systems']['kufrah']['window'])
        for key in ['ahramat','howar','kufrah','tamanrasett','nile']:
            system = data['systems'][key]
            self.assertTrue(system['sources'])
            for path in system['mapped'] + system['inferred']:
                self.assertGreater(len(path), 1)
                for lon,lat in path:
                    self.assertTrue(-18 <= lon <= 40 and 10 <= lat <= 33)
        giza = data['systems']['ahramat']['mapped'][0][0]
        self.assertAlmostEqual(giza[0],31.14,delta=.01)
        self.assertAlmostEqual(giza[1],29.98,delta=.01)

    def test_sahara_basins(self):
        data = json.loads((Path(__file__).parents[1]/'web/assets/rivers.json').read_text())
        lakes = data['lakes']
        self.assertTrue({'megachad','timbuktu','nubia','faiyum','shati'} <= lakes.keys())
        self.assertGreater(len(data['samples']), 1000)
        self.assertGreaterEqual(sum(bool(s['inferred']) for s in data['systems'].values()), 12)
        for key, lake in lakes.items():
            self.assertTrue(lake['sources'] and lake['rings'])
            self.assertLessEqual(lake['window'][0], data['views'][key][-1])
            self.assertGreaterEqual(lake['window'][1], data['views'][key][-1])
            for ring in lake['rings']:
                self.assertEqual(ring[0],ring[-1])
                self.assertGreaterEqual(len(ring),4)
                for x,y in ring:
                    self.assertTrue(-18 < x < 36 and 8 < y < 33)
        chad=lakes['megachad']
        self.assertEqual(chad['window'],[5000,11500])
        self.assertTrue(325000 < chad['area'] < 380000)
        # Both sub-basins are part of the footprint. The downstream Benue valley is outside.
        def inside(x,y):
            return sum((b>y)!=(d>y) and x<a+(c-a)*(y-b)/(d-b)
                       for ring in chad['rings'] for (a,b),(c,d) in zip(ring,ring[1:])) % 2
        self.assertTrue(inside(14.2,13.2) and inside(17,16.5))
        self.assertFalse(inside(12.5,9.3))

    def test_richat_local_drainage(self):
        data = json.loads((Path(__file__).parents[1]/'web/assets/rivers.json').read_text())
        s = data['systems']['richat']
        self.assertIsNone(s['window'])
        self.assertEqual(len(data['views']['richat']),4)
        self.assertFalse(s['mapped'])
        self.assertIn('Copernicus',s['credit'])
        self.assertEqual(len(s['places']),6)
        for group in ['inferred','tributaries','gullies']:
            self.assertGreater(len(s[group]),10)
            for path in s[group]:
                self.assertGreater(len(set(map(tuple,path))),1)
                for x,y in path:
                    self.assertTrue(-12<x<-11 and 20.8<y<21.5)
        points = [p for line in s['tributaries'] for p in line]
        for x,y in [(-11.4,21.12),(-11.51,21.26),(-11.27,21.21),(-11.53,21.09)]:
            self.assertTrue(any(abs(x-a)<.035 and abs(y-b)<.035 for a,b in points))

    def test_greater_adrar(self):
        data = json.loads((Path(__file__).parents[1]/'web/assets/rivers.json').read_text())
        lat,lon,width,height = data['views']['adrar']
        seen = set()
        for key,x,y in [('baten',-11.34,21.49), ('seguellil',-13.05,20.52),
                        ('adrar',-12.36,20.46), ('ouarane',-10.87,20.29),
                        ('khatt',-11.745,19.132)]:
            s = data['systems'][key]
            self.assertIsNone(s['window'])
            self.assertFalse(s['mapped'])
            self.assertIn('WorldDEM-90',s['credit'])
            self.assertTrue(s['sources'] and s['places'])
            self.assertLess(abs(x-lon),width/2)
            self.assertLess(abs(y-lat),height/2)
            points = []
            for group in ['inferred','tributaries','gullies']:
                self.assertTrue(s[group])
                for line in s[group]:
                    self.assertGreater(len(line),1)
                    self.assertNotIn(str(line),seen)
                    seen.add(str(line))
                    points.extend(line)
            self.assertTrue(any(abs(x-a)<.06 and abs(y-b)<.06 for a,b in points),key)
            self.assertFalse(any(abs(a+11.4)<.095 and abs(b-21.12)<.095 for a,b in points))
