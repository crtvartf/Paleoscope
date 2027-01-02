"""Catalogue data layer: the SQLite atlas, its seeds and library queries."""
from functools import lru_cache
from urllib.parse import urlsplit, quote
from . import core
import csv
import json
import sqlite3
import re
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / 'paleoscope.sqlite'
SOURCES = BASE/'data/videos'
# Stills are frames of someone else's footage, so they stay on this device: a private record with the same
# video id replaces the public one, which carries only the link and timestamped notes.
PRIVATE_SOURCES = BASE/'local/videos'
MEDIA = BASE/'web/media'


def read_sources(folder=None):
    """Video records from one folder, or the public ones each replaced by a private record of the same id."""
    items = {}
    for place in ((folder,) if folder is not None else (SOURCES, PRIVATE_SOURCES)):
        for path in sorted(Path(place).glob('*.json')):
            item = json.loads(path.read_text())
            if not re.fullmatch(r'[\w-]{11}', item['id'], re.ASCII) or path.stem != item['id']:
                raise ValueError(f'Invalid video ID in {path}')
            validate(item)
            items[item['id']] = item
    yield from (items[k] for k in sorted(items))


def validate(item):
    for seconds, caption in item['photos'] + item['moments']:
        if type(seconds) is not int or not 0 <= seconds < item['duration'] or not caption.strip():
            raise ValueError('Invalid timestamp or caption')
    if not item['moments']:
        raise ValueError('Include at least one timestamped note')


with (BASE/'data/places.psv').open(encoding='utf-8') as src:
    PLACES=list(csv.DictReader(src,delimiter='|'))
for place in PLACES:
    # Other phase subjects that belong to this place's card, such as a stela between a statue's paws.
    place['phase_aliases']=[a.strip() for a in (place.get('phase_aliases') or '').split(';') if a.strip()]
    place['lat']=float(place['lat'])
    place['lon']=float(place['lon'])
    place['evidence']=[dict(keys=place.pop('symbols').split(),note=place['summary'],url=place['source'])]
with (BASE/'data/parts.psv').open(encoding='utf-8') as src:
    for part in csv.DictReader(src,delimiter='|'):
        place=next(p for p in PLACES if p['site']==part['site'] and p['name']==part['place'])
        place.setdefault('parts',[]).append(dict(name=part['name'],note=part['note'],url=part['url']))
        place['evidence'].append(dict(keys=part['symbols'].split(),note=part['note'],url=part['url']))
with (BASE/'data/features.psv').open(encoding='utf-8') as src:
    FEATURES=list(csv.DictReader(src,delimiter='|'))
with (BASE/'data/sites.psv').open(encoding='utf-8') as src:
    # Per-site traits that steer code: label rank, Wikipedia title, title aliases and
    # similarly named neighbours. They live in the seed so any site can gain them.
    TRAITS={row['name']:dict(rank=int(row['rank']) if row['rank'] else None,wikipedia=row['wikipedia'],country=row['country'],
                             aliases=[a.strip() for a in row['aliases'].split(';') if a.strip()],
                             confused_with=[a.strip() for a in row['confused_with'].split(';') if a.strip()])
            for row in csv.DictReader(src,delimiter='|')}


# Glyph key -> name, read from the one list the web app draws (web/glyphs.js).
GLYPHS=dict(re.findall(r"(\w+):\s*'([^']+)'",(BASE/'web/glyphs.js').read_text(encoding='utf-8')
                       .split('export const names = {')[1].split('};')[0]))


TOPICS=BASE/'data/topics.json'
RESEARCH_KEYS=('periods','terms','stop','queries','fallback_queries','thematic_places')


def _topics(path,stamp):
    try:
        data=json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    return data if isinstance(data,dict) else {}
_topics=lru_cache(maxsize=4)(_topics)


def topics():
    """data/topics.json, re-read when it changes: {'sites': {site: [topic]}, 'research': {key: terms}}."""
    try:
        stamp=TOPICS.stat().st_mtime_ns
    except FileNotFoundError:
        return {}
    return _topics(TOPICS,stamp)


