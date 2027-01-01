"""Follow explicit links on a map record. A nearby place or a name match alone cannot supply photos."""
import json
import re
import time
from hashlib import sha256
from urllib.parse import quote, unquote, urlencode, urlsplit

from . import atlas, dataset, flagship, source_index

HOME = atlas.BASE/'local/ai/areas/records'


def cached(url):
    path = HOME/(sha256(url.encode()).hexdigest()+'.json')
    try:
        if time.time()-path.stat().st_mtime<7*86400:
            return json.loads(path.read_bytes())
    except (ValueError,OSError):
        pass
    raw = source_index.download(url,timeout=5)
    data = json.loads(raw)
    HOME.mkdir(parents=True,exist_ok=True)
    path.write_bytes(raw)
    return data


def photos(site,data):
    for page in data.get('query',{}).get('pages',{}).values():
        title=page.get('title','')
        if not title.lower().endswith(('.jpg','.jpeg','.png')) or flagship.MAP_FILE.search(title):
            continue
        info=(page.get('imageinfo') or [{}])[0]
        meta=info.get('extmetadata',{})
        author=flagship._author(meta.get('Artist',{}).get('value',''))
        license=meta.get('LicenseShortName',{}).get('value','')
        if not author or not flagship.REUSABLE.fullmatch(license):
            continue
        thumb=info.get('thumburl','').split('?')[0].replace('https://thumb.wikimedia.org/','https://upload.wikimedia.org/')
        if not thumb.startswith('https://upload.wikimedia.org/wikipedia/commons/'):
            continue
        file=quote(title.replace(' ','_'),safe=':()')
        image=dict(kind='Images',label=site,caption=site,place=site,url='https://commons.wikimedia.org/wiki/'+file,
                   thumbnail=thumb,license=license,author=author,credit=author+' · '+license)
        if not dataset.validate_image(image):
            yield image


def collect(item,fetch=cached):
    def get(url):
        try:
            return fetch(url)
        except source_index.ERRORS:
            return {}
    docs,files=[],[]
    qid=item.get('qid','')
    if not qid:
        for ref in item['references']:
            match=re.fullmatch(r'https://www\.wikidata\.org/wiki/(Q[0-9]+)',ref['url'])
            if match:
                qid=match[1]
                break
    title=category=''
    entity={}
    if re.fullmatch('Q[0-9]+',qid):
        entity=get('https://www.wikidata.org/wiki/Special:EntityData/'+qid+'.json').get('entities',{}).get(qid,{})
        links=entity.get('sitelinks',{})
        title=links.get('enwiki',{}).get('title','')
        category=links.get('commonswiki',{}).get('title','')
        for claim in entity.get('claims',{}).get('P18',[]):
            if claim.get('rank')!='deprecated':
                files.append(claim['mainsnak'].get('datavalue',{}).get('value',''))
    if not title:
        for ref in item['references']:
            if not re.fullmatch(r'https://pleiades\.stoa\.org/places/\d+',ref['url']):
                continue
            record=get(ref['url']+'/json')
            for link in record.get('references',[]):
                url=link.get('accessURI') or ''
                if url.startswith('https://en.wikipedia.org/wiki/'):
                    candidate=unquote(urlsplit(url).path.split('/wiki/')[-1])
                    if atlas.site_pattern(item['site']).search(atlas.folded(candidate)):
                        title=candidate
                        break
    if title and '|' not in title:
        title=title.replace('_',' ')
        params=dict(action='query',format='json',prop='extracts|pageprops|pageimages',explaintext=1,exchars=10000,
                    ppprop='wikibase_item',piprop='name',titles=title)
        result=get('https://en.wikipedia.org/w/api.php?'+urlencode(params))
        page=next(iter(result.get('query',{}).get('pages',{}).values()),{})
        if page.get('extract') and (not qid or page.get('pageprops',{}).get('wikibase_item')==qid):
            # The map label can differ from the title (Saint / St.). The entity ID ties both to this place.
            label=title if atlas.site_pattern(item['site']).search(atlas.folded(title)) else item['site']+' · '+title
            docs.append(dict(url=flagship.wiki(title.replace(' ','_')),title=label,body=page['extract'][:10000],
                             origin='Wikipedia',kind='article',credit='Wikipedia contributors · CC BY-SA 4.0'))
            files.append(page.get('pageimage','').replace('_',' '))
    if not docs and entity.get('descriptions'):
        descriptions=entity['descriptions']
        language=next((k for k in ['en',*descriptions] if k in descriptions and k in entity.get('labels',{})),None)
        if language:
            label=entity['labels'][language]['value']
            docs.append(dict(url='https://www.wikidata.org/wiki/'+qid,title=item['site'],kind='reference',
                             body=label+' — '+descriptions[language]['value'],origin='Wikidata',
                             locator=language,credit='Wikidata contributors · CC0'))
    params=dict(action='query',format='json',prop='imageinfo',iiprop='url|extmetadata',iiurlwidth=500,
                iiextmetadatafilter='LicenseShortName|Artist')
    files=list(dict.fromkeys(f for f in files if f and '|' not in f))
    images={}
    queries=[]
    if files:
        queries.append(dict(titles='|'.join('File:'+f for f in files[:3])))
    if category.startswith('Category:'):
        queries.append(dict(generator='categorymembers',gcmtitle=category,gcmtype='file',gcmlimit=8))
    for query in queries:
        data=get(flagship.COMMONS_API+'?'+urlencode({**params,**query}))
        for photo in photos(item['site'],data):
            images[photo['url']]=photo
    return docs,list(images.values())[:6]
