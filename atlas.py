"""Local Paleoscope server. Run with python3 atlas.py."""
from video import read_sources, MEDIA
from urllib.parse import urlsplit, parse_qs, quote
import core
import csv
import json
import sqlite3
import re
import unicodedata
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

BASE = Path(__file__).resolve().parent
DB = BASE / 'paleoscope.sqlite'
with (BASE/'data/places.psv').open(encoding='utf-8') as src:
    PLACES=list(csv.DictReader(src,delimiter='|'))
for place in PLACES:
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
# Keep existing local edits. Only replace these exact retired seed values.
LEGACY = {'Göbekli Tepe': {'finds': 'T-shaped pillars, Animal reliefs, Flint tools', 'summary': 'Early Neolithic builders set carved limestone pillars in monumental enclosures in southeast Anatolia. The site is part of the Taş Tepeler research project.'},
          'Newgrange': {'summary': 'A passage tomb in the Boyne Valley admits the winter solstice '
                          'sunrise through an opening above the entrance.',
               'form': 'Passage tomb'},
 'Ħaġar Qim': {'form': 'Megalithic temple'},
 'Giza': {'finds': 'Pyramids, Boat pits, Sarcophagi',
          'summary': 'Old Kingdom royal tombs dominate a plateau of smaller burials and '
                     'mortuary buildings.',
          'note': 'The smaller tombs and causeways show how much social organization lay '
                  'behind the famous silhouettes.'},
 'Poulnabrone': {'summary': 'A sloping limestone capstone covers a Neolithic burial chamber '
                            'in the Burren. The people buried here span several centuries.'},
 'Ġgantija': {'summary': 'Two prehistoric temples stand side by side within a massive stone '
                         'boundary on Gozo.',
              'form': 'Megalithic temple'},
 'West Kennet Long Barrow': {'summary': 'A long earthen mound covers a sequence of stone '
                                        'burial chambers near Avebury.',
                             'form': 'Chambered tomb'}}


RETIRED_SUMMARIES = {
    'Stonehenge': 'A circular earthwork preceded the famous stone settings on Salisbury Plain.',
    'Giza': 'Three large pyramids, smaller pyramids, cut chambers, causeways and the Great Sphinx occupy the plateau. Their construction and use span multiple phases.',
    'Caral': 'Large platforms and circular sunken courts form a monumental settlement in the Supe Valley.',
    'Derinkuyu': 'Narrow passages connect chambers, shafts and a chapel beneath Derinkuyu in Cappadocia.',
    'Hawara': 'At the edge of the Fayum, the pyramid of Amenemhat III overlooks the remains of the complex known as the Egyptian Labyrinth. The marker locates the pyramid. The Labyrinth lies to its south.',
    'Sacsayhuamán': 'Inca citadel on a steep hill above Cusco with massive mortarless walls, terraces, towers and underground buildings, later pillaged by Spaniards.',
}


def folded(text):
    text=unicodedata.normalize('NFKD',text.casefold().replace('ı','i'))
    return ' '.join(re.findall(r'[^\W_]+',''.join(c for c in text if not unicodedata.combining(c))))


OTHER_SITES={'Boncuklu Höyük':'tarla','Hacılar Höyük':'buyuk'}


def site_pattern(site):
    name=re.sub(r' (hoyuk|tepesi|cave)$','',folded(site))
    # These are neighbouring or similarly named settlements, not spelling variants.
    exclude=r'(?! '+OTHER_SITES[site]+r'\b)' if site in OTHER_SITES else ''
    return re.compile(r'\b'+r'\s*'.join(map(re.escape,name.split()))+r'\b'+exclude)


def ambiguous_site(site,body,excerpt):
    if site not in OTHER_SITES:
        return False
    # In a comparison passage, only a quotation naming the right settlement can resolve it.
    other=folded(site).split()[0]+' '+OTHER_SITES[site]
    return other in folded(body) and not site_pattern(site).search(folded(excerpt or ''))


