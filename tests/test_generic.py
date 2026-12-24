import csv, io, json, re, tokenize, unicodedata, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Words of site names that are ordinary vocabulary, so alone they never identify a site.
# A whole multi-word name still counts ("Red Pyramid", "Great Zimbabwe"); only the lone word is ignored,
# and a one-word site named by one of these words (a site called "Temple") is ignored too.
# Words of three letters or fewer (el, la, ta, abu, red, ...) are ignored by length for the same reason.
GENERIC = {
    # English landscape and monument nouns and adjectives (Arbor Low, Long Meg, Aswan Quarry, South Abydos,
    # Takasago Burial Site, Hoshigatō Obsidian Mine Site, ...).
    'arbor', 'barrow', 'bent', 'burial', 'cave', 'chambered', 'circle', 'circles', 'city', 'giant', 'great', 'head',
    'hill', 'lake', 'long', 'mound', 'mounds', 'mount', 'obsidian', 'pyramid', 'quarry', 'ring', 'sands', 'shell', 'site',
    'south', 'standing', 'star', 'stone', 'stones', 'temple', 'tomb', 'underground', 'west', 'white',
    # UI and research vocabulary: the relief map layer, settlement evidence, masonry walls
    # (İvriz relief, Barnhouse Settlement, Durrington Walls).
    'relief', 'settlement', 'walls',
    # Ordinary English words inside new site names (Mausoleum of the First Qin Emperor, Poverty Point, Tomb of the
    # General, Locmariaquer megaliths, Etowah Indian Mounds, Dolmen de Soto): code uses them in their plain sense.
    'dolmen', 'first', 'general', 'indian', 'megaliths', 'point', 'tombs',
    # Common nouns in Turkish, Spanish, Quechua, Arabic, Khmer, Japanese and Scots place names:
    # tell/tepe/tepesi/höyük (mound), han (inn, and the underground city Han), cueva (cave), cerro (hill), huaca (shrine), deir (monastery),
    # preah (sacred), beng (pond), chan (plain), kosk (pavilion), mori (forest), odai (heights),
    # knap (hillock), ness (headland).
    'tell', 'tepe', 'tepesi', 'hoyuk', 'han', 'cueva', 'cerro', 'huaca', 'deir', 'preah', 'beng', 'chan', 'kosk',
    'mori', 'odai', 'knap', 'ness',
}

# The Doggerland survey layer (module, API route and seed file named after the survey) is a dataset
# layer, not a site trait. Renaming it was deferred by review; only these files and the module path
# may name it until then.
DEFERRED = {'doggerland': {'paleoscope/core.py', 'paleoscope/server.py', 'paleoscope/publish.py',
                           'web/doggerland.js'}}
DEFERRED_LITERALS = {'./doggerland.js'}


def fold(text):
    text = unicodedata.normalize('NFKD', str(text).casefold().replace('ı', 'i').replace('’', "'"))
    return ''.join(c for c in text if not unicodedata.combining(c))


def site_names():
    with open(ROOT / 'data' / 'sites.psv', encoding='utf-8', newline='') as handle:
        names = {row['name'] for row in csv.DictReader(handle, delimiter='|')}
    for path in (ROOT / 'data' / 'research').glob('*.json'):
        names.add(json.loads(path.read_text(encoding='utf-8'))['site'])
    return {name.strip() for name in names if name.strip()}


def place_names():
    """Names of places and parts within sites (data/places.psv, data/parts.psv): monuments such as a pyramid
    or a stela are site traits too, so code must not name them either."""
    names = set()
    for seed in ('places.psv', 'parts.psv'):
        with open(ROOT / 'data' / seed, encoding='utf-8', newline='') as handle:
            names |= {row['name'].strip() for row in csv.DictReader(handle, delimiter='|') if row['name'].strip()}
    return names


# Region, culture, period and monument words, and local-language research words, that once steered the
# default researcher towards one site. They belong in data (data/topics.json), never in code. Rock types
# (tuff, basalt) and feature types (underground city, a glyph name) are general vocabulary and stay allowed.
REGIONAL_TERMS = ('anatolia', 'byzantine', 'byzant', 'cappadocia', 'hittite', 'inca', 'kazi', 'middle east technical',
                  'ottoman', 'phrygian', 'roman', 'seljuk', 'sehri', 'tunc cag', 'yeralti', 'khufu', 'sphinx',
                  'dream stela')


