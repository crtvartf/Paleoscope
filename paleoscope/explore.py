"""Explore any site or catastrophe with Curiosity v3 and write the results in the open dataset format.

python3 -m paleoscope.explore "Site name" [--send] [--dataset] [--no-vision]
python3 -m paleoscope.explore --event "Event name" [--topic impact] [--send] [--dataset]
python3 -m paleoscope.explore --all [--send] [--no-vision] [--force] [--limit N] [--only NAME ...]
python3 -m paleoscope.explore --from-report PATH [--dataset]

Without --send it is a dry run: it lists the sources it would use and the estimated
number of model calls, makes no paid call and writes no research file.
"""
import argparse, json, logging, os, re, sqlite3, statistics, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlencode, urlsplit
from . import area_search, atlas, candidate_sources, curiosity, curiosity_v3, describe, eras, flagship, open_sources, source_index
from . import dataset as ds
from . import research as r

log = logging.getLogger('paleoscope.explore')

REPORTS = curiosity_v3.HOME  # private full reports of send runs: local/ai/curiosity_v3/
WIKI_API = 'https://en.wikipedia.org/w/api.php?'
WIKIDATA_API = 'https://www.wikidata.org/w/api.php?'
NO_ARTICLE = 'no confirmed article — add a wikipedia title in data/sites.psv'
VISION_LIMIT = 3  # curiosity_v3.inspect_images looks at no more photos than this


def _get(fetch, base, **params):
    return json.loads(fetch(base + urlencode(dict(params, format='json', formatversion=2))))


def _wiki_slug(url):
    parts = urlsplit(str(url or ''))
    if parts.scheme == 'https' and parts.hostname == 'en.wikipedia.org' and parts.path.startswith('/wiki/'):
        return unquote(parts.path[len('/wiki/'):]) or None
    return None


def known_sites():
    """Catalogue sites and dataset sites (local layer included) as {name, source, wikipedia} rows.

    wikipedia is the article title: the catalogue's wikipedia column first, then a Wikipedia source URL, then the
    dataset record. Empty when none names one; explore then searches Wikipedia, and the dry run shows the hit."""
    db = atlas.database(':memory:')
    try:
        sites = [dict(name=n, source=s or '') for n, s in db.execute('select name, source from sites')]
    finally:
        db.close()
    for row in sites:
        row['wikipedia'] = ((atlas.TRAITS.get(row['name']) or {}).get('wikipedia') or _wiki_slug(row['source']) or '')
    by_name = {s['name']: s for s in sites}
    for name, doc in ds.load(local=True).items():
        wiki = (doc.get('record') or {}).get('wikipedia') or ''
        row = by_name.get(name)
        if row is None:
            sites.append(dict(name=name, source=flagship.wiki(wiki) if wiki else '', wikipedia=wiki))
        elif wiki and not row['wikipedia']:
            row['wikipedia'] = wiki
    return sites


def _title(site_row):
    return site_row.get('wikipedia') or _wiki_slug(site_row.get('source')) or None


def _page(title, fetch):
    """(title, Wikidata id) of an English Wikipedia article, or None."""
    data = _get(fetch, WIKI_API, action='query', redirects=1, prop='pageprops',
                ppprop='wikibase_item|disambiguation', titles=title)
    pages = (data.get('query') or {}).get('pages') or []
    page = pages[0] if pages else {}
    props = page.get('pageprops') or {}
    if page.get('missing') or page.get('invalid') or 'disambiguation' in props or not props.get('wikibase_item'):
        return None
    return page['title'], props['wikibase_item']


def wikipedia_article(name, fetch=None):
    """Find the English Wikipedia article for a name: exact title first, then the top search hit."""
    fetch = fetch or flagship.fetch
    found = _page(name, fetch)
    if found is None:
        hits = (_get(fetch, WIKI_API, action='query', list='search', srsearch=name, srlimit=1)
                .get('query') or {}).get('search') or []
        found = _page(hits[0]['title'], fetch) if hits else None
    if found is None:
        raise ValueError(f'no Wikipedia article found for {name!r}')
    return found


def _value(entity, prop):
    rows = [c for c in (entity.get('claims') or {}).get(prop) or [] if c.get('rank') != 'deprecated']
    rows.sort(key=lambda c: c.get('rank') != 'preferred')
    for c in rows:
        value = ((c.get('mainsnak') or {}).get('datavalue') or {}).get('value')
        if value:
            return value
    return None


def _entity(fetch, item, **params):
    return (_get(fetch, WIKIDATA_API, action='wbgetentities', ids=item, **params).get('entities') or {}).get(item) or {}


def resolve(name, sites, *, fetch=None):
    """Match a typed name to a known site, or build a new site record from Wikipedia and Wikidata.

    Returns {site, wikipedia, record}; record is None for a known site. Raises ValueError when
    nothing is found or the place has no coordinates.
    """
    key = atlas.folded(str(name or '').strip())
    if not key:
        raise ValueError('give a site name')
    for s in sites:
        if atlas.folded(s['name']) == key:
            return dict(site=s['name'], wikipedia=_title(s), record=None)
    fetch = fetch or flagship.fetch
    title, item = wikipedia_article(name.strip(), fetch)
    slug = title.replace(' ', '_')
    for s in sites:
        known = _title(s)
        if atlas.folded(s['name']) == atlas.folded(title) or (known and atlas.folded(known) == atlas.folded(slug)):
            return dict(site=s['name'], wikipedia=known or slug, record=None)
    if '/' in title or '\\' in title or title.startswith('.'):
        raise ValueError(f'cannot use {title!r} as a site name')
    entity = _entity(fetch, item, props='claims')
    coords = _value(entity, 'P625')
    if not isinstance(coords, dict) or coords.get('latitude') is None or coords.get('longitude') is None:
        raise ValueError(f'{title!r} has no coordinates on Wikidata')
    country = ''
    place = _value(entity, 'P17')
    if isinstance(place, dict) and place.get('id'):
        labels = _entity(fetch, place['id'], props='labels', languages='en').get('labels') or {}
        country = str((labels.get('en') or {}).get('value') or '')
    record = dict(country=country, lat=round(float(coords['latitude']), 6),
                  lon=round(float(coords['longitude']), 6), summary='', wikipedia=slug)
    problem = ds.validate_record(record)
    if problem:
        raise ValueError(f'{title!r}: {problem}')
    return dict(site=title, wikipedia=slug, record=record)


