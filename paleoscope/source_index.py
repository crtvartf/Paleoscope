"""Public research metadata. Index first, select passages separately. No dependency on atlas records."""
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import closing
from collections import defaultdict
import gzip
from http.client import HTTPException
import json
import re
import sqlite3
import threading
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from . import atlas, research as r

HOME = atlas.BASE/'local/ai/sources'
JOAD = 'https://api.crossref.org/journals/2049-1565/works?rows=250&select=DOI,title,abstract,author,issued'
DATACITE = 'https://api.datacite.org/dois?'
CLIENTS = {'ADS':'bl.ads','tDAR':'asu.tdar,sml.tdar'}
FIELDS = 'doi,titles,types,descriptions,publisher,publicationYear,url,creators'
OA_FIELDS = 'id,doi,title,authorships,publication_year,abstract_inverted_index,is_retracted,primary_location,type'
SOURCES = ('OpenAlex','CORE','Semantic Scholar','ADS','tDAR','Open Context','JOAD','Dataverse','arXiv')
LOCKS = {name:threading.Lock() for name in SOURCES}
COOLDOWN = {}
# Socket timeouts do not cover DNS. Late responses can still populate the next preview.
POOL = ThreadPoolExecutor(18)
SPECIALIST = {'ADS','tDAR','Open Context','JOAD'}
ERRORS = (OSError,HTTPException,ValueError,TypeError,KeyError,AttributeError,IndexError,ET.ParseError)


def record(url,title,kind='paper',body='',authors=(),year=None):
    credit = ', '.join(filter(None,authors[:4]))
    if len(authors)>4:
        credit += ' et al.'
    if kind=='paper' and re.match(r'^(?:photograph|photo|image|slide) of ',body or '',re.I):
        kind = 'archive'
    if body and kind=='paper':
        kind = 'abstract'
    return dict(url=url,title=r._clean(title)[:600],kind=kind,body=r._clean(body)[:32000],
                credit=' · '.join(str(v) for v in (credit,year) if v)[:500])


def sitemap(raw):
    """tDAR publishes public links. A URL slug is only a finding aid, never evidence."""
    root = ET.fromstring(gzip.decompress(raw))
    for node in root.findall('./{*}url/{*}loc'):
        url = node.text or ''
        match = re.fullmatch(r'https://core\.tdar\.org/(document|dataset|project|collection)/\d+/([^/?#]+)',url)
        if match:
            yield record(url,unquote(match[2]).replace('-',' '),'dataset' if match[1]=='dataset' else 'archive')


def journal(data):
    for work in data['message']['items']:
        authors = [a.get('family') for a in work.get('author',[])]
        year = ((work.get('issued') or {}).get('date-parts') or [[None]])[0][0]
        if work.get('title'):
            yield record(r._doi(work['DOI']),work['title'][0],body=work.get('abstract'),authors=authors,year=year)


def datacite(data):
    for item in data['data']:
        a = item['attributes']
        if not a.get('titles'):
            continue
        types = a.get('types') or {}
        nature = (types.get('resourceType') or '').lower()
        kind = 'paper' if nature in ('article','journal article') else 'report' if (
            nature=='report' or types.get('resourceTypeGeneral')=='Text') else 'dataset'
        body = next((d['description'] for d in a.get('descriptions') or []
                     if d.get('description') and d.get('descriptionType') in ('Abstract','Other')), '')
        authors = [c.get('name') for c in a.get('creators') or []]
        yield record(r._doi(a['doi']),a['titles'][0]['title'],kind,body,authors,a.get('publicationYear'))


def alex(data):
    for raw,row in zip(data['results'],r.alex_rows(data['results'])):
        kind = {'dataset':'dataset','report':'report','book':'book','other':'archive',
                'paratext':'archive','reference-entry':'reference','standard':'reference'}.get(raw.get('type'),'paper')
        yield record(row['url'],row['title'],'retracted' if row['retracted'] else kind,
                     row['body'],row['authors'],row['year'])


def europe(data):
    for p in data['resultList']['result']:
        url = r._doi(p.get('doi')) or f"https://europepmc.org/article/{p['source']}/{p['id']}"
        yield record(url,p.get('title'),'retracted' if p.get('isRetracted') in (True,'Y') else 'paper',
                     p.get('abstractText'),(p.get('authorString') or '').split(', '),p.get('pubYear'))


