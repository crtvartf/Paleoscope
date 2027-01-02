import logging, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import json
from paleoscope import dataset, atlas, flagship, eras


def claim(note='Pottery lay in the trench.', url='https://example.org/a', **extra):
    c = dict(id=dataset.claim_id('Baalbek', url, note), kind='observation', note=note, glyphs=[],
             place='', part='', young=-1, old=-1, quote='Pottery lay in the trench.', author='researcher',
             source=dict(url=url, title='Survey', credit='Author', **{'class': 'curated'}))
    c.update(extra)
    return c


class Format(unittest.TestCase):
    def test_slug_folds_accents(self):
        self.assertEqual(dataset.slug('Göbekli Tepe'), 'gobekli-tepe')
        self.assertEqual(dataset.slug('Serapeum of Saqqara'), 'serapeum-of-saqqara')

    def test_claim_id_stable_and_normalised(self):
        a = dataset.claim_id('Baalbek', 'https://x.org', 'A b.')
        self.assertEqual(a, dataset.claim_id('Baalbek', 'https://x.org', ' a  B'))
        self.assertNotEqual(a, dataset.claim_id('Baalbek', 'https://y.org', 'A b.'))
        self.assertTrue(a.startswith('baalbek-'))

    def test_trim_quote_and_source_of_are_public(self):
        self.assertEqual(dataset.trim_quote('a  b\n c'), 'a b c')
        self.assertLessEqual(len(dataset.trim_quote('word ' * 100)), dataset.QUOTE_MAX)
        self.assertEqual(dataset.source_of('https://x.org', None, 'C', 'odd')['class'], 'curated')

    def test_validate_claim(self):
        self.assertIsNone(dataset.validate_claim(claim()))
        bad = [
            claim(source=dict(title='t', credit='c', **{'class': 'curated'})),
            claim(url='http://example.org/a'),
            claim(quote='x' * 301),
            claim(kind='hypothesis'),
            claim(quote=''),
        ]
        for c in bad:
            self.assertTrue(dataset.validate_claim(c))
        self.assertIsNone(dataset.validate_claim(claim(quote='', author='person')))

    def test_trim_quote_keeps_a_word_ending_at_the_limit(self):
        quote = 'abcd ' * 59 + 'efghi more words'
        self.assertEqual(dataset.trim_quote(quote), 'abcd ' * 59 + 'efghi')
        self.assertEqual(dataset.trim_quote('abcd ' * 59 + 'efghij more'), ('abcd ' * 59).strip())

    def test_write_is_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.json'
            doc = dict(site='Baalbek', claims=[claim('Zed.'), claim('Alpha.')])
            dataset.write(path, doc)
            first = path.read_bytes()
            dataset.write(path, dataset.read(path))
            self.assertEqual(first, path.read_bytes())
            ids = [c['id'] for c in dataset.read(path)['claims']]
            self.assertEqual(ids, sorted(ids))
            self.assertTrue(first.endswith(b'\n'))


class MigrateEras(unittest.TestCase):
    """migrate converts flagship calendar years once, through eras.to_bp (cases in test_eras)."""
    def test_migrate_converts_flagship_calendar_years(self):
        url = 'https://example.org/z'
        base = dict(kind='phase', glyph='', place='', part='event', url=url, credit='A', title='T')
        rows = [dict(base, note='In 1170 an earthquake ruined the walls.', quote='In 1170 an earthquake ruined the walls.',
                     young=1170, old=1170),
                dict(base, note='It was listed as a heritage site in 1984.', quote='It was listed in 1984.',
                     young=1984, old=1984)]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(flagship, 'targets', return_value={'Zzyzx Hall': 'Zzyzx_Hall'}), \
                patch.object(dataset, 'load', return_value={}), \
                patch.object(flagship, 'records', return_value=(rows, [])):
            dataset.migrate(Path(tmp), db_path=Path(tmp) / 'none.sqlite')
            doc = dataset.read(Path(tmp) / 'zzyzx-hall.json')
        got = {c['note']: (c['kind'], c['young'], c['old']) for c in doc['claims']}
        self.assertEqual(got['In 1170 an earthquake ruined the walls.'], ('phase', 830, 830))
        self.assertEqual(got['It was listed as a heritage site in 1984.'], ('observation', -1, -1))