def name_pattern(names, whole_only=()):
    """Folded names in space, hyphen, underscore and joined forms, and their distinctive words.
    A whole name may continue into a longer token (derinkuyuundergroundcity); a lone word may not.
    Names in whole_only count only as whole names, never by their separate words."""
    whole, words = set(), set()
    for name in [*names, *whole_only]:
        parts = re.findall(r'[a-z0-9]+', fold(name))
        if len(parts) > 1 or parts and parts[0] not in GENERIC:
            whole.update(sep.join(parts) for sep in (' ', '-', '_', ''))
        if len(parts) > 1 and name not in whole_only:
            words.update(w for w in parts if len(w) > 3 and w not in GENERIC)
    alternatives = sorted(whole - {''}, key=len, reverse=True)
    return re.compile(r'(?<![a-z0-9])(?:(' + '|'.join(map(re.escape, alternatives)) + r')|('
                      + '|'.join(map(re.escape, sorted(words, key=len, reverse=True))) + r')(?![a-z0-9]))')


def python_literals(text):
    """(line, text) for every string literal, f-string part included, outside comments."""
    kinds = {tokenize.STRING} | {getattr(tokenize, 'FSTRING_MIDDLE', tokenize.STRING)}
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type in kinds:
            yield token.start[0], token.string


def js_literals(text):
    """(line, text) for every quoted, double-quoted or template literal outside comments.
    Regex literals are skipped by the usual previous-token rule."""
    i, n, line, last = 0, len(text), 1, ''
    while i < n:
        c = text[i]
        if c == '\n':
            line += 1
        if text.startswith('//', i):
            i = text.find('\n', i)
            i = n if i < 0 else i
            continue
        if text.startswith('/*', i):
            end = text.find('*/', i + 2)
            end = n if end < 0 else end + 2
            line += text.count('\n', i, end)
            i = end
            continue
        if c in '\'"`':
            start, j = line, i + 1
            while j < n and text[j] != c:
                if text[j] == '\\':
                    j += 1
                elif text[j] == '\n':
                    line += 1
                j += 1
            yield start, text[i + 1:j]
            i, last = j + 1, c
            continue
        if c == '/' and (not last or last in '(,=:[!&|?{};+-*%<>~^'):
            j, klass = i + 1, False
            while j < n and text[j] != '\n' and (text[j] != '/' or klass):
                if text[j] == '\\':
                    j += 1
                elif text[j] == '[':
                    klass = True
                elif text[j] == ']':
                    klass = False
                j += 1
            i, last = j + 1, '/'
            continue
        if not c.isspace():
            last = c
        i += 1


def offenders(pattern=None):
    pattern = pattern or name_pattern(site_names(), whole_only=place_names() - site_names())
    found = []
    files = [(p, python_literals) for p in sorted((ROOT / 'paleoscope').glob('*.py'))]
    files += [(p, js_literals) for p in sorted((ROOT / 'web').glob('*.js'))]
    for path, literals in files:
        where = path.relative_to(ROOT).as_posix()
        for number, text in literals(path.read_text(encoding='utf-8')):
            if text in DEFERRED_LITERALS:
                continue
            hit = pattern.search(fold(text))
            if hit and hit.group(0) not in DEFERRED or hit and where not in DEFERRED[hit.group(0)]:
                found.append(f'{path.relative_to(ROOT)}:{number}: {hit.group(0)!r} in {text[:70]!r}')
    return found


class Generic(unittest.TestCase):
    def test_no_site_names_in_code(self):
        found = offenders()
        self.assertFalse(found, 'Site names hard-coded in code:\n' + '\n'.join(found))

    def test_no_region_period_or_monument_terms_in_code(self):
        pattern = re.compile(r'(?<![a-z0-9])(?:' + '|'.join(map(re.escape, REGIONAL_TERMS)) + r')(?![a-z0-9])')
        found = offenders(pattern)
        self.assertFalse(found, 'Region, period or monument terms in code (move them to data/topics.json):\n'
                         + '\n'.join(found))

    def test_scanner_sees_place_and_part_names_whole(self):
        pattern = name_pattern({'Kel Mound'}, whole_only={'Pillar of Kel Ra', 'North entrance'})
        for text in ('pillar of kel ra', 'Pillar-of-Kel-Ra', 'north entrance'):
            self.assertTrue(pattern.search(fold(text)), text)
        for text in ('pillar', 'north side', 'entrance hall'):
            self.assertFalse(pattern.search(fold(text)), text)

    def test_scanner_sees_folded_forms_templates_and_comments(self):
        pattern = name_pattern({'Göbekli Tepe', 'Derinkuyu', 'Temple'})
        for text in ('gobekli', 'GÖBEKLI-TEPE', 'gobeklitepe', 'derinkuyuundergroundcity\\.com', 'derinkuyu.de'):
            self.assertTrue(pattern.search(fold(text)), text)
        for text in ('temple wall', 'tepe', 'underground city'):
            self.assertFalse(pattern.search(fold(text)), text)
        js = "const a=`x ${y} Derinkuyu`\n/* 'Derinkuyu' */\n// 'Derinkuyu'\nconst b=s.replace(/'/g,'')\n * 'z'"
        self.assertEqual([t for _, t in js_literals(js)], ['x ${y} Derinkuyu', '', 'z'])