def to_dataset(site, report, *, findings=False):
    """Accepted, flagship-valid Curiosity v3 claims as dataset claims; invalid ones are dropped."""
    docs = report.get('sourceDocuments') or []
    claims, seen = [], set()
    for item in report.get('accepted') or []:
        if not isinstance(item, dict) or item.get('flagshipValid') is not True:
            continue
        i = item.get('doc')
        if type(i) is not int or not 0 <= i < len(docs) or not isinstance(docs[i], dict):
            continue
        src = docs[i]
        url = str(src.get('url') or '')
        note = ' '.join(str(item.get('note') or '').split())
        glyph = item.get('glyph') or ''
        kind, young, old = eras.to_bp(item.get('kind'), item.get('young', -1), item.get('old', -1),
                                      note + ' ' + str(item.get('quote') or ''))
        title = src.get('title') or ''
        if item.get('locator'):
            title = title + ' · ' + item['locator']
        c = dict(id=ds.claim_id(site, url, note), kind=kind, note=note,
                 glyphs=[glyph] if isinstance(glyph, str) and glyph else [],
                 place=str(item.get('place') or ''), part=str(item.get('part') or ''),
                 young=young, old=old, quote=ds.trim_quote(item.get('quote')),
                 author='researcher', source=ds.source_of(url, title, src.get('credit'),
                                                        item.get('sourceClass') or src.get('sourceClass')))
        if ds.validate_claim(c) is None and c['id'] not in seen:
            seen.add(c['id'])
            if findings:
                claims.append(dict(title=note,url=url,quote=c['quote'],origin=item.get('origin'),
                                   direct=item.get('answersQuestion') is True))
            else:
                claims.append(c)
    return claims


def to_images(report):
    """Photos with cached Commons rights as dataset image rows."""
    images = []
    for p in (report.get('merged') or {}).get('photos') or []:
        if not isinstance(p, dict):
            continue
        row = {k: p[k] for k in ds.IMAGE_KEYS if k not in ('frame', 'caption') and isinstance(p.get(k), str) and p[k]}
        if ds.validate_image(row) is None and row not in images:
            images.append(row)
    return images


def planned_calls(report, *, vision):
    """Estimated model calls for a live run: one per passage up to the budget, plus image checks."""
    calls = min(int((report.get('budget') or {}).get('max_calls') or 0),
                int((report.get('usage') or {}).get('passages') or 0))
    if vision:
        calls += min(VISION_LIMIT, len(report.get('photos') or []))
    return calls


def _summary_from(site, claims, *, write):
    """A new site's description: drafted from its claims by the writer (paleoscope/describe.py) after a paid
    run, else the first observation that reads as a clean one-sentence description."""
    if write:
        try:
            text = describe.draft(site, claims=claims, send=True)['text']
        except Exception as e:   # the claims are paid for; a failed description must not lose them
            log.warning('%s: description not drafted: %s: %s', site, type(e).__name__, e)
            text = None
        if text:
            return text
        log.warning('%s: description falls back to one observation; rewrite it with python3 -m paleoscope.describe', site)
    return describe.fallback(claims)


def keep_report(site, report):
    """Write the full v3 report to the private working store and return its path."""
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path = REPORTS / f'{ds.slug(site)}.{stamp}.report.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)
    return path


def _keep(site, report):
    """keep_report after a paid run: a disk error must not lose the claims just paid for. When the report
    folder cannot be written, the report goes to a private file (mode 600) in the system temp folder; None
    only when that fails too, and then the claims are lost."""
    try:
        return keep_report(site, report)
    except OSError as e:
        log.warning('%s: private report not kept: %s', site, e)
    try:
        fd, name = tempfile.mkstemp(prefix=f'paleoscope-{ds.slug(site)}-', suffix='.json')
        with os.fdopen(fd, 'w') as f:
            json.dump(report, f, ensure_ascii=False)
    except OSError as e:
        log.warning('%s: report could not be saved anywhere; its claims are lost: %s', site, e)
        return None
    log.warning('%s: report and its claims saved instead at %s', site, name)
    return Path(name)


def _has_tavily():
    """True when a Tavily key is configured; a missing key means no Tavily search."""
    try:
        return bool(r.api_key('TAVILY_API_KEY'))
    except ValueError:
        return False


def _site_excerpts(site,record):
    """Use published passages and verbatim public quotes, never summaries or personal annotations."""
    path=atlas.BASE/'data/excerpts'/(ds.slug(site)+'.json')
    if path.is_file():
        for doc in open_sources.supplied(site,path):
            yield dict(doc,kind='article',origin='Published excerpt')
    grouped={}
    for claim in record.get('claims',[]):
        source=claim['source']
        quote=claim.get('quote','').strip()
        if not quote or not source['credit'].strip() or not source['title'].strip():
            continue
        url=source['url']
        doc=grouped.setdefault(url,dict(url=url,title=source['title'],credit=source['credit'],
            sourceClass=source['class'],kind='excerpt',origin='Catalogue',locator='Previously cited passages',quotes=[]))
        if quote not in doc['quotes']:doc['quotes'].append(quote)
    for doc in grouped.values():
        doc['body']='\n'.join(doc.pop('quotes'))
        yield doc


def _papers(site, query, offline, index_home, *, catalogue=False, excerpts=()):
    docs, links, warnings, indexes, blocked = [], [], [], {}, set()
    if index_home is not None:
        try:
            primary = source_index.find(site,index_home,offline=offline,timeout=10)
            docs, links = primary['docs'], primary['leads']
            indexes, blocked = primary['indexes'], primary['blocked']
            warnings.extend(primary['unavailable'])
        except sqlite3.Error:
            warnings.append('Research index')
    elif catalogue:
        # Legacy CLI packets are separate from the public discovery workspace.
        docs, _ = curiosity.load_flagship_site(site, flagship.HOME)
    for term in dict.fromkeys([query, '']):
        packet = open_sources.gather(site, term, offline=offline)
        blocked.update(packet.get('blocked',[]))
        docs.extend(packet['docs'])
        links.extend(candidate_links(site,packet['leads']))
        warnings.extend(packet['unavailable'])
        if index_home is not None and not offline:
            try:
                source_index.supplement(index_home,site,packet)
            except sqlite3.Error:
                warnings.append('Research index')
            for name in ('Crossref','Europe PMC','DataCite'):
                indexes[name] = 'unavailable' if name in warnings else 'searched'
        if (offline or any(d.get('kind') in ('article','abstract','report') and 'wikipedia.org/' not in d['url'] for d in docs)
                or any(d['kind']=='paper' for d in links)
                or {'Crossref','Europe PMC'}.issubset(warnings)):
            break
    # Keep index hits first and never revive a withdrawn paper via a saved page link.
    docs.extend(excerpts)
    docs = [d for d in docs if d['url'].split('#')[0].casefold().rstrip('/') not in blocked]
    docs.sort(key=lambda d: d.get('kind')!='article')
    seen = blocked | {d['url'].casefold().rstrip('/') for d in docs}
    titles = {atlas.folded(d['title']) for d in docs}
    leads = []
    for row in links:
        key = row['url'].casefold().rstrip('/')
        title = atlas.folded(row['title'])
        if key not in seen and title not in titles:
            leads.append(row)
            seen.add(key)
            titles.add(title)
    return dict(docs=docs, leads=leads, unavailable=list(dict.fromkeys(warnings)),indexes=indexes)