class Loading(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.data, self.local = root / 'data', root / 'local'
        for p in (patch.object(dataset, 'DATA', self.data), patch.object(dataset, 'LOCAL', self.local)):
            p.start()
            self.addCleanup(p.stop)

    def test_photo_repeated_in_local_research_keeps_original_and_distinct_figures(self):
        photo = dict(url='https://commons.wikimedia.org/wiki/File:Lake_Van.jpg', label='Shore')
        figures = [dict(url='https://example.org/study#page='+n) for n in ('11','12')]
        dataset.write(self.data / 'van.json', dict(site='Van', claims=[], images=[photo, *figures]))
        repeat = dict(photo, kind='Images')
        thumb = dict(url='https://example.org/lake',
                     thumbnail='https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Lake%20Van.jpg/500px-Lake_Van.jpg')
        dataset.write(self.local / 'van.json', dict(site='Van', claims=[], images=[repeat, thumb]))
        self.assertEqual(dataset.load(local=True)['Van']['images'], [photo, *figures])

    def test_load_skips_invalid_claims(self):
        good, bad = claim(), claim('Other.', kind='hypothesis')
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[good, bad]))
        with self.assertLogs('paleoscope.dataset', logging.WARNING) as logs:
            docs = dataset.load(local=False)
        self.assertEqual([c['id'] for c in docs['Baalbek']['claims']], [good['id']])
        self.assertEqual(len(logs.records), 1)
        self.assertIn('baalbek.json', logs.output[0])

    def test_load_skips_non_list_claims_with_one_line(self):
        record = dict(country='Lebanon', lat=1, lon=2)
        for value in (5, True, 'abc', {'a': 1}):
            self.data.mkdir(parents=True, exist_ok=True)
            (self.data / 'baalbek.json').write_text(json.dumps(dict(site='Baalbek', claims=value, record=record)))
            with self.assertLogs('paleoscope.dataset', logging.WARNING) as logs:
                doc = dataset.load(local=False)['Baalbek']
            self.assertEqual((doc['claims'], doc['record']), ([], record))
            self.assertEqual(len(logs.records), 1)
            self.assertIn('claims must be a list', logs.output[0])

    def test_person_claim_without_quote_key_loads(self):
        mine = claim('My own reading.', author='person')
        del mine['quote']
        self.assertIsNone(dataset.validate_claim(mine))
        dataset.write(self.local / 'baalbek.json', dict(site='Baalbek', claims=[mine]))
        doc = dataset.load(local=True)['Baalbek']
        self.assertEqual(doc['claims'][0]['quote'], '')
        sites = [dict(name='Baalbek', age=None, debated=False, phases=[], source='')]
        dataset.attach(sites, {'Baalbek': doc})
        self.assertEqual(sites[0]['research'][0]['quote'], '')
        researcher = claim()
        del researcher['quote']
        self.assertTrue(dataset.validate_claim(researcher))

    def test_load_merges_duplicate_site_files_and_logs(self):
        a, b = claim(), claim('Second.', 'https://example.org/b')
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[a]))
        dataset.write(self.data / 'baalbek-2.json', dict(site='Baalbek', claims=[a, b]))
        with self.assertLogs('paleoscope.dataset', logging.WARNING) as logs:
            docs = dataset.load(local=False)
        self.assertEqual(sorted(c['id'] for c in docs['Baalbek']['claims']), sorted([a['id'], b['id']]))
        self.assertEqual(len(logs.records), 1)
        self.assertIn('baalbek-2.json', logs.output[0])
        self.assertIn('baalbek.json', logs.output[0])

    def test_load_skips_bad_json_and_duplicate_ids_and_takes_a_local_record(self):
        self.data.mkdir(parents=True)
        (self.data / 'broken.json').write_text('{"site": "Broken", "claims": [')
        a = claim()
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[a, dict(claim('Other.'), id=a['id'])]))
        dataset.write(self.local / 'baalbek.json', dict(site='Baalbek', claims=[],
                                                         record=dict(country='Lebanon', lat=1, lon=2)))
        with self.assertLogs('paleoscope.dataset', logging.WARNING) as logs:
            docs = dataset.load(local=True)
        self.assertNotIn('Broken', docs)
        self.assertEqual([c['note'] for c in docs['Baalbek']['claims']], [a['note']])
        self.assertEqual(docs['Baalbek']['record']['country'], 'Lebanon')
        self.assertEqual(len(logs.records), 2)
        self.assertIn('duplicate id', ' '.join(logs.output))

    def test_local_layer_adds_glyphs_never_replaces(self):
        base = claim(glyphs=['tell'])
        mine = dict(claim(glyphs=['megablock'], note='Different words.'), id=base['id'])
        only = claim('Local only.')
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[base],
                                                        record=dict(country='Lebanon', lat=1, lon=2)))
        dataset.write(self.local / 'baalbek.json', dict(site='Baalbek', claims=[mine, only],
                                                         record=dict(country='Elsewhere', lat=3, lon=4)))
        doc = dataset.load(local=True)['Baalbek']
        self.assertEqual(len(doc['claims']), 2)
        merged = next(c for c in doc['claims'] if c['id'] == base['id'])
        self.assertEqual(merged['note'], base['note'])
        self.assertEqual(merged['glyphs'], ['tell', 'megablock'])
        self.assertFalse(merged.get('local'))
        self.assertTrue(next(c for c in doc['claims'] if c['id'] == only['id'])['local'])
        self.assertEqual(doc['record']['country'], 'Lebanon')
        self.assertEqual(dataset.load(local=False)['Baalbek']['claims'][0]['glyphs'], ['tell'])


