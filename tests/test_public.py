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
            events=json.loads((out/'atlas.json').read_text())['events']
            self.assertEqual([e['bp'] for e in events],[14600,12900,11300,8150,7700,4750])
            self.assertFalse(any(e.get('local') or any(c.get('local') for c in e['claims']) for e in events))
            researched=[s for s in sites if s.get('research')]
            self.assertTrue(researched)
            for s in researched:
                for r in s['research']:
                    self.assertNotIn('offset',r)
                    self.assertFalse(r.get('local'))
            i=next(n for n,s in enumerate(sites) if s['name']=='Baalbek')
            groups=json.loads((out/'sources'/f'{i}.json').read_text())
            urls={c['source']['url'] for c in dataset.read(publish.ROOT/'data/research/baalbek.json')['claims']}
            self.assertTrue(urls&{r['url'] for r in groups['References']})
            self.assertIn('data-public',(out/'index.html').read_text())
            self.assertIn('frame-ancestors',(out/'_headers').read_text())
            # Hosts that ignore _headers (GitHub Pages) still get the policy from the page itself.
            policy=next(l.split(':',1)[1].strip() for l in (out/'_headers').read_text().splitlines()
                        if l.strip().startswith('Content-Security-Policy:'))
            meta='; '.join(d for d in policy.split('; ') if not d.startswith('frame-ancestors'))
            self.assertIn(f'<meta http-equiv="Content-Security-Policy" content="{meta}">',(out/'index.html').read_text())
            self.assertFalse((out/'media').exists())
            self.assertFalse((out/'ai.js').exists())
            self.assertTrue(all(f.suffix not in {'.py','.sqlite','.psv','.env'} for f in out.rglob('*')))
            with self.assertRaises(FileExistsError):
                build(out)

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