def download(url,headers=None,timeout=10):
    req = Request(url,headers=r.UA)
    for k,v in (headers or {}).items():
        req.add_unredirected_header(k,v)
    with urlopen(req,timeout=timeout) as res:
        return res.read(12_000_000)


def fetch(name,site):
    def get(base,params,headers=None):
        return json.loads(download(base+urlencode(params),headers))
    if name=='OpenAlex':
        # Anonymous search cannot consume a prepaid account's balance.
        return alex(get('https://api.openalex.org/works?',dict(search='"'+site+'"',per_page=40,select=OA_FIELDS,
                        filter='primary_topic.subfield.id:1204|3302')))
    if name in CLIENTS:
        return datacite(get(DATACITE,{'client-id':CLIENTS[name],'query':'"'+site+'"','page[size]':30,'fields[dois]':FIELDS}))
    if name=='JOAD':
        return journal(json.loads(download(JOAD)))
    if name=='Open Context':
        data = get('https://opencontext.org/query/.json?',dict(q=site,type='projects',rows=30),
                   {'User-Agent':'oc-api-client'})
        rows = [*data.get('features',[]),*data.get('oc-api:has-no-geo-results',[])]
        if 'totalResults' not in data:
            raise ValueError('Missing project results')
        return [record(a['href'],a['label'],'dataset') for item in rows
                if (a:=item.get('properties',{})).get('feature-type')=='item record']
    if name=='Dataverse':
        data = get('https://dataverse.harvard.edu/api/search?',dict(q='"'+site+'"',type='dataset',per_page=25))
        return [record(r._doi(a.get('global_id','').removeprefix('doi:')) or a['url'],a['name'],'dataset',
                       a.get('description')) for a in data['data']['items']]
    if name=='arXiv':
        url = 'https://export.arxiv.org/api/query?'+urlencode(dict(search_query=f'all:"{site}"',max_results=20))
        papers = r.arxiv_rows(download(url))
    elif name=='CORE':
        key = r._optional_key('CORE_API_KEY')
        terms = '"'+site+'" AND (archaeology OR archaeological OR excavations OR arqueología)'
        data = get('https://api.core.ac.uk/v3/search/works?',dict(q=terms,limit=30),
                   {'Authorization':'Bearer '+key} if key else {})
        papers = r.core_rows(data)
    else:
        key = r._optional_key('SEMANTIC_SCHOLAR_API_KEY')
        data = get('https://api.semanticscholar.org/graph/v1/paper/search?',
                   dict(query=site,limit=30,fields='title,abstract,year,authors,externalIds,url'),
                   {'x-api-key':key} if key else {})
        papers = r.semantic_rows(data)
    return [record(p['url'],p['title'],'paper',p['body'],p['authors'],p['year']) for p in papers]