class Attach(unittest.TestCase):
    def site(self):
        return dict(name='Baalbek', country='Lebanon', lat=34.0, lon=36.2, source='https://example.org',
                    age=None, debated=False, summary='S', evidence=[], phases=[], places=[])

    def test_attach_matches_flagship_shape(self):
        obs = claim('Large blocks lie in the quarry.', place='Stone quarry', glyphs=['megablock'])
        ph = claim('The temple was built later.', kind='phase', young=1900, old=2000)
        sites = [self.site()]
        dataset.attach(sites, dict(Baalbek=dict(site='Baalbek', claims=[obs, ph])))
        s = sites[0]
        self.assertEqual(len(s['research']), 2)
        self.assertTrue(all('id' in r and 'glyphs' in r and 'local' in r for r in s['research']))
        place = next(p for p in s['places'] if p['name'] == 'Stone quarry')
        self.assertTrue(place['unmapped'])
        self.assertEqual(place['evidence'][0]['keys'], ['megablock'])
        self.assertEqual([p['basis'] for p in s['phases']], ['Source claim'])
        self.assertNotIn('research', s['phases'][0])
        self.assertNotIn('research', place['evidence'][0])
        self.assertEqual(s['phases'][0]['claim'], ph['id'])
        self.assertEqual(place['evidence'][0]['claim'], obs['id'])
        self.assertEqual(s['research'][0]['source']['class'], 'curated')
        self.assertNotIn('url', s['research'][0])

    def test_attach_creates_research_only_site(self):
        doc = dict(site='Doggerland', record=dict(country='North Sea', lat=54.5, lon=2.5, summary='Drowned land',
                                                  wikipedia='Doggerland', area=True), claims=[claim()])
        sites = []
        dataset.attach(sites, dict(Doggerland=doc))
        self.assertEqual(len(sites), 1)
        self.assertTrue(sites[0]['researchOnly'])
        self.assertTrue(sites[0]['areaOnly'])
        self.assertEqual((sites[0]['lat'], sites[0]['lon']), (54.5, 2.5))

    def test_research_only_site_never_dates_itself_by_modern_events(self):
        record = dict(country='Nowhere', lat=1, lon=2, summary='A mound.')
        modern = claim('Zzyzx Mound was listed as a heritage site in 1992.', kind='phase', part='listing',
                       young=8, old=8)
        old = claim('The mound was described by travellers in 1689 and 1700.', kind='phase', part='visits',
                    young=300, old=311)
        sites = []
        dataset.attach(sites, {'Zzyzx Mound': dict(site='Zzyzx Mound', record=record, claims=[modern]),
                               'Qwerty Cairn': dict(site='Qwerty Cairn', record=record, claims=[modern, old])})
        phases = {s['name']: [(p['young'], p['old']) for p in s['phases']] for s in sites}
        self.assertEqual(phases, {'Zzyzx Mound': [], 'Qwerty Cairn': [(300, 311)]})

    def test_thematic_places_of_a_country_come_from_data(self):
        topics = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'topics.json'
        topics.write_text(json.dumps({'research': {'Lebanon': {'thematic_places': ['Bekaa Valley']}}}))
        rows = [claim('The Bekaa Valley holds many sites.', place='Bekaa Valley'),
                claim('The north gate has a lintel.', place='North gate'),
                claim('The geology is limestone.', place='Geology')]
        sites = [self.site()]
        with patch.object(atlas, 'TOPICS', topics):
            dataset.attach(sites, dict(Baalbek=dict(site='Baalbek', claims=rows)))
        self.assertEqual([p['name'] for p in sites[0]['places']], ['North gate'])

    def test_photos_reach_their_monument_when_a_site_has_no_claims(self):
        site = dict(self.site(), places=[dict(name='Temple of Jupiter', media=[], evidence=[])])
        photo = dict(url='https://commons.wikimedia.org/wiki/File:A.jpg', place='Temple of Jupiter',
                     label='Temple of Jupiter · Columns', credit='A · CC BY 4.0')
        dataset.attach([site], dict(Baalbek=dict(site='Baalbek', claims=[], images=[photo])))
        self.assertEqual([m['url'] for m in site['places'][0]['media']], [photo['url']])

    def test_research_keeps_no_place_named_after_a_renamed_site(self):
        # Photos and claims bind to monuments by name: an old site name matches nothing after a rename,
        # unless the old site became a monument of the new one (a pyramid within its necropolis).
        monuments = {atlas.folded(p['name']) for p in atlas.PLACES}
        renamed = {atlas.folded(r['old']) for r in json.loads((atlas.BASE / 'data/retired.json').read_text()).get('renamed', [])
                   } - monuments
        stale = []
        for path in sorted(dataset.DATA.glob('*.json')):
            doc = dataset.read(path)
            for item in (doc.get('images') or []) + (doc.get('claims') or []):
                names = [item.get('place', '')] + str(item.get('label', '')).split(' · ')[:1]
                stale += [(path.name, n) for n in names if atlas.folded(n.strip()) in renamed]
        self.assertEqual(sorted(set(stale)), [])

    def test_area_only_comes_from_the_record_not_the_name(self):
        record = dict(country='Nowhere', lat=1, lon=2, summary='A mound.')
        sites = []
        dataset.attach(sites, {'Unknown Mound': dict(site='Unknown Mound', record=dict(record, area=True), claims=[claim()]),
                               'Doggerland': dict(site='Doggerland', record=record, claims=[claim()])})
        self.assertEqual({s['name']: s['areaOnly'] for s in sites}, {'Unknown Mound': True, 'Doggerland': False})
        self.assertEqual(dataset.validate_record(dict(record, area='yes')), 'record area must be true or false')


