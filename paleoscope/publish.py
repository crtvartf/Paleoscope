"""Build a static beta from audited seed files. Never read a running atlas."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
SEEDS = """density.json doggerland.json features.psv gazetteer.psv media.psv
parts.psv phases.psv places.psv references.psv samples.psv sites.psv""".split()
MODULES = """app areas backup board claims coast dates doggerland event-glyphs finds globe
glyphs history impacts library moments notebook panels region relief sharing sites
stills study terrain catalogue""".split()
ASSETS = """OFL-cormorant.txt OFL-inter.txt OFL-mono.txt OFL-space.txt cormorant.woff2
countries.json inter-ext.woff2 inter.woff2 mono.ttf relief.jpg shelf.png space.ttf terrain-credits.txt""".split()
HEADERS = """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  Content-Security-Policy: default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'none'; frame-src 'none'; media-src 'self' blob:; img-src 'self' data: https://upload.wikimedia.org; connect-src 'self' https://tiles.maps.eox.at https://s3.amazonaws.com
"""


def snapshot(out):
    # Executed only in a clean temporary directory.
    from . import atlas
    from . import core

    def write(name, data):
        (out/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')

    db = atlas.database(':memory:')
    sites = atlas.catalogue(db)
    write('atlas.json',dict(sites=sites))
    write('doggerland.json',core.doggerland(db))
    (out/'sources').mkdir()
    for i, site in enumerate(sites):
        groups = {}
        for kind in atlas.KINDS:
            page = atlas.library_page(db,site['name'],kind)
            if not page['total']:
                continue
            items = groups[kind] = page['items']
            for n in range(2, 2+(page['total']-1)//page['size']):
                items.extend(atlas.library_page(db,site['name'],kind,page=n)['items'])
        write(f'sources/{i}.json',groups)
    db.close()


def build(out):
    out = out.absolute()
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        stage = work/'public'
        stage.mkdir()

        def copy(src,dest):
            if src.resolve()!=src:
                raise ValueError('Refusing symlink '+src.name)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dest)

        reviewed = json.loads((ROOT/'public-seeds.json').read_text())
        for name in SEEDS:
            dest = work/'data'/name
            copy(ROOT/'data'/name,dest)
            if hashlib.sha256(dest.read_bytes().replace(b'\r\n', b'\n')).hexdigest()!=reviewed[name]:
                raise ValueError(f'Unreviewed public seed: {name}')
        for src in (ROOT/'paleoscope').glob('*.py'):
            copy(src,work/'paleoscope'/src.name)
        subprocess.run([sys.executable,'-ES','-c',"import paleoscope.publish as publish; publish.snapshot(publish.ROOT/'public')"],
                       cwd=work,env={},check=True)
        web=ROOT/'web'
        for name in [m+'.js' for m in MODULES]+['ai.css','board.css','history.css','panels.css','study.css','style.css','mark.svg']:
            copy(web/name,stage/name)
        for name in ASSETS:
            copy(web/'assets'/name,stage/'assets'/name)
        for layer,pattern in [('glaciers',r'\d+\.png'),('shelf',r'\d+-\d+\.png')]:
            for src in (web/'assets'/layer).iterdir():
                if re.fullmatch(pattern,src.name):
                    copy(src,stage/'assets'/layer/src.name)
        copy(web/'index.html',stage/'index.html')
        index=stage/'index.html'
        index.write_text(index.read_text(encoding='utf8').replace('<html lang="en">','<html lang="en" data-public>'),encoding='utf8')
        (stage/'_headers').write_text(HEADERS)
        (stage/'404.html').write_text('<title>Paleoscope</title>Page unavailable')
        stage.rename(out)


if __name__=='__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'local/public')
