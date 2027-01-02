"""The open research dataset: JSON files per site, plus a private local layer."""
import hashlib, json, logging, re, sqlite3, sys, tempfile, unicodedata
from pathlib import Path
from urllib.parse import unquote
from . import atlas, description_rules, eras

log = logging.getLogger('paleoscope.dataset')

DATA = atlas.BASE / 'data/research'
LOCAL = atlas.BASE / 'local/research'
EVENTS = atlas.BASE / 'data/events.json'
SEEDS = atlas.BASE / 'public-seeds.json'

KINDS = ('observation', 'interpretation', 'phase')
AUTHORS = ('researcher', 'person')
CLASSES = ('curated', 'independent')
QUOTE_MAX = 300

# Place values that name a research theme, not a monument. Regional ones (a region, a period, an institution)
# are data: 'thematic_places' for a site or its country in data/topics.json.
THEMATIC_PLACES = {
    'archaeology', 'architecture', 'artifacts', 'chronology',
    'church', 'churches', 'cistern', 'cisterns', 'construction', 'culture', 'dating',
    'drill core', 'environment', 'excavation', 'features', 'finds', 'geology',
    'geomorphology', 'history', 'host rock', 'landscape', 'local archives', 'masonry',
    'materials', 'monuments', 'passages', 'reports and local archives',
    'research', 'settlement', 'shafts', 'shafts and ventilation', 'stone', 'stratigraphy',
    'survey', 'tunnels', 'tunnels and passages', 'underground', 'underground passages',
    'unexcavated extent', 'university', 'ventilation', 'water', 'water management',
}


def _thematic_place(value, site=None, country=None):
    key = atlas.folded(str(value or ''))
    if key in THEMATIC_PLACES:
        return True
    extra = atlas.research_terms(site, country).get('thematic_places') if site else None
    return key in {atlas.folded(t) for t in extra or [] if isinstance(t, str)}


def slug(name):
    text = unicodedata.normalize('NFKD', str(name).casefold())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-')


def claim_id(site, url, note):
    norm = ' '.join(str(note).casefold().split()).rstrip('.')
    return slug(site) + '-' + hashlib.sha256((url + '\n' + norm).encode()).hexdigest()[:8]


NAME_MAX = 120


def validate_site_name(name):
    """Return the problem with a site name as text, or None. Names reach file names and the page, so
    markup, path characters, control characters and a leading dot are refused."""
    if not isinstance(name, str) or not name.strip():
        return 'site must be a name'
    if len(name) > NAME_MAX:
        return f'site name is longer than {NAME_MAX} characters'
    if re.search(r'[<>/\\\x00-\x1f\x7f]', name) or name.strip().startswith('.'):
        return f'site name {name!r} has a character that is not allowed (<, >, /, \\, a control character or a leading dot)'
    return None


def validate_claim(c):
    """Return the first problem with a claim as text, or None."""
    if not isinstance(c, dict):
        return 'claim is not an object'
    for key in ('id', 'note', 'place', 'part'):
        if not isinstance(c.get(key), str):
            return f'{key} must be text'
    if not c['id'] or not c['note'].strip():
        return 'id and note must not be empty'
    if c.get('kind') not in KINDS:
        return f"unknown kind {c.get('kind')!r}"
    glyphs = c.get('glyphs')
    if not isinstance(glyphs, list) or not all(isinstance(g, str) for g in glyphs):
        return 'glyphs must be a list of text'
    unknown = next((g for g in glyphs if g not in atlas.GLYPHS), None)
    if unknown is not None:
        return f'unknown glyph {unknown!r}'
    for key in ('young', 'old'):
        if type(c.get(key)) is not int:
            return f'{key} must be an integer'
    quote = c.get('quote', '')   # a person's own claim may have no quote at all
    if not isinstance(quote, str):
        return 'quote must be text'
    if len(quote) > QUOTE_MAX:
        return f'quote is longer than {QUOTE_MAX} characters'
    if c.get('author') not in AUTHORS:
        return f"unknown author {c.get('author')!r}"
    if c['author'] == 'researcher' and not quote.strip():
        return 'researcher claim needs a quote'
    src = c.get('source')
    if not isinstance(src, dict):
        return 'source must be an object'
    url = src.get('url')
    if not isinstance(url, str) or not url.startswith('https://') or len(url) <= 8:
        return 'source.url must be an https URL'
    for key in ('title', 'credit'):
        if not isinstance(src.get(key), str):
            return f'source.{key} must be text'
    if src.get('class') not in CLASSES:
        return f"unknown source.class {src.get('class')!r}"
    return None