def connect(home):
    home.mkdir(parents=True,exist_ok=True)
    conn = sqlite3.connect(home/'catalogue.sqlite',timeout=30)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        create table if not exists pages(source,query,updated,primary key(source,query));
        create table if not exists records(id integer primary key, source, url text collate nocase,
          kind,credit,unique(source,url));
        create index if not exists withdrawals on records(url) where kind='retracted';
        create virtual table if not exists words using fts5(title,body,tokenize='unicode61 remove_diacritics 2');
    """)
    return conn


def store(home,name,query,rows):
    """Commit a complete result page and its freshness marker in a single transaction."""
    with closing(connect(home)) as db, db:
        for row in rows:
            url = row.get('url') or ''
            if not row.get('title') or not url.startswith('https://'):
                continue
            try:
                r.validate_url(url)
            except ValueError:
                continue
            kind = row['kind']
            if re.match(r'retract(ed|ion)\b',row['title'],re.I):
                kind = 'retracted'
            saved = db.execute("""insert into records(source,url,kind,credit) values(?,?,?,?)
                on conflict(source,url) do update set kind=excluded.kind,credit=excluded.credit
                where records.kind!='retracted' and (excluded.kind!='paper' or records.kind='paper')
                returning id""",(name,url,kind,row.get('credit',''))).fetchone()
            if saved:
                db.execute('insert or replace into words(rowid,title,body) values(?,?,?)',
                           (saved[0],row['title'],row.get('body') or ''))
        db.execute('insert or replace into pages values(?,?,?)',(name,query,time.time()))


def supplement(home,site,packet):
    """Keep useful supplementary metadata searchable across different questions and sites."""
    grouped = defaultdict(list)
    for row in [*packet['docs'], *packet['leads']]:
        if row.get('kind')=='article':
            # PMC excerpts have paragraph offsets specific to this query. Keep them in their own cache.
            continue
        origin = row.get('origin') or ('DataCite' if row.get('kind')=='dataset' else '')
        if origin:
            grouped[origin].append(row)
    for url in packet.get('blocked',[]):
        grouped['withdrawals'].append(record(url,'Withdrawn','retracted'))
    for source,rows in grouped.items():
        store(home,source,'extra/'+atlas.folded(site),rows)


def refresh(home,source,site):
    query = '*' if source=='JOAD' else 'site/'+atlas.folded(site)
    with LOCKS[source]:
        with closing(connect(home)) as db:
            cached = db.execute('select updated from pages where source=? and query=?',(source,query)).fetchone()
        if cached and time.time()-cached[0]<7*86400:
            return 'indexed'
        if COOLDOWN.get(source,0)>time.monotonic():
            return 'rate limited'
        if COOLDOWN.get(('outage',source),0)>time.monotonic():
            return 'unavailable'
        try:
            if source=='arXiv':
                time.sleep(max(0,COOLDOWN.get('next_arxiv',0)-time.monotonic()))
                COOLDOWN['next_arxiv']=time.monotonic()+3
            rows = list(fetch(source,site))
            store(home,source,query,rows)
            return 'searched'
        except HTTPError as exc:
            if exc.code==429:
                delay = (exc.headers or {}).get('Retry-After','')
                COOLDOWN[source] = time.monotonic()+(int(delay) if delay.isdigit() else 300)
                return 'rate limited'
            if exc.code>=500:
                COOLDOWN['outage',source] = time.monotonic()+60
            return 'unavailable'
        except ERRORS:
            COOLDOWN['outage',source] = time.monotonic()+60
            return 'unavailable'


def find(site,home=HOME,*,offline=False,timeout=None):
    """Search all enabled collections. A hit from one never suppresses another."""
    statuses = {}
    if not offline:
        jobs = {name:POOL.submit(refresh,home,name,site) for name in SOURCES}
        done,pending = wait(jobs.values(),timeout=timeout)
        for job in pending:
            job.cancel()
        statuses = {name:job.result() if job in done else 'timed out' for name,job in jobs.items()}
    docs,leads,blocked = {},{},set()
    with closing(connect(home)) as db:
        phrase = ' OR '.join('"'+name.replace('"','""')+'"' for name in [site,*atlas.paper_aliases(site)])
        rows = db.execute("""select source,url,title,body,kind,credit from words join records on records.id=words.rowid
                            where words match ? order by kind='archive',bm25(words,6,1) limit 150""",(phrase,)).fetchall()
        named = atlas.paper_pattern(site)
        for row in rows:
            doc = dict(row)
            name = doc.pop('source')
            title,body = atlas.folded(doc['title']),atlas.folded(doc['body'])
            key = doc['url'].casefold().rstrip('/')
            if db.execute("select 1 from records where url=? and kind='retracted'",(doc['url'],)).fetchone():
                blocked.add(key)
                continue
            if name not in SPECIALIST and name!='OpenAlex' and not r.PAPER_CONTEXT.search(title+' '+body):
                continue
            if not (named.search(title) or named.search(body)):
                continue
            doc['origin'] = name
            if doc['kind'] in ('abstract','report','book') and doc['credit'] and len(doc['body'])>=100:
                doc['locator'] = {'abstract':'Abstract','report':'Report description','book':'Book description'}[doc['kind']]
                docs.setdefault(key,doc)
            else:
                doc.pop('body')
                if doc['kind']=='abstract':
                    doc['kind']='paper'
                leads.setdefault(key,doc)
    return dict(docs=list(docs.values()),leads=[v for k,v in leads.items() if k not in docs],
                unavailable=[name for name,status in statuses.items() if status not in ('indexed','searched')],
                indexes=statuses,blocked=blocked)
