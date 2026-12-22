"""One loopback research workspace. Discovery and paid execution are separate jobs."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing,contextmanager
from copy import deepcopy
from functools import lru_cache
import json
import re
import secrets
import sqlite3
import threading
import time
from urllib.error import HTTPError

from . import atlas
from .lead_index import HOME, km
from . import research as r

TOPICS={
    'overview':'archaeology',
    'dating':'radiocarbon chronology stratigraphy',
    'architecture':'architecture excavations masonry',
    'finds':'artifacts pottery stone tools ornaments',
    'landscape':'palaeoenvironment paleoclimate settlement'
}
EVIDENCE={
    'dating':r'\b(?:bc|bce|bp|cal|dated|radiocarbon|chronolog\w*)\b',
    'architecture':r'wall|hous|structure|enclosure|pillar|building|foundation|stonework|floor|masonry',
    'finds':r'artifact|artefact|obsidian|ceramic|pottery|ornament|burial|skeleton|tool|bead|remains',
    'landscape':r'climate|shoreline|coast|river|vegetation|landscape|environment|pollen'
}
BUSY=('searching','running','stopping')
ALIASES={'Troy':'Troy Anatolia Bronze Age','Kültepe':'Kültepe Kanesh','Hacılar Höyük':'Hacilar Anatolia pottery',
         'Aktopraklık Höyük':'Aktopraklık Neolithic','Çayönü Tepesi':'Çayönü Neolithic','Karain Cave':'Karain Cave Paleolithic'}


def topics(text):
    return [k for k,pattern in EVIDENCE.items() if re.search(pattern,text,re.I)]


@lru_cache(maxsize=64)
def discover(site,query,day):
    # Cache only public search hits, never provider completions or personal material.
    return list(r.openalex_papers(site,query))[:10]


def distinct(papers,used):
    # A translated/reprinted paper can still share a dataset. This counts documents only.
    seen={v for p in used for v in (p['url'],atlas.folded(p['title']),p['body'])}
    for p in papers:
        keys=(p['url'],atlas.folded(p['title']),p['body'])
        if seen.isdisjoint(keys):
            seen.update(keys)
            yield p


def message(exc):
    if isinstance(exc,HTTPError):
        return {401:'Check provider credentials.',402:'Provider credit required.',429:'Rate limited. Retry later.'}.get(exc.code,'Source service unavailable.')
    if isinstance(exc,sqlite3.Error):return 'Research storage is unavailable.'
    if isinstance(exc,OSError):return 'Network or file unavailable. Retry later.'
    return 'Incomplete or invalid evidence. Try another source.'


class Workspace:
    def __init__(self,db=atlas.DB,home=HOME):
        self.home,self.db=home,db
        self.lock=threading.RLock()
        self.stop=threading.Event()
        self.plan={}
        self.report=home/'latest.json'
        try:
            self.job=json.loads(self.report.read_text())
        except (OSError,ValueError):
            self.job=dict(phase='idle')

    def resolve(self,target):
        if not isinstance(target,dict):raise ValueError('Invalid target')
        if set(target)=={'site'} and isinstance(target['site'],str):
            path,sql,key=self.db,'select name site,country,lat,lon from sites where name=?',target['site']
        elif set(target)=={'lead'} and isinstance(target['lead'],str) and re.fullmatch('[a-f0-9]{20}',target['lead']):
            path,sql,key=self.home/'index.sqlite','select * from leads where lead=?',target['lead']
        else:
            raise ValueError('Select a catalogue site or indexed lead')
        if not path.is_file():raise ValueError('Build the area index first')
        with closing(sqlite3.connect(path)) as db:
            db.row_factory=sqlite3.Row
            row=db.execute(sql,(key,)).fetchone()
            if not row:raise ValueError('Unknown research target')
            return dict(row)

    @contextmanager
    def connection(self,record):
        path=self.db
        if 'lead' in record:
            # Separate queues keep unreviewed names and coordinates out of the public atlas.
            path=self.home/('lead-'+record['lead']+'.sqlite')
            if not path.exists():
                with closing(atlas.database(path,seed=False)) as db,db:
                    db.execute('''insert into sites(name,country,lat,lon,source) values(:site,:country,:lat,:lon,:source)
                                  on conflict(name) do update set country=excluded.country,lat=excluded.lat,lon=excluded.lon''',
                               dict(record,source=atlas.SAMPLE_SOURCE))
        with closing(atlas.open_queue(path)) as db:
            yield db

    def area(self,lat,lon,radius):
        if (any(type(v) not in (int,float) for v in (lat,lon,radius)) or not -90<=lat<=90
                or not -180<=lon<=180 or radius not in (25,75,150,300,500)):
            raise ValueError('Invalid search area')
        def nearby(path,sql):
            with closing(sqlite3.connect(path)) as db:
                db.row_factory=sqlite3.Row
                result=[]
                for row in db.execute(sql+' where lat between ? and ?',(lat-radius/110,lat+radius/110)):
                    distance=km(lat,lon,row['lat'],row['lon'])
                    if distance<=radius:result.append(dict(row,km=round(distance,1)))
                return sorted(result,key=lambda r:r['km'])
        sites=nearby(self.db,'select name site,country,lat,lon from sites')
        index=self.home/'index.sqlite'
        if not index.is_file():return dict(sites=sites,leads=[],indexed=False)
        leads=[]
        known=[(atlas.site_pattern(p['site']),p) for p in sites]
        for candidate in nearby(index,'select * from leads'):
            name=atlas.folded(candidate['site'])
            if any(pattern.search(name) and km(s['lat'],s['lon'],candidate['lat'],candidate['lon'])<12
                   for pattern,s in known):continue
            if any(atlas.folded(s['site'])==name and abs(s['km']-candidate['km'])<2 for s in leads):continue
            leads.append(candidate)
            if len(leads)>=40:break
        return dict(sites=sites,leads=leads,indexed=True)

    def site_claims(self,site):
        from .campaign import report, classify, comparisons
        record=self.resolve({'site':site})
        with self.connection(record) as db:
            data=report(db,site,site_board=True)
            for item in data['findings']+data['flagged']:
                classify(site,item)
            if db.execute("select 1 from sqlite_master where type='table' and name='field_pairs'").fetchone():
                data['comparisons']=list(comparisons(db,data['findings']))
            return data

    def coverage(self,site):
        from .campaign import coverage
        record=self.resolve({'site':site})
        with self.connection(record) as db:
            if not db.execute("select 1 from sqlite_master where type='table' and name='field_hits'").fetchone():
                return None
            return coverage(db,site)

    def state(self):
        with self.lock:
            return deepcopy(self.job)

    def preview(self,targets,topic,depth):
        if (not isinstance(targets,list) or not 1<=len(targets)<=5 or type(depth)!=int
                or depth not in (1,2,3) or not isinstance(topic,str) or topic not in TOPICS):
            raise ValueError('Choose up to five targets and a depth of one to three sources')
        with self.lock:
            if self.job['phase'] in BUSY:raise ValueError('A batch is already active')
            items=[dict(self.resolve(t),sources=[],findings=[],status='Queued') for t in targets]
            if len({item['site'] for item in items})!=len(items):raise ValueError('Choose distinct sites')
            self.home.mkdir(parents=True,exist_ok=True)
            self.plan={}
            self.job=dict(id=secrets.token_urlsafe(16),topic=topic,depth=depth,items=items,phase='searching')
            return self.launch(False)

    def start(self,job):
        with self.lock:
            if job!=self.job.get('id') or self.job['phase']!='ready' or not self.plan:
                raise ValueError('Preview these sources before starting')
            for key in ('VENICE_API_KEY','OPENROUTER_API_KEY'):r.api_key(key)
            self.job['phase']='running'
            return self.launch(True)

    def launch(self,paid):
        self.stop.clear()
        threading.Thread(target=self.process,args=(paid,),daemon=True).start()
        return self.state()

    def cancel(self,job):
        with self.lock:
            if job!=self.job.get('id') or self.job['phase'] not in BUSY:
                raise ValueError('No matching active batch')
            self.job['phase']='stopping'
            self.stop.set()
            return self.state()

    def process(self,paid):
        def work(item):
            if self.stop.is_set():return
            try:
                if paid:self.research(item)
                else:self.search(item)
            except Exception as exc:
                with self.lock:item.update(status=message(exc),failed=True)
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(work,self.job['items']))
        with self.lock:
            if self.stop.is_set():
                self.job['phase']='cancelled'
            elif paid:
                self.job['phase']='done'
                try:
                    tmp=self.report.with_suffix('.tmp')
                    tmp.write_text(json.dumps(self.job,ensure_ascii=False),encoding='utf-8')
                    tmp.replace(self.report)
                except OSError:
                    self.job['warning']='Could not persist this report.'
            else:
                self.job['phase']='ready' if self.plan else 'empty'

    def search(self,item):
        name=item['site']
        with self.lock:item['status']='Finding publications'
        query=ALIASES.get(name,name)
        today=int(time.time()/86400)
        topic=self.job['topic']
        papers=discover(name,query,today)
        depth=self.job['depth']
        if not self.stop.is_set() and (len(papers)<depth or
                topic!='overview' and not any(topic in topics(p['body']) for p in papers)):
            extra=discover(name,name+' '+item['country']+' '+TOPICS[topic],today)
            papers=papers+list(distinct(extra,papers))
        if topic!='overview':
            papers=sorted(papers,key=lambda p:topic not in topics(p['title']+' '+p['body']))
        with self.lock:
            if not papers:
                item['status']='No matching abstracts'
                return
            self.plan[name]=papers[:depth]
            item.update(status='Ready',sources=[dict(title=p['title'],url=p['url'],credit=p['credit'])
                                                for p in self.plan[name]])

    def research(self,item):
        name=item['site']
        if name not in self.plan:return
        pool=self.plan[name]
        used=[]
        findings=[]
        focus=self.job['topic']
        depth=len(pool)
        with self.lock:item.update(status='Reviewing sources',sources=[])
        with self.connection(item) as db:
            for i in range(depth):
                if self.stop.is_set():return
                coverage=topics(' '.join(f['claim'] for f in findings))
                if i and findings and (focus in coverage or (focus=='overview' and len(coverage)>=2)):
                    break
                gap=focus if focus!='overview' else next((k for k in EVIDENCE if k not in coverage),'overview')
                candidates=list(distinct(pool,used))
                if not candidates or self.stop.is_set():break
                p=min(candidates,key=lambda x:gap not in topics(x['title']+' '+x['body'])) if i else candidates[0]
                used.append(p)
                with db:sid=r.add(db,name,**p)
                with self.lock:
                    item['status']=f'Evaluating source {i+1} of {depth}'
                    item['sources'].append(dict(title=p['title'],url=p['url'],credit=p['credit']))
                with db:r.extract(db,sid)
                if self.stop.is_set():return
                with db:r.check(db,sid)
                for cid,claim,category,screen,quote,obj,relation in db.execute("""select id,claim,category,screen,quote,dated_object,association from screened_claims
                        where source_id=? and status!='rejected' order by id""",(sid,)):
                    if screen!='eligible':
                        with self.lock:
                            item.setdefault('flagged',[]).append(dict(id=cid,claim=claim,category=category,
                                source=i,screen=screen,quote=quote,datedObject=obj,context=r.context_note(relation)))
                    elif not any(claim==f['claim'] and i==f['source'] for f in findings):
                        findings.append(dict(id=cid,claim=claim,category=category,source=i))
                with self.lock:item['findings']=list(findings)
        with self.lock:
            item['status']='Ready for review' if findings or item.get('flagged') else 'No findings'


workspace=Workspace()