def _open_packet(site, topic, offline, evidence, index_home=None):
    supplied = open_sources.supplied(site, evidence) if evidence else []
    record = ds.load(local=False).get(site,{}) if not offline or index_home is not None else {}
    excerpts = _site_excerpts(site,record) if index_home is not None else ()
    packet = _papers(site,topic,offline,index_home,catalogue=True,excerpts=excerpts)
    packet['docs'] = [*supplied, *packet['docs']]
    urls = {d['url'].casefold() for d in supplied}
    packet['leads'] = [lead for lead in packet['leads'] if lead['url'].casefold() not in urls]
    photos = {}
    if not offline:
        for photo in [*curiosity_v3.collect_photos(site, [], flagship.HOME),
                      *record.get('images', [])]:
            if (photo.get('license') and photo.get('credit') and
                    photo.get('thumbnail','').startswith('https://upload.wikimedia.org/wikipedia/commons/')):
                photos.setdefault(photo['url'], photo)
    return dict(packet, site=site, photos=list(photos.values()))


def candidate_links(name, rows):
    # A town, school or clinic may share the name. Require a research context for title-only hits.
    mention = atlas.paper_pattern(name)
    context = re.compile(r'arqueol|ancient|antiqu|prehisp|settlement|asentamiento|excava|temple|tomb|totenfeld|'
                         r'funera|ruin|architektur|megalith|monument|pyramid|piramide|empire|museo de sitio|'
                         r'radiocarbon|petroglyph|rock art|dolmen|menhir|tumulus|necropolis|heritage')
    for row in rows:
        title = atlas.folded(row.get('title',''))
        if mention.search(title) and (title==atlas.folded(name) or r.PAPER_CONTEXT.search(title) or context.search(title)):
            yield row


def check_location(packet,name,country):
    """For ambiguous area hits, keep unlocated material as links for human review."""
    if not country or len(name.split())!=1:
        return
    local = atlas.folded(country)
    qualifier = re.compile(r'(?i:\b'+re.escape(name)+r')\s*[(,–-]\s*([A-ZÀ-Þ][^\W\d_]{3,})')
    places = {atlas.folded(p) for d in packet['docs'] for p in qualifier.findall(d['title']+' '+d['body'])}
    if local not in places or len(places)<2:
        return
    supported = []
    for doc in packet['docs']:
        if atlas.site_pattern(country).search(atlas.folded(doc['title']+' '+doc['body'])):
            supported.append(doc)
        else:
            packet['leads'].append(dict(url=doc['url'],title=doc['title'],kind='check location',origin=doc.get('origin')))
    packet['docs'] = supported


def explore_lead(item, *, topic, offline, packet, send, index_home=None):
    """Keep unverified geographic evidence separate from similarly named sites."""
    site = item['site']
    candidate = 'references' in item
    kind = 'candidate' if candidate else 'sample'
    if packet is None:
        if send:
            raise ValueError('Preview the lead first')
        location = item['country'] or area_search.country_at(item['lat'],item['lon'])
        query = f"{location} archaeology {topic}".strip()
        fields = ('references','kind') if candidate else ('lab','samples')
        name = area_search.search_name(site) if candidate else site
        packet = dict(_papers(name,query,offline,index_home),
                      site=site,search_name=name,photos=[])
        if candidate:
            check_location(packet,name,location)
            if not offline:
                try:
                    docs,packet['photos'] = candidate_sources.collect(item)
                    packet['docs'].extend(docs)
                except source_index.ERRORS:
                    packet['unavailable'].append('Linked site records')
        packet[kind] = {k:item[k] for k in ('lead','country','lat','lon',*fields)}
    if packet[kind]['lead'] != item['lead']:
        raise ValueError('Preview the lead again')
    return _open_site(site,topic=topic,offline=offline,evidence=None,packet=packet,vision=False,send=send)


def write_card(site,report):
    """Draft only from verified observations or the map's own classification."""
    research = report['research'] = to_dataset(site,report)
    for claim in research:
        # Reader probes are search topics. Only the writer links physical features.
        claim.update(glyphs=[],part='')
    facts = [c for c in research if c['kind']=='observation']
    if not facts:
        facts = [dict(id='map',kind='observation',note=report['candidate']['kind'])]
    log_data = {'responses':[]}
    token = r.usage_log.set(log_data)
    started = time.monotonic()
    try:
        draft = describe.draft(site,claims=facts,send=True,link_features=True)
        report['description'] = draft['text'] or ''
        for claim in research:
            claim['glyphs'] = draft.get('links',{}).get(claim['id'],[])
            claim['part'] = draft.get('parts',{}).get(claim['id'],'')
    except Exception as error:
        log.warning('%s: could not draft a description (%s)',site,type(error).__name__)
        report['usage']['failed_calls'] += 1
    finally:
        r.usage_log.reset(token)
        usage = report['usage']
        usage['wallSeconds'] += round(time.monotonic()-started,3)
        responses = log_data.pop('responses')
        usage['responses'] += len(responses)
        usage['calls'] += len(responses)
        usage['reportedModels'] = sorted(set(usage['reportedModels']).union(filter(None,responses)))
        for key,value in log_data.items():
            report['tokens'][key] += value
        if responses and 'cost' not in log_data:
            report['tokens']['priced'] = False


def review_details(site,report):
    """Private result fields. Keep text selection separate from successful reader calls."""
    usage = report['usage']
    review = dict(processed=report['processedSources'],stop=report['stopReason'],
                  calls=usage['calls'],responses=usage.get('responses'),
                  reportedModels=usage.get('reportedModels',[]),tokens=report['tokens']['total_tokens'])
    citations = [{k:doc[k] for k in ('url','title','origin','credit','kind','locator','processed','sent') if k in doc}
                 for doc in report['sources']]
    return dict(review=review,citations=citations,findings=to_dataset(site,report,findings=True),
                research=report['research'] if 'research' in report else to_dataset(site,report),
                description=report.get('description',''))


def _open_site(site, *, topic, offline, evidence, packet, vision, send, index_home=None):
    if packet is None:
        packet = _open_packet(site, topic, offline, evidence, index_home)
    if packet['site'] != site:
        raise ValueError('Preview the chosen site again')
    vision = bool(vision and not offline and packet['photos'] and r.model_config('vision'))
    if send:
        r.model_summary(vision=vision, check=True)
    report = curiosity_v3.run(packet.get('search_name',site), docs=packet['docs'], packet_photos=packet['photos'], send=send,
                              vision=vision, questions=[topic] if topic else [])
    report['leads'] = packet['leads']
    report['unavailable'] = packet['unavailable']
    report['indexes'] = packet.get('indexes',{})
    report['question'] = topic
    docs = report['sourceDocuments']
    info = dict(site=site, wikipedia=None, sources=[d['url'] for d in docs], models=report['models'],
                citations=[dict(url=d['url'],title=d['title'],credit=d['credit'],locator=d['locator'],kind=d['kind'],origin=d.get('origin')) for d in docs],
                leads=packet['leads'], unavailable=packet['unavailable'], indexes=packet.get('indexes',{}),
                photos=packet['photos'] if 'candidate' in packet else packet['photos'][:VISION_LIMIT] if vision else [])
    if not send:
        calls = planned_calls(report, vision=vision) + (2 if 'candidate' in packet else 0)
        return dict(info, planned_calls=calls,packet=packet,
                    selected=report.get('processedSources',0))
    if not docs and not vision and 'candidate' not in packet:
        raise ValueError('No readable evidence for this site')
    if 'sample' in packet or 'candidate' in packet:
        kind = 'candidate' if 'candidate' in packet else 'sample'
        report[kind] = packet[kind]
        if kind=='candidate':
            write_card(site,report)
        kept = _keep(kind+'-'+packet[kind]['lead'], report)
        out = dict(claims_added=0, path=kept and str(kept), failed_calls=_calls(report)[1],
                   seconds=report['usage'].get('wallSeconds'),cost=report['tokens'].get('cost'))
    else:
        kept, out = _save_site(site, None, report, dataset=False)
    if not report['tokens']['priced']:
        out['cost'] = None
    return dict(info | out | review_details(site,report), report=kept and str(kept),
                visionLeads=report['visionLeads'],unassessed=report['usage'].get('unassessedPhotos',0))