def research_terms(site,country=None):
    """Research vocabulary for one site from data/topics.json 'research': the entry for its country, overlaid
    by the entry for the site itself (a site key replaces the country's). Keys: periods (named periods and
    cultures for chronology), terms (topic words for discovery), stop (words never searched), queries
    (probe -> search template with {site}), fallback_queries (searched when nothing else is found) and
    thematic_places (place values that name a theme or region, not a monument). Empty without an entry."""
    entries=(topics().get('research') or {})
    by_key={folded(k):v for k,v in entries.items() if isinstance(v,dict)}
    country=country if country is not None else (TRAITS.get(site) or {}).get('country','')
    out={}
    for key in (country,site):
        entry=by_key.get(folded(key or ''))
        if entry:
            out.update({k:v for k,v in entry.items() if k in RESEARCH_KEYS})
    return out


AREAS=BASE/'data/areas.json'


def areas(path=None):
    """Map areas for the area picker: key, name, centre, zoom, search radius and optional layer."""
    rows=json.loads(Path(path or AREAS).read_text(encoding='utf-8'))
    for row in rows:
        if not (isinstance(row.get('key'),str) and re.fullmatch(r'[a-z0-9-]+',row['key']) and isinstance(row.get('name'),str)
                and all(type(row.get(k)) in (int,float) for k in ('lat','lon','zoom','radius'))):
            raise ValueError(f'Invalid area {row!r:.80}')
    return rows


def folded(text):
    # Turkish PDFs often substitute Đ/đ for İ/ı; fold both to i so site names match.
    text=unicodedata.normalize('NFKD',text.casefold().replace('ı','i').replace('đ','i'))
    return ' '.join(re.findall(r'[^\W_]+',''.join(c for c in text if not unicodedata.combining(c))))


def _stem(site):
    return re.sub(r' (hoyuk|tepesi|cave)$','',folded(site))


def _neighbours(site):
    """Folded names of similarly named settlements that are not spelling variants of this site."""
    stem=_stem(site)
    names=[folded(n) for n in TRAITS.get(site,{}).get('confused_with',())]
    return [n for n in names if n.startswith(stem+' ')]


def site_pattern(site):
    name=_stem(site)
    exclude=''.join(r'(?! '+re.escape(n[len(name)+1:])+r'\b)' for n in _neighbours(site))
    return re.compile(r'\b'+r'\s*'.join(map(re.escape,name.split()))+r'\b'+exclude)


def paper_aliases(site):
    """Use complete catalogue phrases for regional papers. Short aliases may be ordinary words."""
    primary=site_pattern(site)
    return [a for a in TRAITS.get(site,{}).get('aliases',())
            if len(folded(a).split())>=3 and not primary.search(folded(a))]


def paper_pattern(site):
    names=[site_pattern(site).pattern,*(r'\b'+re.escape(folded(a))+r'\b' for a in paper_aliases(site))]
    return re.compile('|'.join(names))


def ambiguous_site(site,body,excerpt):
    others=_neighbours(site)
    if not others:
        return False
    # In a comparison passage, only a quotation naming the right settlement can resolve it.
    text=folded(body)
    return any(n in text for n in others) and not site_pattern(site).search(folded(excerpt or ''))


def open_queue(path):
    db=sqlite3.connect(path,timeout=12)
    db.create_function("ambiguous_site",3,ambiguous_site,deterministic=True)
    # One policy for CLI review and publication, recomputed from the stored evidence.
    db.execute("""create temp view screened_claims as
        select c.*, case
            when s.site_judge is null or c.judge is null or s.site_score is null or
                 c.support is null or c.conflict is null or c.attribution is null or c.grounding is null
                 then 'unchecked'
            when c.origin in ('worker','curiosity_v3') and (length(trim(coalesce(c.quote,'')))=0 or instr(s.body,c.quote)=0)
                 then 'missing_quote'
            when s.site_score < 0.85 or c.attribution < 0.85 or ambiguous_site(s.site,s.body,c.quote)
                 then 'wrong_or_uncertain_site'
            when c.conflict > 0.10 then 'conflict'
            when c.support < 0.85 then 'unsupported'
            when c.grounding < 0.80 then 'weak_evidence'
            when c.association in ('surface','adjacent','sealed_below','uncertain') then 'check_sequence'
            when c.category='hypothesis' and length(trim(c.test))=0 then 'untestable'
            else 'eligible'
        end screen from claims c join research_sources s on s.id=c.source_id""")
    return db