class Migrate(unittest.TestCase):
    def test_migrate_flagship_counts(self):
        url = 'https://example.org/a'
        base = dict(kind='observation', glyph='', place='', part='', young=-1, old=-1, url=url,
                    credit='Author', title='Survey', offset=12)
        rows = [dict(base, note='One.', quote='Q one.', glyph='megablock'),
                dict(base, note='Two.', quote='word ' * 80),
                dict(base, note='Three.', quote='Q three.', sourceClass='independent')]
        images = [dict(kind='Images', label='L', place='Quarry', url='https://example.org/i.jpg', credit='C',
                       thumbnail='', license='CC0', author='A')]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(flagship, 'targets', return_value={'Baalbek': 'Baalbek'}), \
                patch.object(dataset, 'load', return_value={'Baalbek': dict(site='Baalbek', claims=[], record=dict(
                    country='Lebanon', lat=0, lon=0, summary='', wikipedia='Baalbek'))}), \
                patch.object(flagship, 'records', return_value=(rows, images)), \
                patch.object(flagship, 'batches', side_effect=lambda n: iter([[dict(
                    coords='34.0;36.2', url=flagship.wiki('Baalbek'))]])):
            counts = dataset.migrate(Path(tmp), db_path=Path(tmp) / 'none.sqlite')
            doc = dataset.read(Path(tmp) / 'baalbek.json')
        self.assertEqual(counts, {'Baalbek': 3})
        self.assertEqual(len(doc['claims']), 3)
        long = next(c for c in doc['claims'] if c['note'] == 'Two.')
        self.assertLessEqual(len(long['quote']), 300)
        self.assertTrue(('word ' * 80).startswith(long['quote']))
        self.assertEqual(len(doc['images']), 1)
        self.assertEqual(next(c for c in doc['claims'] if c['note'] == 'One.')['glyphs'], ['megablock'])
        self.assertEqual(next(c for c in doc['claims'] if c['note'] == 'Three.')['source']['class'], 'independent')
        self.assertEqual(doc['record']['country'], 'Lebanon')
        self.assertNotIn('offset', json.dumps(doc))

    def test_migrate_refuses_a_folder_that_already_holds_dataset_files(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(flagship, 'targets', return_value={}), \
                patch.object(dataset, 'load', return_value={}):
            out = Path(tmp)
            (out / 'kept.json').write_text('{"site": "Kept", "claims": []}')
            with self.assertRaisesRegex(ValueError, '--force'):
                dataset.migrate(out, db_path=out / 'none.sqlite')
            self.assertEqual((out / 'kept.json').read_text(), '{"site": "Kept", "claims": []}')
            self.assertEqual(dataset.migrate(out, db_path=out / 'none.sqlite', force=True), {})

    def test_migrate_sqlite_screen_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            # A checkout path with a space, '#' or '?' must still open read-only.
            path = Path(tmp) / 'my #1 copy?' / 'p.sqlite'
            path.parent.mkdir()
            db = atlas.database(path, seed=False)
            db.execute("insert into sites(name) values ('Giza')")
            body = 'The shaft is cut in the rock. ' * 3
            db.execute("insert into research_sources(id,site,url,title,body,credit,source_class,site_score,site_judge)"
                       " values (1,'Giza','https://example.org/g','Giza report',?,'Author','curated',0.95,'j')", (body,))
            specs = [('eligible', 'worker', 'pending', 0.95, 0.9),
                     ('unchecked', 'worker', 'pending', None, None),
                     ('wrong', 'worker', 'pending', 0.2, 0.9),
                     ('nquote', 'curiosity_v3', 'pending', 0.95, 0.9),
                     ('weak', 'worker', 'approved', 0.95, 0.5),
                     ('rejected', 'worker', 'rejected', 0.95, 0.9)]
            for i, (name, origin, status, attr, ground) in enumerate(specs, 1):
                quote = 'not in body' if name == 'nquote' else 'The shaft is cut in the rock.'
                category = 'hypothesis' if name == 'eligible' else 'observation'
                db.execute("insert into claims(id,source_id,claim,quote,origin,judge,support,conflict,status,category,"
                           "test,attribution,grounding,dated_object,association) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (i, 1, f'Claim {name}.', quote, origin, None if attr is None else 'j', 0.95, 0.0, status,
                            category, 'Core it' if category == 'hypothesis' else '', attr, ground, 'shaft', 'none'))
            db.execute("insert into feature_support values (1,'Shaft','shaft','A shaft.')")
            db.commit()
            db.close()
            with patch.object(flagship, 'targets', return_value={}):
                counts = dataset.migrate(Path(tmp) / 'out', db_path=path)
            doc = dataset.read(Path(tmp) / 'out' / 'giza.json')
        self.assertEqual(counts, {'Giza': 3})
        notes = {c['note']: c for c in doc['claims']}
        self.assertEqual(set(notes), {'Claim eligible.', 'Claim unchecked.', 'Claim weak.'})
        e = notes['Claim eligible.']
        self.assertEqual(e['kind'], 'interpretation')
        self.assertEqual(e['glyphs'], ['shaft'])
        self.assertEqual(e['place'], 'Shaft')
        self.assertEqual(e['test'], 'Core it')
        self.assertEqual(e['dated_object'], 'shaft')
        self.assertIsNone(dataset.validate_claim(e))