def explore_site(name, *, send=False, dataset=False, vision=True, fetch=None, sites=None, confirmed_only=False,
                 topic='', sources='classic', evidence=None, packet=None, index_home=None):
    """Research one site with Curiosity v3. A dry run (send false) spends nothing and writes no research file;
    it may cache a free seed packet (Wikipedia and OpenAlex) when none exists yet. With confirmed_only a paid run
    of a site whose article would come from a search hit is skipped (returns {site, skipped}) before any call.
    Free and offline runs take a fixed packet for a known record. Classic mode can resolve new sites."""
    if sources != 'classic':
        if sources not in ('free', 'offline') or dataset:
            raise ValueError('Free and offline research write only to the private layer')
        if sources=='free' and index_home is None:
            index_home = source_index.HOME
        catalogue = known_sites() if sites is None else sites
        site = next((s['name'] for s in catalogue if atlas.folded(s['name'])==atlas.folded(name.strip())), None)
        if not site:
            raise ValueError('Choose an existing site or area record')
        return _open_site(site,topic=topic,offline=sources=='offline',evidence=evidence,packet=packet,
                          vision=vision,send=send,index_home=index_home)
    found = resolve(name, known_sites() if sites is None else sites, fetch=fetch)
    site = found['site']
    wiki = found['wikipedia']
    searched = not wiki
    if searched and send and confirmed_only:
        return dict(site=site, skipped=NO_ARTICLE)
    wiki = wiki or wikipedia_article(site, fetch)[0].replace(' ', '_')
    r.used.clear()   # which paper sources served this site, for its report
    # The cached seed packet must hold this article: a packet built from another article is rebuilt.
    differs = (flagship.packet_article(site) or '').replace(' ', '_') != wiki
    # A packet built from fallback papers is rebuilt (OpenAlex may be back); if that fails the cached one is used.
    if (differs or flagship.is_fallback(site)) and not flagship.prepare(site, slug=wiki) and differs:
        raise ValueError(f'{site}: the seed packet (Wikipedia article {wiki!r} and papers) could not be built; nothing was run or written')
    tavily = send and _has_tavily()
    vision = bool(vision and r.model_config('vision'))
    if send:
        flagship.check_pictures(site)   # free Commons licence check, so the run can attach reusable photos
    report = curiosity_v3.run(site, send=send, discover=send, tavily=tavily, vision=vision and send,
                              flagship_home=flagship.HOME, **({'questions': event_terms(topic)} if topic else {}))
    sources = [d.get('url') for d in report.get('sourceDocuments') or [] if isinstance(d, dict) and d.get('url')]
    if not send:
        return dict(site=site, wikipedia=wiki, searched=searched, sources=sources,
                    planned_calls=planned_calls(report, vision=vision))
    report['paperSources'] = dict(r.used)
    kept, out = _save_site(site, found['record'], report, dataset=dataset)
    return dict(out, wikipedia=wiki, sources=sources, report=kept and str(kept), papers=dict(r.used))


def _save_site(site, record, report, *, dataset):
    kept = _keep(site, report)
    try:
        curiosity_v3.db_import(site, report)
    except Exception as e:   # the private queue is optional; a paid run must always reach the merge
        log.warning('%s: private database import skipped: %s: %s', site, type(e).__name__, e)
    out = _write_site(site, record, report, dataset=dataset, write=True)
    return kept, out


def _calls(report):
    usage = report.get('usage') or {}
    return int(usage.get('calls') or 0), int(usage.get('failed_calls') or 0)


def _write_site(site, record, report, *, dataset, write=False):
    """Merge a site report's claims and images into the local layer, or the dataset; return a summary. write
    lets the description writer make one model call (a paid run); a replay never calls a model."""
    claims = to_dataset(site, report)
    doc = dict(site=site, claims=claims, images=to_images(report))
    if record and claims:
        doc['record'] = dict(record, summary=record['summary'] or _summary_from(site, claims, write=write))
    into = ds.DATA if dataset else ds.LOCAL
    counts = ds.merge_docs([doc], into=into, seeds=dataset)
    path = into / (ds.slug(site) + '.json')
    calls, failed = _calls(report)
    return dict(site=site, claims_added=counts['added'], calls=calls, failed_calls=failed,
                seconds=(report.get('usage') or {}).get('wallSeconds'),
                cost=(report.get('tokens') or {}).get('cost'), path=str(path) if path.exists() else None)


def replay_report(path, *, dataset=False, fetch=None):
    """Write a kept private site report (local/ai/curiosity_v3/*.report.json) into the local layer, or the
    dataset, without any model call: the way back when a paid run's merge did not happen."""
    try:
        report = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise ValueError(f'cannot read report {path}: {e}')
    if not isinstance(report, dict) or not isinstance(report.get('site'), str) or report.get('version') != 'curiosity_v3':
        raise ValueError(f'{path} is not a Curiosity v3 site report')
    if report.get('discoveryQueries') is not None:
        raise ValueError(f'{path} is a catastrophe report; replay supports site reports only')
    found = resolve(report['site'], known_sites(), fetch=fetch)
    return _write_site(found['site'], found['record'], report, dataset=dataset)


def add_pictures(only=(), *, dataset=False):
    """Check the Commons licences of each site's seed-packet photos (free, no model call) and merge the reusable
    ones into the local layer, or the dataset. Sites without a cached packet are left out. Returns one row per
    site: {site, checked, images}."""
    wanted = {ds.slug(n) for n in only}
    names = [s['name'] for s in known_sites() if not wanted or ds.slug(s['name']) in wanted]
    rows, docs = [], []
    for site in names:
        if not (flagship.HOME / f'{site}.json').exists():
            continue
        checked = flagship.check_pictures(site)
        photos = curiosity_v3.collect_photos(site, [], flagship.HOME)
        images = to_images(dict(merged=dict(photos=curiosity_v3.to_flagship_photos(photos))))
        rows.append(dict(site=site, checked=checked, images=len(images)))
        if images:
            docs.append(dict(site=site, claims=[], images=images))
    if docs:
        ds.merge_docs(docs, into=ds.DATA if dataset else ds.LOCAL, seeds=dataset)
    return rows