class Traits(unittest.TestCase):
    """Site traits come from data, so any site can gain them."""

    def test_catalogue_rank_comes_from_sites_seed(self):
        from paleoscope import atlas
        db = atlas.database(':memory:')
        self.addCleanup(db.close)
        ranked = sorted((s['rank'], s['name']) for s in atlas.catalogue(db) if s['rank'] is not None)
        expected = sorted((t['rank'], n) for n, t in atlas.TRAITS.items() if t['rank'] is not None)
        self.assertEqual(ranked, expected)
        self.assertTrue(ranked)

    def test_retired_seed_values_are_replaced_on_rebuild(self):
        import sqlite3, tempfile
        from paleoscope import atlas
        retired = json.loads(atlas.RETIRED.read_text(encoding='utf-8'))
        entry = retired['sites'][0]
        phase = retired['phases'][0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'old.sqlite'
            atlas.database(path).close()
            db = sqlite3.connect(path)
            current = db.execute(f"select {entry['column']} from sites where name=?", (entry['site'],)).fetchone()[0]
            self.assertEqual(current, entry['new'])
            db.execute(f"update sites set {entry['column']}=? where name=?", (entry['old'], entry['site']))
            db.execute("update sites set summary='My own note.' where name=?", ('Hawara',))
            db.execute(f"insert into phases({','.join(atlas.PHASE_FIELDS)}) values({','.join('?' * len(atlas.PHASE_FIELDS))})",
                       tuple(phase[f] for f in atlas.PHASE_FIELDS))
            db.commit()
            db.close()
            db = atlas.database(path)
            try:
                self.assertEqual(db.execute(f"select {entry['column']} from sites where name=?",
                                            (entry['site'],)).fetchone()[0], entry['new'])
                self.assertEqual(db.execute("select summary from sites where name='Hawara'").fetchone()[0], 'My own note.')
                self.assertFalse(db.execute('select 1 from phases where site=? and subject=?',
                                            (phase['site'], phase['subject'])).fetchone())
            finally:
                db.close()

    def test_renamed_site_moves_its_records_on_rebuild(self):
        import sqlite3, tempfile
        from paleoscope import atlas
        from paleoscope import campaign
        rename = json.loads(atlas.RETIRED.read_text(encoding='utf-8'))['renamed'][0]
        old, new = rename['old'], rename['new']
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'old.sqlite'
            atlas.database(path).close()
            db = sqlite3.connect(path)
            campaign.setup(db)
            db.execute("insert into sites(name,country,lat,lon,age,finds,summary,note,source,scope,form) "
                       "select ?,country,lat,lon,age,finds,summary,note,source,scope,form from sites where name=?", (old, new))
            db.execute("insert into phases(site,subject,evidence,status,young,old,basis,source,counter,response) "
                       "select ?,subject,evidence,status,young,old,basis,source,counter,response from phases where site=?", (old, new))
            db.execute("insert into field_search values(?,'quarry','granite',3,1)", (old,))
            db.commit()
            db.close()
            db = atlas.database(path)
            try:
                for table in ('sites', 'phases', 'field_search'):
                    column = 'name' if table == 'sites' else 'site'
                    self.assertFalse(db.execute(f'select 1 from {table} where {column}=?', (old,)).fetchone(), table)
                    self.assertTrue(db.execute(f'select 1 from {table} where {column}=?', (new,)).fetchone(), table)
                self.assertEqual(db.execute('select count(*) from sites where name=?', (new,)).fetchone()[0], 1)
            finally:
                db.close()

    def test_retired_values_point_at_current_seed_values(self):
        from paleoscope import atlas
        with open(ROOT / 'data' / 'sites.psv', encoding='utf-8', newline='') as handle:
            seed = {row['name']: row for row in csv.DictReader(handle, delimiter='|')}
        retired = json.loads(atlas.RETIRED.read_text(encoding='utf-8'))
        for row in retired['sites']:
            self.assertIn(row['column'], atlas.RETIRABLE)
            self.assertEqual(row['new'], seed[row['site']][row['column']], row['site'])
            self.assertNotEqual(row['old'], row['new'])
        for row in retired.get('renamed', []):
            self.assertIn(row['new'], seed)
            self.assertNotIn(row['old'], seed)

    def test_phase_aliases_come_from_places_seed(self):
        from paleoscope import atlas
        with open(ROOT / 'data' / 'phases.psv', encoding='utf-8', newline='') as handle:
            subjects = [(row['site'], row['subject']) for row in csv.DictReader(handle, delimiter='|')]
        aliased = [p for p in atlas.PLACES if p['phase_aliases']]
        self.assertTrue(aliased)
        for place in atlas.PLACES:
            self.assertIsInstance(place['phase_aliases'], list)
            for alias in place['phase_aliases']:
                self.assertTrue(any(site == place['site'] and subject.startswith(alias) for site, subject in subjects),
                                f"{place['name']}: alias {alias!r} names no phase")

    def test_neighbour_names_come_from_data(self):
        from unittest.mock import patch
        from paleoscope import atlas
        traits = dict(atlas.TRAITS, **{'Kel Höyük': dict(rank=None, wikipedia='', aliases=[], confused_with=['Kel Ridge'])})
        with patch.object(atlas, 'TRAITS', traits):
            self.assertIsNone(atlas.site_pattern('Kel Höyük').search('kel ridge survey'))
            self.assertTrue(atlas.site_pattern('Kel Höyük').search('kel hoyuk survey'))
            self.assertTrue(atlas.ambiguous_site('Kel Höyük', 'Kel and Kel Ridge compared.', 'Kel Ridge had pits.'))
            self.assertFalse(atlas.ambiguous_site('Kel Höyük', 'Kel and Kel Ridge compared.', 'Kel Höyük had pits.'))
        self.assertTrue(atlas.site_pattern('Kel Höyük').search('kel ridge survey'))

    def test_campaign_topics_come_from_data(self):
        import json, tempfile
        from unittest.mock import patch
        from paleoscope import campaign
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'topics.json'
            path.write_text(json.dumps({'sites': {'Kel Mound': [
                dict(topic='Gate', query='gate excavation', followup='"Kel gate" timber', match='gate|portal'),
                dict(topic='Ditch', query='ditch fill'),
                dict(topic='Wall')]}}))
            with patch.object(campaign, 'TOPICS', path):
                self.assertEqual(campaign.plan('Kel Mound'), {'Gate': 'gate excavation', 'Ditch': 'ditch fill'})
                self.assertEqual(campaign.followups('Kel Mound'), {'Gate': '"Kel gate" timber', 'Ditch': 'ditch fill'})
                finding = dict(claim='A timber portal and a wall stood by the ditch.')
                campaign.classify('Kel Mound', finding)
                self.assertEqual(finding['topics'], ['Gate', 'Ditch', 'Wall'])
                self.assertIn('Chronology', campaign.plan('Other Mound'))
                self.assertEqual(campaign.followups('Other Mound')['Chronology'],
                                 'radiocarbon stratigraphy archaeological evidence')

    def test_flagship_targets_come_from_dataset(self):
        import json, tempfile
        from unittest.mock import patch
        from paleoscope import flagship
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'kel-mound.json').write_text(json.dumps(dict(site='Kel Mound', claims=[])))
            Path(tmp, 'far-plain.json').write_text(json.dumps(dict(
                site='Far Plain', claims=[], record=dict(wikipedia='Far_Plain_(site)'))))
            Path(tmp, 'broken.json').write_text('{')
            with patch.object(flagship, 'RESEARCH', Path(tmp)):
                self.assertEqual(flagship.targets(), {'Far Plain': 'Far_Plain_(site)', 'Kel Mound': 'Kel_Mound'})

if __name__ == '__main__':
    unittest.main()