def open_queue(path):
    db=sqlite3.connect(path,timeout=12)
    db.create_function("ambiguous_site",3,ambiguous_site,deterministic=True)
    # One policy for CLI review and publication, recomputed from the stored evidence.
    db.execute("""create temp view screened_claims as
        select c.*, case
            when s.site_judge is null or c.judge is null or s.site_score is null or
                 c.support is null or c.conflict is null or c.attribution is null or c.grounding is null
                 then 'unchecked'
            when c.origin='worker' and (length(trim(coalesce(c.quote,'')))=0 or instr(s.body,c.quote)=0)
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
            debated INTEGER, finds TEXT, summary TEXT, note TEXT, source TEXT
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
            body TEXT, worker TEXT, UNIQUE(site,url,body)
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
    ''')
    with db:
        # Upgrade existing catalogues without replacing local descriptions or bookmarks.
        # Old two-score decisions lack the site and evidence checks. Keep their history
        # but require a new check before exposing the claim in the library.
        upgrades={
            'research_sources':dict(kind="text not null default 'excerpt'",credit="text not null default ''",
                                    locator="text not null default ''",weight="text not null default 'unrated'",
                                    site_score='real',site_judge='text'),
            'claims':dict(category="text not null default 'observation'",test="text not null default ''",
                          attribution='real',grounding='real',review_note="text not null default ''",
                          dated_object="text not null default ''",association="text not null default 'none'")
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
                    insert into sites(name,country,lat,lon,age,debated,finds,summary,note,source,scope,form)
                    values(:name,:country,:lat,:lon,:age,:debated,:finds,:summary,:note,:source,:scope,:form)
                    on conflict(name) do update set
                        scope=coalesce(sites.scope, excluded.scope),
                        form=coalesce(sites.form, excluded.form)
                    where sites.scope is null or sites.form is null
                """, row)
                if row['name'] in RETIRED_SUMMARIES:
                    db.execute('update sites set summary=? where name=? and summary=?',
                               (row['summary'],row['name'],RETIRED_SUMMARIES[row['name']]))
                if row['name']=='Göbekli Tepe':
                    db.execute('update sites set summary=? where name=? and summary=?',
                               (row['summary'],row['name'],'Early Neolithic builders set carved limestone pillars in monumental enclosures in southeast Anatolia.'))
                for field, previous in LEGACY.get(row['name'], {}).items():
                    db.execute(f'update sites set {field}=? where name=? and {field}=?',
                               (row[field],row['name'],previous))
        # Replace only the previous editorial seed, preserving user edits.
        db.execute("""delete from phases where site='Sacsayhuamán' and subject='Earlier occupation · Pottery'
                      and evidence=? and status='reference' and young=1100 and old=1100
                      and basis='Approximate chronology' and source='https://en.wikipedia.org/wiki/Sacsayhuam%C3%A1n'
                      and counter='' and response=''""",('Surface pottery points to activity around 900 CE. The massive retaining walls belong to the later Inca complex.',))
        with (BASE / 'data/phases.psv').open(encoding='utf-8') as src:
            rows = csv.reader(src, delimiter='|')
            next(rows)
            db.executemany('insert or ignore into phases values(?,?,?,?,?,?,?,?,?,?)', rows)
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