def database(path=DB,*,seed=True):
    db=open_queue(path)
    if seed:
        core.attach(db,path)
        core.schema(db)
    db.executescript('''
        CREATE TABLE IF NOT EXISTS sites (
            name TEXT PRIMARY KEY, country TEXT, lat REAL, lon REAL, age INTEGER,
            finds TEXT, summary TEXT, note TEXT, source TEXT
        );
        CREATE TABLE IF NOT EXISTS phases (
            site TEXT REFERENCES sites(name), subject TEXT, status TEXT,
            young INTEGER, old INTEGER CHECK(old>=young), basis TEXT,
            evidence TEXT, source TEXT, counter TEXT, response TEXT,
            PRIMARY KEY(site,subject)
        );
        CREATE TABLE IF NOT EXISTS videos (
            id TEXT PRIMARY KEY, site TEXT REFERENCES sites(name), record TEXT
        );
        CREATE TABLE IF NOT EXISTS library (
            site TEXT, kind TEXT, label TEXT, url TEXT, credit TEXT DEFAULT '',
            frame TEXT DEFAULT '', notes TEXT DEFAULT '', UNIQUE(site,kind,url)
        );
        CREATE INDEX IF NOT EXISTS library_page ON library(site,kind);
        CREATE TABLE IF NOT EXISTS research_sources (
            id INTEGER PRIMARY KEY, site TEXT REFERENCES sites(name), url TEXT, title TEXT,
            body TEXT, worker TEXT, source_class TEXT NOT NULL DEFAULT 'curated',
            UNIQUE(site,url,body)
        );
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY, source_id INTEGER REFERENCES research_sources(id),
            claim TEXT, quote TEXT, origin TEXT, judge TEXT, support REAL, conflict REAL,
            status TEXT DEFAULT 'pending', UNIQUE(source_id,origin,claim)
        );
        CREATE TABLE IF NOT EXISTS feature_support (
            claim_id INTEGER PRIMARY KEY REFERENCES claims(id) ON DELETE CASCADE,
            place TEXT NOT NULL, feature TEXT NOT NULL, summary TEXT NOT NULL
        );
        CREATE TRIGGER IF NOT EXISTS clear_feature_support AFTER DELETE ON claims
        BEGIN DELETE FROM feature_support WHERE claim_id=old.id; END;
        CREATE TABLE IF NOT EXISTS density (lat REAL, lon REAL, age INTEGER, n INTEGER);
        CREATE TABLE IF NOT EXISTS research_runs (
            id INTEGER PRIMARY KEY, site TEXT NOT NULL REFERENCES sites(name),
            version TEXT NOT NULL DEFAULT '', mode TEXT NOT NULL DEFAULT 'dry-run',
            started_at TEXT NOT NULL DEFAULT '', seconds REAL NOT NULL DEFAULT 0,
            stop_reason TEXT NOT NULL DEFAULT '', sources INTEGER NOT NULL DEFAULT 0,
            passages INTEGER NOT NULL DEFAULT 0, calls INTEGER NOT NULL DEFAULT 0,
            prompt_tokens INTEGER, completion_tokens INTEGER, total_tokens INTEGER,
            cost REAL, budget TEXT NOT NULL DEFAULT '{}', usage TEXT NOT NULL DEFAULT '{}',
            ledger TEXT NOT NULL DEFAULT '{}', queue TEXT NOT NULL DEFAULT '[]',
            fingerprint TEXT NOT NULL DEFAULT '', tavily TEXT NOT NULL DEFAULT '{}'
        );
        CREATE TABLE IF NOT EXISTS research_run_claims (
            run_id INTEGER NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
            claim_id INTEGER NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
            probe TEXT NOT NULL DEFAULT '', score REAL,
            social_status TEXT NOT NULL DEFAULT 'open', origin TEXT NOT NULL DEFAULT '',
            quote_start INTEGER, quote_end INTEGER,
            reasons TEXT NOT NULL DEFAULT '[]', PRIMARY KEY(run_id, claim_id)
        );
        CREATE INDEX IF NOT EXISTS research_runs_site ON research_runs(site, id);
        CREATE INDEX IF NOT EXISTS research_run_claims_claim ON research_run_claims(claim_id);
    ''')
    with db:
        # Upgrade existing catalogues without replacing local descriptions or bookmarks.
        # Old two-score decisions lack the site and evidence checks. Keep their history
        # but require a new check before exposing the claim in the library.
        upgrades={
            'research_sources':dict(kind="text not null default 'excerpt'",credit="text not null default ''",
                                    locator="text not null default ''",weight="text not null default 'unrated'",
                                    site_score='real',site_judge='text',
                                    source_class="text not null default 'curated'"),
            'claims':dict(category="text not null default 'observation'",test="text not null default ''",
                          attribution='real',grounding='real',review_note="text not null default ''",
                          dated_object="text not null default ''",association="text not null default 'none'"),
            'research_runs':dict(tavily="text not null default '{}'")
        }
        for table,fields in upgrades.items():
            existing={row[1] for row in db.execute(f'pragma table_info({table})')}
            for field,definition in fields.items():
                if field not in existing:
                    db.execute(f'alter table {table} add column {field} {definition}')
        columns = {row[1] for row in db.execute('pragma table_info(sites)')}
        for field in ('scope', 'form'):
            if field not in columns:
                db.execute(f'alter table sites add column {field} text')
        if not seed:return db
        core.seed(db)
        with (BASE / 'data/sites.psv').open(encoding='utf-8') as src:
            for row in csv.DictReader(src, delimiter='|'):
                row['age'] = int(row['age']) if row['age'] else None
                if row['source'].isdecimal():
                    row['source'] = f"https://whc.unesco.org/en/list/{row['source']}/"
                db.execute("""
                    insert into sites(name,country,lat,lon,age,finds,summary,note,source,scope,form)
                    values(:name,:country,:lat,:lon,:age,:finds,:summary,:note,:source,:scope,:form)
                    on conflict(name) do update set
                        scope=coalesce(sites.scope, excluded.scope),
                        form=coalesce(sites.form, excluded.form)
                    where sites.scope is null or sites.form is null
                """, row)
        retire(db)
        with (BASE / 'data/phases.psv').open(encoding='utf-8') as src:
            rows = csv.reader(src, delimiter='|')
            next(rows)
            db.executemany('insert or ignore into phases values(?,?,?,?,?,?,?,?,?,?)', rows)
        # Phases carry no verdict: an older database may still mark a phase as a disputed hypothesis.
        db.execute("update phases set status='reference' where status='hypothesis'")
        for item in read_sources():
            if not db.execute('select 1 from sites where name=?',(item['site'],)).fetchone():
                raise ValueError(f"Unknown video site {item['site']}")
            db.execute('insert or replace into videos values(?,?,?)',
                       (item['id'],item['site'],json.dumps(item)))
        if not db.execute('select 1 from density').fetchone():
            db.executemany('insert into density values(?,?,?,?)',
                           json.loads((BASE / 'data/density.json').read_text()))
        index_library(db)
    return db