IMAGE_KEYS = ('url', 'thumbnail', 'credit', 'license', 'author', 'place', 'label', 'caption', 'kind', 'frame')
URL_MAX = 2000
SUMMARY_MAX = 600


THUMBNAIL_HOST = 'https://upload.wikimedia.org/'


# A Commons file page, the original and resized previews all name the same photo.
_COMMONS_PHOTO = re.compile(
    r'https://(?:commons\.wikimedia\.org/wiki/File:|upload\.wikimedia\.org/wikipedia/commons/(?:thumb/)?[a-f0-9]/[a-f0-9]{2}/)'
    r'([^/?#]+\.(?:jpe?g|png|gif|webp|tiff?))(?=[/?#]|$)', re.I)


def _image_keys(image):
    # Keep full citations for separate survey pages, figures and video timestamps.
    keys = {image['url']}
    for url in (image['url'], image.get('thumbnail', '')):
        match = _COMMONS_PHOTO.match(url) if isinstance(url, str) else None
        if match:
            name = unicodedata.normalize('NFC', unquote(match[1])).replace(' ', '_')
            keys.add('commons:' + name)
    return keys


def new_images(images, existing=()):
    """Keep the first row for a photo within one site."""
    seen = set()
    for row in existing:
        if isinstance(row, dict) and isinstance(row.get('url'), str):
            seen.update(_image_keys(row))
    fresh = []
    for row in images:
        keys = _image_keys(row)
        if seen.isdisjoint(keys):
            fresh.append(row)
            seen.update(keys)
    return fresh


def validate_image(i):
    """Return the first problem with an image row as text, or None."""
    if not isinstance(i, dict):
        return 'image is not an object'
    extra = sorted(set(i) - set(IMAGE_KEYS))
    if extra:
        return f'image has unknown key {extra[0]!r}'
    for key in ('url', 'thumbnail'):
        if key in i or key == 'url':
            v = i.get(key)
            if not isinstance(v, str) or not v.startswith('https://') or len(v) <= 8 or len(v) > URL_MAX:
                return f'image {key} must be an https URL'
    # The atlas CSP admits images only from upload.wikimedia.org, so any other thumbnail host would never load.
    if 'thumbnail' in i and not i['thumbnail'].startswith(THUMBNAIL_HOST):
        return f'image thumbnail must start with {THUMBNAIL_HOST}'
    for key, v in i.items():
        if key not in ('url', 'thumbnail') and (not isinstance(v, str) or len(v) > QUOTE_MAX):
            return f'image {key} must be text of at most {QUOTE_MAX} characters'
    # Readers see the label and caption; a file name such as 'Site 101.jpg' tells them nothing.
    for key in ('label', 'caption'):
        if re.search(r'\.(jpe?g|png|gif|tiff?|webp|svg)$', i.get(key, ''), re.I):
            return f'image {key} must describe the picture, not repeat its file name'
    return None


def validate_record(r):
    """Return the first problem with a site record as text, or None."""
    if not isinstance(r, dict):
        return 'record is not an object'
    for key in ('country', 'summary', 'wikipedia'):
        if key in r and not isinstance(r[key], str):
            return f'record {key} must be text'
    if len(r.get('summary', '')) > SUMMARY_MAX:
        return f'record summary is longer than {SUMMARY_MAX} characters'
    for key, limit in (('lat', 90), ('lon', 180)):
        v = r.get(key)
        if type(v) not in (int, float) or v != v or not -limit <= v <= limit:
            return f'record {key} must be a number within {-limit}..{limit}'
    if 'area' in r and not isinstance(r['area'], bool):
        return 'record area must be true or false'
    return None


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, doc):
    path = Path(path)
    doc = dict(doc)
    if 'claims' in doc:
        doc['claims'] = sorted(doc['claims'], key=lambda c: c['id'])
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    temp.replace(path)