SAMPLE_SOURCE=core.SAMPLE_SOURCE
KINDS = ('References','Research','Chronology','Radiocarbon','Images','Videos','3D scans','Plans','Monuments','Features')
PAGE_SIZE = 12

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
        add(site,'Chronology',subject,url,'Disputed proposal' if status=='hypothesis' else status.title())
        if response:
            add(site,'Chronology',subject+' · Further evidence',response)
    with (BASE/'data/media.psv').open(encoding='utf-8') as src:
        for row in csv.DictReader(src,delimiter='|'):
            if row['kind']=='3D scans':
                if row['preview'] or not row['author'].strip() or not row['license'].strip():
                    raise ValueError('Scan references require author, license and no preview')
                add(row['site'],row['kind'],row['label'],row['url'],row['credit'],
                    moments=dict(author=row['author'],license=row['license']))
            else:
                add(row['site'],row['kind'],row['label'],row['url'],row['credit'],row['preview'])
    # Only human-approved summaries enter the public index. Keep full texts and scores local.
    approved={}
    for site,url,title,kind,credit,locator,claim,category in db.execute("""
            select site,url,title,kind,credit,locator,claim,category from research_sources s
            join screened_claims c on c.source_id=s.id where c.status='approved' and c.origin='worker'
            and (c.screen='eligible' or length(trim(c.review_note))>0)
            and c.screen not in ('missing_quote','untestable')
            and length(trim(c.quote))>0 and instr(s.body,c.quote)>0
            and not ambiguous_site(s.site,s.body,c.quote)
            and (c.category!='hypothesis' or length(trim(c.test))>0) order by s.id,c.id"""):
        credits,claims=approved.setdefault((site,url),({},[]))
        credits[' · '.join(filter(None,(title,kind,credit)))]=None
        if category=='hypothesis':
            claim='Hypothesis — '+claim
        elif category=='interpretation':
            claim='Source interpretation — '+claim
        claims.append(f'{claim} ({locator})' if locator else claim)
    for (site,url),(credits,claims) in approved.items():
        add(site,'Research',' · '.join(claims),url,' / '.join(credits))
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
    result = db.execute('''select name,country,lat,lon,age,debated,finds,summary,note,source,scope,form
                           from sites order by name''')
    keys = [field[0] for field in result.description]
    sites = {row[0]: dict(zip(keys,row), phases=[],evidence=[]) for row in result}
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
            note=f'{count} radiocarbon sample'+('s' if count!=1 else '')+' in p3k14c 2022.06. Construction link unverified.'))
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
        where c.origin='worker' and c.category='observation' and c.screen='eligible'
          and c.status in ('pending','approved') order by f.claim_id"""):
        target=targets.get((site,place))
        if not target or not any(key in e['keys'] for p in [target,*target.get('places',[])]
                                 for e in p['evidence']):
            continue
        pmc=re.match(r'https://pmc-oa-opendata\.s3\.amazonaws\.com/(PMC[0-9]+)\.',url)
        if pmc:
            url=f'https://pmc.ncbi.nlm.nih.gov/articles/{pmc[1]}/'
        target.setdefault('support',[]).append(dict(key=key,note=note,url=url,locator=locator,status=status))


class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(BASE/'web'),**kwargs)

    def parse_request(self):
        if not super().parse_request():
            return False
        host=self.headers.get('Host','').lower()
        if host not in {h+suffix for h in ('127.0.0.1','localhost')
                        for suffix in ('',f':{self.server.server_port}')}:
            self.send_error(403)
            return False
        return True

    def list_directory(self,path):
        self.send_error(404)

    def send_head(self):
        path=Path(self.translate_path(self.path))
        root=BASE/'web'
        if not path.resolve().is_relative_to(root) or any(
                part.startswith('.') for part in path.relative_to(root).parts):
            return self.send_error(404)
        return super().send_head()

    def end_headers(self):
        # Revalidate local modules together after the preview is updated.
        self.send_header("Cache-Control", "no-cache")
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        player=getattr(self.server,'player',None) or "'none'"
        self.send_header('Content-Security-Policy',
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; "
            f"form-action 'none'; frame-src {player}; media-src 'self' blob:; "
            "img-src 'self' data: https://upload.wikimedia.org; "
            "connect-src 'self' https://tiles.maps.eox.at https://s3.amazonaws.com")
        super().end_headers()

    def do_GET(self):
        url=urlsplit(self.path)
        if url.path=='/api/thumbnail':
            frame=parse_qs(url.query).get('frame',[''])[0]
            if (Path(frame).name!=frame or frame.startswith('.') or not frame.lower().endswith('.jpg')
                    or not (MEDIA/frame).resolve().is_relative_to(BASE/'web') or not (MEDIA/frame).is_file()):
                return self.send_error(404)
            try:
                from PIL import Image
                from io import BytesIO
                with Image.open(MEDIA/frame) as image:
                    image.thumbnail((460,320))
                    out=BytesIO()
                    image.convert('RGB').save(out,'JPEG',quality=78)
            except (ImportError,OSError):
                return self.send_error(404)
            self.send_response(200)
            self.send_header('Content-Type','image/jpeg')
            self.send_header('Content-Length',str(out.tell()))
            self.end_headers()
            self.wfile.write(out.getvalue())
            return
        if url.path not in ('/api/atlas','/api/library','/api/video-search','/api/doggerland'):
            return super().do_GET()
        params=dict((k,v[0]) for k,v in parse_qs(url.query).items())
        query=params.get('q','').strip()
        with open_queue(DB) as db:
            core.attach(db,DB)
            if url.path=='/api/doggerland':
                payload=core.doggerland(db)
            elif url.path=='/api/library':
                page=params.get('page','1')
                if not page.isdecimal() or len(page)>9 or int(page)<1:
                    return self.send_error(400,'Invalid page')
                import flagship
                payload=library_page(db,params.get('site',''),params.get('kind','References'),query,int(page))
                flagship.extra_library(payload,params.get('site',''),params.get('kind','References'),query,int(page))
            elif url.path=='/api/video-search':
                payload=[r[0] for r in db.execute(
                    '''select distinct site from library where (kind='Videos' or (frame!='' and url like 'https://www.youtube.com/%'))
                       and instr(lower(label||' '||credit||' '||url||' '||notes),lower(?))''',(query,))]
            else:
                payload=dict(sites=catalogue(db))
                attach_support(db,payload['sites'])
                import flagship
                flagship.attach(payload['sites'])
        self.send_json(payload)

    def send_json(self,payload,status=200):
        data=json.dumps(payload,separators=(',',':')).encode()
        self.send_response(status)
        if self.path=='/api/doggerland' and 'gzip' in self.headers.get('Accept-Encoding','').split(', '):
            import gzip
            data=gzip.compress(data,compresslevel=5)
            self.send_header('Content-Encoding','gzip')
            self.send_header('Vary','Accept-Encoding')
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        video=self.path=='/api/video'
        if not video and self.path!='/api/research':
            return self.send_error(404)
        if (self.headers.get('Origin')!='http://'+self.headers['Host'] or
                self.headers.get('X-Paleoscope')!=('video' if video else 'research') or
                self.headers.get_content_type()!='application/json' or
                self.headers.get('Transfer-Encoding')):
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=(12288 if video else 4096):return self.send_error(413)
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):raise ValueError('Expected an object')
            if video:
                from video_study import handle
                payload=handle(data)
                if data.get('action')=='open':payload['player']=getattr(self.server,'player','')
                return self.send_json(payload)
            from workspace import workspace
            action=data.get('action')
            if action=='status':payload=workspace.state()
            elif action=='site-claims':
                import flagship
                name=data.get('site')
                report=({'findings':[],'flagged':[]} if isinstance(name,str) and name in flagship.COUNTRIES else workspace.site_claims(name))
                payload={'report':flagship.report(name,report)}
            elif action=='coverage':payload={'report':workspace.coverage(data.get('site'))}
            elif action=='area':payload=workspace.area(data.get('lat'),data.get('lon'),data.get('radius'))
            elif action=='preview':payload=workspace.preview(data.get('targets'),data.get('topic'),data.get('depth'))
            elif action=='run':payload=workspace.start(data.get('id'))
            elif action=='cancel':payload=workspace.cancel(data.get('id'))
            else:raise ValueError('Unknown research action')
        except (json.JSONDecodeError,UnicodeError):
            return self.send_json(dict(error='Invalid JSON'),400)
        except ValueError as exc:
            return self.send_json(dict(error=str(exc)),400)
        except (sqlite3.Error,OSError):
            return self.send_json(dict(error='Local research storage is unavailable'),503)
        self.send_json(payload)


if __name__ == '__main__':
    database().close()
    print('Paleoscope at http://127.0.0.1:8765', flush=True)
    from video_study import player_server
    with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as server, player_server(server.server_port) as player:
        server.player=player
        server.serve_forever()