class Serving(unittest.TestCase):
    def doc(self):
        c = claim(kind='phase', place='Court', part='Trench', young=100, old=200)
        return dict(site='Baalbek', claims=[claim(), c, claim('Second.', place='Court', glyphs=['ceramic'])],
                    images=[dict(kind='Images', label='Court photo', place='Court', url='https://c.org/i',
                                 credit='A', thumbnail='https://u.org/t.jpg', license='CC0', author='A')])

    def test_library_items_rows_by_kind(self):
        items = dataset.library_items(self.doc())
        kinds = [i['kind'] for i in items]
        self.assertEqual(kinds.count('References'), 1)
        self.assertEqual(kinds.count('Chronology'), 1)
        self.assertEqual(kinds.count('Features'), 2)
        self.assertEqual(kinds.count('Images'), 1)
        ref = next(i for i in items if i['kind'] == 'References')
        self.assertEqual((ref['label'], ref['url']), ('Survey', 'https://example.org/a'))
        chron = next(i for i in items if i['kind'] == 'Chronology')
        self.assertEqual(chron['label'], 'Court \u00b7 Trench \u00b7 Pottery lay in the trench.')

    def test_library_items_image_without_kind(self):
        doc = self.doc()
        doc['images'] = [dict(label='Bare', place='Court', url='https://c.org/b')]
        images = [i for i in dataset.library_items(doc) if i['kind'] == 'Images']
        self.assertEqual([i['label'] for i in images], ['Bare'])

    def test_local_report_photo_stays_out_of_public_rows(self):
        doc = self.doc()
        image = doc['images'][0]
        del image['thumbnail']
        with tempfile.TemporaryDirectory() as tmp, patch.object(atlas, 'MEDIA', Path(tmp)):
            photo = dataset.preview_path(image['url'])
            photo.touch()
            payload = dict(counts={}, items=[], total=0, size=10)
            dataset.extra_library(payload, 'Baalbek', 'Images', '', 1, {'Baalbek': doc})
            self.assertEqual(payload['items'][0]['thumbnail'], '/media/' + photo.name)
            self.assertNotIn('thumbnail', dataset.library_items(doc)[0])

    def test_earlier_page_photo_is_not_counted_again(self):
        doc = self.doc()
        doc['images'].append(dict(url='https://example.org/fresh'))
        payload = dict(size=1, total=1, items=[], counts={'Images': 1})
        dataset.extra_library(payload, 'Baalbek', 'Images', '', 2, {'Baalbek': doc},
                              existing=[dict(url='https://c.org/i')])
        self.assertEqual((payload['total'], payload['counts']['Images']), (2, 2))
        self.assertEqual([i['url'] for i in payload['items']], ['https://example.org/fresh'])

    def test_extra_library_pages_and_counts(self):
        payload = dict(size=2, total=1, items=[{}], counts={})
        dataset.extra_library(payload, 'Baalbek', 'Features', '', 1, {'Baalbek': self.doc()})
        self.assertEqual((payload['total'], len(payload['items'])), (3, 2))
        self.assertEqual(payload['counts']['Features'], 2)
        none = dict(size=2, total=0, items=[], counts={})
        dataset.extra_library(none, 'Nowhere', 'Features', '', 1, {'Baalbek': self.doc()})
        self.assertEqual((none['total'], none['counts']), (0, {}))

    def test_refresh_seeds_matches_build_hash(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'research').mkdir()
            f = root / 'research' / 'a.json'
            f.write_bytes(b'{"x":1}\r\n')
            seeds = root / 'seeds.json'
            seeds.write_text('{\n  "sites.psv": "abc"\n}\n')
            with patch.object(dataset, 'SEEDS', seeds), patch.object(dataset, 'DATA', root / 'research'):
                dataset.refresh_seeds([f])
            text = seeds.read_text()
            got = json.loads(text)
        self.assertEqual(got['sites.psv'], 'abc')
        self.assertEqual(got['research/a.json'], hashlib.sha256(b'{"x":1}\n').hexdigest())
        self.assertEqual(text, json.dumps(got, indent=2, sort_keys=True) + '\n')


