"""Build or update public research metadata before opening the map.

python3 -m paleoscope.index_sources [--only SOURCE] [--pages N] [--site NAME]
"""
import argparse
from contextlib import closing
import json
import re
import time
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

from . import source_index as ix

BULK = ('JOAD','Open Context','tDAR','ADS','OpenAlex','Europe PMC')
TDAR = 'https://core.tdar.org/sitemap/sitemap_index.xml'
PMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?'
TERMS = '(TITLE_ABS:archaeology OR TITLE_ABS:archaeological OR TITLE_ABS:archaeogenetics) AND HAS_ABSTRACT:Y'


def build(home,source,pages,*,refresh=False):
    """Reuse completed pages. A partially downloaded or invalid page is never marked complete."""
    directory = home/'pages'
    directory.mkdir(parents=True,exist_ok=True)
    with closing(ix.connect(home)) as db:
        known = dict(db.execute('select query,updated from pages where source=?',(source,)))

    def page(tag,url,parse):
        key = '*' if source=='JOAD' else 'bulk/'+tag
        path = directory/tag
        valid = not refresh and time.time()-known.get(key,0)<30*86400
        if valid and path.exists():
            return json.loads(path.read_bytes()) if parse!=ix.sitemap else None
        raw = ix.download(url,timeout=75)
        data = raw if parse==ix.sitemap else json.loads(raw)
        rows = list(parse(data))
        ix.store(home,source,key,rows)
        # Keep only pagination metadata to resume cursor walks without duplicating texts.
        if parse!=ix.sitemap:
            path.write_text(json.dumps({k:data[k] for k in ('links','nextCursorMark','meta') if k in data}))
        else:
            path.touch()
        return data

    if source=='JOAD':
        page('joadall',ix.JOAD,ix.journal)
        return
    if source=='tDAR':
        root = ET.fromstring(ix.download(TDAR,timeout=45))
        for node in root.findall('./{*}sitemap/{*}loc'):
            match = re.fullmatch(r'https://core\.tdar\.org/sitemap/sitemap(\d+)\.xml\.gz',node.text or '')
            if match:
                page('tdar'+match[1],node.text,ix.sitemap)
    cursor = '*'
    if source in ix.CLIENTS or source=='Open Context':
        params = {'client-id':ix.CLIENTS[source]} if source in ix.CLIENTS else {'query':'publisher:"Open Context"'}
        params.update({'page[size]':1000,'fields[dois]':ix.FIELDS})
        url = ix.DATACITE+urlencode({**params,'page[cursor]':'1'})
        recent = 0
    for n in range(1,pages+1):
        if source=='OpenAlex':
            params = dict(filter='primary_topic.subfield.id:1204,has_abstract:true',
                          per_page=100,page=n,sort='cited_by_count:desc',select=ix.OA_FIELDS)
            page('oa'+str(n),'https://api.openalex.org/works?'+urlencode(params),ix.alex)
        elif source=='Europe PMC':
            params = dict(query=TERMS,format='json',resultType='core',pageSize=200,cursorMark=cursor)
            data = page('epmc'+str(n),PMC+urlencode(params),ix.europe)
            cursor = data.get('nextCursorMark')
            if not cursor:
                break
        else:
            prefix = {'ADS':'ads','tDAR':'tdardoi','Open Context':'oc'}[source]
            if recent:
                url = ix.DATACITE+urlencode({**params,'page[number]':recent})
                page(prefix+'recent'+str(recent),url,ix.datacite)
                if recent==10:
                    break
                recent += 1
                continue
            data = page(prefix+str(n),url,ix.datacite)
            url = data.get('links',{}).get('next')
            if not url:
                # A partially populated DataCite page can lose its next link.
                # Use the ten most recent numbered pages where available.
                if n>=data.get('meta',{}).get('totalPages',n):
                    break
                recent = 1
            elif not url.startswith(ix.DATACITE):
                raise ValueError('Unexpected pagination URL')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only',choices=BULK,action='append')
    parser.add_argument('--pages',type=int,default=5,help='Pages per paged feed, in addition to public tDAR sitemaps')
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--site',action='append',help='Index a named site across the research services')
    parser.add_argument('--stats',action='store_true',help='Print index sizes without network requests')
    args = parser.parse_args()
    if args.pages<1:
        parser.error('Choose at least one page')
    failed = []
    if not args.stats:
        for name in args.only or (() if args.site else BULK):
            try:
                build(ix.HOME,name,args.pages,refresh=args.refresh)
            except ix.ERRORS as exc:
                print(name,'incomplete',type(exc).__name__)
                failed.append(name)
        for site in args.site or []:
            print(site,ix.find(site)['indexes'])
    with closing(ix.connect(ix.HOME)) as db:
        for name,count in db.execute('select source,count(*) from records group by source'):
            print(name,count)
    if failed:
        raise SystemExit(1)


if __name__=='__main__':
    main()
