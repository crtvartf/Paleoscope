import json
import shutil
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from paleoscope import dataset, publish
from paleoscope.publish import build


class PublicSnapshot(unittest.TestCase):
    def test_isolated_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'public'
            build(out)
            self.assertGreaterEqual(len(json.loads((out/'atlas.json').read_text())['sites']),207)
            sites=json.loads((out/'atlas.json').read_text())['sites']
            obelisks = {site['name'] for site in sites
                        for place in [site, *site.get('places', [])]
                        for item in place['evidence'] if 'obelisk' in item['keys'] and item['url']}
            self.assertTrue({'Aswan Quarry', 'Karnak', 'Luxor Temple', 'Nimrud', 'Saqqara',
                             "Dra' Abu el-Naga", 'Karahan Tepe', 'Chavín de Huántar'} <= obelisks)
            events=json.loads((out/'atlas.json').read_text())['events']
            self.assertEqual([e['bp'] for e in events],[14600,12900,11300,8150,7700])
            self.assertFalse(any(e.get('local') or any(c.get('local') for c in e['claims']) for e in events))
            researched=[s for s in sites if s.get('research')]
            self.assertTrue(researched)
            for s in researched:
                for r in s['research']:
                    self.assertNotIn('offset',r)
                    self.assertFalse(r.get('local'))
            for path in (out/'sources').glob('*.json'):
                photos=json.loads(path.read_text()).get('Images',[])
                self.assertEqual(len({p['url'] for p in photos}),len(photos),path.name)
            i=next(n for n,s in enumerate(sites) if s['name']=='Baalbek')
            groups=json.loads((out/'sources'/f'{i}.json').read_text())
            urls={c['source']['url'] for c in dataset.read(publish.ROOT/'data/research/baalbek.json')['claims']}
            self.assertTrue(urls&{r['url'] for r in groups['References']})
            self.assertIn('data-public',(out/'index.html').read_text())
            self.assertTrue((out/'assets/relative-sea.png').is_file())
            for tile in json.loads((out/'assets/calibration.json').read_text()):
                self.assertTrue((out/'assets/shelf'/(tile+'.png')).is_file())
            area = next(s for s in sites if s['name']=='Gulf of Cádiz')
            self.assertTrue(area['areaOnly'])
            self.assertIsNone(area['age'])
            self.assertFalse(area['phases'])
            keys = {key for row in area['evidence'] for key in row['keys']}
            self.assertTrue({'megablock', 'submerged'} <= keys)
            self.assertNotIn('masonry', keys)
            harbour = next(s for s in sites if s['name']=='Adilcevaz')
            self.assertTrue(any('ashlar' in row['keys'] for row in harbour['evidence']))
            self.assertIn('frame-ancestors',(out/'_headers').read_text())
            # Hosts that ignore _headers (GitHub Pages) still get the policy from the page itself.
            policy=next(l.split(':',1)[1].strip() for l in (out/'_headers').read_text().splitlines()
                        if l.strip().startswith('Content-Security-Policy:'))
            meta='; '.join(d for d in policy.split('; ') if not d.startswith('frame-ancestors'))
            self.assertIn(f'<meta http-equiv="Content-Security-Policy" content="{meta}">',(out/'index.html').read_text())
            self.assertFalse((out/'media').exists())
            self.assertFalse((out/'ai.js').exists())
            self.assertFalse('id="aiKey"' in (out/'index.html').read_text())
            self.assertFalse('id="aiDesk"' in (out/'index.html').read_text())
            self.assertTrue(all(f.suffix not in {'.py','.sqlite','.psv','.env'} for f in out.rglob('*')))
            with self.assertRaises(FileExistsError):
                build(out)

    @unittest.skipUnless(shutil.which('jpegtran'),'fast build needs jpegtran')
    def test_fast_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'public'
            build(out,fast_start=True)
            page=(out/'index.html').read_text()
            folder,=(out/'assets/terrain').iterdir()
            self.assertIn(folder.relative_to(out).as_posix(),page)
            self.assertIn('rel="preload" as="fetch" href="atlas.json"',page)
            self.assertIn('immutable',(out/'_headers').read_text())
            self.assertEqual(len(list(folder.glob('*.jpg'))),128)
            self.assertEqual((out/'assets/relief.jpg').read_bytes(),(publish.ROOT/'web/assets/relief.jpg').read_bytes())
            countries=json.loads((folder/'borders.json').read_text())
            for parts in countries.values():
                for rings in parts:
                    for i,coords in enumerate(rings):
                        x=y=0
                        rings[i]=[]
                        for dx,dy in zip(coords[::2],coords[1::2]):
                            x+=dx
                            y+=dy
                            rings[i].append([x/10000,y/10000])
            self.assertEqual(countries,json.loads((out/'assets/countries.json').read_text()))

    def test_unreviewed_research_seed_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'repo'
            shutil.copytree(publish.ROOT/'data',root/'data')
            shutil.copy(publish.ROOT/'public-seeds.json',root/'public-seeds.json')
            target=sorted((root/'data/research').glob('*.json'))[0]
            target.write_text(target.read_text()+' ')
            with patch.object(publish,'ROOT',root):
                with self.assertRaisesRegex(ValueError,target.name):
                    build(Path(tmp)/'public')