def _read_dir(directory):
    """Yield (path, document) for each readable file; bad files are logged and skipped."""
    for path in sorted(Path(directory).glob('*.json')):
        if path.name == EVENTS.name:   # the local events file shares this directory
            continue
        try:
            doc = read(path)
            if not isinstance(doc, dict):
                raise ValueError('missing site name')
            problem = validate_site_name(doc.get('site'))
            if problem:
                raise ValueError(problem)
        except (OSError, ValueError) as e:
            log.warning('%s: skipped file: %s', path, e)
            continue
        claims = []
        seen = set()
        rows = doc.get('claims')
        if rows is None:
            rows = []
        elif not isinstance(rows, list):
            log.warning('%s: skipped claims: claims must be a list', path)
            rows = []
        for c in rows:
            problem = validate_claim(c)
            if problem is None and c['id'] in seen:
                problem = 'duplicate id'
            if problem:
                log.warning('%s: skipped claim %s: %s', path, c.get('id') if isinstance(c, dict) else '?', problem)
                continue
            seen.add(c['id'])
            claims.append(c if 'quote' in c else dict(c, quote=''))
        out = dict(doc, claims=claims)
        if doc.get('record') is None:
            out.pop('record', None)
        else:
            problem = validate_record(doc['record'])
            if problem:
                log.warning('%s: skipped record: %s', path, problem)
                del out['record']
        images = doc.get('images') or []
        if not isinstance(images, list):
            log.warning('%s: skipped images: not a list', path)
            images = []
        good = []
        for i in images:
            problem = validate_image(i)
            if problem:
                log.warning('%s: skipped image: %s', path, problem)
            else:
                good.append(i)
        out['images'] = new_images(good)
        yield path, out


def load(*, local):
    """Site name -> merged document from DATA, and LOCAL too when local is true."""
    docs, origin = {}, {}
    for path, doc in _read_dir(DATA):
        name = doc['site']
        first = docs.get(name)
        if first is None:
            docs[name], origin[name] = doc, path
            continue
        # Two files for one site: keep both sets of claims, the first file's text and record win.
        log.warning('%s: site %r is also in %s; claims merged', path, name, origin[name].name)
        ids = {c['id'] for c in first['claims']}
        first['claims'] += [c for c in doc['claims'] if c['id'] not in ids]
        first['images'] += new_images(doc['images'], first['images'])
        if not first.get('record') and doc.get('record'):
            first['record'] = doc['record']
    if not local:
        return docs
    for _, extra in _read_dir(LOCAL):
        name = extra['site']
        doc = docs.get(name)
        if doc is None:
            docs[name] = dict(extra, claims=[dict(c, local=True) for c in extra['claims']])
            continue
        by_id = {c['id']: c for c in doc['claims']}
        for c in extra['claims']:
            mine = by_id.get(c['id'])
            if mine is None:
                mine = by_id[c['id']] = dict(c, local=True)
                doc['claims'].append(mine)
            else:
                mine['glyphs'] = list(mine['glyphs']) + [g for g in c['glyphs'] if g not in mine['glyphs']]
        if not doc.get('record') and extra.get('record'):
            doc['record'] = extra['record']
        doc['images'] += new_images(extra['images'], doc['images'])
    return docs

SCOPES = ('regional', 'global')
TOPICS = ('cause', 'effect', 'date', 'extent')
STANCES = ('supports', 'disputes', 'alternative')
BP_MAX = 24000


def _numbers(value, count):
    return isinstance(value, list) and len(value) in count and all(
        type(n) in (int, float) for n in value)


def validate_event_claim(c):
    """First problem with an event claim: a claim plus topic and stance (site-only fields default)."""
    if not isinstance(c, dict):
        return 'claim is not an object'
    base = dict(place='', part='', kind='interpretation', glyphs=[], young=0, old=0, author='researcher')
    problem = validate_claim({**base, **c})
    if problem:
        return problem
    if c.get('topic') not in TOPICS:
        return f"unknown topic {c.get('topic')!r}"
    if c.get('stance') not in STANCES:
        return f"unknown stance {c.get('stance')!r}"
    return None


