"""Publish reviewed YouTube references and local stills to Paleoscope."""
import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT/'data/videos'
MEDIA = ROOT/'web/media'


def read_sources(folder=SOURCES):
    for path in sorted(folder.glob('*.json')):
        item = json.loads(path.read_text())
        if not re.fullmatch(r'[\w-]{11}', item['id'], re.ASCII) or path.stem != item['id']:
            raise ValueError(f'Invalid video ID in {path}')
        validate(item)
        yield item


def validate(item):
    for seconds, caption in item['photos'] + item['moments']:
        if type(seconds) is not int or not 0 <= seconds < item['duration'] or not caption.strip():
            raise ValueError('Invalid timestamp or caption')
    if not item['photos'] or not item['moments']:
        raise ValueError('Include at least one still and one timestamped note')


def youtube_id(url):
    import sys
    path=str(ROOT.parent/'skills/youtube')
    if path not in sys.path:sys.path.insert(0,path)
    from read import video_id
    return video_id(url)


def collect(url, times):
    from video_study import require_public_embed
    key=youtube_id(url)
    require_public_embed(key)
    url='https://www.youtube.com/watch?v='+key
    args = ['--at',*map(str,times)] if times else ['--frames','9']
    result = subprocess.check_output([ROOT.parent/'home','youtube',url,'--json','--height','1080',*args])
    return Path(json.loads(result)['folder'])


def attach(folder, site, notes):
    from PIL import Image
    from atlas import database
    ref = json.loads((folder/'reference.json').read_text())
    key = ref['url'].split('v=')[-1]
    if not re.fullmatch(r'[\w-]{11}',key,re.ASCII):
        raise ValueError('Invalid YouTube ID')
    from video_study import require_public_embed
    require_public_embed(key)
    with database() as db:
        if not db.execute('select 1 from sites where name=?',(site,)).fetchone():
            raise ValueError('Add the reviewed site to data/sites.psv first')
    source = dict(id=key,site=site,title=ref['title'],channel=ref['channel'],duration=ref['duration'],
                  automatic=ref.get('generated'),sources=notes.get('sources',[]),photos=notes['photos'],moments=notes['moments'])
    validate(source)
    target = SOURCES/(key+'.json')
    if target.exists() and json.loads(target.read_text())['site'] != site:
        raise ValueError('This video already belongs to a different site')
    frames = {int(f['seconds']):f['file'] for f in ref['frames']}
    MEDIA.mkdir(exist_ok=True)
    for t,_ in source['photos']:
        with Image.open(folder/frames[t]) as image:
            image.convert('RGB').save(MEDIA/f'{key}-{t}.jpg',quality=92)
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps(source,indent=2,ensure_ascii=False)+'\n')
    temp.replace(target)
    if ref.get("segments"):
        from video_study import cache_track
        cache_track(key,ref)
    with database() as db:
        print(site, key, len(source['photos']), 'photos')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url')
    parser.add_argument('--at', type=int, nargs='+')
    parser.add_argument('--site')
    parser.add_argument('--notes',type=Path)
    parser.add_argument('--folder',type=Path)
    args = parser.parse_args()
    if bool(args.site) != bool(args.notes):
        parser.error('Use --site and --notes together')
    notes = json.loads(args.notes.read_text()) if args.notes else None
    times = [t for t,_ in notes['photos']] if notes else args.at
    folder = args.folder or collect(args.url,times)
    print(folder/'sheet.jpg',folder/'reference.json',sep='\n')
    if notes:
        if youtube_id(args.url) != youtube_id(json.loads((folder/'reference.json').read_text())['url']):
            parser.error('Video and reference folder do not match')
        attach(folder,args.site,notes)