RETIRED=BASE/'data/retired.json'
RETIRABLE=('finds','summary','note','form','scope')
PHASE_FIELDS=('site','subject','evidence','status','young','old','basis','source','counter','response')
RENAMED_TABLES=('phases','videos','research_sources','field_search','research_runs','library')


def retire(db,path=None):
    """Replace retired seed values that an existing catalogue still holds, preserving local edits.
    A value changes only while it still equals the retired text; a phase row goes only on an exact match."""
    data=json.loads(Path(path or RETIRED).read_text(encoding='utf-8'))
    for row in data.get('sites',[]):
        if row['column'] not in RETIRABLE:
            raise ValueError(f"Cannot retire sites.{row['column']}")
        db.execute(f"update sites set {row['column']}=? where name=? and {row['column']}=?",
                   (row['new'],row['site'],row['old']))
    for row in data.get('phases',[]):
        db.execute('delete from phases where '+' and '.join(f'{f}=?' for f in PHASE_FIELDS),
                   tuple(row[f] for f in PHASE_FIELDS))
    # A renamed site was already seeded under its new name: move what the old row gathered, then drop it.
    # shortcut: local edits to the old row's text are not carried over; copy them if renames become common.
    present={name for (name,) in db.execute("select name from sqlite_master where type='table'")}
    for row in data.get('renamed',[]):
        for table in present.intersection(RENAMED_TABLES):   # field_search exists only after a campaign
            db.execute(f'update or ignore {table} set site=? where site=?',(row['new'],row['old']))
            db.execute(f'delete from {table} where site=?',(row['old'],))
        db.execute('delete from sites where name=?',(row['old'],))


SAMPLE_SOURCE=core.SAMPLE_SOURCE
KINDS = ('References','Research','Chronology','Radiocarbon','Images','Videos','3D scans','Plans','Monuments','Features')
PAGE_SIZE = 12

def media_rows():
    with (BASE/'data/media.psv').open(encoding='utf-8') as src:
        yield from csv.DictReader(src,delimiter='|')


