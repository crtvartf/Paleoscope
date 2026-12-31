"""Small public searches. Only attributed, target-specific text enters the reader."""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import sqlite3
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
import json
import re
from tempfile import NamedTemporaryFile
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from . import atlas, campaign, research as r
from .lead_index import km

HOME = atlas.BASE / 'local/ai/open'
_crossref = threading.Lock()
_last = 0


def search(url):
    global _last
    def read():
        with urlopen(Request(url, headers=r.UA), timeout=12) as response:
            return json.loads(response.read(4_000_000))
    if 'api.crossref.org/' not in url:
        return read()
    with _crossref:
        time.sleep(max(0, _last + 1 - time.monotonic()))
        _last = time.monotonic()
        return read()


def xml(revision):
    if not re.fullmatch(r'PMC[1-9]\d*\.\d+', revision):
        raise ValueError('Invalid PMC revision')
    url = f'https://pmc-oa-opendata.s3.amazonaws.com/{revision}/{revision}.xml'
    with urlopen(url, timeout=15) as response:
        return response.read(8_000_000)


def article(site, raw, revision, doi):
    root = ET.fromstring(raw)
    title, credit = campaign.attribution(root)
    identifier = root.findtext('./front/article-meta/article-id[@pub-id-type="doi"]', '')
    if not doi or r._doi(identifier).casefold() != doi.casefold():
        raise ValueError('Wrong article DOI')
    named = atlas.site_pattern(site)
    passages, locations = [], []
    for i, sec in enumerate(root.findall('./body//sec'), 1):
        heading = campaign.jats_text(sec.find('title'))
        if re.search('supplement|consent|acknowledg|availability|references', heading, re.I):
            continue
        for n, node in enumerate(sec.findall('p'), 1):
            text = campaign.jats_text(node)
            if named.search(atlas.folded(text)):
                passages.append(text)
                locations.append(f'{heading[:48] or i} ¶{n}')
    for tag in ('fig', 'table-wrap'):
        for node in root.findall(f'./body//{tag}'):
            text = campaign.jats_text(node.find('caption'))
            if named.search(atlas.folded(text)):
                passages.append(text)
                locations.append(campaign.jats_text(node.find('label')) or node.get('id') or tag)
    if not passages:
        raise ValueError('No matching passage')
    # Offsets preserve the exact paragraph without duplicating its text in the report.
    offsets, start = [], 0
    for label, passage in zip(locations, passages):
        if start >= 32000:
            break
        offsets.append([label, start, start + len(passage)])
        start += len(passage) + 1
    return dict(url=doi, title=title, body='\n'.join(passages)[:32000], kind='article', credit=credit,
                locator=' · '.join([revision,*locations])[:250], origin='PMC', weight='context',
                locations=offsets, revision=revision, digest=sha256(raw).hexdigest())


def datasets(rows):
    """Keep a single version per series, preferring a specific deposit over the parent."""
    records, parent = {}, {}
    for row in rows:
        a = row['attributes']
        if (a.get('types') or {}).get('resourceTypeGeneral') != 'Dataset':
            continue
        doi = r._doi(a['doi']).casefold()
        if not doi or not a.get('titles'):
            continue
        records[doi] = dict(url=doi, title=a['titles'][0]['title'], kind='dataset')
        for rel in a.get('relatedIdentifiers') or []:
            target = r._doi(rel.get('relatedIdentifier')).casefold()
            if rel.get('relationType') == 'IsVersionOf' and target:
                parent[doi] = target
            elif rel.get('relationType') == 'HasVersion' and target:
                parent[target] = doi
    chosen = {}
    for doi in sorted(records, key=lambda x: x not in parent):
        chosen.setdefault(parent.get(doi,doi), records[doi])
    return list(chosen.values())


def local_sources(site, db, *, catalogue, location=None):
    """Only attributed public papers. A different site's paper can mention the selected place."""
    if db is None or not db.is_file():
        return [], []
    named = atlas.site_pattern(site)
    docs, links = [], []
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        places = dict((name,(lat,lon)) for name,lat,lon in conn.execute('select name,lat,lon from sites'))
        location = location or places.get(site)
        rows = conn.execute("""select site, url, title, body, kind, credit, locator, weight
            from research_sources where kind in ('article','abstract') and source_class='curated'
            and url like 'https://%' and url not like '%wikipedia.org/%' and credit!=''
            and (site_score is null or site_score>=0.85) order by (site=?) desc, kind, id""", (site,))
        for row in rows:
            doc = dict(row)
            owner = doc.pop('site')
            if owner!=site or not catalogue:
                # A passing mention of a distant namesake is a poor match for a map pin.
                origin = places.get(owner)
                if location and origin and km(*location,*origin)>150 and not named.search(atlas.folded(doc['title'])):
                    continue
                if not named.search(atlas.folded(doc['body'])):
                    continue
            docs.append(doc)
        if catalogue:
            links = [dict(row,kind='reference') for row in conn.execute(
                """select url,label as title,credit from library where site=? and kind='References'
                   and url like 'https://%'""",(site,))]
    return docs, links