def validate_event(e):
    """Return the first problem with an event as text, or None."""
    if not isinstance(e, dict):
        return 'event is not an object'
    for key in ('id', 'title', 'glyph', 'summary'):
        if not isinstance(e.get(key), str) or not e[key].strip():
            return f'{key} must be text'
    if type(e.get('bp')) is not int or not 0 <= e['bp'] <= BP_MAX:
        return f'bp must be a whole number from 0 to {BP_MAX}'
    if e.get('scope') not in SCOPES:
        return f"unknown scope {e.get('scope')!r}"
    if not str(e.get('source')).startswith('https://'):
        return 'source must be an https URL'
    geo = e.get('map')
    if geo is not None:
        if not isinstance(geo, dict):
            return 'map must be an object'
        for key, count in (('view', (3,)), ('origin', (2,)), ('evidence_view', (3,))):
            if key in geo and not _numbers(geo[key], count):
                return f'map.{key} must be numbers'
        if 'zone' in geo and not (isinstance(geo['zone'], list) and len(geo['zone']) >= 3
                                  and all(_numbers(p, (2,)) for p in geo['zone'])):
            return 'map.zone must be a list of at least three [latitude, longitude] points'
        if 'zone' in geo and not all(isinstance(geo.get(k), str) and geo[k] for k in ('caption', 'credit')):
            return 'map.caption and map.credit must be text'
        if 'url' in geo and not str(geo['url']).startswith('https://'):
            return 'map.url must be an https URL'
    for n, point in enumerate(e.get('evidence') or [], 1):
        if not (isinstance(point, list) and len(point) == 4 and _numbers(point[:2], (2,))
                and isinstance(point[2], str) and str(point[3]).startswith('https://')):
            return f'evidence {n} must be [latitude, longitude, label, https URL]'
    if not isinstance(e.get('claims', []), list):
        return 'claims must be a list'
    for n, c in enumerate(e.get('claims') or [], 1):
        problem = validate_event_claim(c)
        if problem:
            return f'claim {n}: {problem}'
    return None


def _read_events(path):
    """Valid events from one file; a missing file is empty, bad events and claims are logged and skipped."""
    path = Path(path)
    if not path.exists():
        return []
    try:
        doc = read(path)
        rows = doc['events']
        if not isinstance(rows, list):
            raise ValueError('events must be a list')
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning('%s: skipped file: %s', path, e)
        return []
    out, seen = [], set()
    for e in rows:
        claims = []
        if isinstance(e, dict) and isinstance(e.get('claims'), list):
            ids = set()
            for c in e['claims']:
                problem = validate_event_claim(c)
                if problem is None and c['id'] in ids:
                    problem = 'duplicate id'
                if problem:
                    log.warning('%s: skipped claim %s: %s', path, c.get('id') if isinstance(c, dict) else '?', problem)
                    continue
                ids.add(c['id'])
                claims.append(c)
        good = dict(e, claims=claims) if isinstance(e, dict) else e
        problem = validate_event(good)
        if problem is None and good['id'] in seen:
            problem = 'duplicate id'
        if problem:
            log.warning('%s: skipped event %s: %s', path, e.get('id') if isinstance(e, dict) else '?', problem)
            continue
        seen.add(good['id'])
        out.append(good)
    return out


def load_events(*, local):
    """Timeline events, oldest first, from EVENTS and, when local is true, the local layer's events.json."""
    events = _read_events(EVENTS)
    if local:
        by_id = {e['id']: e for e in events}
        for extra in _read_events(LOCAL / EVENTS.name):
            mine = by_id.get(extra['id'])
            if mine is None:
                events.append(dict(extra, local=True, claims=[dict(c, local=True) for c in extra['claims']]))
                continue
            held = {c['id'] for c in mine['claims']}
            mine['claims'] = mine['claims'] + [dict(c, local=True) for c in extra['claims'] if c['id'] not in held]
    return sorted(events, key=lambda e: -e['bp'])


