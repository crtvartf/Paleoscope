"""Public documents: relative links resolve, and no private planning material is published."""
import os
import re
import subprocess
import unittest
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELF = 'tests/test_docs.py'
# Never published: ignored by Git, or private working folders.
SKIP_DIRS = {'.git', 'local', 'docs/superpowers', '__pycache__', '.venv', 'venv', 'ext-sources',
             'graphify-out', '.tools', '.agents', '.codex'}
SUFFIXES = ('.md', '.py', '.js', '.html', '.css')
# Business, pricing, outreach and roadmap material stays in local/private-docs/.
PRIVATE = [re.compile(p) for p in (r'(?i)roadmap', r'(?i)business-strategy', r'(?i)business plan',
                                   r'HOSTING\.md', r'(?i)subscriber', r'(?i)pricing', r'(?i)outreach', '€')]
# Prose only: price lines and budgets. Code may say `price` or `budget` (research call limits).
MD_PRIVATE = [re.compile(p) for p in (r'[$£¥]\s?\d', r'(?i)\bpric(e|es|ed)\b', r'(?i)\bbudget',
                                      r'(?i)(/|\bper )\s?(month|mo|year|yr)\b')]
LINK = re.compile(r'!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)')


def public_files():
    """Files that a commit would publish: tracked plus untracked-but-not-ignored. Without Git
    (a copied checkout), every file outside the private and generated folders."""
    try:
        out = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z'], cwd=ROOT,
                             capture_output=True, check=True).stdout.decode('utf-8')
        names = [n for n in out.split('\0') if n]
    except (OSError, subprocess.CalledProcessError):
        names = []
        for top, dirs, files in os.walk(ROOT):
            rel = Path(top).relative_to(ROOT).as_posix()
            dirs[:] = [d for d in dirs if (d if rel == '.' else f'{rel}/{d}') not in SKIP_DIRS and d not in SKIP_DIRS]
            names += [(f if rel == '.' else f'{rel}/{f}') for f in files]
    return sorted(n for n in names if (ROOT / n).is_file()
                  and not any(n == d or n.startswith(d + '/') for d in SKIP_DIRS))


def anchors(path):
    """GitHub-style heading anchors of a Markdown file."""
    text = re.sub(r'(?ms)^```.*?^```', '', path.read_text(encoding='utf-8'))
    out = set()
    for heading in re.findall(r'(?m)^#{1,6}\s+(.+?)\s*#*\s*$', text):
        heading = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', heading)
        slug = ''.join(c for c in unicodedata.normalize('NFC', heading.lower())
                       if c.isalnum() or c in ' -_').replace(' ', '-')
        out.add(slug)
    return out


class Docs(unittest.TestCase):
    def test_markdown_links_resolve(self):
        broken = []
        for name in public_files():
            if not name.endswith('.md'):
                continue
            path = ROOT / name
            text = path.read_text(encoding='utf-8')
            text = re.sub(r'(?ms)^```.*?^```', '', text)
            text = re.sub(r'`[^`\n]*`', '', text)
            for target in LINK.findall(text):
                if re.match(r'[a-z][a-z0-9+.-]*:', target, re.I):
                    continue
                file, _, anchor = target.partition('#')
                dest = (path.parent / file).resolve() if file else path
                if not dest.exists():
                    broken.append(f'{name}: {target}')
                elif anchor and dest.suffix == '.md' and anchor not in anchors(dest):
                    broken.append(f'{name}: {target} (no such heading)')
        self.assertEqual(broken, [])

    def test_no_private_material_in_public_files(self):
        found = []
        for name in public_files():
            if name == SELF or name.startswith('data/') or not name.endswith(SUFFIXES):
                continue
            for n, line in enumerate((ROOT / name).read_text(encoding='utf-8', errors='replace').splitlines(), 1):
                for pattern in PRIVATE + (MD_PRIVATE if name.endswith('.md') else []):
                    if pattern.search(line):
                        found.append(f'{name}:{n}: {pattern.pattern}')
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
