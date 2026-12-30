"""Build a static beta from audited seed files. Never read a running atlas."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
from . import dataset, eras
SEEDS = """areas.json density.json descriptions.json doggerland.json retired.json features.psv gazetteer.psv media.psv
parts.psv phases.psv places.psv references.psv samples.psv sites.psv""".split()
MODULES = """app areas backup board claims coast dates doggerland event-glyphs export finds globe
glyphs grid grid-worker history impacts library moments notebook panels region relief rivers sharing sites
stills study terrain catalogue""".split()
ASSETS = """OFL-cormorant.txt OFL-inter.txt OFL-mono.txt OFL-space.txt cormorant.woff2
countries.json rivers.json inter-ext.woff2 inter.woff2 mono.ttf relief.jpg relative-sea.png calibration.json shelf.png space.ttf terrain-credits.txt""".split()
HEADERS = """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  Content-Security-Policy: default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'none'; frame-src 'none'; media-src 'self' blob:; img-src 'self' data: https://upload.wikimedia.org; connect-src 'self' https://tiles.maps.eox.at https://s3.amazonaws.com
"""


def csp_meta():
    """The _headers Content-Security-Policy as a meta tag, for hosts that ignore _headers (GitHub Pages).
    frame-ancestors is left out: browsers ignore it in a meta tag and log an error."""
    policy=next(l.split(':',1)[1].strip() for l in HEADERS.splitlines() if l.strip().startswith('Content-Security-Policy:'))
    policy='; '.join(d for d in policy.split('; ') if not d.startswith('frame-ancestors'))
    return f'<meta http-equiv="Content-Security-Policy" content="{policy}">'


def snapshot(out):
    # Executed only in a clean temporary directory.
    from . import atlas
    from . import core

    def write(name, data):
        (out/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')

    db = atlas.database(':memory:')
    sites = atlas.catalogue(db)
    docs = dataset.load(local=False)
    dataset.attach(sites,docs)
    eras.align_sites(sites)
    write('atlas.json',dict(sites=sites,events=dataset.load_events(local=False),areas=atlas.areas()))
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
        for item in dataset.library_items(docs.get(site['name']) or {}):
            rows = groups.setdefault(item['kind'],[])
            if item['kind']=='References' and any(r.get('url')==item['url'] for r in rows):
                continue
            rows.append(item)
        write(f'sources/{i}.json',groups)
    db.close()


def build(out, *, feedback=False):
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
            if dataset.seed_hash(dest.read_bytes())!=reviewed[name]:
                raise ValueError(f'Unreviewed public seed: {name}')
        files = sorted((ROOT/'data/research').glob('*.json'))
        if (ROOT/'data/events.json').exists():
            files.append(ROOT/'data/events.json')
        for src in files:
            key = src.relative_to(ROOT/'data').as_posix()
            dest = work/'data'/key
            copy(src,dest)
            if dataset.seed_hash(dest.read_bytes())!=reviewed.get(key):
                raise ValueError(f'Unreviewed public seed: {key}')
        for src in (ROOT/'paleoscope').glob('*.py'):
            copy(src,work/'paleoscope'/src.name)
        copy(ROOT/'web/glyphs.js',work/'web/glyphs.js')   # atlas.GLYPHS, the glyph keys claims may use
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
        for key in json.loads((stage/'assets/calibration.json').read_text(encoding='utf8')):
            if not re.fullmatch('[a-z0-9-]+',key):
                raise ValueError('Invalid shelf tile name')
            copy(web/'assets/shelf'/(key+'.png'),stage/'assets/shelf'/(key+'.png'))
        copy(web/'index.html',stage/'index.html')
        index=stage/'index.html'
        page=index.read_text(encoding='utf8').replace('<html lang="en">','<html lang="en" data-public>')
        page=page.replace('<meta charset="utf-8">','<meta charset="utf-8">'+csp_meta(),1)
        if feedback:
            page=page.replace('<button id="feedback" hidden','<button id="feedback"')
        if csp_meta() not in page:
            raise ValueError('index.html has no <meta charset="utf-8"> to place the Content-Security-Policy after')
        index.write_text(page,encoding='utf8')
        (stage/'_headers').write_text(HEADERS)
        (stage/'404.html').write_text('<title>Paleoscope</title>Page unavailable')
        stage.rename(out)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('out',nargs='?',type=Path,default=ROOT/'local/public')
    parser.add_argument('--feedback',action='store_true',help='Enable the same-origin feedback Worker')
    build(**vars(parser.parse_args()))
