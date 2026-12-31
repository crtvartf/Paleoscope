"""Local research workspace. Preview the sources before running any models."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from contextvars import copy_context
from copy import deepcopy
import json
import secrets
import sqlite3
import threading
from urllib.error import HTTPError

from . import atlas, dataset
from .lead_index import HOME, km
from . import explore, research as r

BUSY=('searching','running','stopping')


def message(exc):
    if isinstance(exc,HTTPError):
        return {401:'Check provider credentials.',402:'Provider credit required.',429:'Rate limited. Retry later.'}.get(exc.code,'Source service unavailable.')
    if isinstance(exc,ValueError):return str(exc)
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
        if not isinstance(targets,list) or not 1<=len(targets)<=5:
            raise ValueError('Choose one to five catalogue sites')
        with self.lock:
            if self.job['phase'] in BUSY:raise ValueError('A batch is already active')
            items=[dict(self.resolve(t),sources=[],status='Queued') for t in targets]
            if len({item['site'] for item in items})!=len(items):raise ValueError('Choose distinct sites')
            self.home.mkdir(parents=True,exist_ok=True)
            self.plan={}
            self.job=dict(id=secrets.token_urlsafe(16),items=items,phase='searching',
                          topic=topic.strip(),sources='offline' if offline else 'free',
                          models=r.model_summary(vision=not offline))
            return self.launch(False)

    def start(self,job):
        with self.lock:
            if job!=self.job.get('id') or self.job['phase']!='ready' or not self.plan:
                raise ValueError('Preview these sources before starting')
            vision='vision' in self.job['models']
            if r.model_summary(vision=vision,check=True)!=self.job['models']:
                raise ValueError('Models changed. Preview again.')
            self.job['phase']='running'
            return self.launch(True)

    def launch(self,paid):
        self.stop.clear()
        threading.Thread(target=copy_context().run,args=(self.process,paid),daemon=True).start()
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
                else:self.look(item)
            except Exception as exc:
                with self.lock:item.update(status=message(exc),failed=True)
        with ThreadPoolExecutor(3) as pool:
            tasks=[pool.submit(copy_context().run,work,item) for item in self.job['items']]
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
                if not any(item.get('photos') for item in self.job['items']):
                    self.job['models'].pop('vision',None)
                self.job['phase']='ready' if self.plan else 'empty'

    def look(self,item):
        """Free dry run: list what explore would read. Nothing is sent to a paid service."""
        with self.lock:item['status']='Finding sources'
        plan=explore.explore_site(item['site'],sources=self.job['sources'],topic=self.job['topic'],
                                  vision='vision' in self.job['models'])
        with self.lock:
            item.update(sources=plan.get('citations') or [dict(url=u) for u in plan['sources']],
                        planned_calls=plan['planned_calls'],leads=plan.get('leads',[]),
                        unavailable=plan.get('unavailable',[]),photos=plan.get('photos',[]))
            if not item['sources'] and not item['photos']:
                item.update(status='No readable sources',failed=True)
                return
            self.plan[item['site']]=plan.get('packet')
            item.update(status='Ready')

    def research(self,item):
        if item['site'] not in self.plan:
            with self.lock:
                item.update(status='Not researched · preview failed: '+item['status'],failed=True)
            return
        with self.lock:item['status']='Researching'
        done=explore.explore_site(item['site'],send=True,sources=self.job['sources'],topic=self.job['topic'],
                                  vision='vision' in self.job['models'],packet=self.plan[item['site']])
        with self.lock:
            item.update(status='Done' if done['claims_added'] else 'No new claims',claims=done['claims_added'],
                        seconds=done['seconds'],cost=done['cost'],path=done['path'],
                        visionLeads=done.get('visionLeads',[]),unassessed=done.get('unassessed',0),
                        failedCalls=done.get('failed_calls',0))


workspace=Workspace()