class Contributions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data, self.local = self.root / 'data/research', self.root / 'local/research'
        self.seeds = self.root / 'data/seeds.json'
        self.seeds.parent.mkdir(parents=True)
        self.seeds.write_text('{}\n')
        for p in (patch.object(dataset, 'DATA', self.data), patch.object(dataset, 'LOCAL', self.local),
                  patch.object(dataset, 'SEEDS', self.seeds)):
            p.start()
            self.addCleanup(p.stop)

    def sent(self, *claims, **extra):
        f = self.root / 'mine.json'
        doc = dict(format='paleoscope-research/1', sites=[dict(site='Baalbek', claims=list(claims), **extra)])
        f.write_text(json.dumps(doc))
        return f

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}

    def test_export_local_wraps_local_layer(self):
        dataset.write(self.local / 'baalbek.json', dict(site='Baalbek', claims=[claim()]))
        out = dataset.export_local()
        self.assertEqual(out['format'], 'paleoscope-research/1')
        self.assertEqual([d['site'] for d in out['sites']], ['Baalbek'])
        self.assertEqual(out['sites'][0]['claims'][0]['id'], claim()['id'])

    def test_merge_adds_claims_and_refreshes_seeds(self):
        a, b = claim(), claim('Second.', 'https://example.org/b')
        counts = dataset.merge(self.sent(a, b))
        self.assertEqual(counts['added'], 2)
        self.assertEqual(len(dataset.read(self.data / 'baalbek.json')['claims']), 2)
        seeds = json.loads(self.seeds.read_text())
        self.assertEqual(seeds['research/baalbek.json'],
                         dataset.seed_hash((self.data / 'baalbek.json').read_bytes()))

    def test_merge_follows_load_rule_for_existing_claims(self):
        base = claim(glyphs=['tell'])
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[base],
                                                        record=dict(country='Lebanon', lat=1, lon=2)))
        mine = dict(claim(glyphs=['megablock'], note='Different words.'), id=base['id'])
        dataset.merge(self.sent(mine, record=dict(country='Elsewhere', lat=3, lon=4)), seeds=False)
        doc = dataset.read(self.data / 'baalbek.json')
        self.assertEqual(doc['claims'][0]['note'], base['note'])
        self.assertEqual(doc['claims'][0]['glyphs'], ['tell', 'megablock'])
        self.assertEqual(doc['record']['country'], 'Lebanon')

    def test_merge_rejects_malformed_file_atomically(self):
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[claim()]))
        good = claim('Fine.', 'https://example.org/c')
        bad_docs = [
            dict(format='other/1', sites=[]),
            dict(format='paleoscope-research/1', sites={}),
            dict(format='paleoscope-research/1', sites=[dict(site='Baalbek', claims='x')]),
            dict(format='paleoscope-research/1', sites=[dict(site='Baalbek', claims=[good]),
                 dict(site='Other', claims=[claim(url='http://example.org/a')])]),
            dict(format='paleoscope-research/1', sites=[dict(site='Baalbek', claims=[good, 5])]),
        ]
        for doc in bad_docs:
            f = self.root / 'bad.json'
            f.write_text(json.dumps(doc))
            before = self.snapshot()
            with self.assertRaises(ValueError):
                dataset.merge(f)
            self.assertEqual(self.snapshot(), before)
        f.write_text('not json')
        with self.assertRaises(ValueError):
            dataset.merge(f)

    def test_merge_refuses_a_record_description_with_research_process_wording(self):
        rec = dict(country='Lebanon', lat=34.0, lon=36.2, summary='Wikipedia calls the platform a temple.')
        f = self.sent(claim(), record=rec)
        before = self.snapshot()
        with self.assertRaises(ValueError) as e:
            dataset.merge(f, seeds=False)
        self.assertIn('research-process wording', str(e.exception))
        self.assertEqual(self.snapshot(), before)

    def test_research_only_site_without_a_description_shows_one_observation(self):
        doc = dict(site='Kel Mound', record=dict(lat=1, lon=2),
                   claims=[claim('Wikipedia says the mound is large.'), claim('The mound is 12 m high and built of mudbrick.')])
        row = dataset._site_row('Kel Mound', doc)
        self.assertEqual(row['summary'], 'The mound is 12 m high and built of mudbrick.')

    def test_merge_writes_valid_record_and_image(self):
        img = dict(url='https://example.org/i.jpg', thumbnail='https://upload.wikimedia.org/t.jpg', credit='C', place='Hall')
        rec = dict(country='Lebanon', lat=34.0, lon=36.2, summary='A temple site.')
        dataset.merge(self.sent(claim(), record=rec, images=[img]), seeds=False)
        doc = dataset.read(self.data / 'baalbek.json')
        self.assertEqual((doc['record'], doc['images']), (rec, [img]))

    def test_merge_dedupes_images_by_url(self):
        img = dict(url='https://example.org/i.jpg', label='Hall · Columns', place='Hall')
        dataset.merge(self.sent(claim(), images=[img]), seeds=False)
        relabelled = dict(img, label='Baalbek · Columns', place='Baalbek')
        other = dict(url='https://example.org/j.jpg')
        dataset.merge(self.sent(claim(), images=[relabelled, other, dict(other, label='Twice')]), seeds=False)
        doc = dataset.read(self.data / 'baalbek.json')
        self.assertEqual(doc['images'], [img, other])

    def test_local_research_adds_claim_and_only_new_photos(self):
        img = dict(url='https://commons.wikimedia.org/wiki/File:West_Door.jpg')
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[], images=[img]))
        repeat = dict(url='https://commons.wikimedia.org/wiki/File:West%20Door.jpg', kind='Images')
        other = dict(url='https://example.org/east', thumbnail='https://upload.wikimedia.org/wikipedia/commons/b/bc/East.jpg')
        resized = dict(url='https://example.org/resize',
                       thumbnail='https://upload.wikimedia.org/wikipedia/commons/thumb/b/bc/East.jpg/320px-East.jpg')
        doc = dict(site='Baalbek', claims=[claim()], images=[repeat, other, resized])
        dataset.merge_docs([doc], into=self.local, seeds=False)
        saved = dataset.read(self.local / 'baalbek.json')
        self.assertEqual(saved['claims'], [claim()])
        self.assertEqual(saved['images'], [other])

    def test_merge_rejects_unsafe_images_and_records(self):
        ok = dict(url='https://example.org/i.jpg')
        cases = [
            dict(images=[dict(ok, offset=12)]),
            dict(images=[dict(url='http://example.org/i.jpg')]),
            dict(images=[dict(ok, caption='x' * 301)]),
            dict(images=[dict(ok, thumbnail='ftp://x')]),
            dict(images=[dict(ok, label='Site · Site underground city 101.jpg')]),
            # The atlas CSP loads images only from upload.wikimedia.org; Commons now hands out thumb.wikimedia.org.
            dict(images=[dict(ok, thumbnail='https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/X.jpg/500px-X.jpg')]),
            dict(record=dict(country='X', lat='x', lon=1, summary='s')),
            dict(record=dict(country='X', lat=True, lon=1, summary='s')),
            dict(record=dict(country='X', lat=95, lon=1, summary='s')),
            dict(record=dict(country='X', lat=1, lon=1, summary='s' * 601)),
        ]
        dataset.write(self.data / 'other.json', dict(site='Other', claims=[claim()]))
        for extra in cases:
            f = self.sent(claim('New.', 'https://example.org/n'), **extra)
            before = self.snapshot()
            with self.assertRaises(ValueError, msg=str(extra)):
                dataset.merge(f)
            self.assertEqual(self.snapshot(), before)

    def test_merge_rejects_non_list_glyphs(self):
        f = self.sent(claim(glyphs='tell'))
        before = self.snapshot()
        with self.assertRaises(ValueError):
            dataset.merge(f)
        self.assertEqual(self.snapshot(), before)
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[dict(claim(), glyphs='tell')]))
        f = self.sent(claim(glyphs=['tell']))
        before = self.snapshot()
        with self.assertRaises(ValueError):
            dataset.merge(f)
        self.assertEqual(self.snapshot(), before)

    def test_load_skips_bad_images_and_records(self):
        good = dict(url='https://example.org/i.jpg')
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[claim()],
            record=dict(country='X', lat='x', lon=1, summary='s'), images=[good, dict(good, offset=3)]))
        with self.assertLogs('paleoscope.dataset', logging.WARNING) as logs:
            doc = dataset.load(local=False)['Baalbek']
        self.assertNotIn('record', doc)
        self.assertEqual(doc['images'], [good])
        self.assertEqual(len(logs.records), 2)

    def test_merge_same_site_twice_keeps_both(self):
        a, b = claim(), claim('Second.', 'https://example.org/b')
        f = self.root / 'twice.json'
        f.write_text(json.dumps(dict(format='paleoscope-research/1', sites=[
            dict(site='Baalbek', claims=[a]), dict(site='baalbek', claims=[b])])))
        counts = dataset.merge(f, seeds=False)
        self.assertEqual((counts['added'], counts['sites']), (2, 1))
        doc = dataset.read(self.data / 'baalbek.json')
        self.assertEqual(sorted(c['id'] for c in doc['claims']), sorted([a['id'], b['id']]))
        self.assertEqual(doc['site'], 'Baalbek')

    def test_merge_accepts_person_claim_without_quote_key(self):
        mine = claim('My own reading.', author='person')
        del mine['quote']
        self.assertEqual(dataset.merge(self.sent(mine), seeds=False)['added'], 1)
        self.assertEqual(dataset.read(self.data / 'baalbek.json')['claims'][0]['quote'], '')

    def test_merge_errors_name_the_site_and_claim(self):
        bad = claim('Too long.', quote='x' * 301)
        with self.assertRaisesRegex(ValueError, r"Baalbek.*claim 2 \(baalbek-[0-9a-f]{8}\).*longer than 300"):
            dataset.merge(self.sent(claim(), bad))
        self.data.mkdir(parents=True)
        (self.data / 'baalbek.json').write_text('[]')
        f = self.sent(claim())
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'baalbek.json: existing file is not a site document'):
            dataset.merge(f)
        self.assertEqual(self.snapshot(), before)
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[dict(claim(), glyphs='tell')]))
        with self.assertRaisesRegex(ValueError, r'baalbek.json: existing claim baalbek-[0-9a-f]{8} has glyphs'):
            dataset.merge(self.sent(claim(glyphs=['tell'])))

    def test_merge_into_foreign_folder_with_seeds_refuses_before_writing(self):
        other = self.root / 'elsewhere'
        f = self.sent(claim())
        before = self.snapshot()
        with self.assertRaises(ValueError):
            dataset.merge(f, into=other)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(other.exists())
        self.assertEqual(dataset.merge(f, into=other, seeds=False)['added'], 1)

    def test_validate_claim_rejects_unknown_glyph_keys(self):
        self.assertIsNone(dataset.validate_claim(claim(glyphs=['tell', 'megablock'])))
        for key in ('nope', 'tell" onmouseover="alert(1)', '<img src=x>', ''):
            self.assertRegex(dataset.validate_claim(claim(glyphs=[key])) or '', 'glyph', key)

    def test_merge_rejects_hostile_site_names(self):
        for name in ('<img src=x onerror=alert(1)>', 'a/b', 'a\\b', '.hidden', 'bell\x07', 'x' * 121, ' '):
            f = self.root / 'hostile.json'
            f.write_text(json.dumps(dict(format='paleoscope-research/1', sites=[dict(site=name, claims=[claim()])])))
            before = self.snapshot()
            with self.assertRaises(ValueError, msg=repr(name)):
                dataset.merge(f)
            self.assertEqual(self.snapshot(), before)
        self.assertIsNone(dataset.validate_site_name("Tassili n'Ajjer"))
        self.assertIsNone(dataset.validate_site_name('Çayönü Tepesi'))

    def test_load_skips_files_with_hostile_site_names(self):
        dataset.write(self.data / 'bad.json', dict(site='<b>Bad</b>', claims=[claim()]))
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[claim()]))
        with self.assertLogs('paleoscope.dataset', logging.WARNING):
            docs = dataset.load(local=False)
        self.assertEqual(list(docs), ['Baalbek'])

    def test_merge_dedupes_by_source_url_and_quote(self):
        held = claim('Pottery lay in the trench.', glyphs=['tell'])
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[held]))
        rerun = claim('Pottery was found lying in the trench.', glyphs=['ceramic'])
        self.assertNotEqual(rerun['id'], held['id'])
        counts = dataset.merge(self.sent(rerun), seeds=False)
        self.assertEqual((counts['added'], counts['updated']), (0, 1))
        doc = dataset.read(self.data / 'baalbek.json')
        self.assertEqual([c['id'] for c in doc['claims']], [held['id']])
        self.assertEqual(doc['claims'][0]['note'], held['note'])
        self.assertEqual(doc['claims'][0]['glyphs'], ['tell', 'ceramic'])
        other = claim('Another reading of the trench.', 'https://example.org/z')
        self.assertEqual(dataset.merge(self.sent(other), seeds=False)['added'], 1)

    def test_merge_adds_an_observation_and_a_phase_that_share_a_quote(self):
        seen = claim('The hall was built about 1600-1100 BC.', quote='The hall was built about 1600-1100 BC.')
        dated = claim('Hall construction.', quote='The hall was built about 1600-1100 BC.', kind='phase',
                      part='Hall', young=3100, old=3600)
        counts = dataset.merge(self.sent(seen, dated), seeds=False)
        self.assertEqual(counts['added'], 2)
        kinds = sorted(c['kind'] for c in dataset.read(self.data / 'baalbek.json')['claims'])
        self.assertEqual(kinds, ['observation', 'phase'])

    def test_merge_keeps_incoming_claims_with_one_quote_and_different_notes(self):
        a = claim('Pottery lay in the trench.')
        b = claim('Sherds were recorded in the trench fill.')
        self.assertEqual(dataset.merge(self.sent(a, b), seeds=False)['added'], 2)
        self.assertEqual(len(dataset.read(self.data / 'baalbek.json')['claims']), 2)

    def test_merge_never_folds_a_phase_into_an_existing_observation(self):
        held = claim('The hall was built about 1600-1100 BC.', quote='The hall was built about 1600-1100 BC.')
        dataset.write(self.data / 'baalbek.json', dict(site='Baalbek', claims=[held]))
        dated = claim('Hall construction.', quote='The hall was built about 1600-1100 BC.', kind='phase',
                      part='Hall', young=3100, old=3600)
        self.assertEqual(dataset.merge(self.sent(dated), seeds=False)['added'], 1)

    def test_merge_keeps_quoteless_person_claims_apart(self):
        a = claim('My first reading.', author='person', quote='')
        b = claim('My second reading.', author='person', quote='')
        self.assertEqual(dataset.merge(self.sent(a, b), seeds=False)['added'], 2)

    def test_merge_skips_sourceless_person_claims(self):
        loose = claim('Only mine.', author='person', quote='')
        loose['source'] = dict(title='', credit='', **{'class': 'independent'})
        counts = dataset.merge(self.sent(loose, claim()), seeds=False)
        self.assertEqual((counts['skipped'], counts['added']), (1, 1))
        ids = [c['id'] for c in dataset.read(self.data / 'baalbek.json')['claims']]
        self.assertEqual(ids, [claim()['id']])