def index_library(db):
    """Rebuild the derived index from the catalogue and the owner's link files."""
    db.execute('delete from library')
    sites={row[0] for row in db.execute('select name from sites')}

    def add(site,kind,label,url,credit='',frame='',moments=None):
        if site not in sites or kind not in KINDS or not url.startswith('https://') or not urlsplit(url).hostname:
            raise ValueError(f'Invalid reference for {site}: {kind}, {url}')
        db.execute('''insert into library(site,kind,label,url,credit,frame,notes)
                      values(?,?,?,?,?,?,?)
                      on conflict(site,kind,url) do update set label=library.label||' · '||excluded.label
                      where library.kind in ('Chronology','Monuments','Features') and library.label!=excluded.label''',
                   (site,kind,label,url,credit,frame,json.dumps(moments,ensure_ascii=False) if moments else ''))

    for site,url in db.execute('select name,source from sites'):
        add(site,'References',site+' · Site overview',url)
    for site,qid,revision,author,license in db.execute("""
            select g.site,g.qid,g.revision,s.author,s.license
            from core.gazetteer g join core.sources s on g.source_id=s.id"""):
        add(site,'References',f'Wikidata · {qid} · Approximate location',
            f'https://www.wikidata.org/wiki/{qid}?oldid={revision}',f'{author} · {license}')
    for site,subject,status,url,response in db.execute('select site,subject,status,source,response from phases'):
        add(site,'Chronology',subject,url,status.title())
        if response:
            add(site,'Chronology',subject+' · Further evidence',response)
    for row in media_rows():
        if row['kind']=='3D scans':
            if row['preview'] or not row['author'].strip() or not row['license'].strip():
                raise ValueError('Scan references require author, license and no preview')
            add(row['site'],row['kind'],row['label'],row['url'],row['credit'],
                moments=dict(author=row['author'],license=row['license']))
        else:
            add(row['site'],row['kind'],row['label'],row['url'],row['credit'],row['preview'])
    for file in ('references.psv','private.psv'):
        path=BASE/'data'/file
        if path.exists():
            with path.open(encoding='utf-8') as src:
                for row in csv.DictReader(src,delimiter='|'):
                    try:
                        add(row['site'],row['kind'],row['label'],row['url'])
                    except (KeyError,ValueError,TypeError,AttributeError):
                        if file!='private.psv':
                            raise
                        print('Skipping invalid private reference for',row.get('site'),flush=True)
    for row in FEATURES:
        add(row['site'],'Features',row['observation'],row['url'])
    for place in PLACES:
        add(place['site'],'Monuments',place['name'],place['source'])
        add(place['site'],'Features',place['name']+' · '+place['summary'],place['source'])
        for part in place.get('parts',[]):
            kind='Videos' if part['url'].startswith('https://www.youtube.com/') else 'Features'
            add(place['site'],kind,place['name']+' · '+part['name'],part['url'])
    for site,record in db.execute('select site,record from videos order by id'):
        v=json.loads(record)
        url='https://www.youtube.com/watch?v='+v['id']
        credit=v['channel']
        add(site,'Videos',v['title'],url,credit+(' · Auto captions' if v.get('automatic') else ''),moments=v['moments'])
        for t,caption in v['photos']:
            add(site,'Images',caption,url+f'&t={t}s',credit,f"{v['id']}-{t}.jpg")
        for label,href in v.get('sources',[]):
            add(site,'Images' if 'commons.wikimedia.org/wiki/File:' in href else 'References',label,href)


