"""Private, resumable site research. Only campaign-discovered public text is sent."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import re
import time
import sys
from urllib.error import HTTPError

from . import atlas
from . import research as r

GIZA={
    'Khufu · chambers':'Great Pyramid chambers gallery',
    'Khufu · scanning':'Khufu muon corridor void',
    'Sphinx · geology':'Great Sphinx limestone erosion weathering',
    'Khafre · temples':'Khafre valley temple causeway',
    'Menkaure':'Menkaure pyramid granite',
    'Osiris Shaft':'Osiris shaft excavation',
    'Settlement':'Heit el Ghurab workers settlement excavation',
    'Landscape':'pyramids Nile branch sediment harbour',
    'Quarries':'pyramid limestone quarry petrography',
    'Dating':'pyramids radiocarbon dating mortar',
    'Cemeteries':'western cemetery mastaba tomb',
    'Material culture':'settlement pottery faunal remains',
    'Khufu · boats':'Khufu solar boat wood',
    'Sphinx · restoration':'Sphinx restoration geology conservation',
    'Masonry':'pyramid casing stones construction',
    'Survey':'plateau geophysical archaeological survey',
}
FOLLOWUPS={
    'Sphinx · geology':'"Great Sphinx" weathering enclosure stratigraphy',
    'Sphinx · restoration':'"Great Sphinx" deterioration conservation groundwater',
    'Khufu · boats':'"Khufu" second boat timbers',
    'Dating':'radiocarbon old kingdom monuments chronology dates',
    'Osiris Shaft':'"Osiris Shaft" Egypt tomb',
    'Khafre · temples':'"Khafre" pyramid temple stone',
    'Quarries':'petrographic analysis limestone Egyptian pyramids',
    'Settlement':'"Heit el-Ghurab" animal bones',
    'Landscape':'palaeochannel Nile sediment core',
}
CONTEXT=re.compile(r'\b(pyramid\w*|sphinx|khufu|khafre|menkaure|mastaba\w*|temple\w*|quarr\w*|geophys\w*|tombs?)\b')


def plan(site):
    if site=='Giza':
        return GIZA
    topics={p['name']:p['name'] for p in atlas.PLACES if p['site']==site}
    topics.update({'Chronology':'radiocarbon stratigraphy','Architecture':'architecture excavation',
                   'Material culture':'artifacts pottery tools','Landscape':'palaeoenvironment settlement'})
    return topics


def setup(db):
    db.executescript('''
    create table if not exists field_search(
      site text, topic text, query text, hits integer, searched integer, primary key(site,topic,query));
    create table if not exists field_hits(
      sid integer references research_sources(id), topic text, rank integer, primary key(sid,topic));
    create table if not exists field_pairs(
      first_id integer, second_id integer, judge text, equivalent real, opposed real,
      primary key(first_id,second_id,judge));
    create table if not exists field_calls(
      sid integer references research_sources(id), step text, started integer, result text, usage text);
    ''')


def papers(site,query):
    return list(r.openalex_papers(site,query,extra=CONTEXT))


def discover(db,site,topics,refresh=False):
    r.known_site(db,site)
    seen={}
    for sid,url,title,body in db.execute('select id,url,title,body from research_sources where site=?',(site,)):
        for key in (url.casefold(),atlas.folded(title),body):
            seen[key]=sid
    public={row[0] for row in db.execute('select sid from field_hits')}
    for topic,suffix in topics.items():
        query=site+' '+suffix
        if not refresh and db.execute('select 1 from field_search where site=? and topic=? and query=?',
                                      (site,topic,query)).fetchone():
            continue
        try:
            rows=papers(site,query)
        except (OSError,ValueError,KeyError) as exc:
            print(topic,'search failed',type(exc).__name__,flush=True,file=sys.stderr)
            continue
        with db:
            for rank,row in enumerate(rows):
                keys=(row['url'].casefold(),atlas.folded(row['title']),row['body'])
                sid=next((seen[k] for k in keys if k in seen),None)
                if sid is None:
                    sid=r.add(db,site,locator='Abstract',**row)
                    public.add(sid)
                    seen.update(dict.fromkeys(keys,sid))
                if sid in public:
                    db.execute('insert or ignore into field_hits values(?,?,?)',(sid,topic,rank))
            db.execute('insert or replace into field_search values(?,?,?,?,?)',
                       (site,topic,query,len(rows),int(time.time())))
        print(topic,len(rows),flush=True,file=sys.stderr)


def queue(db,site,include_leads=False):
    rows=db.execute("""with used as (select url,count(*) n from research_sources
        where site=? and worker is not null group by url)
        select s.id,s.worker,s.url,s.title from research_sources s left join used u on s.url=u.url
        join field_hits h on h.sid=s.id where s.site=? and
        (s.worker is null or (s.site_score is null and exists
        (select 1 from claims c where c.source_id=s.id and c.origin='worker')))
        order by s.worker is null,coalesce(u.n,0),h.rank,s.id""",(site,site))
    jobs=[]
    seen=set()
    for sid,worker,url,title in rows:
        if sid in seen or (not worker and not include_leads and lead(url,title)):
            continue
        seen.add(sid)
        jobs.append((sid,'verify' if worker else 'extract'))
    return jobs


def lead(url,title):
    return bool(re.search(r'/(10\.5281|10\.21203|10\.48550)/',url,re.I) or
                re.search(r'preregistration|hypothesis|proposal|retracted',title,re.I))


def execute(db,sid,step,comparison=None):
    with db:
        rid=db.execute("insert into field_calls values(?,?,?,'interrupted','{}')",
                       (sid,step,int(time.time()))).lastrowid
    usage={}
    token=r.usage_log.set(usage)
    result='ok'
    try:
        with db:
            if step=='compare':
                compare(db,comparison)
            elif step=='extract':
                r.extract(db,sid)
            else:
                r.check(db,sid)
    except HTTPError as exc:
        result='HTTP '+str(exc.code)
    except (OSError,ValueError,TypeError,KeyError,IndexError) as exc:
        result=type(exc).__name__
    finally:
        r.usage_log.reset(token)
    with db:
        db.execute('update field_calls set result=?,usage=? where rowid=?',(result,json.dumps(usage),rid))
    return result


def run(db,site,target,calls,include_leads=False,workers=1):
    """Bound each run, finish verification first and never retry a failure in a loop."""
    path=db.execute('pragma database_list').fetchone()[2]
    def worker(job):
        if workers==1:
            return execute(db,*job)
        with closing(atlas.open_queue(path)) as conn:
            return execute(conn,*job)
    attempted=set()
    failures=0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while calls>0:
            remaining=target-len(report(db,site)['findings'])
            if remaining<=0:
                break
            todo=[job for job in queue(db,site,include_leads) if job not in attempted]
            batch=todo[:min(calls,workers,remaining)]
            if not batch:
                break
            attempted.update(batch)
            calls-=len(batch)
            results=list(map(worker,batch) if workers==1 else pool.map(worker,batch))
            print(batch,results,flush=True,file=sys.stderr)
            if any(code in ('HTTP 401','HTTP 402','HTTP 403','HTTP 429') for code in results):
                return
            for code in results:
                failures=0 if code=='ok' else failures+1
            if failures>=3:
                return
    if calls:
        items=report(db,site)['findings']
        for item in items:
            classify(site,item)
        for pair in comparisons(db,items):
            if not calls:
                break
            if pair.get('checked'):
                continue
            left,right=items[pair['first']],items[pair['second']]
            calls-=1
            if execute(db,left['citations'][0]['source'],'compare',(left,right))!='ok':
                break


def report(db,site,*,site_board=False):
    groups={}
    flagged=[]
    screens=Counter()
    scope=("c.status='pending' and c.origin in ('worker','curiosity_v3')" if site_board
           else "(s.id in (select sid from field_hits) or c.origin='curiosity_v3') and c.status!='rejected' "
                "and c.origin in ('worker','curiosity_v3')")
    for sid,cid,category,claim,quote,test,screen,url,title,credit,locator,obj,relation,status,source_class in db.execute(f"""
        select s.id,c.id,c.category,c.claim,c.quote,c.test,c.screen,s.url,s.title,s.credit,s.locator,c.dated_object,c.association,c.status,s.source_class
        from research_sources s join screened_claims c on s.id=c.source_id
        where s.site=? and {scope} order by c.id""",(site,)):
        screens[screen]+=1
        citation=dict(id=cid,source=sid,url=url,title=title,credit=credit,
                      locator=locator,quote=quote,lead=lead(url,title),datedObject=obj,
                      context=r.context_note(relation),advice=screen,status=status,
                      sourceClass=source_class)
        if screen!='eligible' and status!='approved':
            flagged.append(dict(claim=claim,category=category,test=test,screen=screen,citations=[citation]))
            continue
        key=(category,' '.join(claim.casefold().split()).rstrip('.'))
        item=groups.setdefault(key,dict(claim=claim,category=category,test=test,citations=[]))
        item['citations'].append(citation)
    return dict(site=site,screening=dict(screens),findings=list(groups.values()),flagged=flagged)


def article(db,site,pmcid,topic):
    """Fetch a specific open JATS revision, retaining only attributed research passages."""
    import xml.etree.ElementTree as ET
    from urllib.request import urlopen
    if not re.fullmatch(r'PMC[1-9]\d*\.\d+',pmcid):
        raise ValueError('Specify a versioned PMC identifier')
    url=f'https://pmc-oa-opendata.s3.amazonaws.com/{pmcid}/{pmcid}.xml'
    with urlopen(url,timeout=30) as response:
        root=ET.fromstring(response.read(8_000_000))
    return sections(db,site,root,topic,url)


def sections(db,site,root,topic,url):
    meta=root.find('./front/article-meta')
    def text(node):
        return ' '.join(''.join(node.itertext()).split()) if node is not None else ''
    rights=text(meta.find('./permissions/license'))
    if not rights.startswith('https://creativecommons.org/licenses/by/4.0/'):
        raise ValueError('Full paper requires explicit CC BY 4.0')
    title=text(meta.find('title-group/article-title'))
    authors=[text(a.find('given-names'))+' '+text(a.find('surname'))
             for a in meta.findall('contrib-group/contrib/name')]
    context=title
    named=any(p['site']==site and atlas.folded(p['name']) in atlas.folded(title) for p in atlas.PLACES)
    if site=='Giza' and re.search(r'\bkhufu (cheops )?pyramid\b',atlas.folded(title)):
        named=True
    if not named and not atlas.site_pattern(site).search(atlas.folded(title)):
        sentence=next((x for x in re.split(r'(?<=\.) ',text(meta.find('abstract')))
                       if atlas.site_pattern(site).search(atlas.folded(x))),None)
        if not sentence:
            raise ValueError('Target missing from paper')
        context+=' — '+sentence
    if not authors or not all(a.strip() for a in authors) or not title:
        raise ValueError('Missing attribution')
    credit=', '.join(authors)
    if len(credit)>460:
        raise ValueError('Review long attribution')
    ids=[]
    for n,sec in enumerate(root.findall('./body//sec'),1):
        heading=text(sec.find('title'))
        if re.search('supplement|consent|acknowledg|availability|references',heading,re.I):
            continue
        chunk=''
        start=1
        paragraphs=[text(p) for p in sec.findall('p')]
        for pos,para in enumerate(paragraphs,1):
            chunk+='\n'+para
            if len(chunk)<1050 and pos<len(paragraphs):
                continue
            if len(chunk)>180:
                locator=f'Body section {n} · {heading[:145]} · ¶{start}–{pos}'
                body='Article context only: '+context+'\nEvidence:\n'+chunk.strip()
                sid=r.add(db,site,url,title,body,kind='article',credit=credit+' · CC BY 4.0',
                          locator=locator,weight='context')
                db.execute('insert or ignore into field_hits values(?,?,?)',(sid,topic,pos))
                ids.append(sid)
            chunk=''
            start=pos+1
    return ids


# Search hits are not evidence of coverage. Classify the screened statement itself.
SUBJECTS={
    'Khufu · chambers':r'king s chamber|queen s chamber|grand gallery|granite (?:block|beam)|chamber wall',
    'Khufu · scanning':r'north face corridor|\bnfc\b|chevron|muon|big void',
    'Khufu · boats':r'solar boat|khufu ship|boat pit',
    'Sphinx · restoration':r'sphinx.*(?:restor|repair|conserv)',
    'Sphinx · geology':r'sphinx.*(?:erosion|weather|bedrock|limestone)',
    'Great Sphinx':r'sphinx',
    'Khafre · temples':r'valley temple|khafre.*temple|causeway',
    'Menkaure':r'menkaure|mycerinus',
    'Osiris Shaft':r'osiris shaft|shaft of osiris',
    'Settlement':r'heit el|workers settlement|workers village|barracks',
    'Landscape':r'nile|khufu branch|harbou?r|floodplain|pollen',
    'Quarries':r'quarr|tura limestone',
    'Dating':r'radiocarbon|carbon 14|14c|cal bc',
    'Cemeteries':r'cemeter|mastaba|burial|tomb',
    'Material culture':r'pottery|vessel|ceramic|statuette|sculpture|wooden|pigment',
    'Masonry':r'mortar|masonry|limestone|casing|stone block|granite',
    'Survey':r'geophys|survey|tomography|resistivity|radar|ultrasonic',
    'Khufu':r'khufu|cheops|great pyramid',
    'Khafre':r'khafre|chephren',
}
FEATURES={'pyramid':r'pyramid','shaft':r'shaft','ceramic':r'pottery|ceramic',
          'statue':r'statue|statuette','pigment':r'pigment','quarry':r'quarr',
          'tool':r'tool','remains':r'human (?:bone|remains|skull)','column':r'column|pillar',
          'relief':r'bas relief','painting':r'wall painting','mudbrick':r'mud ?brick'}


def classify(site,finding):
    text=atlas.folded(finding['claim'])
    subjects=SUBJECTS if site=='Giza' else {k:re.escape(atlas.folded(k)) for k in plan(site)}
    finding['topics']=[key for key,pattern in subjects.items() if re.search(pattern,text)] or ['Other']
    finding['glyphHints']=[key for key,pattern in FEATURES.items() if re.search(pattern,text)]
    finding['measurements']=re.findall(r'(?<!\w)\d+(?:[.,]\d+)?\s*(?:mm|cm|m|km|kg|BP|BCE|years)\b',
                                       finding['claim'],re.I)


def pairs(items):
    # A possible discrepancy is a reading prompt, never a contradiction verdict.
    terms=[]
    for i,item in enumerate(items):
        words={w for w in atlas.folded(item['claim']).split() if len(w)>3 and w not in
               {'that','from','with','were','study','passage','great','pyramid','giza','reports'}}
        for j,other in enumerate(terms):
            overlap=words & other
            if len(overlap)<5 or len(overlap)/len(words|other)<.30:
                continue
            left,right=items[j]['measurements'],item['measurements']
            delta=bool(left and right and set(left)!=set(right))
            yield dict(first=j,second=i,reason='Compare measurements' if delta else 'Possible overlap')
        terms.append(words)


def compare(db,pair):
    state={}
    ids=[]
    for key,item in zip(('first','second'),pair):
        citation=item['citations'][0]
        ids.append(citation['id'])
        state[key]=dict(claim=item['claim'],quote=citation['quote'],source=citation['title'])
    questions={
        'same':r.question('Do both claims report the same observation with equivalent scope, numbers, object and qualifications? Related details alone do not count.'),
        'opposed':r.question('Do the claims make mutually incompatible statements about the same object under comparable conditions? Different dates, methods, locations, uncertainty or rounding alone do not constitute a contradiction.')}
    answers=r.request(r.ROUTER+'/decisions',dict(model=r.JUDGE,state=state,questions=questions),
                      'OPENROUTER_API_KEY')['answers']
    db.execute('insert or replace into field_pairs values(?,?,?,?,?)',
               (*ids,r.JUDGE,r.probability(answers['same']),r.probability(answers['opposed'])))


def comparisons(db,items):
    for pair in pairs(items):
        ids=[items[pair[key]]['citations'][0]['id'] for key in ('first','second')]
        scores=db.execute('select equivalent,opposed from field_pairs where first_id=? and second_id=? and judge=?',
                          (*ids,r.JUDGE)).fetchone()
        if scores:
            same,opposed=scores
            pair['checked']=True
            if opposed>=.85:
                pair['reason']='Possible contradiction'
            elif same>=.85:
                pair['reason']='Likely restatement'
            else:
                pair['reason']='Related details'
        yield pair


def coverage(db,site):
    data=report(db,site)
    items=data['findings']
    by_topic=defaultdict(set)
    for item in items:
        classify(site,item)
        for topic in item['topics']:
            by_topic[topic].update(c['url'] for c in item['citations'])
    for item in data['flagged']:
        classify(site,item)
    documents=Counter(c['url'] for f in items for c in f['citations'])
    top_five=sum(n for _,n in documents.most_common(5))
    summary={}
    for step,result,raw in db.execute('''select step,result,usage from field_calls f
            join research_sources s on s.id=f.sid where s.site=?''',(site,)):
        counts=summary.setdefault(step,Counter())
        counts['calls']+=1
        counts[result]+=1
        amounts=json.loads(raw)
        counts.update(amounts)
        if 'cost' not in amounts:
            counts['unpriced']+=1
    total,passages=db.execute('''select count(distinct url),count(*) from research_sources
         where site=? and id in (select sid from field_hits)''',(site,)).fetchone()
    return dict(**data,documents=total,passages=passages,cited=len(documents),topFive=top_five,
                coverage={k:len(by_topic[k]) for k in dict.fromkeys([*plan(site),*by_topic])},
                comparisons=list(comparisons(db,items)),usage=summary,remaining=len(queue(db,site)),
                held=len(queue(db,site,True))-len(queue(db,site)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('site')
    parser.add_argument('--discover',action='store_true')
    parser.add_argument('--gaps',action='store_true',help='Follow up topics with fewer than three cited documents')
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--paper',nargs=2,action='append',metavar=('PMC_VERSION','TOPIC'))
    parser.add_argument('--target',type=int,default=200)
    parser.add_argument('--send',type=int,metavar='MAX_CALLS',default=0)
    parser.add_argument('--include-leads',action='store_true')
    parser.add_argument('--workers',type=int,choices=[1,2,3],default=3)
    parser.add_argument('--json',action='store_true',help='Include private citations and excerpts')
    args=parser.parse_args()
    if args.target<1 or args.send<0:
        parser.error('Use a positive target and a nonnegative call limit')
    with closing(atlas.database(seed=False) if atlas.DB.exists() else atlas.database()) as db:
        setup(db)
        r.known_site(db,args.site)
        if args.discover or args.refresh:
            discover(db,args.site,plan(args.site),args.refresh)
        if args.gaps:
            counts=coverage(db,args.site)['coverage']
            queries={k:FOLLOWUPS.get(k,q) if args.site=='Giza' else q+' archaeological evidence'
                     for k,q in plan(args.site).items() if counts[k]<3}
            discover(db,args.site,queries)
        for pmc,topic in args.paper or []:
            with db:
                article(db,args.site,pmc,topic)
        if args.send:
            r.api_key('VENICE_API_KEY')
            r.api_key('OPENROUTER_API_KEY')
            run(db,args.site,args.target,args.send,args.include_leads,args.workers)
        data=coverage(db,args.site)
        if not args.json:
            data['findings']=len(data['findings'])
            data['comparisons']=len(data['comparisons'])
            data['flagged']=len(data['flagged'])
        print(json.dumps(data,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