# Every site ---------------------------------------------------------------------------------------

STOP_AFTER = 3   # consecutive sites whose model calls all failed: the provider limit is reached


def _latest_report(site):
    found = sorted(REPORTS.glob(f'{ds.slug(site)}.*.report.json'))
    for path in reversed(found):
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
    return None


def done(site):
    """True when the site's latest kept report is a completed paid run whose model calls all succeeded. A partly
    failed run, or a report from before failed calls were counted, is run again; the merge dedupes reruns."""
    report = _latest_report(site)
    if not isinstance(report, dict) or report.get('mode') != 'send':
        return False
    usage = report.get('usage') or {}
    if 'failed_calls' not in usage:
        return False
    calls, failed = _calls(report)
    return calls > 0 and failed == 0


def explore_all(*, send=False, vision=True, force=False, limit=None, only=(), stop_after=STOP_AFTER,
                fetch=None, say=print):
    """Explore every catalogue and research site in turn, into the local layer only.

    A site already done (see done) is skipped unless force. limit counts the sites actually run. The run stops
    after stop_after consecutive sites whose model calls all failed. Returns the summary, which every run that
    listed a site, dry runs included, also writes to local/ai/curiosity_v3/batch-<UTC>.json."""
    sites = known_sites()
    chosen = sites
    if only:
        by_key = {atlas.folded(s['name']): s for s in sites}
        missing = [n for n in only if atlas.folded(n.strip()) not in by_key]
        if missing:
            raise ValueError('not in the catalogue or dataset: ' + ', '.join(missing))
        keys = list(dict.fromkeys(atlas.folded(n.strip()) for n in only))
        chosen = [by_key[k] for k in keys]
    started = datetime.now(timezone.utc)
    summary = dict(started=started.strftime('%Y-%m-%dT%H:%M:%SZ'), mode='send' if send else 'dry-run',
                   vision=vision, force=force, limit=limit, only=list(only), sites=[], stopped=None, resume=None)
    ran, streak = 0, []
    for row in chosen:
        name = row['name']
        if limit is not None and ran >= limit:
            break
        if send and not force and done(name):
            summary['sites'].append(dict(site=name, wikipedia=row.get('wikipedia') or '', status='skipped'))
            say(f'{name} | {row.get("wikipedia") or "?"} | skipped, already done (--force to run again)')
            continue
        ran += 1
        clock = time.monotonic()
        try:
            out = explore_site(name, send=send, dataset=False, vision=vision, fetch=fetch, sites=sites,
                               confirmed_only=True)
        except r.QuotaSpent as e:   # every later site would fail the same way: stop, and resume here next time
            summary['sites'].append(dict(site=name, wikipedia=row.get('wikipedia') or '', status='error',
                                         error=f'QuotaSpent: {e}', seconds=round(time.monotonic() - clock, 1)))
            summary['stopped'], summary['resume'] = 'quota', name
            say(f'{name} | stopped: {e}; nothing was written for this site, so the next run starts here')
            break
        except Exception as e:   # one broken site must not stop the others
            seconds = round(time.monotonic() - clock, 1)
            summary['sites'].append(dict(site=name, wikipedia=row.get('wikipedia') or '', status='error',
                                         error=f'{type(e).__name__}: {e}', seconds=seconds))
            say(f'{name} | {row.get("wikipedia") or "?"} | error: {e} | {seconds} s')
            continue
        seconds = round(time.monotonic() - clock, 1)
        if not send:
            title = out['wikipedia'] + (' (search hit, check it)' if out.get('searched') else '')
            summary['sites'].append(dict(site=out['site'], wikipedia=out['wikipedia'], searched=out['searched'],
                                         sources=len(out['sources']), status='dry-run'))
            say(f"{out['site']} → {title} → {len(out['sources'])} sources")
            continue
        if out.get('skipped'):
            ran -= 1
            summary['sites'].append(dict(site=out['site'], wikipedia='', status='skipped', reason=out['skipped']))
            say(f"{out['site']} | ? | skipped: {out['skipped']}")
            continue
        calls, failed = out['calls'], out['failed_calls']
        summary['sites'].append(dict(site=out['site'], wikipedia=out['wikipedia'], status='done',
                                     claims_added=out['claims_added'], calls=calls, failed_calls=failed,
                                     seconds=seconds, report=out['report'], papers=out.get('papers') or {}))
        stand_ins = {k: v for k, v in (out.get('papers') or {}).items() if k != 'openalex'}
        via = ' | papers via ' + ', '.join(f'{k} {v}' for k, v in stand_ins.items()) if stand_ins else ''
        say(f"{out['site']} | {out['wikipedia']} | {out['claims_added']} claims added | {failed} failed calls | "
            f"{seconds} s{via}")
        if calls and failed == calls:
            streak.append(out['site'])
            if len(streak) >= stop_after:
                summary['stopped'], summary['resume'] = 'provider limit', streak[0]
                break
        elif calls:
            streak = []
    summary['finished'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    if summary['sites']:
        path = REPORTS / f"batch-{started.strftime('%Y%m%dT%H%M%SZ')}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        summary['path'] = str(path)
    return summary


# Catastrophes -----------------------------------------------------------------------------------

EVENT_SIDES = ('', 'evidence', 'criticism', 'alternative explanation', 'independent researcher')
EVENT_KEYS = ('id', 'title', 'bp', 'scope', 'glyph', 'summary', 'source')
# Words in a new event's title and summary that pick its timeline glyph (web/event-glyphs.js).
EVENT_GLYPHS = (('comet', r'impact|comet|meteor\w*|asteroid|airburst|bolide'),
                ('eruption', r'erupt\w*|volcan\w*|caldera|tephra'),
                ('wave', r'tsunami|flood\w*|landslide|slide'),
                ('melt', r'melt\w*|sea[- ]level|deglacia\w*'),
                ('cold', r'cool\w*|cold|glacia\w*|stadial|winter'))
DATE_FIELD = {'date', 'dates', 'time', 'age', 'eruption', 'occurred', 'start', 'period', 'when'}
# A number, or the first (older) number of a range such as "12,900-11,700".
_NUM = r'(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?:\s*(?:–|—|-|to)\s*\d[\d,.]*)?'
DATE_PATTERNS = (
    (re.compile(_NUM + r'\s*(?:million\s+years|Ma|Mya|Myr)\b', re.I), lambda n: n * 1000000),
    (re.compile(_NUM + r'\s*(?:ka|kya|ky|thousand\s+years)\b', re.I), lambda n: n * 1000),
    (re.compile(_NUM + r'\s*(?:(?:cal(?:ibrated)?\.?\s*)?(?:years?|yrs?)\s*)?(?:cal\.?\s*)?'
                r'(?:BP|B\.P\.|before\s+present|ago)\b', re.I), lambda n: n),
    (re.compile(_NUM + r'\s*(?:BCE|BC|B\.C\.)', re.I), lambda n: n + 1950),
    (re.compile(r'(?:\bAD|\bCE)\s*' + _NUM + r'|' + _NUM + r'\s*(?:AD|CE)\b'), lambda n: max(0, 1950 - n)),
)


def event_terms(topic):
    """Discovery terms for every side of a question: the topic, its evidence, criticism, alternatives and
    independent proponents."""
    topic = ' '.join(str(topic or '').split())
    return [t for t in (' '.join(filter(None, (topic, side))) for side in EVENT_SIDES) if t]


def match_event(name, events):
    """The event whose folded title or id equals the name, else the one event whose title starts with it
    (a title such as "Storegga tsunami" is found by "storegga"). Several prefix matches refuse."""
    key = atlas.folded(str(name or ''))
    if not key:
        return None
    for e in events:
        if atlas.folded(e['title']) == key or e['id'] == ds.slug(name):
            return e
    near = [e for e in events if atlas.folded(e['title']).startswith(key + ' ')]
    if len(near) > 1:
        raise ValueError(f'{name!r} matches several events ({", ".join(e["title"] for e in near)}); give the full title')
    return near[0] if near else None


def resolve_event(name, events, *, fetch=None):
    """Match a typed name to a known event and find the Wikipedia article that names the research subject.

    Returns {event, subject, wikipedia}; event is None for a catastrophe not yet in the timeline.
    """
    name = ' '.join(str(name or '').split())
    if not name:
        raise ValueError('give an event name')
    fetch = fetch or flagship.fetch
    event = match_event(name, events)
    wiki = _wiki_slug(event['source']) if event else None
    if wiki:
        title = wiki.replace('_', ' ')
    else:
        title = wikipedia_article(name, fetch)[0]
        wiki = title.replace(' ', '_')
    if event is None:
        event = match_event(title, events) or next(
            (e for e in events if atlas.folded(_wiki_slug(e['source']) or '') == atlas.folded(wiki)), None)
    if '/' in title or '\\' in title or title.startswith('.'):
        raise ValueError(f'cannot use {title!r} as a research subject')
    return dict(event=event, subject=title, wikipedia=wiki)


def date_bp(text):
    """Years BP of the first date written in a piece of wikitext, or None."""
    text = re.sub(r'<ref[^>/]*/>|<ref[^>]*>.*?</ref>|<[^>]+>', ' ', str(text or ''), flags=re.S)
    text = ' '.join(re.sub(r'[\[\]{}|]|&nbsp;', ' ', text).split())
    found = []
    for pattern, to_bp in DATE_PATTERNS:
        m = pattern.search(text)
        if m:
            number = float(next(g for g in m.groups() if g).replace(',', ''))
            found.append((m.start(), int(round(to_bp(number)))))
    if found:
        return min(found)[1]
    year = re.search(r'\b(1\d{3}|20[0-2]\d)\b', text)   # a bare year in an event infobox is CE
    return max(0, 1950 - int(year.group(1))) if year else None


def infobox_bp(title, fetch):
    """Years BP from the first date field of the article's infobox, or None."""
    data = _get(fetch, WIKI_API, action='parse', page=title, prop='wikitext', section=0, redirects=1)
    wikitext = (data.get('parse') or {}).get('wikitext') or ''
    if isinstance(wikitext, dict):
        wikitext = wikitext.get('*') or ''
    for m in re.finditer(r'^\s*\|\s*([A-Za-z][\w ]*?)\s*=\s*(.+)$', wikitext, re.M):
        if DATE_FIELD & set(re.split(r'[_\s]+', m.group(1).casefold())):
            bp = date_bp(m.group(2))
            if bp is not None:
                return bp
    return None


def wikipedia_intro(title, fetch):
    """The first sentences of an article as plain text, cut to the summary limit."""
    data = _get(fetch, WIKI_API, action='query', prop='extracts', exintro=1, explaintext=1, exsentences=2,
                redirects=1, titles=title)
    pages = (data.get('query') or {}).get('pages') or []
    text = ' '.join(str((pages[0] if pages else {}).get('extract') or '').split())
    return text if len(text) <= ds.SUMMARY_MAX else text[:ds.SUMMARY_MAX].rsplit(' ', 1)[0]


def new_event_bp(report, infobox):
    """Years BP for a new event: the median of the researcher's phase claims, else the infobox date.
    Project stored calendar phases onto the 1950 axis and retain source BP ages."""
    middles = []
    for item in report.get('accepted') or []:
        if not isinstance(item, dict) or item.get('flagshipValid') is not True or item.get('kind') != 'phase':
            continue
        young, old = item.get('young'), item.get('old')
        if type(young) is int and type(old) is int and 0 <= young <= old:
            middles.append(sum(eras.earth_bounds(item)) / 2)
    return int(round(statistics.median(middles))) if middles else infobox


def to_event_claims(event_id, report):
    """Accepted claims with a topic and a stance as event claims. Every stance is kept: a claim is dropped only
    when it fails the quote and source checks."""
    docs = report.get('sourceDocuments') or []
    claims, seen = [], set()
    for item in report.get('accepted') or []:
        if not isinstance(item, dict) or item.get('flagshipValid') is not True:
            continue
        i = item.get('doc')
        if type(i) is not int or not 0 <= i < len(docs) or not isinstance(docs[i], dict):
            continue
        src = docs[i]
        url = str(src.get('url') or '')
        note = ' '.join(str(item.get('note') or '').split())
        c = dict(id=ds.claim_id(event_id, url, note), topic=item.get('topic'), stance=item.get('stance'), note=note,
                 quote=ds.trim_quote(item.get('quote')), author='researcher',
                 source=ds.source_of(url, src.get('title'), src.get('credit'),
                                     item.get('sourceClass') or src.get('sourceClass')))
        if ds.validate_event_claim(c) is None and c['id'] not in seen:
            seen.add(c['id'])
            claims.append(c)
    return claims


def _event_glyph(text):
    for glyph, pattern in EVENT_GLYPHS:
        if re.search(r'\b(?:' + pattern + r')\b', text, re.I):
            return glyph
    return 'event'


def _event_scope(claims):
    """global when a supporting extent claim calls it so; otherwise regional (edit by hand if wrong)."""
    wide = re.compile(r'\b(?:global\w*|worldwide|world-wide|hemispher\w*|planet\w*)\b', re.I)
    return 'global' if any(c['topic'] == 'extent' and c['stance'] == 'supports' and wide.search(c['note'])
                           for c in claims) else 'regional'


def merge_event(event, claims, *, path, seeds):
    """Add new claims to the event in an events file (adding the event when absent); returns the number added."""
    path = Path(path)
    try:
        doc = ds.read(path) if path.exists() else dict(events=[])
    except (OSError, ValueError) as e:
        raise ValueError(f'{path.name}: cannot read existing file: {e}')
    rows = doc.get('events') if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        raise ValueError(f'{path.name}: events must be a list')
    entry = next((e for e in rows if isinstance(e, dict) and e.get('id') == event['id']), None)
    if entry is None:
        entry = dict({k: event[k] for k in EVENT_KEYS}, claims=[])
        rows.append(entry)
    if not isinstance(entry.get('claims', []), list):
        raise ValueError(f"{path.name}: claims of {event['id']} must be a list")
    held = {c.get('id') for c in entry.get('claims', []) if isinstance(c, dict)}
    fresh = [c for c in claims if c['id'] not in held]
    if not fresh:
        return 0
    entry['claims'] = list(entry.get('claims', [])) + fresh
    problem = ds.validate_event(entry)
    if problem:
        raise ValueError(f"{event['id']}: {problem}")
    rows.sort(key=lambda e: -e['bp'] if isinstance(e, dict) and type(e.get('bp')) is int else 0)
    ds.write(path, doc)
    if seeds:
        ds.refresh_seeds([path])
    return len(fresh)


def explore_event(name, *, topic='', send=False, dataset=False, fetch=None):
    """Research a catastrophe from every side with Curiosity v3 and add claims with topic and stance to it.

    A name matching a timeline event adds claims to that event. Any other name becomes a new event dated by the
    researcher's phase claims or the Wikipedia infobox; it is refused unless the date is within 0 to BP_MAX years BP.
    A dry run (send false) spends nothing and writes no research file; it may cache a free seed packet.
    """
    fetch = fetch or flagship.fetch
    found = resolve_event(name, ds.load_events(local=True), fetch=fetch)
    event, subject, wiki = found['event'], found['subject'], found['wikipedia']
    infobox = None
    if event is None:
        infobox = infobox_bp(subject, fetch)
        if infobox is not None and not 0 <= infobox <= ds.BP_MAX:
            raise ValueError(f'{subject!r} dates to about {infobox} BP, outside the timeline '
                             f'(0 to {ds.BP_MAX} BP); no event created')
    differs = (flagship.packet_article(subject) or '').replace(' ', '_') != wiki
    if (differs or flagship.is_fallback(subject)) and not flagship.prepare(subject, slug=wiki) and differs:
        raise ValueError(f'{subject}: the Wikipedia article {wiki!r} could not be fetched; nothing was run or written')
    terms = event_terms(topic)
    report = curiosity_v3.run(subject, send=send, discover=send, tavily=send and _has_tavily(), vision=False,
                              flagship_home=flagship.HOME, terms=terms, event=True)
    sources = [d.get('url') for d in report.get('sourceDocuments') or [] if isinstance(d, dict) and d.get('url')]
    title = event['title'] if event else subject
    if not send:
        return dict(site=title, event=event['id'] if event else None, new=event is None,
                    bp=event['bp'] if event else infobox, wikipedia=wiki, terms=terms, sources=sources,
                    planned_calls=planned_calls(report, vision=False))
    kept = _keep(subject, report)
    event_id = event['id'] if event else ds.slug(subject)
    claims = to_event_claims(event_id, report)
    new = event is None
    if new:
        bp = new_event_bp(report, infobox)
        if bp is None or not 0 <= bp <= ds.BP_MAX:
            raise ValueError(f'{subject!r}: no date within 0 to {ds.BP_MAX} BP from phase claims or the '
                             f'Wikipedia infobox; no event created ('
                             + (f'report kept at {kept})' if kept else
                                'the report could not be saved anywhere, so its claims were lost)'))
        summary = _event_summary(subject, claims) or wikipedia_intro(subject, fetch) or \
            ' '.join(c['note'] for c in claims[:2])
        event = dict(id=event_id, title=subject, bp=bp, scope=_event_scope(claims),
                     glyph=_event_glyph(subject + ' ' + summary), summary=summary, source=flagship.wiki(wiki))
    path = ds.EVENTS if dataset else ds.LOCAL / ds.EVENTS.name
    added = merge_event(event, claims, path=path, seeds=dataset) if claims else 0
    stances = {}
    for c in claims:
        stances[c['stance']] = stances.get(c['stance'], 0) + 1
    return dict(site=title, event=event_id, new=new, claims_added=added, stances=stances, sources=sources,
                seconds=(report.get('usage') or {}).get('wallSeconds'),
                cost=(report.get('tokens') or {}).get('cost'), path=str(path) if path.exists() else None,
                report=kept and str(kept))


def _event_summary(subject, claims):
    """A new catastrophe's description: the change itself, drafted from its claims by the writer
    (paleoscope/describe.py); None when the draft fails, so the Wikipedia intro stands in."""
    try:
        return describe.draft(subject, claims=claims, send=True, kind='event')['text']
    except Exception as e:   # the claims are paid for; a failed description must not lose them
        log.warning('%s: description not drafted: %s: %s', subject, type(e).__name__, e)
        return None


def _print_event(out, send):
    if not send:
        print(f"{out['site']}: dry run, no paid calls, no research files written")
        if out['new']:
            when = f"about {out['bp']} BP from the Wikipedia infobox" if out['bp'] is not None else \
                'date unknown; a send run is refused unless phase claims date it'
            print(f'event: new, {when}')
        else:
            print(f"event: {out['event']} ({out['bp']} BP)")
        print(f"wikipedia: {out['wikipedia']}")
        print('searches on --send: ' + '; '.join(out['terms']))
        print(f"sources: {len(out['sources'])}")
        for url in out['sources']:
            print('  ' + url)
        print(f"planned model calls: {out['planned_calls']}")
        print('Run again with --send to research and write the results.')
        return
    cost = out['cost']
    sides = ', '.join(f'{n} {s}' for s, n in sorted(out['stances'].items())) or 'none'
    print(f"{out['site']}: {out['claims_added']} claims added ({sides}) from {len(out['sources'])} sources "
          f"in {out['seconds']} s, reported cost {'unknown' if cost is None else f'${cost:.4f}'}")
    print(f"written: {out['path'] or 'nothing new'}")
    print(f"private report: {out['report'] or 'not saved anywhere; its claims were lost (see the warning above)'}")


def _print_site(out, send):
    for role,model in out.get('models',{}).items():
        print(f"{role}: {model['model']} at {model['host']}")
    for result in out.get('visionLeads',[]):
        print('Unverified photo lead',result['image'],*result['visible'])
    if out.get('unassessed'):
        print('Photos skipped',out['unassessed'])
    for lead in out.get('leads',[]):
        print(f"{lead['kind']} lead: {lead['title']} {lead['url']}")
    if out.get('unavailable'):
        print('Unavailable: '+', '.join(out['unavailable']))
    if not send:
        print(f"{out['site']}: dry run, no paid calls, no research files written")
        if 'models' not in out:
            print(f"wikipedia: {out['wikipedia'] or 'none'}" + (' (search hit, check it)' if out.get('searched') else ''))
        print(f"sources: {len(out['sources'])}")
        for url in out['sources']:
            print('  ' + url)
        print(f"planned model calls: {out['planned_calls']}")
        print('Run again with --send to research and write the results.')
        return
    cost = out['cost']
    print(f"{out['site']}: {out['claims_added']} claims added from {len(out['sources'])} sources "
          f"in {out['seconds']} s, reported cost {'unknown' if cost is None else f'${cost:.4f}'}")
    print(f"model calls: {out['calls']}, {out['failed_calls']} of {out['calls']} model calls failed")
    print(f"written: {out['path'] or 'nothing new'}")
    print(f"private report: {out['report'] or 'not saved anywhere; its claims were lost (see the warning above)'}")


def main(argv=None):
    parser = argparse.ArgumentParser(description='Explore a site or catastrophe with Curiosity v3 and write dataset claims.')
    parser.add_argument('name', nargs='?', help='Any site name; unknown names are looked up on Wikipedia')
    parser.add_argument('--sources', choices=('free','offline','classic'), help='Single site discovery mode')
    parser.add_argument('--evidence',type=Path,help='Attributed JSON excerpts for free or offline research')
    parser.add_argument('--event', metavar='NAME', help='Research a catastrophe instead of a site')
    parser.add_argument('--topic', default='',
                        help='With a site name or --event: a question to search from every side, e.g. impact')
    parser.add_argument('--all', action='store_true',
                        help='Every catalogue and research site in turn, into the local layer only')
    parser.add_argument('--from-report', metavar='PATH',
                        help='Write a kept private site report into the local layer (or --dataset); no model call')
    parser.add_argument('--pictures', action='store_true',
                        help='Check the Commons licences of every site\'s photos (free) and add the reusable ones')
    parser.add_argument('--send', action='store_true', help='Make the paid model calls and write results')
    parser.add_argument('--dataset', action='store_true',
                        help='Write to data/research (data/events.json with --event) instead of local/research')
    parser.add_argument('--no-vision', action='store_true', help='Skip the image inspection calls')
    parser.add_argument('--force', action='store_true', help='With --all: run sites already done again')
    parser.add_argument('--limit', type=int, metavar='N', help='With --all: run at most N sites')
    parser.add_argument('--only', nargs='+', metavar='NAME', default=[], help='With --all: only these sites')
    parser.add_argument('--stop-after', type=int, default=STOP_AFTER, metavar='N',
                        help=f'With --all: stop after N consecutive sites whose model calls all failed (default {STOP_AFTER})')
    args = parser.parse_args(argv)
    modes = [m for m in ('name', 'event', 'all', 'from_report', 'pictures') if getattr(args, m)]
    if len(modes) != 1:
        parser.error('give one of: a site name, --event NAME, --all, --from-report PATH or --pictures')
    if (args.sources or args.evidence) and not args.name:
        parser.error('--sources and --evidence need a single site')
    if args.evidence and args.sources=='classic':
        parser.error('--evidence requires free or offline mode')
    if args.pictures:
        if args.send or args.force or args.limit is not None or args.stop_after != STOP_AFTER:
            parser.error('--pictures makes no model call; it takes only --only and --dataset')
        rows = add_pictures(args.only, dataset=args.dataset)
        print(f"{len(rows)} sites; {sum(r['checked'] for r in rows)} photo licences checked; "
              f"{sum(1 for r in rows if r['images'])} sites have reusable photos "
              f"({sum(r['images'] for r in rows)} in all), added to the {'dataset' if args.dataset else 'local layer'}")
        return
    if args.topic and not (args.event or args.name):
        parser.error('--topic needs a site name or --event')
    if (args.force or args.limit is not None or args.only or args.stop_after != STOP_AFTER) and not args.all:
        parser.error('--force, --limit, --only and --stop-after need --all')
    if args.all and args.dataset:
        parser.error('--all writes to the local layer only; review it, then merge it into the dataset')
    if args.from_report and args.send:
        parser.error('--from-report makes no model call; leave out --send')
    if args.limit is not None and args.limit < 1 or args.stop_after < 1:
        parser.error('--limit and --stop-after must be at least 1')
    try:
        if args.all:
            summary = explore_all(send=args.send, vision=not args.no_vision, force=args.force, limit=args.limit,
                                  only=args.only, stop_after=args.stop_after)
        elif args.from_report:
            out = replay_report(args.from_report, dataset=args.dataset)
        elif args.event:
            out = explore_event(args.event, topic=args.topic, send=args.send, dataset=args.dataset)
        else:
            out = explore_site(args.name, send=args.send, dataset=args.dataset, vision=not args.no_vision,
                               topic=args.topic, evidence=args.evidence,
                               sources=args.sources or ('offline' if args.evidence else
                                       'free' if r.setting('PALEOSCOPE_TEXT_MODEL') else 'classic'))
    except r.QuotaSpent as e:
        sys.exit(f'explore: stopped: {e}. Run the same command again after the reset; nothing was spent or written for this run.')
    except ValueError as e:
        sys.exit(f'explore: {e}')
    if args.all:
        rows = summary['sites']
        if not args.send:
            print(f'{len(rows)} sites listed; dry run, no paid calls. Check each article, then run with --send.')
        else:
            count = {k: sum(1 for r in rows if r['status'] == k) for k in ('done', 'skipped', 'error')}
            print(f"{count['done']} sites run, {count['skipped'] - sum(1 for r in rows if r.get('reason'))} skipped as done, {count['error']} errors; "
                  f"{sum(r.get('claims_added') or 0 for r in rows)} claims added to the local layer")
            noart = [r['site'] for r in rows if r.get('reason') == NO_ARTICLE]
            if noart:
                print(f'{len(noart)} skipped: {NO_ARTICLE}: ' + ', '.join(noart))
            partly = [r['site'] for r in rows if r['status'] == 'done' and 0 < (r.get('failed_calls') or 0) < (r.get('calls') or 0)]
            if partly:
                print('partly failed: ' + ', '.join(partly) + ' (run again later; finished sites are skipped)')
            stand = [r['site'] for r in rows if any(k != 'openalex' for k in (r.get('papers') or {}))]
            if stand:
                print('papers from fallback sources while OpenAlex was spent: ' + ', '.join(stand)
                      + ' (to top them up later: --all --send --force --only NAME ...)')
        if summary.get('path'):
            print(f"summary: {summary['path']}")
        if summary['stopped'] == 'quota':
            sys.exit(f"explore: stopped at {summary['resume']}: {summary['sites'][-1]['error'].split(': ',1)[-1]}. "
                     'Run the same command again after the reset: sites already done are skipped.')
        if summary['stopped']:
            sys.exit(f"explore: stopped after {args.stop_after} sites in a row had every model call fail "
                     f"(provider limit reached?). Resume later from {summary['resume']} with the same command: "
                     'sites already done are skipped.')
        return
    if args.from_report:
        print(f"{out['site']}: {out['claims_added']} claims added from the kept report")
        print(f"written: {out['path'] or 'nothing new'}")
        return
    if args.event:
        _print_event(out, args.send)
        return
    _print_site(out, args.send)
    if args.send and out['calls'] and out['failed_calls'] == out['calls']:
        sys.exit(f"explore: all {out['calls']} model calls failed ({out['failed_calls']} of {out['calls']} model calls "
                 'failed): check the provider key and limits; nothing new came from the model')


if __name__ == '__main__':
    main()