def gather(site, topic='', *, home=HOME, offline=False):
    """Cache each successful response separately. Offline reads the same query even after expiry."""
    query = ' '.join(f'{site} {topic}'.split())
    docs, leads, unavailable = {}, {}, []

    def cached(name, url, read):
        path = home / (sha256(url.encode()).hexdigest()+'.json')
        try:
            if offline or time.time()-path.stat().st_mtime < 7*86400:
                return json.loads(path.read_text(encoding='utf-8'))
        except (ValueError, OSError):
            pass
        if offline:
            return None
        try:
            value = read()
            home.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode='w', dir=home, delete=False, encoding='utf-8') as f:
                json.dump(value,f,ensure_ascii=False)
            Path(f.name).replace(path)
            return value
        except (OSError, HTTPException, ValueError, KeyError, TypeError, ET.ParseError):
            unavailable.append(name)
            return None

    endpoints = {
        'Crossref': 'https://api.crossref.org/works?'+urlencode({'query.bibliographic':query,'rows':6}),
        'Europe PMC': 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urlencode(
            dict(query=query,format='json',resultType='core',pageSize=6)),
        'DataCite': 'https://api.datacite.org/dois?'+urlencode({'query':query,'page[size]':8}),
    }
    abstracts, candidates, blocked = [], [], set()
    def lookup(name):
        url = endpoints[name]
        return name, cached(name,url,lambda: search(url))
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lookup,endpoints))
    for name,data in results:
        if not data:
            continue
        try:
            if name=='DataCite':
                for lead in datasets(data['data']):
                    leads[lead['url']] = lead
                continue
            cross = name=='Crossref'
            for item in (data['message']['items'] if cross else data['resultList']['result']):
                doi = r._doi(item.get('DOI' if cross else 'doi')).casefold()
                title = r._clean((item.get('title') or [''])[0] if cross else item.get('title'))
                if not doi or not title:
                    continue
                if item.get('isRetracted') in ('Y', True) or re.match(r'retract',title,re.I):
                    blocked.add(doi)
                    continue
                leads[doi] = dict(url=doi,title=title,kind='paper')
                if cross:
                    authors = [' '.join(filter(None,(a.get('given'),a.get('family')))) for a in item.get('author') or []]
                else:
                    authors = (item.get('authorString') or '').split(', ')
                    if item.get('isOpenAccess')=='Y' and item.get('pmcid'):
                        candidates.append((doi,item['pmcid']+'.1'))
                abstracts.append(dict(url=doi, title=title, authors=authors, year=item.get('pubYear'),doi=doi,
                                      body=r._clean(item.get('abstract' if cross else 'abstractText'))))
        except (KeyError, TypeError, IndexError, AttributeError):
            unavailable.append(name)
    def full_text(candidate):
        doi,revision = candidate
        key = f'passages-v2|{site}|{revision}|{doi}'
        return doi, cached(revision,key,lambda: article(site,xml(revision),revision,doi))
    with ThreadPoolExecutor(2) as pool:
        for doi,doc in pool.map(full_text,[c for c in candidates[:2] if c[0] not in blocked]):
            if doc:
                docs[doi] = doc
    for doc in r._kept(site,abstracts):
        if doc['credit'] and doc['url'] not in blocked:
            docs.setdefault(doc['url'],dict(doc,locator='Abstract'))
    return dict(docs=list(docs.values()),leads=[lead for url,lead in leads.items() if url not in docs and url not in blocked],
                unavailable=sorted(set(unavailable)))


def supplied(site, path):
    """Explicit, attributed excerpts from reports or data exports. Never fetch supplied links."""
    try:
        rows = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError('Cannot read the JSON evidence file') from exc
    if not isinstance(rows,list) or not 1 <= len(rows) <= 20:
        raise ValueError('Supply one to twenty excerpts')
    docs = []
    for row in rows:
        if not isinstance(row,dict) or row.get('site') != site:
            raise ValueError('Each excerpt needs the exact target name')
        doc = {}
        for field,limit in dict(title=500, credit=500, locator=250, body=32000, url=2000).items():
            value = row.get(field)
            if not isinstance(value,str) or not 1 <= len(value.strip()) <= limit:
                raise ValueError(f'Provide {field} of 1–{limit} characters')
            doc[field] = value.strip()
        r.validate_url(doc['url'])
        if any(d['url']==doc['url'] or d['title']==doc['title'] for d in docs):
            raise ValueError('Combine excerpts from the same source into a single record')
        docs.append(dict(doc,kind='report',origin='supplied'))
    return docs
