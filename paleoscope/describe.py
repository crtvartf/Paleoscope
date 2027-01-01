"""Site and catastrophe descriptions: what is physically there.

The description is the first text a visitor reads about a site or a catastrophe. It says what could be found and
measured there at any point of the site's timeline; purpose, builders and dates live in claims and the dating
panel, where they are cited and can be disputed. RULES is the writer prompt, check() the checker shared by the
model writer, dataset merge and the tests, and apply() the one way a batch of rewrites reaches the data.

    python3 -m paleoscope.describe check            # every description in the default dataset
    python3 -m paleoscope.describe draft SITE [--send]
    python3 -m paleoscope.describe draft EVENT_ID --event [--send]
    python3 -m paleoscope.describe apply FILE       # [{"site"|"event": ..., "text": ...}, ...]
"""
import argparse, json, re, sys
from pathlib import Path
from . import atlas, dataset as ds
from . import research as r
from .dataset import refresh_seeds
from .description_rules import (EVENT_RULES, MAX_CHARS, MAX_SENTENCES, RULES, SCHEMA, USE_WORDS, check, fallback,  # noqa: F401
                                sentences, ungrounded)


# ---- the site's own data -------------------------------------------------------------------------------------

def _psv(path):
    lines = Path(path).read_text(encoding='utf-8').splitlines()
    head = lines[0].split('|')
    return head, [dict(zip(head, line.split('|'))) for line in lines[1:] if line.strip()]


def site_data(paths=None):
    """{site: {'names', 'claims', 'facts', 'summary', 'where'}} for every site in sites.psv and research records."""
    base = atlas.BASE
    paths = {**dict(sites=base / 'data/sites.psv', research=ds.DATA, places=base / 'data/places.psv',
                    features=base / 'data/features.psv'), **(paths or {})}
    out = {}
    _, rows = _psv(paths['sites'])
    for row in rows:
        aliases = [a.strip() for a in (row.get('aliases') or '').split(';') if a.strip()]
        out[row['name']] = dict(names=[row['name'], *aliases], claims=[], summary=row.get('summary', ''),
                                facts=' '.join(row.values()), where='sites')
    for path in sorted(Path(paths['research']).glob('*.json')):
        doc = ds.read(path)
        name = doc.get('site')
        if not isinstance(name, str):
            continue
        rec = doc.get('record') or {}
        entry = out.get(name)
        if entry is None:
            if not rec.get('summary'):
                continue
            entry = out[name] = dict(names=[name], claims=[], summary=rec['summary'], facts='', where=str(path))
        entry['claims'] += doc.get('claims') or []
        entry['facts'] += ' ' + ' '.join(f"{c.get('note', '')} {c.get('quote', '')}" for c in doc.get('claims') or [])
    for key in ('places', 'features'):
        if Path(paths[key]).exists():
            _, rows = _psv(paths[key])
            for row in rows:
                entry = out.get(row.get('site', ''))
                if entry:
                    entry['facts'] += ' ' + ' '.join(row.values())
                    entry['names'].append(row.get('name', ''))
    return out


def check_dataset(paths=None):
    """check() over every site and catastrophe description in the default dataset, keyed by name."""
    results = {name: check(e['summary'], names=e['names'], claims=e['claims'], facts=e['facts'])
               for name, e in site_data(paths).items()}
    events = Path((paths or {}).get('events', ds.EVENTS))
    for e in json.loads(events.read_text(encoding='utf-8'))['events']:
        results['event:' + e['id']] = check(e.get('summary', ''), kind='event')
    return results


# ---- the writer ----------------------------------------------------------------------------------------------

