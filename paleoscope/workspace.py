"""Local research workspace. Preview the sources before running any models."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from contextvars import copy_context
from copy import deepcopy
import json
import math
import secrets
import sqlite3
import threading
from urllib.error import HTTPError

from . import area_search, atlas, dataset
from .lead_index import HOME, km
from . import explore, research as r

BUSY=('searching','running','stopping')


def message(exc):
    if isinstance(exc,HTTPError):
        return {401:'Check provider credentials.',402:'Provider credit required.',403:'Provider access denied.',404:'Configured model unavailable.',429:'Rate limited. Retry later.'}.get(exc.code,'Source service unavailable.')
    if isinstance(exc,(ValueError,r.chatgpt.Error)):return str(exc)
    if isinstance(exc,sqlite3.Error):return 'Research storage is unavailable.'
    if isinstance(exc,OSError):return 'Network or file unavailable. Retry later.'
    return 'Incomplete or invalid evidence. Try another source.'


def map_distance(view):
    """Match globe.point or region.project in map units, before pin clustering and offsets."""
    if not isinstance(view,dict):raise ValueError('Invalid map view')
    projection,lat,lon,box=(view.get(k) for k in ('projection','lat','lon','box'))
    if (projection not in ('globe','region') or not isinstance(box,list) or len(box)!=4
            or any(type(v) not in (int,float) or not -360<=v<=360 for v in [lat,lon,*box])
            or abs(lat)>90 or abs(lon)>180):
        raise ValueError('Invalid map view')
    left,bottom,right,top=box
    if left>=right or bottom>=top:raise ValueError('Invalid map bounds')
    sin,cos=math.sin(math.radians(lat)),math.cos(math.radians(lat))
    def distance(a,b):
        x,y=(b-lon+180)%360-180,a-lat
        if projection=='globe':
            u,v=math.radians(x),math.radians(a)
            z=math.cos(v)*math.cos(u)
            if z*cos+math.sin(v)*sin<0:return None
            x,y=math.cos(v)*math.sin(u),math.sin(v)*cos-z*sin
        if left<=x<=right and bottom<=y<=top:
            return math.hypot(x-(left+right)/2,y-(bottom+top)/2)
    return distance


class Workspace:
    def __init__(self,db=atlas.DB,home=HOME):
        self.home,self.db=home,db
        self.lock=threading.RLock()
        self.stop=threading.Event()
        self.candidates={}
        self.plan={}
        self.report=home/'latest.json'
        try:
            self.job=json.loads(self.report.read_text())
        except (OSError,ValueError):
            self.job=dict(phase='idle')

    def resolve(self,target):
        index=self.home/'index.sqlite'
        if isinstance(target,dict) and set(target)=={'lead'} and isinstance(target['lead'],str):
            if target['lead'].startswith('map-'):
                with self.lock:
                    candidate=self.candidates.get(target['lead'])
                    if candidate and candidate.get('unnamed'):raise ValueError('Choose a named candidate for paper search')
                    if candidate:return deepcopy(candidate)
                raise ValueError('Search this area again to refresh the candidates')
            if not index.is_file():raise ValueError('Sample index unavailable')
            with closing(sqlite3.connect(index)) as db:
                db.row_factory=sqlite3.Row
                row=db.execute('select * from leads where lead=?',(target['lead'],)).fetchone()
                if row:return dict(row)
            raise ValueError('Unknown sample lead')
        if not (isinstance(target,dict) and set(target)=={'site'} and isinstance(target['site'],str)):
            raise ValueError('Select a catalogue site')
        if not self.db.is_file():raise ValueError('Build the area index first')
        with closing(sqlite3.connect(self.db)) as db:
            db.row_factory=sqlite3.Row
            row=db.execute('select name site,country,lat,lon from sites where name=?',(target['site'],)).fetchone()
            if row:return dict(row)
        record=dataset.load(local=False).get(target['site'],{}).get('record')
        if not record:raise ValueError('Unknown research target')
        return dict(site=target['site'],country=record.get('country',''),lat=record['lat'],lon=record['lon'])

    @staticmethod
    def radius_distance(lat,lon,radius):
        if (any(type(v) not in (int,float) for v in (lat,lon,radius)) or not -90<=lat<=90
                or not -180<=lon<=180 or radius not in (25,50,75,150,300,500)):
            raise ValueError('Invalid search area')
        def distance(a,b):
            d=km(lat,lon,a,b)
            if d<=radius:return d
        return distance

    def area(self,lat,lon,radius):
        return self._locations(self.radius_distance(lat,lon,radius),radial=True)

    def discover(self,view):
        return self._locations(map_distance(view))

    def survey(self,view,offline):
        if type(offline) is not bool or not isinstance(view,dict):raise ValueError('Invalid area request')
        if 'centre' in view:
            if not isinstance(view['centre'],list) or len(view['centre'])!=2:raise ValueError('Invalid centre')
            distance=self.radius_distance(*view['centre'],view.get('radius'))
        else:
            distance=map_distance(view)
        known=[*self._records().values(),*(dict(site=p['name'],lat=p['lat'],lon=p['lon']) for p in atlas.PLACES)]
        result=area_search.search(view,distance,known,self.home/'areas',offline)
        with self.lock:
            for candidate in result['candidates']:
                candidate['lead']='map-'+secrets.token_urlsafe(16)
                self.candidates[candidate['lead']]=candidate
            # Retain recent selections across tabs without accepting browser-supplied names or URLs.
            if len(self.candidates)>4*area_search.LIMIT:
                self.candidates=dict(list(self.candidates.items())[-4*area_search.LIMIT:])
        return result

    def _records(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.row_factory=sqlite3.Row
            records={row['site']:dict(row) for row in db.execute('select name site,country,lat,lon from sites')}
        for name,doc in dataset.load(local=False).items():
            record=doc.get('record')
            if record and name not in records and not record.get('area'):
                records[name]=dict(site=name,country=record.get('country',''),lat=record['lat'],lon=record['lon'])
        return records

    def _locations(self,distance,radial=False):
        records=self._records()
        matches={}
        # A monument can fall inside the rectangle even when its parent marker is outside.
        for point in [*records.values(),*atlas.PLACES]:
            name=point['site']
            d=distance(point['lat'],point['lon'])
            if d is not None and name in records and d<matches.get(name,math.inf):matches[name]=d
        sites=[records[name] for name in sorted(matches,key=matches.get)]
        if radial:
            for site in sites:site['km']=round(matches[site['site']],1)
        index=self.home/'index.sqlite'
        if not index.is_file():return dict(sites=sites,leads=[],indexed=False)
        with closing(sqlite3.connect(index)) as db:
            db.row_factory=sqlite3.Row
            candidates=[(d,row) for row in db.execute('select * from leads')
                        if (d:=distance(row['lat'],row['lon'])) is not None]
        # Match aliases only near a known site, including across the date line.
        known={}
        for site in sites:
            band=math.floor(site['lat']*5)
            for i in range(band-1,band+2):
                known.setdefault(i,[]).append((atlas.site_pattern(site['site']),site))
        seen={}
        leads=[]
        for d,row in sorted(candidates,key=lambda pair:pair[0]):
            name=atlas.folded(row['site'])
            nearby=known.get(math.floor(row['lat']*5),[])
            if any(pattern.search(name) and km(s['lat'],s['lon'],row['lat'],row['lon'])<12
                   for pattern,s in nearby):continue
            if any(km(s['lat'],s['lon'],row['lat'],row['lon'])<2 for s in seen.get(name,[])):continue
            seen.setdefault(name,[]).append(row)
            lead=dict(row)
            if radial:lead['km']=round(d,1)
            leads.append(lead)
        return dict(sites=sites,leads=leads,indexed=True)

    def coverage(self,site):
        from .campaign import coverage
        self.resolve({'site':site})
        with closing(atlas.open_queue(self.db)) as db:
            if not db.execute("select 1 from sqlite_master where type='table' and name='field_hits'").fetchone():
                return None
            return coverage(db,site)

    def state(self):
        with self.lock:
            return deepcopy(self.job)

    def preview(self,targets,*,topic='',offline=False):
        if not isinstance(topic,str) or len(topic)>240 or type(offline) is not bool:
            raise ValueError('Enter a question of up to 240 characters')
        if not isinstance(targets,list) or not 1<=len(targets)<=area_search.LIMIT:
            raise ValueError(f'Choose one to {area_search.LIMIT} sites or sample leads')
        with self.lock:
            if self.job['phase'] in BUSY:raise ValueError('A batch is already active')
            items=[dict(self.resolve(t),sources=[],status='Queued') for t in targets]
            if len({self.key(item) for item in items})!=len(items):raise ValueError('Choose distinct sites')
            self.home.mkdir(parents=True,exist_ok=True)
            self.plan={}
            self.job=dict(id=secrets.token_urlsafe(16),items=items,phase='searching',
                          topic=topic.strip(),sources='offline' if offline else 'free',
                          chatgpt=bool((r.session_settings.get() or {}).get('chatgpt')),
                          models=r.model_summary(vision=not offline))
            return self.launch(False,items)

    def start(self,job,indices=()):
        with self.lock:
            if job!=self.job.get('id') or self.job['phase']!='ready' or not self.plan:
                raise ValueError('Preview these sources before starting')
            items=self.job['items']
            if (not isinstance(indices,(list,tuple)) or
                    any(type(i) is not int or not 0<=i<len(items) or self.key(items[i]) not in self.plan for i in indices)
                    or len(set(indices))!=len(indices)):
                raise ValueError('Choose available sites from this preview.')
            vision='vision' in self.job['models']
            if r.model_summary(vision=vision,check=True)!=self.job['models']:
                raise ValueError('Models changed. Preview again.')
            if indices:
                for i,item in enumerate(items):
                    if i not in indices and not item.get('failed'):
                        item.update(status='Not selected',skipped=True)
                items=[items[i] for i in indices]
            self.job['phase']='running'
            return self.launch(True,items)

    def launch(self,paid,items):
        self.stop.clear()
        threading.Thread(target=copy_context().run,args=(self.process,paid,items),daemon=True).start()
        return self.state()

    def cancel(self,job):
        with self.lock:
            if job!=self.job.get('id') or self.job['phase'] not in BUSY:
                raise ValueError('No matching active batch')
            self.job['phase']='stopping'
            self.stop.set()
            return self.state()

    def process(self,paid,items):
        def work(item):
            if self.stop.is_set():return
            try:
                if paid:self.research(item)
                else:self.look(item)
            except Exception as exc:
                with self.lock:item.update(status=message(exc),failed=True)
        with ThreadPoolExecutor(3) as pool:
            tasks=[pool.submit(copy_context().run,work,item) for item in items]
            for task in tasks:task.result()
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
                if not any(item.get('photos') and not item.get('lead') for item in self.job['items']):
                    self.job['models'].pop('vision',None)
                self.job['phase']='ready' if self.plan else 'empty'

    @staticmethod
    def key(item):
        return item.get('lead'),item['site']

    def study(self,item,send=False):
        options=dict(send=send,index_home=self.home/'sources',topic=self.job['topic'],packet=self.plan[self.key(item)] if send else None)
        if 'lead' in item:
            return explore.explore_lead(item,offline=self.job['sources']=='offline',**options)
        # resolve() already matched the public record. Avoid rebuilding the catalogue for each site.
        return explore.explore_site(item['site'],sites=[dict(name=item['site'])],sources=self.job['sources'],
                                    vision='vision' in self.job['models'],**options)

    def look(self,item):
        """Free dry run: list what explore would read. Nothing is sent to a paid service."""
        with self.lock:item['status']='Finding sources'
        plan=self.study(item)
        with self.lock:
            item.update(sources=plan.get('citations') or [dict(url=u) for u in plan['sources']],
                        selected=plan.get('selected'),planned_calls=plan['planned_calls'],leads=plan.get('leads',[]),
                        indexes=plan.get('indexes',{}),unavailable=plan.get('unavailable',[]),photos=plan.get('photos',[]))
            if not item['sources'] and not item['photos'] and not item.get('references'):
                item.update(status='No readable sources',failed=True)
                return
            if not plan['planned_calls']:
                item.update(status='No matching passages for AI',failed=True)
                return
            self.plan[self.key(item)]=plan.get('packet')
            item.update(status='Ready')

    def research(self,item):
        if self.key(item) not in self.plan:
            with self.lock:
                item.update(status='Not researched · preview failed: '+item['status'],failed=True)
            return
        with self.lock:item['status']='Researching'
        done=self.study(item,send=True)
        with self.lock:
            item['findings']=done.get('findings',[])
            if 'review' in done:
                item.update(review=done['review'],sources=done['citations'],
                            research=done.get('research',[]),description=done.get('description',''))
            item.update(status='Done' if done['claims_added'] or 'lead' in item else 'No new claims',claims=done['claims_added'],
                        seconds=done['seconds'],cost=done['cost'],path=done['path'],
                        visionLeads=done.get('visionLeads',[]),unassessed=done.get('unassessed',0),
                        failedCalls=done.get('failed_calls',0))


workspace=Workspace()
