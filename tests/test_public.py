import json
from pathlib import Path
import tempfile
import unittest

from paleoscope.publish import build


class PublicSnapshot(unittest.TestCase):
    def test_isolated_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'public'
            build(out)
            self.assertGreaterEqual(len(json.loads((out/'atlas.json').read_text())['sites']),200)
            self.assertIn('data-public',(out/'index.html').read_text())
            self.assertIn('frame-ancestors',(out/'_headers').read_text())
            self.assertFalse((out/'media').exists())
            self.assertFalse((out/'ai.js').exists())
            self.assertTrue(all(f.suffix not in {'.py','.sqlite','.psv','.env'} for f in out.rglob('*')))
            with self.assertRaises(FileExistsError):
                build(out)