def draft(site, *, claims, names=(), places=(), features=(), current='', send=False, provider=None, kind='site', link_features=False):
    """Ask the writer for a description of one site, or with kind='event' of one catastrophe (its claims carry
    a stance, not a kind). Dry run unless send. Returns {'text', 'problems', 'input'}: text is None on a dry run
    or when both attempts fail the checks."""
    event = kind == 'event'
    usable = list(claims) if event else [c for c in claims if c.get('kind') in ('observation', 'interpretation')]
    trace = re.compile(r'burn|ash|flood|tsunami|collaps|subsid|submerg|drown|earthquake|landslide|eruption|silt', re.I)
    usable.sort(key=lambda c: (c.get('kind') != 'observation', not trace.search(c.get('note', ''))))
    if event:
        data = dict(event=site, claims=[dict(stance=c.get('stance', ''), note=c.get('note', '')) for c in usable[:60]],
                    current_description=current)
    else:
        data = dict(site=site, claims=[dict(kind=c['kind'], note=c.get('note', '')) for c in usable[:60]],
                    monuments=list(places)[:30], features=list(features)[:30], current_description=current)
    if not send:
        return dict(text=None, problems=[], input=data)
    facts = ' '.join(c.get('note', '') + ' ' + c.get('quote', '') for c in claims) + ' ' + ' '.join(
        map(str, [*places, *features]))
    schema = SCHEMA
    instructions = EVENT_RULES if event else RULES
    if link_features:
        data['glyphs'] = atlas.GLYPHS
        for index,row in enumerate(data['claims']):
            row['index'] = index
        instructions += ('\nReturn features with the index of the observation that explicitly documents each feature. '
                         'Use only exact glyph meanings. Ordinary blocks do not establish polygonal masonry. '
                         'Where no glyph applies, set glyph to an empty string and use a short physical feature '
                         'name from the observation as label. Otherwise use an empty label. '
                         'Omit unsupported features. Use empty text if there is no physical evidence.')
        link = dict(type='object',additionalProperties=False,required=['claim','glyph','label'],
                    properties=dict(claim=dict(type='integer'),glyph=dict(type='string',enum=['',*atlas.GLYPHS]),
                                    label=dict(type='string')))
        schema = dict(SCHEMA,required=['text','features'],properties=dict(**SCHEMA['properties'],features=dict(type='array',items=link)))
    messages = [dict(role='system', content=instructions),
                dict(role='user', content=json.dumps(data, ensure_ascii=False))]
    limit = '450 characters' if event else '500 characters and four sentences'
    problems = []
    for attempt in range(2):
        payload = dict(max_completion_tokens=1200, temperature=0.2, messages=messages,
                       response_format=dict(type='json_schema',
                                            json_schema=dict(name='description', strict=True, schema=schema)))
        result = r.chat('text', payload, provider=provider)
        content = result['choices'][0]['message']['content']
        try:
            answer = json.loads(content)
            text = ' '.join(answer['text'].split()) if isinstance(answer['text'],str) else ''
        except (ValueError, KeyError, TypeError):
            text = ''
        parts = sentences(text)
        while len(text) > MAX_CHARS and len(parts) > 2:   # too long: the last sentences carry the least
            parts = parts[:-1]
            text = ' '.join(parts)
        found = check(text, kind=kind, names=[site, *names], claims=None if event else claims, facts=facts, strict=True)
        problems = found['errors'] + found['warnings']
        if link_features and (len(text)>500 or len(sentences(text))>4):
            problems.append('Keep the description within 500 characters and four sentences.')
        if not problems:
            result = dict(text=text, problems=[], input=data)
            if link_features:
                links = result['links'] = {}
                parts = result['parts'] = {}
                for row in answer.get('features') or []:
                    if not isinstance(row,dict):continue
                    i,g = row.get('claim'),row.get('glyph')
                    if type(i) is not int or not 0<=i<len(data['claims']) or usable[i]['kind']!='observation':
                        continue
                    claim = usable[i]
                    if isinstance(g,str) and g in atlas.GLYPHS:
                        keys = links.setdefault(claim['id'],[])
                        if g not in keys:keys.append(g)
                    elif g=='':
                        label = str(row.get('label','')).strip()
                        if 2<=len(label)<=50 and label.casefold() in claim['note'].casefold():
                            parts[claim['id']] = label
            return result
        messages = [*messages, dict(role='assistant', content=content),
                    dict(role='user', content=f'Rewrite it: it is {len(text)} characters in {len(sentences(text))} '
                         f'sentences; keep it under {limit}. Problems: ' + '; '.join(problems))]
    return dict(text=None, problems=problems, input=data)


# ---- apply ---------------------------------------------------------------------------------------------------