def _site_row(name, doc):
    rec = doc.get('record')
    if not isinstance(rec, dict):
        return None
    try:
        lat, lon = float(rec['lat']), float(rec['lon'])
    except (KeyError, TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    wiki = rec.get('wikipedia')
    source = 'https://en.wikipedia.org/wiki/' + str(wiki).replace(' ', '_') if wiki else \
        (doc['claims'][0]['source']['url'] if doc['claims'] else '')
    return dict(name=name, country=rec.get('country', ''), lat=lat, lon=lon, source=source,
                age=None, scope='lead', form='', finds='Research lead', note='',
                summary=rec.get('summary') or description_rules.fallback(doc['claims']), evidence=[], phases=[],
                researchOnly=True, areaOnly=rec.get('area') is True)


def attach(sites, docs):
    existing = {s['name']: s for s in sites}
    for name, doc in docs.items():
        rows = doc.get('claims') or []
        if not rows and not doc.get('images'):   # a photo-only file still gives its monuments their pictures
            continue
        s = existing.get(name)
        if s is None:
            s = _site_row(name, doc)
            if s is None:
                continue
            sites.append(s)
            existing[name] = s
        places = {atlas.folded(p['name']): p for p in s.get('places', [])}
        for p in places.values():
            p['parts'] = list(p.get('parts', []))
        site_key = atlas.folded(name)
        for c in rows:
            key = atlas.folded(c['place'].strip())
            if (not key or key == site_key or key in places or c['kind'] != 'observation'
                    or _thematic_place(c['place'], name, s.get('country'))):
                continue
            p = dict(name=c['place'], site=name, unmapped=True, summary=c['note'], source=c['source']['url'],
                     media=[], parts=[], evidence=[])
            places[key] = p
            s.setdefault('places', []).append(p)
        research = s.setdefault('research', [])
        for c in rows:
            src = c['source']
            research.append(dict(id=c['id'], note=c['note'], kind=c['kind'], glyphs=list(c['glyphs']),
                place=c['place'], part=c['part'], young=c.get('young'), old=c.get('old'), quote=c['quote'],
                author=c['author'], source=dict(url=src['url'], title=src['title'], credit=src['credit'],
                                                 **{'class': src['class']}), local=bool(c.get('local'))))
        for c in rows:
            src = c['source']
            key = atlas.folded(c['place'].strip())
            if key and key != site_key and _thematic_place(c['place'], name, s.get('country')):
                key = ''
            p = places.get(key, s)
            # Modern history (wholly after eras.MODERN_AFTER) never becomes a chronology phase, for any site.
            if c['kind'] == 'phase' and eras.to_bp('phase', c['young'], c['old'], '')[0] == 'phase':
                if not s['phases'] and s['age'] is not None:
                    s['phases'].append(dict(subject=name, young=s['age'], old=s['age'], basis='Catalogue estimate',
                        status='reference', source=s['source'], evidence=s['summary']))
                s['phases'].append(dict(subject=' · '.join(filter(None, [c['place'], c['part']])),
                    young=c['young'], old=c['old'], status='reference', basis='Source claim',
                    evidence=c['note'], source=src['url'], claim=c['id']))
            if c['kind'] != 'observation':
                continue
            for g in c['glyphs']:
                p['evidence'].append(dict(keys=[g], note=c['note'], url=src['url'], claim=c['id']))
            if p is not s:
                if c['part']:
                    p['parts'].append(dict(name=c['part'], note=c['note'], url=src['url']))
                elif c['note'] != p['summary']:
                    p['media'].append(dict(kind='Features', label=c['note'], url=src['url'], credit=src['credit']))
        for image in doc.get('images') or []:
            p = places.get(atlas.folded(str(image.get('place', '')).strip()))
            if p and new_images([image], (m for m in p['media'] if m['kind'] == 'Images')):
                p['media'].append(dict(image, kind='Images'))


def library_items(doc, existing=()):
    """References, Features, Chronology and Images rows for one site document."""
    items = [dict(i, kind='Images') for i in new_images(doc.get('images') or [], existing)]
    refs = set()
    for c in doc.get('claims') or []:
        src = c['source']
        if src['url'] not in refs:
            items.append(dict(kind='References', label=src['title'], credit=src['credit'], url=src['url']))
            refs.add(src['url'])
        items.append(dict(kind='Chronology' if c['kind'] == 'phase' else 'Features',
                          label=' \u00b7 '.join(filter(None, [c['place'], c['part'], c['note']])),
                          url=src['url'], credit=src['credit']))
    return items


def preview_path(url):
    """Optional local report photograph keyed by the full citation, including the figure fragment."""
    return atlas.MEDIA / (hashlib.sha256(url.encode()).hexdigest() + '.jpg')


def extra_library(payload, site, kind, query, page, docs, existing=()):
    items = library_items(docs[site], existing) if site in docs else []
    matches = []
    for item in items:
        k = item['kind']
        payload['counts'][k] = payload['counts'].get(k, 0) + 1
        if k == kind and query.casefold() in ' '.join(str(v) for v in item.values()).casefold():
            if k == 'Images':
                photo = preview_path(item['url'])
                if photo.is_file() and not photo.is_symlink():
                    item['thumbnail'] = '/media/' + photo.name
            matches.append(item)
    size = payload['size']
    start = max(0, (page - 1) * size - payload['total'])
    payload['items'].extend(matches[start:start + size - len(payload['items'])])
    payload['total'] += len(matches)


def seed_hash(data):
    """Review hash of a public file: sha256 with CRLF read as LF."""
    return hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest()


def refresh_seeds(paths):
    """Record the current hash of each file in public-seeds.json, keyed relative to data/."""
    base = DATA.parent
    seeds = json.loads(SEEDS.read_text(encoding='utf-8'))
    for path in paths:
        path = Path(path)
        seeds[path.resolve().relative_to(base.resolve()).as_posix()] = seed_hash(path.read_bytes())
    SEEDS.write_text(json.dumps(seeds, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def trim_quote(quote):
    """Collapse whitespace and cut to QUOTE_MAX characters at a word boundary."""
    quote = ' '.join(str(quote or '').split())
    if len(quote) <= QUOTE_MAX:
        return quote
    cut = quote[:QUOTE_MAX]
    if quote[QUOTE_MAX] == ' ':   # the cut already ends on a whole word
        return cut.rstrip()
    return (cut.rsplit(' ', 1)[0] if ' ' in cut[1:] else cut).rstrip()


def source_of(url, title, credit, cls):
    """A dataset source object; an unknown class becomes curated."""
    return dict(url=url, title=title or '', credit=credit or '', **{'class': cls if cls in CLASSES else 'curated'})


def _flagship_doc(name, flagship, record=None):
    """A dataset document from the private flagship caches. A research-only site keeps the
    country, Wikipedia title and other traits of its existing record and refreshes the rest."""
    rows, images = flagship.records(name)
    claims = []
    for c in rows:
        glyph = c.get('glyph')
        kind, young, old = eras.to_bp(c['kind'], c.get('young', -1), c.get('old', -1),
                                      c['note'] + ' ' + str(c.get('quote') or ''))
        claims.append(dict(
            id=claim_id(name, c['url'], c['note']), kind=kind, note=c['note'], place=c.get('place') or '',
            part=c.get('part') or '', glyphs=[glyph] if glyph else [], young=young,
            old=old, quote=trim_quote(c.get('quote')), author='researcher',
            source=source_of(c['url'], c.get('title'), c.get('credit'), c.get('sourceClass') or 'curated')))
    doc = dict(site=name, claims=claims, images=[
        {k: v for k, v in i.items() if k != 'offset'} for i in images])
    if isinstance(record, dict) and record.get('country') and record.get('wikipedia') and claims:
        try:
            first = next(flagship.batches(name))[0]
            lat, lon = map(float, first['coords'].split(';'))
        except (StopIteration, ValueError, KeyError, OSError):
            return doc
        notes = [c['note'] for c in claims if c['kind'] == 'observation']
        if first.get('url') == flagship.wiki(record['wikipedia']) and -90 <= lat <= 90 and -180 <= lon <= 180 and notes:
            doc['record'] = dict(record, lat=lat, lon=lon, summary=' '.join(notes[:2]))
    return doc


def _sqlite_claims(db_path):
    """Yield (site, claim) from the private queue, read-only: the database is copied first."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'copy.sqlite'
        src = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro', uri=True)
        dst = sqlite3.connect(copy)
        src.backup(dst)
        src.close()
        dst.close()
        db = atlas.open_queue(copy)
        features = {cid: (place, feature) for cid, place, feature in
                    db.execute('select claim_id, place, feature from feature_support')}
        rows = db.execute("""select c.id, s.site, s.url, s.title, s.credit, s.source_class, c.category, c.claim,
                c.quote, c.test, c.dated_object, c.association, c.status, c.screen
            from research_sources s join screened_claims c on s.id=c.source_id
            where c.origin in ('worker','curiosity_v3') and c.status!='rejected'
              and (c.screen in ('eligible','unchecked') or c.status='approved') order by c.id""").fetchall()
        db.close()
    for cid, site, url, title, credit, cls, category, note, quote, test, obj, assoc, status, screen in rows:
        place, feature = features.get(cid, ('', ''))
        c = dict(id=claim_id(site, url, note), kind='interpretation' if category == 'hypothesis' else category,
                 note=note, place=place, part='', glyphs=[feature] if feature else [], young=-1, old=-1,
                 quote=trim_quote(quote), author='researcher', source=source_of(url, title, credit, cls))
        for key, value in (('test', test), ('dated_object', obj), ('association', assoc)):
            if value and value != 'none':
                c[key] = value
        yield site, c


def migrate(out=DATA, *, db_path=None, force=False):
    """Write the private research caches into dataset files; return site -> claims written.

    Each file is rebuilt from the caches, not merged, so a folder that already holds dataset files is refused
    unless force is true: a rerun would replace merged and cleaned claims."""
    if not force and any(Path(out).glob('*.json')):
        raise ValueError(f'{out} already holds dataset files; migrate rebuilds them from the private caches and '
                         'would replace merged or cleaned claims. Use merge to add research, or --force to rebuild')
    from . import flagship
    docs = {}
    known = load(local=False)
    for name in flagship.targets():
        doc = _flagship_doc(name, flagship, (known.get(name) or {}).get('record'))
        if doc['claims'] or doc['images']:
            docs[name] = doc
    db_path = Path(atlas.DB if db_path is None else db_path)
    if db_path.exists():
        for site, c in _sqlite_claims(db_path):
            doc = docs.setdefault(site, dict(site=site, claims=[], images=[]))
            if c['id'] not in {x['id'] for x in doc['claims']}:
                doc['claims'].append(c)
    counts = {}
    for name, doc in sorted(docs.items()):
        good = []
        for c in doc['claims']:
            problem = validate_claim(c)
            if problem:
                log.warning('%s: dropped claim %s: %s', name, c['id'], problem)
            elif all(c['id'] != g['id'] for g in good):
                good.append(c)
        doc['claims'] = good
        if not good and not doc['images']:
            continue
        write(Path(out) / (slug(name) + '.json'), doc)
        counts[name] = len(good)
    return counts


FORMAT = 'paleoscope-research/1'


def export_local():
    """The private local layer as one exportable document."""
    return dict(format=FORMAT, sites=[doc for _, doc in _read_dir(LOCAL)])


def _checked(doc, where):
    """Validate one exported site document; return (site, record, claims, images, skipped)."""
    if not isinstance(doc, dict):
        raise ValueError(f'{where}: site must be a name')
    problem = validate_site_name(doc.get('site'))
    if problem:
        raise ValueError(f'{where}: {problem}')
    where = f"{where} ({doc['site']})"
    if not isinstance(doc.get('claims'), list):
        raise ValueError(f"{where}: claims must be a list")
    record, images = doc.get('record'), doc.get('images', [])
    problem = validate_record(record) if record is not None else None
    if problem is None and isinstance(record, dict) and record.get('summary'):
        errors = description_rules.check(record['summary'])['errors']
        problem = errors and 'record summary: ' + '; '.join(errors)
    if problem:
        raise ValueError(f'{where}: {problem}')
    if not isinstance(images, list):
        raise ValueError(f'{where}: images must be a list')
    for n, i in enumerate(images, 1):
        problem = validate_image(i)
        if problem:
            raise ValueError(f'{where}, image {n}: {problem}')
    claims, seen, skipped = [], set(), 0
    for n, c in enumerate(doc['claims'], 1):
        src = c.get('source') if isinstance(c, dict) else None
        if isinstance(c, dict) and (not isinstance(src, dict) or src.get('url') in (None, '')):
            skipped += 1
            continue
        problem = validate_claim(c)
        if problem:
            label = f" ({c['id']})" if isinstance(c, dict) and isinstance(c.get('id'), str) and c['id'] else ''
            raise ValueError(f'{where}, claim {n}{label}: {problem}')
        if c['id'] not in seen:
            seen.add(c['id'])
            claims.append(dict({k: v for k, v in c.items() if k != 'local'}, quote=c.get('quote', '')))
    return doc['site'], record, claims, images, skipped


def merge(file, *, into=None, seeds=True):
    """Merge an exported research file into the dataset; nothing is written if any part is invalid."""
    try:
        data = read(file)
    except (OSError, ValueError) as e:
        raise ValueError(f'cannot read file: {e}')
    if not isinstance(data, dict) or data.get('format') != FORMAT:
        raise ValueError(f'format must be {FORMAT!r}')
    if not isinstance(data.get('sites'), list):
        raise ValueError('sites must be a list')
    return merge_docs(data['sites'], into=into, seeds=seeds)


def merge_docs(sites, *, into=None, seeds=True):
    """Merge site documents in export format into a directory; nothing is written if any part is invalid."""
    into = Path(DATA if into is None else into)
    pending, counts = {}, dict(sites=0, added=0, updated=0, skipped=0)
    catalogue = None
    before = {}   # path -> ids of the claims the file held before this merge
    for n, doc in enumerate(sites, 1):
        site, record, claims, images, skipped = _checked(doc, f'site {n}')
        counts['skipped'] += skipped
        path = into / (slug(site) + '.json')
        try:
            # A site named twice in one file (or spelt two ways) builds on the pending copy.
            mine = pending[path] if path in pending else read(path) if path.exists() else dict(site=site, claims=[])
        except (OSError, ValueError) as e:
            raise ValueError(f'{path.name}: cannot read existing file: {e}')
        if not isinstance(mine, dict):
            raise ValueError(f'{path.name}: existing file is not a site document')
        if not isinstance(mine.get('claims'), list):
            raise ValueError(f'{path.name}: existing claims must be a list')
        by_id = {c['id']: c for c in mine['claims'] if isinstance(c, dict) and 'id' in c}
        for cid, c in by_id.items():
            if not isinstance(c.get('glyphs', []), list):
                raise ValueError(f'{path.name}: existing claim {cid} has glyphs that are not a list')
        if path not in before:
            before[path] = set(by_id)
        # A rerun can word the same finding differently, giving a new id: the same quote of the same kind from
        # the same source as a claim the file already held is the same claim, so that one is kept and only its
        # glyphs grow. Only claims held before this merge count, so no incoming claim absorbs another, and the
        # kind is part of the key, so a phase is never absorbed by an observation quoting the same sentence.
        by_quote = {(c['source'].get('url'), c.get('quote'), c.get('kind')): c for c in mine['claims']
                    if isinstance(c, dict) and c.get('id') in before[path]
                    and isinstance(c.get('source'), dict) and c.get('quote')}
        added = updated = 0
        for c in claims:
            held = by_id.get(c['id'])
            if held is None and c['quote']:
                held = by_quote.get((c['source']['url'], c['quote'], c['kind']))
            if held is None:
                by_id[c['id']] = c
                mine['claims'].append(c)
                added += 1
            else:
                extra = [g for g in c['glyphs'] if g not in held.get('glyphs', [])]
                if extra:
                    held['glyphs'] = list(held.get('glyphs', [])) + extra
                    updated += 1
        fresh_record = bool(record) and not mine.get('record')
        if fresh_record:
            mine['record'] = record
        have = mine.get('images') or []
        if images and catalogue is None:
            catalogue = {}
            if into == LOCAL:
                catalogue = {name: public['images'] for name, public in load(local=False).items()}
            for row in atlas.media_rows():
                if row['kind'] == 'Images':
                    catalogue.setdefault(row['site'], []).append(row)
        fresh = new_images(images, have + catalogue.get(site, [])) if images else []
        if fresh:
            mine['images'] = have + fresh
        if added or updated or fresh or fresh_record:
            pending[path] = mine
        counts['added'] += added
        counts['updated'] += updated
    counts['sites'] = len(pending)
    if seeds:   # public-seeds.json keys are paths under data/: refuse a foreign folder before writing
        for path in pending:
            if not path.resolve().is_relative_to(DATA.parent.resolve()):
                raise ValueError(f'{path.parent}: not under {DATA.parent}; merge there with seeds off')
    for path, doc in pending.items():
        write(path, doc)
    if seeds and pending:
        refresh_seeds(list(pending))
    return counts


if __name__ == '__main__':
    if sys.argv[1:2] == ['migrate'] and sys.argv[2:] in ([], ['--force']):
        try:
            result = migrate(force=sys.argv[2:] == ['--force'])
        except ValueError as e:
            sys.exit(f'migrate refused: {e}')
        for site, n in result.items():
            print(f'{site}: {n}')
        print(f'total: {sum(result.values())} claims in {len(result)} sites')
    elif len(sys.argv) == 3 and sys.argv[1] == 'merge':
        try:
            result = merge(sys.argv[2])
        except ValueError as e:
            sys.exit(f'merge refused: {e}')
        print(', '.join(f'{k}: {v}' for k, v in result.items()))
    else:
        sys.exit('usage: python3 -m paleoscope.dataset migrate [--force] | merge FILE')