def library_page(db,site,kind,query='',page=1):
    counts=dict(db.execute('select kind,count(*) from library where site=? group by kind',(site,)))
    n=db.execute('select count(*) from core.samples where site=?',(site,)).fetchone()[0]
    if n:counts['Radiocarbon']=n
    if kind=='Radiocarbon':
        total,items=core.sample_page(db,site,query,PAGE_SIZE,(page-1)*PAGE_SIZE)
        return dict(counts={k:counts[k] for k in KINDS if k in counts},total=total,items=items,size=PAGE_SIZE)
    where='site=? and kind=?'
    args=[site,kind]
    if query:
        where+=" and instr(lower(label||' '||credit||' '||url||' '||notes),lower(?))"
        args.append(query)
    total=db.execute('select count(*) from library where '+where,args).fetchone()[0]
    rows=db.execute('select label,url,credit,frame,notes from library where '+where+
                    ' order by rowid limit ? offset ?',(*args,PAGE_SIZE,(page-1)*PAGE_SIZE))
    items=[]
    for label,url,credit,frame,notes in rows:
        item=dict(label=label,url=url,credit=credit)
        if kind=='3D scans':
            item['link_only']=True
            if notes:
                rights=json.loads(notes)
                item.update(author=rights['author'],license=rights['license'])
                if item['author'] not in credit:
                    credit=' · '.join(filter(None,[credit,item['author']]))
            item['credit']=' · '.join(filter(None,[credit,item.get('license'),'External link']))
            items.append(item)
            continue
        # Optional local report figures never enter the static build's media directory.
        if kind=='Images' and urlsplit(url).path.lower().endswith('.pdf'):
            if re.fullmatch(r'[a-zA-Z0-9_-]+\.jpg',frame) and (MEDIA/frame).is_file():
                item['thumbnail']='/media/'+frame
        elif frame and url.startswith('https://commons.wikimedia.org/wiki/File:'):
            filename=Path(frame).name
            item['thumbnail']=('/api/thumbnail?frame='+quote(filename) if (MEDIA/filename).is_file()
                               else 'https://upload.wikimedia.org/wikipedia/commons/thumb/'+frame+'/500px-'+filename)
        elif frame:
            item['frame']=frame if (MEDIA/frame).is_file() else None
        if notes:
            item['moments']=json.loads(notes)
        items.append(item)
    return dict(counts={k:counts[k] for k in KINDS if k in counts},total=total,items=items,size=PAGE_SIZE)


def catalogue(db):
    result = db.execute('''select name,country,lat,lon,age,finds,summary,note,source,scope,form
                           from sites order by name''')
    keys = [field[0] for field in result.description]
    sites = {row[0]: dict(zip(keys,row), rank=TRAITS.get(row[0],{}).get('rank'), phases=[],evidence=[]) for row in result}
    for row in FEATURES:
        sites[row['site']]['evidence'].append(dict(keys=row['symbols'].split(),note=row['observation'],url=row['url']))
    phases = db.execute('select * from phases order by rowid')
    fields = [field[0] for field in phases.description]
    for row in phases:
        sites[row[0]]['phases'].append(dict(zip(fields,row)))
    for place in PLACES:
        sites[place['site']].setdefault('places',[]).append(dict(place,evidence=list(place['evidence'])))
    for site,place,count in db.execute('''select site,place,count(*) from core.samples group by 1,2'''):
        record=sites[site]
        if place:
            record=next(p for p in record['places'] if p['name']==place)
        record['evidence'].append(dict(keys=['carbon'],url=SAMPLE_SOURCE,
            note=f'{count} radiocarbon sample'+('s' if count!=1 else '')+'. They date material found here, not the construction.'))
    for site in sites.values():
        if not site.get('places'):
            continue
        for place in site['places']:
            place['media']=[]
            name=place['name']
            for kind in ('Images','3D scans','Radiocarbon'):
                number=1
                while True:
                    page=library_page(db,site['name'],kind,name,number)
                    for item in page['items']:
                        if item.get('sample',{}).get('place')==name or name in item['label'].split(' · '):
                            place['media'].append(dict(item,kind=kind))
                    if number*PAGE_SIZE>=page['total']:
                        break
                    number+=1
    return list(sites.values())

def attach_support(db,sites):
    """Only the local atlas receives explicitly linked research summaries."""
    targets={(s['name'],p['name'] if p is not s else ''):p
             for s in sites for p in [s,*s.get('places',[])]}
    for site,place,key,note,url,locator,status in db.execute("""
        select s.site,f.place,f.feature,f.summary,s.url,s.locator,c.status
        from feature_support f join screened_claims c on c.id=f.claim_id
        join research_sources s on s.id=c.source_id
        where c.origin in ('worker','curiosity_v3') and c.category='observation' and c.screen='eligible'
          and c.status in ('pending','approved') order by f.claim_id"""):
        target=targets.get((site,place))
        if not target or not any(key in e['keys'] for p in [target,*target.get('places',[])]
                                 for e in p['evidence']):
            continue
        pmc=re.match(r'https://pmc-oa-opendata\.s3\.amazonaws\.com/(PMC[0-9]+)\.',url)
        if pmc:
            url=f'https://pmc.ncbi.nlm.nih.gov/articles/{pmc[1]}/'
        target.setdefault('support',[]).append(dict(key=key,note=note,url=url,locator=locator,status=status))
