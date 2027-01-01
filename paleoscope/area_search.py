"""Look for archaeological places outside the atlas. All queries are keyless and read-only."""
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import lru_cache
import gzip
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
import io
import json
import math
import re
from tempfile import NamedTemporaryFile
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import atlas
from .lead_index import km

PLEIADES='https://atlantides.org/downloads/pleiades/dumps/pleiades-places-latest.csv.gz'
TYPES=json.loads((atlas.BASE/'data/area-search.json').read_text(encoding='utf-8'))
LIMIT=500
LOCKS={source:threading.Lock() for source in ('Pleiades','OpenStreetMap','Wikidata')}


@lru_cache(maxsize=1)
def countries():
    return json.loads((atlas.BASE/'web/assets/countries.json').read_text(encoding='utf-8'))


def country_at(lat,lon):
    """Use the atlas borders to distinguish similarly named places in paper queries."""
    for name,parts in countries().items():
        for rings in parts:
            inside=False
            for ring in rings:
                x,y=ring[-1]
                for a,b in ring:
                    if (y>lat)!=(b>lat) and lon<x+(a-x)*(lat-y)/(b-y):inside=not inside
                    x,y=a,b
            if inside:return name
    return ''


def bounds(view):
    """Cover the selection with geographic boxes. The caller clips hits to the exact projection."""
    if 'centre' in view:
        lat,lon=view['centre']
        angle=view['radius']/6371
        height=math.degrees(angle)
        width=180 if abs(lat)+height>=90 else math.degrees(math.asin(math.sin(angle)/math.cos(math.radians(lat))))
        south,north,west,east=lat-height,lat+height,lon-width,lon+width
    else:
        lat,lon=view['lat'],view['lon']
        l,b,r,t=view['box']
        if view['projection']=='region':
            south,north,west,east=lat+b,lat+t,lon+l,lon+r
        else:
            # Bounds on the visible sphere's depth and rotated coordinates.
            def depth(x,y):return math.sqrt(max(0,1-x*x-y*y))
            z0=depth(max(abs(l),abs(r)),max(abs(b),abs(t)))
            z1=depth(max(l,-r,0),max(b,-t,0))
            c,s=math.cos(math.radians(lat)),math.sin(math.radians(lat))
            yz=[(y,z) for y in (b,t) for z in (z0,z1)]
            heights=[math.degrees(math.asin(max(-1,min(1,y*c+z*s)))) for y,z in yz]
            south,north=min(heights),max(heights)
            angles=[math.degrees(math.atan2(x,z*c-y*s)) for x in (l,r) for y,z in yz]
            west,east=lon+min(angles),lon+max(angles)
    south,north=max(-90,south),min(90,north)
    # Large selections still search the complete gazetteer, without issuing planet-scale API queries.
    if east-west>60 or (north-south)*(east-west)>225:return []
    span=east-west
    west=(west+180)%360-180
    east=west+span
    if east>180:return [(south,west,north,180),(south,-180,north,east-360)]
    return [(south,west,north,east)]


def download(url):
    request=Request(url,headers={'User-Agent':'Paleoscope/0.1 (https://github.com/crtvartf/Paleoscope)'})
    with urlopen(request,timeout=30 if url==PLEIADES else 15) as stream:
        return stream.read(12_000_000)


def candidate(source,url,name,lat,lon,kind,context='',qid=''):
    name=' '.join(name.split())[:150]
    a,b=float(lat),float(lon)
    if not name or not -90<=a<=90 or not -180<=b<=180:return
    return dict(site=name,lat=a,lon=b,kind=kind[:60],country=context[:80],qid=qid,
                references=[dict(title=source,url=url)])


def gazetteer(data):
    types=set(TYPES['pleiades'])
    with gzip.open(io.BytesIO(data),'rt',encoding='utf-8-sig',newline='') as stream:
        for record in csv.DictReader(stream):
            kind=next((k for k in record['featureTypes'].split(', ') if k in types),None)
            if not kind or not record['reprLat'] or not record['reprLong'] or not record['id'].isdigit():continue
            yield candidate('Pleiades','https://pleiades.stoa.org/places/'+record['id'],record['title'],
                            record['reprLat'],record['reprLong'],kind,record['geoContext'])


def osm(data):
    for entry in data['elements']:
        tags=entry.get('tags',{})
        name=tags.get('name:en') or tags.get('name') or tags.get('historic:name') or tags.get('alt_name')
        coords=entry.get('center',entry)
        if 'lat' not in coords or entry['type'] not in ('node','way','relation'):continue
        kind=tags.get('archaeological_site') or tags.get('site_type') or tags.get('historic','')
        url=f"https://www.openstreetmap.org/{entry['type']}/{int(entry['id'])}"
        kind=kind.replace('_',' ')
        row=candidate('OpenStreetMap',url,name or 'Unnamed '+kind,coords['lat'],coords['lon'],kind,
                      tags.get('addr:city',''),tags.get('wikidata',''))
        if row and not name:row['unnamed']=True
        yield row


def wikidata(data):
    for entry in data['results']['bindings']:
        qid=entry['item']['value'].split('/')[-1]
        name=entry['itemLabel']['value']
        coords=re.fullmatch(r'Point\(([^ ]+) ([^ ]+)\)',entry['loc']['value'])
        if not coords or not re.fullmatch('Q[0-9]+',qid) or name==qid:continue
        yield candidate('Wikidata','https://www.wikidata.org/wiki/'+qid,name,coords[2],coords[1],
                        entry.get('kindLabel',{}).get('value','archaeological site'),
                        entry.get('countryLabel',{}).get('value',''),qid)