def apply(path, *, paths=None, review=None):
    """Write a batch of reviewed descriptions into the dataset. Every entry is checked first; one problem writes
    nothing. sites.psv rows get a retired.json entry (so existing catalogues update), research records and events
    are edited in place, the file hashes are refreshed and a review file lists old and new text."""
    base = atlas.BASE
    paths = {**dict(sites=base / 'data/sites.psv', retired=base / 'data/retired.json', research=ds.DATA,
                    events=ds.EVENTS), **(paths or {})}
    entries = json.loads(Path(path).read_text(encoding='utf-8'))
    head, rows = _psv(paths['sites'])
    by_site = {row['name']: row for row in rows}
    research = {}
    for p in sorted(Path(paths['research']).glob('*.json')):
        doc = ds.read(p)
        if isinstance(doc.get('site'), str) and (doc.get('record') or {}).get('summary') is not None:
            research[doc['site']] = (p, doc)
    events_doc = json.loads(Path(paths['events']).read_text(encoding='utf-8'))
    by_event = {e['id']: e for e in events_doc['events']}
    problems, changes = [], []
    for n, e in enumerate(entries, 1):
        text = ' '.join(str(e.get('text', '')).split())
        key = e.get('event') or e.get('site')
        if e.get('event'):
            target, old = ('event', by_event[key]['summary']) if key in by_event else (None, None)
        elif key in by_site:
            target, old = 'sites', by_site[key]['summary']
        elif key in research:
            target, old = 'research', research[key][1]['record']['summary']
        else:
            target, old = None, None
        if target is None:
            problems.append(f'entry {n} ({key}): no such site or event')
            continue
        errors = check(text, kind='site' if target != 'event' else 'event', names=[key])['errors']
        if target == 'sites' and '|' in text:
            errors.append('summary cannot contain the | column separator')
        if errors:
            problems.append(f'entry {n} ({key}): ' + '; '.join(errors))
            continue
        if text != old:
            changes.append((target, key, old, text))
    if problems:
        raise ValueError('nothing written:\n' + '\n'.join(problems))
    counts = dict(sites=0, research=0, events=0)
    retired = json.loads(Path(paths['retired']).read_text(encoding='utf-8'))
    touched = set()
    for target, key, old, text in changes:
        if target == 'sites':
            by_site[key]['summary'] = text
            # Every earlier retired summary of this site now points at the newest text, so an old catalogue
            # holding any of them updates in one step.
            for row in retired['sites']:
                if row['site'] == key and row['column'] == 'summary':
                    row['new'] = text
            retired['sites'] = [row for row in retired['sites'] if row['old'] != row['new']]
            retired['sites'].append(dict(site=key, column='summary', old=old, new=text))
        elif target == 'research':   # built from the file on every load, so nothing to retire
            p, doc = research[key]
            doc['record']['summary'] = text
            ds.write(p, doc)
            touched.add(p)
        else:
            by_event[key]['summary'] = text
        counts['events' if target == 'event' else target] += 1
    if counts['sites']:
        body = ['|'.join(head)] + ['|'.join(row.get(h, '') for h in head) for row in rows]
        Path(paths['sites']).write_text('\n'.join(body) + '\n', encoding='utf-8')
        touched.add(Path(paths['sites']))
    if counts['sites']:
        Path(paths['retired']).write_text(json.dumps(retired, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        touched.add(Path(paths['retired']))
    if counts['events']:
        Path(paths['events']).write_text(json.dumps(events_doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        touched.add(Path(paths['events']))
    if touched:
        refresh_seeds(sorted(touched))
    if review:
        lines = ['# Descriptions applied', '']
        for target, key, old, text in changes:
            lines += [f'## {key}', '', f'**Old:** {old}', '', f'**New:** {text}', '']
        Path(review).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return counts


def main(argv=None):
    p = argparse.ArgumentParser(prog='python3 -m paleoscope.describe', description=__doc__.split('\n\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('check', help='check every description in the default dataset')
    d = sub.add_parser('draft', help='draft one site description from its claims')
    d.add_argument('site', help='a site name, or with --event a catastrophe id from data/events.json')
    d.add_argument('--event', action='store_true', help='draft a catastrophe description')
    d.add_argument('--send', action='store_true', help='call the model (default: dry run)')
    a = sub.add_parser('apply', help='write a reviewed batch of descriptions into the dataset')
    a.add_argument('file')
    a.add_argument('--review', help='write old and new text to this Markdown file')
    args = p.parse_args(argv)
    if args.cmd == 'check':
        bad = 0
        for name, out in check_dataset().items():
            for level in ('errors', 'warnings'):
                for msg in out[level]:
                    print(f'{level[:-1]}: {name}: {msg}')
            bad += bool(out['errors'])
        print(f'{bad} with errors')
        return 1 if bad else 0
    if args.cmd == 'draft' and args.event:
        events = {e['id']: e for e in json.loads(ds.EVENTS.read_text(encoding='utf-8'))['events']}
        e = events.get(args.site)
        if not e:
            p.error(f'no catastrophe with id {args.site!r}')
        print(json.dumps(draft(e['title'], claims=e.get('claims') or [], current=e.get('summary', ''),
                               send=args.send, kind='event'), ensure_ascii=False, indent=2))
        return
    if args.cmd == 'draft':
        entry = site_data().get(args.site)
        if entry is None:
            p.error(f'no site named {args.site!r}')
        out = draft(args.site, claims=entry['claims'], names=entry['names'], current=entry['summary'], send=args.send)
        print(json.dumps(out if not args.send else dict(text=out['text'], problems=out['problems']),
                         ensure_ascii=False, indent=2))
        return 0 if (out['text'] or not args.send) else 1
    print(json.dumps(apply(args.file, review=args.review)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