def event(**extra):
    e = dict(id='test-flood', bp=9000, title='Test flood', scope='regional', glyph='wave',
             summary='A flood.', source='https://example.org/flood', claims=[])
    e.update(extra)
    return e


def event_claim(**extra):
    url, note = 'https://example.org/cause', 'A comet caused it.'
    c = dict(id=dataset.claim_id('test-flood', url, note), note=note, topic='cause', stance='supports',
             quote='A comet.', author='researcher',
             source=dict(url=url, title='Paper', credit='Author', **{'class': 'independent'}))
    c.update(extra)
    return c


class Events(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.file, self.local = root / 'events.json', root / 'local'
        for p in (patch.object(dataset, 'EVENTS', self.file), patch.object(dataset, 'LOCAL', self.local),
                  patch.object(dataset, 'DATA', root / 'data')):
            p.start()
            self.addCleanup(p.stop)

    def test_events_file_valid(self):
        events = dataset.read(Path(__file__).resolve().parents[1] / 'data/events.json')['events']
        self.assertEqual([e['bp'] for e in events], [14600, 12900, 11300, 8150, 7700])
        for e in events:
            self.assertIsNone(dataset.validate_event(e), e['id'])
            ids = [c['id'] for c in e['claims']]
            self.assertEqual(len(ids), len(set(ids)), e['id'])
            for c in e['claims']:
                self.assertIsNone(dataset.validate_event_claim(c), c['id'])
                self.assertEqual(c['id'], dataset.claim_id(e['title'], c['source']['url'], c['note']))
        storegga = next(e for e in events if e['bp'] == 8150)
        self.assertTrue(storegga['map']['zone'])
        self.assertEqual(len(storegga['evidence']), 4)

    def test_regional_events_with_an_origin_open_on_their_outline(self):
        # The map shows the origin glyph and moves to the event only in the outline view (web/impacts.js).
        events = dataset.read(Path(__file__).resolve().parents[1] / 'data/events.json')['events']
        for e in events:
            if e['scope'] == 'regional' and e.get('map', {}).get('origin'):
                self.assertTrue(e['map'].get('zone'), e['id'])

    def test_validate_event_rejects(self):
        self.assertIsNone(dataset.validate_event(event()))
        self.assertIsNone(dataset.validate_event(event(claims=[event_claim()])))
        for bad in (event(bp=24001), event(bp=-1), event(bp=1.5), event(scope='local'), event(source='http://x.org'),
                    event(map=dict(zone=[[1, 2]])), event(evidence=[[1, 2, 'label']]),
                    event(claims=[{k: v for k, v in event_claim().items() if k != 'stance'}]),
                    event(claims=[{k: v for k, v in event_claim().items() if k != 'topic'}]),
                    event(claims=[event_claim(stance='mocks')]), event(claims=[event_claim(topic='colour')]),
                    event(claims=[event_claim(quote='x' * 301)])):
            self.assertTrue(dataset.validate_event(bad), bad)

    def test_load_skips_bad_events_and_claims(self):
        good = event(claims=[event_claim(), event_claim(stance='mocks', note='Other.')])
        dataset.write(self.file, dict(events=[good, event(id='bad', bp=99999), event(title='Dup')]))
        with self.assertLogs('paleoscope.dataset', logging.WARNING) as logs:
            events = dataset.load_events(local=False)
        self.assertEqual([e['id'] for e in events], ['test-flood'])
        self.assertEqual(len(events[0]['claims']), 1)
        self.assertEqual(len(logs.records), 3)

    def test_load_events_orders_oldest_first_and_survives_missing_file(self):
        self.assertEqual(dataset.load_events(local=True), [])
        dataset.write(self.file, dict(events=[event(id='b', bp=5000), event(id='a', bp=9000)]))
        self.assertEqual([e['id'] for e in dataset.load_events(local=False)], ['a', 'b'])

    def test_local_event_claims_merge_by_id_and_local_only_events_are_added(self):
        dataset.write(self.file, dict(events=[event(claims=[event_claim()])]))
        mine = event_claim(note='A comet caused it.', stance='disputes')   # same id, local stance ignored
        extra = event_claim(note='Meltwater instead.', stance='alternative')
        extra['id'] = dataset.claim_id('test-flood', extra['source']['url'], extra['note'])
        dataset.write(self.local / 'events.json', dict(events=[
            event(claims=[mine, extra]), event(id='local-only', bp=3000, title='Local only')]))
        public = dataset.load_events(local=False)
        self.assertEqual(len(public), 1)
        both = {e['id']: e for e in dataset.load_events(local=True)}
        self.assertEqual(sorted(both), ['local-only', 'test-flood'])
        claims = both['test-flood']['claims']
        self.assertEqual([c['stance'] for c in claims], ['supports', 'alternative'])
        self.assertTrue(claims[1]['local'])
        self.assertTrue(both['local-only']['local'])

    def test_local_events_file_is_not_a_site_document(self):
        dataset.write(self.local / 'events.json', dict(events=[event()]))
        with self.assertNoLogs('paleoscope.dataset', logging.WARNING):
            self.assertEqual(dataset.load(local=True), {})
            self.assertEqual(dataset.export_local()['sites'], [])


if __name__ == '__main__':
    unittest.main()
