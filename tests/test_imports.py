"""Package layering: the data layer must not import the modules built on top of it."""
import ast
from pathlib import Path
import unittest

PACKAGE=Path(__file__).resolve().parent.parent/'paleoscope'
# shortcut: flagship.run_v3 lazily imports curiosity_v3, which imports flagship. Remove once the
# research agents settle and run_v3 moves into curiosity_v3.
KNOWN={frozenset({'flagship','curiosity_v3'})}


def local_imports(path):
    found=set()
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        if isinstance(node,ast.ImportFrom) and node.level==1:
            found.update([node.module.split('.')[0]] if node.module else [a.name for a in node.names])
    return found


class Layering(unittest.TestCase):
    def test_package_has_no_unexpected_import_cycles(self):
        graph={p.stem:local_imports(p) for p in PACKAGE.glob('*.py')}
        cycles=set()
        for start in graph:
            stack=[(start,[start])]
            while stack:
                name,path=stack.pop()
                for nxt in graph.get(name,()):
                    if nxt==start:
                        cycles.add(frozenset(path))
                    elif nxt not in path:
                        stack.append((nxt,path+[nxt]))
        self.assertEqual(cycles-KNOWN,set())

    def test_atlas_data_layer_does_not_import_server_features(self):
        self.assertFalse(local_imports(PACKAGE/'atlas.py')&{'flagship','workspace','video_study','server'})


if __name__=='__main__':
    unittest.main()