def queries(box):
    south,west,north,east=[f'{n:.6f}' for n in box]
    query=f'''[out:json][timeout:12];
nwr["historic"~"^({'|'.join(TYPES['osm'])})$"]
({south},{west},{north},{east});
out tags center {LIMIT};'''
    yield 'OpenStreetMap','https://overpass-api.de/api/interpreter?'+urlencode(dict(data=query)),osm
    entities=' '.join('wd:'+qid for ids in TYPES['wikidata'].values() for qid in ids)
    query=f'''SELECT DISTINCT ?item ?itemLabel ?loc ?kindLabel ?countryLabel WHERE {{
 SERVICE wikibase:box {{ ?item wdt:P625 ?loc .
 bd:serviceParam wikibase:cornerWest "Point({west} {south})"^^geo:wktLiteral ;
 wikibase:cornerEast "Point({east} {north})"^^geo:wktLiteral . }}
 VALUES ?kind {{ {entities} }}
 ?item wdt:P31 ?kind . OPTIONAL {{ ?item wdt:P17 ?country }}
 SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,mul,es,fr,de,it,ar,tr,el,zh,ru,ja". }}
}} LIMIT {LIMIT}'''
    yield 'Wikidata','https://query.wikidata.org/sparql?'+urlencode(dict(format='json',query=query)),wikidata


def fetch(source,url,parse,folder,offline):
    path=folder/(sha256(url.encode()).hexdigest()+'.json')
    ttl=(30 if url==PLEIADES else 7)*86400
    with LOCKS[source]:
        cached=None
        try:
            cached=json.loads(path.read_text(encoding='utf-8'))
            if offline or time.time()-path.stat().st_mtime<ttl:return cached
        except (OSError,ValueError):pass
        if offline:return [],[source+' not cached']
        try:
            raw=download(url)
            data=raw if url==PLEIADES else json.loads(raw)
            rows=[row for row in parse(data) if row]
            warnings=[]
            if url!=PLEIADES:
                count=len(data['elements'] if source=='OpenStreetMap' else data['results']['bindings'])
                if count>=LIMIT or data.get('remark'):
                    warnings.append(source+' partial · zoom in for more')
            if not warnings:
                folder.mkdir(parents=True,exist_ok=True)
                with NamedTemporaryFile(mode='w',encoding='utf-8',dir=folder,delete=False) as tmp:
                    json.dump([rows,warnings],tmp,ensure_ascii=False)
                Path(tmp.name).replace(path)
            return rows,warnings
        except (HTTPException,OSError,EOFError,csv.Error,ValueError,TypeError,KeyError,AttributeError):
            if cached:return cached[0],[source+' using older data']
            return [],[source+' unavailable']


def short_name(name):
    short=re.sub(r'^(?:zona arqueol[oó]gica|archaeological site of)\s+', '',name,flags=re.I)
    return re.sub(r'\s+kales[iı]$', '',short,flags=re.I)


def search_name(name):
    """Keep short place names qualified for paper searches."""
    short=short_name(name)
    return short.replace('ı','i') if short!=name and len(short)>=4 else name


def place_key(name):
    """Match translated fortress names nearby without shortening the actual paper query."""
    key=atlas.folded(short_name(name)).replace('ı','i')
    return re.sub(r'\s+(castle|fortress)$','',key)


def search(view,distance,known,folder,offline):
    boxes=bounds(view)
    jobs=[('Pleiades',PLEIADES,gazetteer)]
    for box in boxes:jobs.extend(queries(box))
    warnings=[] if boxes else ['Zoom in for OpenStreetMap and Wikidata']
    found,ids,names=[],{},{}
    for place in known:names.setdefault(place_key(place['site']),[]).append(place)
    with ThreadPoolExecutor(3) as pool:
        futures=[pool.submit(fetch,*job,folder,offline) for job in jobs]
        for future in futures:
            rows,notes=future.result()
            warnings.extend(notes)
            for row in rows:
                d=distance(row['lat'],row['lon'])
                if d is None:continue
                key=row['references'][0]['url'] if row.get('unnamed') else place_key(row['site'])
                group=names.setdefault(key,[])
                # Existing atlas complexes may be represented by a monument several km from their centre.
                previous=ids.get(row['qid']) or next((p for p in group if
                    (not row['qid'] or not p.get('qid') or p['qid']==row['qid']) and
                    km(row['lat'],row['lon'],p['lat'],p['lon'])<(
                        .1 if atlas.folded(row['site'])!=atlas.folded(p['site']) else 1 if 'references' in p else 3)),None)
                if previous:
                    if row['qid']:ids[row['qid']]=previous
                    if 'references' in previous:
                        if previous.get('unnamed') and not row.get('unnamed'):
                            previous.pop('unnamed')
                            previous['site']=row['site']
                        if not previous['country']:previous['country']=row['country']
                        if not previous['qid']:previous['qid']=row['qid']
                        for link in row['references']:
                            if link not in previous['references']:previous['references'].append(link)
                    continue
                group.append(row)
                if row['qid']:ids[row['qid']]=row
                found.append((d,row))
    found.sort(key=lambda hit:(hit[1].get('unnamed',False),hit[0],hit[1]['site'],hit[1]['references'][0]['url']))
    if len(found)>LIMIT:warnings.append(f'{LIMIT} shown of {len(found)} candidates · zoom in for more')
    return dict(candidates=[row for _,row in found[:LIMIT]],warnings=list(dict.fromkeys(warnings)))
