"""The explore command: any site name -> Curiosity v3 -> dataset format. Every network call is patched."""
import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from paleoscope import dataset, explore, flagship
from paleoscope import research as r

SITES = [dict(name='Göbekli Tepe', source='https://tastepeler.org/gobeklitepe'),
         dict(name='Baalbek', source='https://en.wikipedia.org/wiki/Baalbek'),
         dict(name='Yonaguni', source='https://en.wikipedia.org/wiki/Yonaguni_Monument')]
BODY = 'The trench beside the Temple of Jupiter contained pottery, glass beads and a sealed hearth below the wall.'


def no_network(url):
    raise AssertionError('unexpected network call: ' + url)


def wiki_fetch(pages, entities, search=None, calls=None):
    """A fake fetch for the Wikipedia and Wikidata APIs."""
    def fetch(url):
        if calls is not None:
            calls.append(url)
        parts = urlsplit(url)
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        if parts.hostname == 'en.wikipedia.org' and q.get('list') == 'search':
            hits = [dict(title=t) for t in (search or {}).get(q['srsearch'], [])]
            return json.dumps(dict(query=dict(search=hits))).encode()
        if parts.hostname == 'en.wikipedia.org':
            page = pages.get(q['titles'], dict(title=q['titles'], missing=True))
            return json.dumps(dict(query=dict(pages=[page]))).encode()
        if parts.hostname == 'www.wikidata.org':
            return json.dumps(dict(entities={i: entities[i] for i in q['ids'].split('|')})).encode()
        raise AssertionError('unexpected host ' + url)
    return fetch


def statement(value, rank='normal'):
    return dict(rank=rank, mainsnak=dict(datavalue=dict(value=value)))


QARAMEL_PAGES = {'Tell Qaramel': dict(title='Tell Qaramel', pageprops=dict(wikibase_item='Q100'))}
QARAMEL_ENTITIES = {
    'Q100': dict(claims=dict(P625=[statement(dict(latitude=36.37305, longitude=37.27472))],
                             P17=[statement(dict(id='Q858'))])),
    'Q858': dict(labels=dict(en=dict(value='Syria'))),
}


def report(site='Baalbek', **extra):
    docs = [dict(url='https://en.wikipedia.org/wiki/Baalbek', title='Baalbek', body=BODY,
                 credit='Wikipedia contributors · CC BY-SA 4.0', sourceClass='curated')]
    good = dict(doc=0, quote=BODY, note='Pottery and glass beads lay in the trench by the Temple of Jupiter.',
                claim='Pottery and glass beads lay in the trench by the Temple of Jupiter.', glyph='ceramic',
                place='Temple of Jupiter', part='finds', kind='observation', young=-1, old=-1,
                sourceClass='curated', flagshipValid=True, probe='finds', score=3)
    bad = dict(good, note='A sealed hearth lay below the wall.', flagshipValid=False)
    photo = dict(image=0, place='Temple of Jupiter', caption='Columns', frame='a/ab/x.jpg', kind='Images',
                 label='Temple of Jupiter · Columns', url='https://commons.wikimedia.org/wiki/File:x.jpg',
                 credit='Author · CC BY-SA 4.0', thumbnail='https://upload.wikimedia.org/x.jpg',
                 license='CC BY-SA 4.0', author='Author')
    out = dict(site=site, version='curiosity_v3', accepted=[good, bad], sourceDocuments=docs,
               photos=[photo], merged=dict(photos=[photo]), budget=dict(max_calls=6),
               usage=dict(wallSeconds=12.5, passages=4, calls=0), tokens=dict(cost=0.0123))
    out.update(extra)
    return out


class Resolve(unittest.TestCase):
    def test_resolve_matches_catalogue_case_and_accents(self):
        for typed in ('gobekli tepe', ' Göbekli Tepe ', 'GÖBEKLİ TEPE'):
            found = explore.resolve(typed, SITES, fetch=no_network)
            self.assertEqual(found['site'], 'Göbekli Tepe')
            self.assertIsNone(found['record'])
        self.assertEqual(explore.resolve('baalbek', SITES, fetch=no_network)['wikipedia'], 'Baalbek')

    def test_resolve_new_site_builds_record(self):
        found = explore.resolve('Tell Qaramel', SITES, fetch=wiki_fetch(QARAMEL_PAGES, QARAMEL_ENTITIES))
        self.assertEqual(found['site'], 'Tell Qaramel')
        self.assertEqual(found['wikipedia'], 'Tell_Qaramel')
        rec = found['record']
        self.assertEqual((rec['lat'], rec['lon'], rec['country'], rec['wikipedia']),
                         (36.37305, 37.27472, 'Syria', 'Tell_Qaramel'))
        self.assertIsNone(dataset.validate_record(rec))

    def test_resolve_uses_search_and_reuses_catalogue_article(self):
        pages = {'Yonaguni Monument': dict(title='Yonaguni Monument', pageprops=dict(wikibase_item='Q1'))}
        found = explore.resolve('yonaguni underwater', SITES, fetch=wiki_fetch(
            pages, {}, search={'yonaguni underwater': ['Yonaguni Monument']}))
        self.assertEqual(found['site'], 'Yonaguni')
        self.assertIsNone(found['record'])

    def test_resolve_rejects_place_without_coordinates(self):
        pages = {'Atlantis': dict(title='Atlantis', pageprops=dict(wikibase_item='Q2'))}
        with self.assertRaisesRegex(ValueError, 'coordinates'):
            explore.resolve('Atlantis', SITES, fetch=wiki_fetch(pages, {'Q2': dict(claims={})}))
        with self.assertRaisesRegex(ValueError, 'Wikipedia'):
            explore.resolve('Nowhere at all', SITES, fetch=wiki_fetch({}, {}))


class KnownSites(unittest.TestCase):
    def test_catalogue_wikipedia_title_comes_first(self):
        traits = dict(explore.atlas.TRAITS)
        traits['Abu Simbel'] = dict(traits['Abu Simbel'], wikipedia='Abu_Simbel_temples')
        traits['Temple of Edfu'] = dict(traits['Temple of Edfu'], wikipedia='')
        with patch.object(explore.atlas, 'TRAITS', traits), patch.object(dataset, 'load', return_value={}):
            rows = {s['name']: s for s in explore.known_sites()}
        self.assertEqual(explore.resolve('abu simbel', list(rows.values()), fetch=no_network)['wikipedia'],
                         'Abu_Simbel_temples')   # over the catalogue source, a Wikipedia URL
        self.assertEqual(rows['Temple of Edfu']['wikipedia'], 'Temple_of_Edfu')   # the catalogue source is a Wikipedia URL

    def test_dataset_record_title_names_a_research_only_site(self):
        doc = dict(site='Tell Qaramel', claims=[], record=dict(wikipedia='Tell_Qaramel'))
        with patch.object(dataset, 'load', return_value={'Tell Qaramel': doc}):
            rows = {s['name']: s for s in explore.known_sites()}
        self.assertEqual(rows['Tell Qaramel']['wikipedia'], 'Tell_Qaramel')


class ToDataset(unittest.TestCase):
    def test_to_dataset_keeps_valid_claims_with_their_source(self):
        rep = report()
        rep['accepted'].append(dict(rep['accepted'][0], doc=5, note='Out of range document claim.'))
        rep['accepted'].append(dict(rep['accepted'][0], kind='hypothesis', note='Unknown kind claim here.'))
        claims = explore.to_dataset('Baalbek', rep)
        self.assertEqual(len(claims), 1)
        c = claims[0]
        self.assertIsNone(dataset.validate_claim(c))
        self.assertEqual((c['author'], c['glyphs'], c['source']['url'], c['source']['class']),
                         ('researcher', ['ceramic'], 'https://en.wikipedia.org/wiki/Baalbek', 'curated'))
        self.assertEqual(c['id'], dataset.claim_id('Baalbek', c['source']['url'], c['note']))
        self.assertNotIn('offset', c)


    def test_to_dataset_converts_calendar_years_and_drops_modern_phases(self):
        rep = report()
        base = rep['accepted'][0]
        rep['accepted'] = [
            dict(base, kind='phase', part='flood', note='In 1318 a flood ruined the lower town of Zzyzx.',
                 young=1318, old=1318),
            dict(base, kind='phase', part='listing', note='Zzyzx was inscribed as a heritage site in 1984.',
                 young=1984, old=1984)]
        claims = {c['note']: c for c in explore.to_dataset('Zzyzx', rep)}
        flood = claims['In 1318 a flood ruined the lower town of Zzyzx.']
        self.assertEqual((flood['kind'], flood['young'], flood['old']), ('phase', 682, 682))
        listing = claims['Zzyzx was inscribed as a heritage site in 1984.']
        self.assertEqual((listing['kind'], listing['young'], listing['old']), ('observation', -1, -1))


class ExploreSite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.data, self.local, self.home = root / 'data/research', root / 'local/research', root / 'flagship'
        self.seeds = root / 'data/seeds.json'
        self.seeds.parent.mkdir(parents=True)
        self.seeds.write_text('{}\n')
        self.home.mkdir()
        (self.home / 'Baalbek.json').write_text(json.dumps([dict(
            url=flagship.wiki('Baalbek'), title='Baalbek', body=BODY, kind='article')]))
        self.reports = root / 'curiosity_v3'
        self.addCleanup(patch.stopall)
        self.prepare = patch.object(flagship, 'prepare').start()
        self.db_import = patch.object(explore.curiosity_v3, 'db_import', return_value=dict(runId=1)).start()
        self.run = patch.object(explore.curiosity_v3, 'run', side_effect=lambda site, **kw: report(site)).start()
        for p in (patch.object(dataset, 'DATA', self.data), patch.object(dataset, 'LOCAL', self.local),
                  patch.object(dataset, 'SEEDS', self.seeds), patch.object(flagship, 'HOME', self.home),
                  patch.object(flagship, 'fetch', no_network),
                  patch.object(explore, 'known_sites', return_value=list(SITES)),
                  patch.object(explore, 'REPORTS', self.reports),
                  patch.object(r, 'api_key', side_effect=ValueError('no key'))):
            p.start()

    def files(self):
        return [p for d in (self.data, self.local) if d.exists() for p in d.rglob('*') if p.is_file()]

    def test_pictures_adds_only_photos_with_checked_rights(self):
        import hashlib
        frames = {'a/ab/Temple.jpg': 'The temple.', 'c/cd/Refused.jpg': 'No licence.'}
        (self.home / 'Baalbek.json').write_text(json.dumps([dict(url=flagship.wiki('Baalbek'), title='Baalbek',
                                                                 body=BODY, kind='article', images=frames)]))
        (self.home / 'images').mkdir()
        rights = lambda frame: self.home / 'images' / (hashlib.sha256(frame.encode()).hexdigest() + '.json')
        rights('a/ab/Temple.jpg').write_text(json.dumps(dict(
            frame='a/ab/Temple.jpg', url='https://commons.wikimedia.org/wiki/File:Temple.jpg',
            thumbnail='https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Temple.jpg/500px-Temple.jpg',
            author='Ann Lee', license='CC BY 4.0', credit='Ann Lee · CC BY 4.0')))
        rights('c/cd/Refused.jpg').write_text('{}')
        rows = explore.add_pictures(['Baalbek'])
        self.assertEqual(rows, [dict(site='Baalbek', checked=0, images=1)])
        doc = json.loads((self.local / 'baalbek.json').read_text())
        self.assertEqual([i['url'] for i in doc['images']], ['https://commons.wikimedia.org/wiki/File:Temple.jpg'])
        self.assertEqual(doc['images'][0]['credit'], 'Ann Lee · CC BY 4.0')
        self.assertFalse(self.data.exists())
        self.assertEqual(self.seeds.read_text(), '{}\n')

    def test_topic_searches_its_sides_first_with_site_extraction(self):
        explore.explore_site('Baalbek', topic='red coating')
        kw = self.run.call_args.kwargs
        self.assertEqual(kw['questions'], explore.event_terms('red coating'))
        self.assertNotIn('event', kw)
        explore.explore_site('Baalbek')
        self.assertNotIn('questions', self.run.call_args.kwargs)

    def test_dry_run_writes_nothing(self):
        out = explore.explore_site('Baalbek')
        self.assertEqual(self.files(), [])
        self.assertEqual(self.seeds.read_text(), '{}\n')
        kw = self.run.call_args.kwargs
        self.assertEqual(self.run.call_args.args, ('Baalbek',))
        self.assertEqual((kw['send'], kw['discover'], kw['tavily'], kw['vision']), (False, False, False, False))
        self.assertEqual(kw['flagship_home'], self.home)
        self.assertEqual(out['site'], 'Baalbek')
        self.assertEqual(out['sources'], ['https://en.wikipedia.org/wiki/Baalbek'])
        self.assertEqual(out['planned_calls'], 4 + 1)
        self.assertEqual(out['wikipedia'], 'Baalbek')
        self.prepare.assert_not_called()
        self.assertFalse(self.reports.exists())
        self.db_import.assert_not_called()

    def test_send_keeps_private_report_and_imports_it(self):
        out = explore.explore_site('Baalbek', send=True)
        saved = list(self.reports.glob('baalbek.*.report.json'))
        self.assertEqual([str(p) for p in saved], [out['report']])
        kept = json.loads(saved[0].read_text())
        self.assertEqual((kept['site'], kept['tokens']['cost']), ('Baalbek', 0.0123))
        self.assertEqual(self.db_import.call_args.args[0], 'Baalbek')
        self.assertEqual(self.db_import.call_args.args[1]['site'], 'Baalbek')

    def test_send_survives_db_import_refusal(self):
        import sqlite3
        for error in (ValueError('Site is not in the atlas catalogue'), sqlite3.OperationalError('locked')):
            self.db_import.side_effect = error
            with self.assertLogs('paleoscope.explore', 'WARNING') as logs:
                out = explore.explore_site('Baalbek', send=True)
            self.assertEqual(len(logs.records), 1)
            self.assertTrue(Path(out['report']).exists())
            self.assertTrue((self.local / 'baalbek.json').exists())

    def test_send_keeps_claims_when_private_report_cannot_be_written(self):
        self.reports.parent.mkdir(parents=True, exist_ok=True)
        self.reports.write_text('a file where the report folder should be')
        scratch = Path(self.tmp.name) / 'scratch'
        scratch.mkdir()
        with self.assertLogs('paleoscope.explore', 'WARNING') as logs, \
                patch.object(explore.tempfile, 'tempdir', str(scratch)):
            out = explore.explore_site('Baalbek', send=True)
        self.assertIn('private report not kept', logs.output[0])
        self.assertEqual(Path(out['report']).parent, scratch)
        self.assertIn('accepted', json.loads(Path(out['report']).read_text()))
        self.assertTrue((self.local / 'baalbek.json').exists())
        self.assertGreater(out['claims_added'], 0)

    def test_send_writes_local_then_dataset(self):
        out = explore.explore_site('Baalbek', send=True)
        kw = self.run.call_args.kwargs
        self.assertEqual((kw['send'], kw['discover'], kw['tavily'], kw['vision']), (True, True, False, True))
        doc = dataset.read(self.local / 'baalbek.json')
        self.assertEqual(len(doc['claims']), 1)
        self.assertEqual(doc['claims'][0]['author'], 'researcher')
        self.assertEqual([i['url'] for i in doc['images']], ['https://commons.wikimedia.org/wiki/File:x.jpg'])
        self.assertFalse(self.data.exists())
        self.assertEqual(self.seeds.read_text(), '{}\n')
        self.assertEqual((out['site'], out['claims_added'], out['seconds'], out['cost']), ('Baalbek', 1, 12.5, 0.0123))
        self.assertEqual(out['path'], str(self.local / 'baalbek.json'))

        with patch.object(r, 'api_key', return_value='key'):
            out = explore.explore_site('Baalbek', send=True, dataset=True, vision=False)
        kw = self.run.call_args.kwargs
        self.assertEqual((kw['tavily'], kw['vision']), (True, False))
        path = self.data / 'baalbek.json'
        self.assertEqual(len(dataset.read(path)['claims']), 1)
        self.assertEqual(json.loads(self.seeds.read_text())['research/baalbek.json'],
                         dataset.seed_hash(path.read_bytes()))
        self.assertEqual(out['path'], str(path))

        again = explore.explore_site('Baalbek', send=True, dataset=True)
        self.assertEqual(again['claims_added'], 0)
        self.assertEqual(len(dataset.read(path)['claims']), 1)

    def test_new_site_prepares_packet_with_slug_and_writes_record(self):
        fetch = wiki_fetch(QARAMEL_PAGES, QARAMEL_ENTITIES, search={'tell qaramel': ['Tell Qaramel']})
        dry = explore.explore_site('tell qaramel', fetch=fetch)
        self.prepare.assert_called_once_with('Tell Qaramel', slug='Tell_Qaramel')
        self.assertEqual(self.files(), [])
        self.assertEqual(dry['site'], 'Tell Qaramel')
        explore.explore_site('Tell Qaramel', send=True, fetch=fetch)
        doc = dataset.read(self.local / 'tell-qaramel.json')
        self.assertEqual(doc['site'], 'Tell Qaramel')
        self.assertEqual((doc['record']['country'], doc['record']['wikipedia']), ('Syria', 'Tell_Qaramel'))
        self.assertIn('Pottery and glass beads', doc['record']['summary'])
        self.assertIsNone(dataset.validate_record(doc['record']))

    def test_paid_run_describes_a_new_site_with_the_writer(self):
        fetch = wiki_fetch(QARAMEL_PAGES, QARAMEL_ENTITIES, search={'tell qaramel': ['Tell Qaramel']})
        text = 'A low mound holds round stone towers and a sealed hearth below a wall.'
        with patch.object(explore.describe, 'draft', return_value=dict(text=text, problems=[], input={})) as draft:
            explore.explore_site('Tell Qaramel', send=True, fetch=fetch)
        self.assertEqual(dataset.read(self.local / 'tell-qaramel.json')['record']['summary'], text)
        self.assertTrue(draft.call_args.kwargs['send'])
        self.assertTrue(draft.call_args.kwargs['claims'])

    def test_failed_draft_keeps_one_clean_observation_sentence(self):
        fetch = wiki_fetch(QARAMEL_PAGES, QARAMEL_ENTITIES, search={'tell qaramel': ['Tell Qaramel']})
        with patch.object(explore.describe, 'draft', return_value=dict(text=None, problems=['x'], input={})):
            explore.explore_site('Tell Qaramel', send=True, fetch=fetch)
        doc = dataset.read(self.local / 'tell-qaramel.json')
        notes = [c['note'] for c in doc['claims'] if c['kind'] == 'observation']
        self.assertIn(doc['record']['summary'], notes)
        self.assertEqual(explore.describe.check(doc['record']['summary'])['errors'], [])

    def test_replaying_a_report_never_calls_the_writer(self):
        fetch = wiki_fetch(QARAMEL_PAGES, QARAMEL_ENTITIES, search={'tell qaramel': ['Tell Qaramel']})
        explore.explore_site('Tell Qaramel', send=True, fetch=fetch)
        with patch.object(explore.describe, 'draft', side_effect=AssertionError('model call')):
            kept = sorted(self.reports.glob('*.report.json'))[-1]
            (self.local / 'tell-qaramel.json').unlink()
            explore.replay_report(kept, fetch=fetch)
        self.assertTrue(dataset.read(self.local / 'tell-qaramel.json')['record']['summary'])

    def test_packet_for_another_article_is_prepared_again(self):
        (self.home / 'Baalbek.json').write_text(json.dumps([dict(
            url=flagship.wiki('Baalbek_District'), title='Baalbek District', body=BODY, kind='article')]))
        self.prepare.side_effect = lambda site, slug: True
        explore.explore_site('Baalbek')
        self.prepare.assert_called_once_with('Baalbek', slug='Baalbek')

    def test_missing_article_stops_the_site_before_any_call(self):
        (self.home / 'Baalbek.json').unlink()
        self.prepare.return_value = False
        with self.assertRaisesRegex(ValueError, 'Wikipedia article'):
            explore.explore_site('Baalbek', send=True)
        self.run.assert_not_called()

    def test_cli_prints_dry_run_summary(self):
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            explore.main(['Baalbek'])
        text = buf.getvalue()
        self.assertIn('https://en.wikipedia.org/wiki/Baalbek', text)
        self.assertIn('planned model calls: 5', text)
        self.assertIn('wikipedia: Baalbek', text)
        self.assertIn('no paid calls, no research files written', text)
        self.assertFalse(self.run.call_args.kwargs['send'])
        with self.assertRaises(SystemExit), patch.object(flagship, 'fetch', wiki_fetch({}, {})):
            explore.main(['Nowhere'])


    def test_send_reports_failed_calls_and_exits_non_zero_when_all_failed(self):
        import io, contextlib
        self.run.side_effect = lambda site, **kw: report(site, usage=dict(wallSeconds=1.0, passages=4, calls=3,
                                                                           failed_calls=3), accepted=[])
        out = explore.explore_site('Baalbek', send=True)
        self.assertEqual((out['calls'], out['failed_calls'], out['claims_added']), (3, 3, 0))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as stop:
            explore.main(['Baalbek', '--send'])
        self.assertNotEqual(stop.exception.code, 0)
        self.assertIn('3 of 3 model calls failed', buf.getvalue() + str(stop.exception.code))
        self.run.side_effect = lambda site, **kw: report(site, usage=dict(wallSeconds=1.0, passages=4, calls=3,
                                                                           failed_calls=1))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            explore.main(['Baalbek', '--send'])
        self.assertIn('1 of 3 model calls failed', buf.getvalue())

    def test_send_merges_even_when_the_private_import_breaks(self):
        self.db_import.side_effect = RuntimeError('schema drift')
        with self.assertLogs('paleoscope.explore', 'WARNING') as logs:
            out = explore.explore_site('Baalbek', send=True)
        self.assertIn('schema drift', logs.output[0])
        self.assertEqual(out['claims_added'], 1)
        self.assertTrue((self.local / 'baalbek.json').exists())

    def test_from_report_replays_a_kept_report(self):
        kept = Path(self.tmp.name) / 'kept.report.json'
        kept.write_text(json.dumps(report('Baalbek')))
        out = explore.replay_report(kept)
        self.assertEqual((out['site'], out['claims_added']), ('Baalbek', 1))
        self.assertEqual(len(dataset.read(self.local / 'baalbek.json')['claims']), 1)
        self.run.assert_not_called()
        self.db_import.assert_not_called()
        self.assertEqual(explore.replay_report(kept)['claims_added'], 0)
        explore.main(['--from-report', str(kept), '--dataset'])
        self.assertEqual(len(dataset.read(self.data / 'baalbek.json')['claims']), 1)
        self.assertIn('research/baalbek.json', json.loads(self.seeds.read_text()))
        kept.write_text('{"site": "Baalbek"')
        with self.assertRaises(SystemExit):
            explore.main(['--from-report', str(kept)])


class Batch(unittest.TestCase):
    """explore --all: every catalogue and research site in turn, into the local layer only."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.data, self.local, self.home = root / 'data/research', root / 'local/research', root / 'flagship'
        self.reports = root / 'curiosity_v3'
        self.seeds = root / 'data/seeds.json'
        self.seeds.parent.mkdir(parents=True)
        self.seeds.write_text('{}\n')
        self.home.mkdir()
        self.sites = [dict(name='Baalbek', source='', wikipedia='Baalbek'),
                      dict(name='Göbekli Tepe', source='', wikipedia='Göbekli_Tepe'),
                      dict(name='Yonaguni', source='', wikipedia='Yonaguni_Monument'),
                      dict(name='Kel Mound', source='', wikipedia='')]
        self.usage = dict(wallSeconds=2.0, passages=4, calls=2, failed_calls=0)
        self.addCleanup(patch.stopall)
        self.prepare = patch.object(flagship, 'prepare', return_value=True).start()
        self.packet = patch.object(flagship, 'packet_article', return_value=None).start()
        self.run = patch.object(explore.curiosity_v3, 'run', side_effect=lambda site, **kw: report(
            site, usage=dict(self.usage), mode='send' if kw['send'] else 'dry-run')).start()
        patch.object(explore.curiosity_v3, 'db_import', return_value=dict(runId=1)).start()
        search = {'Kel Mound': ['Kel Mound (hill)']}
        pages = {'Kel Mound (hill)': dict(title='Kel Mound (hill)', pageprops=dict(wikibase_item='Q9'))}
        for p in (patch.object(dataset, 'DATA', self.data), patch.object(dataset, 'LOCAL', self.local),
                  patch.object(dataset, 'SEEDS', self.seeds), patch.object(flagship, 'HOME', self.home),
                  patch.object(flagship, 'fetch', wiki_fetch(pages, {}, search=search)),
                  patch.object(explore, 'known_sites', side_effect=lambda: [dict(s) for s in self.sites]),
                  patch.object(explore, 'REPORTS', self.reports),
                  patch.object(r, 'api_key', side_effect=ValueError('no key'))):
            p.start()

    def cli(self, *args):
        import io, contextlib
        buf = io.StringIO()
        code = 0
        with contextlib.redirect_stdout(buf):
            try:
                explore.main(['--all', *args])
            except SystemExit as e:
                code = e.code
        return buf.getvalue(), code

    def summary(self):
        found = sorted(self.reports.glob('batch-*.json'))
        self.assertEqual(len(found), 1)
        return json.loads(found[0].read_text())

    def test_dry_run_lists_each_site_with_its_article_and_sources(self):
        text, code = self.cli()
        self.assertEqual(code, 0)
        self.assertIn('Baalbek → Baalbek → 1 sources', text)
        self.assertIn('Yonaguni → Yonaguni_Monument → 1 sources', text)
        self.assertIn('Kel Mound → Kel_Mound_(hill) (search hit, check it) → 1 sources', text)
        self.assertFalse(self.local.exists())
        self.assertTrue(all(not c.kwargs['send'] for c in self.run.call_args_list))

    def test_send_runs_each_site_into_the_local_layer_and_writes_a_summary(self):
        text, code = self.cli('--send', '--no-vision')
        self.assertEqual(code, 0)
        self.assertEqual(sorted(p.name for p in self.local.glob('*.json')),
                         ['baalbek.json', 'gobekli-tepe.json', 'yonaguni.json'])
        self.assertFalse(self.data.exists())
        self.assertEqual(self.seeds.read_text(), '{}\n')
        self.assertTrue(all(c.kwargs['vision'] is False for c in self.run.call_args_list))
        line = next(l for l in text.splitlines() if l.startswith('Baalbek'))
        self.assertRegex(line, r'Baalbek \| Baalbek \| 1 claims added \| 0 failed calls \| [0-9.]+ s')
        rows = self.summary()['sites']
        self.assertEqual([(row['site'], row['status']) for row in rows],
                         [('Baalbek', 'done'), ('Göbekli Tepe', 'done'), ('Yonaguni', 'done'), ('Kel Mound', 'skipped')])

    def test_send_batch_skips_a_site_whose_article_is_only_a_search_hit(self):
        text, code = self.cli('--send')
        self.assertEqual(code, 0)
        self.assertNotIn('Kel Mound', [c.args[0] for c in self.run.call_args_list])
        row = next(x for x in self.summary()['sites'] if x['site'] == 'Kel Mound')
        self.assertEqual((row['status'], row['reason']), ('skipped', explore.NO_ARTICLE))
        self.assertIn('Kel Mound | ? | skipped: no confirmed article — add a wikipedia title in data/sites.psv', text)
        self.assertIn('1 skipped: no confirmed article', text)
        self.assertIn('3 sites run, 0 skipped as done', text)

    def test_a_single_site_send_may_still_use_a_search_hit(self):
        out = explore.explore_site('Kel Mound', send=True)
        self.assertEqual(out['wikipedia'], 'Kel_Mound_(hill)')
        self.assertEqual(self.run.call_args.args, ('Kel Mound',))

    def test_send_skips_sites_already_done_unless_forced(self):
        self.cli('--send')
        self.run.reset_mock()
        for p in self.reports.glob('batch-*.json'):
            p.unlink()
        text, _ = self.cli('--send')
        self.run.assert_not_called()
        self.assertEqual({row['status'] for row in self.summary()['sites']}, {'skipped'})
        for p in self.reports.glob('batch-*.json'):
            p.unlink()
        self.cli('--send', '--force', '--only', 'baalbek')
        self.assertEqual([c.args[0] for c in self.run.call_args_list], ['Baalbek'])

    def test_a_site_whose_calls_all_failed_is_not_done(self):
        self.usage = dict(self.usage, failed_calls=2)
        self.cli('--send', '--limit', '1')
        self.run.reset_mock()
        self.usage = dict(self.usage, failed_calls=0)
        self.cli('--send', '--limit', '1')
        self.assertEqual([c.args[0] for c in self.run.call_args_list], ['Baalbek'])

    def test_a_partly_failed_site_is_not_done_and_is_listed(self):
        self.usage = dict(self.usage, failed_calls=1)
        text, code = self.cli('--send', '--limit', '1')
        self.assertEqual(code, 0)
        self.assertIn('partly failed: Baalbek', text)
        self.run.reset_mock()
        self.usage = dict(self.usage, failed_calls=0)
        self.cli('--send', '--limit', '1')
        self.assertEqual([c.args[0] for c in self.run.call_args_list], ['Baalbek'])

    def test_a_report_from_before_failed_calls_were_counted_is_not_done(self):
        self.reports.mkdir(parents=True)
        (self.reports / 'baalbek.20261201T000000Z.report.json').write_text(json.dumps(
            dict(site='Baalbek', version='curiosity_v3', mode='send', usage=dict(calls=3))))
        self.assertFalse(explore.done('Baalbek'))
        self.cli('--send', '--only', 'Baalbek')
        self.assertEqual([c.args[0] for c in self.run.call_args_list], ['Baalbek'])
        self.assertTrue(explore.done('Baalbek'))

    def test_stops_after_consecutive_failed_sites_and_says_where_to_resume(self):
        self.usage = dict(self.usage, failed_calls=2)
        text, code = self.cli('--send', '--stop-after', '2')
        self.assertNotEqual(code, 0)
        self.assertEqual([c.args[0] for c in self.run.call_args_list], ['Baalbek', 'Göbekli Tepe'])
        self.assertIn('resume', (text + str(code)).lower())
        self.assertIn('Baalbek', str(code) + text)
        summary = self.summary()
        self.assertEqual(summary['stopped'], 'provider limit')
        self.assertEqual(summary['resume'], 'Baalbek')

    def test_limit_and_only_choose_the_sites(self):
        self.cli('--send', '--limit', '2')
        self.assertEqual([c.args[0] for c in self.run.call_args_list], ['Baalbek', 'Göbekli Tepe'])
        self.run.reset_mock()
        self.cli('--send', '--only', 'yonaguni', 'KEL MOUND')
        self.assertEqual([c.args[0] for c in self.run.call_args_list], ['Yonaguni'])
        text, code = self.cli('--only', 'Atlantis')
        self.assertIn('Atlantis', str(code))

    def test_a_failing_site_does_not_stop_the_batch(self):
        def run(site, **kw):
            if site == 'Göbekli Tepe':
                raise ValueError('broken packet')
            return report(site, usage=dict(self.usage), mode='send')
        self.run.side_effect = run
        text, code = self.cli('--send')
        self.assertEqual(code, 0)
        statuses = {row['site']: row['status'] for row in self.summary()['sites']}
        self.assertEqual(statuses['Göbekli Tepe'], 'error')
        self.assertEqual(statuses['Yonaguni'], 'done')
        self.assertIn('broken packet', text)

    def test_the_summary_names_sites_whose_papers_came_from_a_fallback(self):
        def run(site, **kw):
            if site == 'Yonaguni':
                r.used['europepmc'] = 3
            return report(site, usage=dict(self.usage), mode='send')
        self.run.side_effect = run
        text, code = self.cli('--send')
        papers = {row['site']: row.get('papers') for row in self.summary()['sites']}
        self.assertEqual(papers['Yonaguni'], {'europepmc': 3})
        self.assertEqual(papers['Baalbek'], {})
        self.assertIn('papers via europepmc 3', text)
        self.assertIn('fallback sources while OpenAlex was spent: Yonaguni', text)

    def test_a_spent_quota_stops_the_batch_and_leaves_the_site_not_done(self):
        def run(site, **kw):
            if site == 'Göbekli Tepe':
                raise r.QuotaSpent('api.openalex.org daily allowance is used up; it resets in about 17.9 h')
            return report(site, usage=dict(self.usage), mode='send')
        self.run.side_effect = run
        text, code = self.cli('--send')
        self.assertNotEqual(code, 0)
        self.assertEqual([c.args[0] for c in self.run.call_args_list], ['Baalbek', 'Göbekli Tepe'])
        summary = self.summary()
        self.assertEqual((summary['stopped'], summary['resume']), ('quota', 'Göbekli Tepe'))
        self.assertIn('allowance', str(code) + text)
        self.assertFalse(explore.done('Göbekli Tepe'))

    def test_all_refuses_dataset_and_other_modes(self):
        for args in (['--all', '--dataset'], ['--all', 'Baalbek'], ['--all', '--event', 'Storegga'],
                     ['--limit', '2', 'Baalbek'], ['--from-report', 'x.json', '--all']):
            with self.assertRaises(SystemExit) as stop:
                with patch('sys.stderr'):
                    explore.main(args)
            self.assertNotEqual(stop.exception.code, 0, args)
        self.run.assert_not_called()


class Prepare(unittest.TestCase):
    def patches(self, tmp, article):
        return (patch.object(flagship, 'HOME', Path(tmp)), patch.object(flagship, 'article', side_effect=article),
                patch.object(flagship.r, 'paper_search', return_value=[]), patch.object(flagship.time, 'sleep'))

    def test_prepare_rebuilds_a_packet_for_another_article(self):
        page = lambda slug: dict(url=flagship.wiki(slug), title=slug.replace('_', ' '), body='x' * 400, kind='article')
        with tempfile.TemporaryDirectory() as tmp:
            for p in self.patches(tmp, page):
                p.start()
            self.addCleanup(patch.stopall)
            packet = Path(tmp) / 'Carn.json'
            packet.write_text(json.dumps([page('Carn_(town)')]))
            self.assertEqual(flagship.packet_article('Carn'), 'Carn_(town)')
            self.assertTrue(flagship.prepare('Carn', slug='Carn_stones'))
            self.assertEqual(flagship.packet_article('Carn'), 'Carn_stones')
            flagship.article.reset_mock()
            self.assertTrue(flagship.prepare('Carn', slug='Carn stones'))
            flagship.article.assert_not_called()

    def test_prepare_writes_no_packet_when_the_article_fetch_fails(self):
        def broken(slug):
            raise OSError('timed out')
        with tempfile.TemporaryDirectory() as tmp:
            for p in self.patches(tmp, broken):
                p.start()
            self.addCleanup(patch.stopall)
            flagship.r.paper_search.return_value = [dict(url='https://doi.org/10.1/x', title='Paper', body='b' * 200)]
            self.assertFalse(flagship.prepare('Carn', slug='Carn_stones'))
            self.assertFalse((Path(tmp) / 'Carn.json').exists())
            self.assertIsNone(flagship.packet_article('Carn'))

    def test_prepare_writes_nothing_when_an_openalex_lookup_fails(self):
        page = lambda slug: dict(url=flagship.wiki(slug), title=slug, body='x' * 400, kind='article')
        paper = dict(url='https://doi.org/10.1/x', title='Paper', body='b' * 200)
        calls = []
        def papers(site, query, **kw):
            calls.append(query)
            if len(calls) == 3:
                raise OSError('HTTP Error 429')
            return [paper]
        with tempfile.TemporaryDirectory() as tmp:
            for p in self.patches(tmp, page):
                p.start()
            self.addCleanup(patch.stopall)
            flagship.r.paper_search.side_effect = papers
            with patch('builtins.print') as say:
                self.assertFalse(flagship.prepare('Carn', slug='Carn_stones'))
            self.assertFalse((Path(tmp) / 'Carn.json').exists())
            self.assertEqual(sum('literature' in str(c) for c in say.call_args_list), 1)
            flagship.r.paper_search.side_effect = None
            flagship.r.paper_search.return_value = []
            self.assertTrue(flagship.prepare('Carn', slug='Carn_stones'))

    def test_prepare_uses_given_slug(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(flagship, 'HOME', Path(tmp)), \
                patch.object(flagship, 'article', return_value=dict(url='https://en.wikipedia.org/wiki/Tell_Qaramel',
                                                                     title='Tell Qaramel', body='x' * 400)) as art, \
                patch.object(flagship.r, 'paper_search', return_value=[]), \
                patch.object(flagship.time, 'sleep'):
            flagship.prepare('Tell Qaramel', slug='Tell_Qaramel')
            art.assert_called_once_with('Tell_Qaramel')
            self.assertTrue((Path(tmp) / 'Tell Qaramel.json').exists())



YD_EVENT = dict(id='younger-dryas-onset', bp=12900, title='Younger Dryas onset', scope='global', glyph='cold',
                summary='A sharp return to colder conditions affected much of the Northern Hemisphere.',
                source='https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=noaa-lake-9717',
                map=dict(view=[55, -20, 2.2]), claims=[])
YD_PAGES = {'Younger Dryas': dict(title='Younger Dryas', pageprops=dict(wikibase_item='Q1')),
            'Toba catastrophe theory': dict(title='Toba catastrophe theory', pageprops=dict(wikibase_item='Q2')),
            'Laacher See': dict(title='Laacher See', pageprops=dict(wikibase_item='Q3'))}
WIKITEXT = {'Toba catastrophe theory': '{{Infobox event\n| name = Toba\n| date = {{circa}} 74,000 years ago<ref>x</ref>\n}}',
            'Laacher See': '{{Infobox volcano\n| name = Laacher See\n| last_eruption = 10,950 BCE\n}}',
            'Younger Dryas': 'No infobox here.'}
EXTRACTS = {'Laacher See': 'Laacher See is a caldera lake in Germany. Its eruption spread ash across Europe.'}
SUPPORT = 'Platinum and nanodiamond peaks at the Younger Dryas boundary point to a cosmic impact as the trigger of cooling.'
CRITIQUE = 'We find no reproducible impact markers at the Younger Dryas boundary and reject the impact hypothesis.'
MELTWATER = 'Freshwater outflow from Lake Agassiz weakened ocean overturning and best explains the Younger Dryas cooling.'


def event_fetch(calls=None):
    """Fake Wikipedia API: page lookup, search, infobox wikitext and intro extracts."""
    def fetch(url):
        if calls is not None:
            calls.append(url)
        parts = urlsplit(url)
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        if parts.hostname != 'en.wikipedia.org':
            raise AssertionError('unexpected host ' + url)
        if q.get('action') == 'parse':
            return json.dumps(dict(parse=dict(title=q['page'], wikitext=WIKITEXT.get(q['page'], '')))).encode()
        if q.get('list') == 'search':
            typed = atlas_folded(q['srsearch'])
            hits = [t for t in YD_PAGES if typed in atlas_folded(t) or atlas_folded(t) in typed]
            return json.dumps(dict(query=dict(search=[dict(title=t) for t in hits]))).encode()
        if q.get('prop') == 'extracts':
            page = dict(title=q['titles'], extract=EXTRACTS.get(q['titles'], ''))
            return json.dumps(dict(query=dict(pages=[page]))).encode()
        page = YD_PAGES.get(q['titles'], dict(title=q['titles'], missing=True))
        return json.dumps(dict(query=dict(pages=[page]))).encode()
    return fetch


def atlas_folded(text):
    from paleoscope import atlas
    return atlas.folded(text)


def event_report(site='Younger Dryas', **extra):
    urls = ('https://doi.org/10.1/support', 'https://doi.org/10.1/critique', 'https://independent.example/agassiz')
    docs = [dict(url=u, title=t, body=b, credit=c, sourceClass=k) for u, t, b, c, k in (
        (urls[0], 'Impact markers at the Younger Dryas boundary', SUPPORT, 'Firestone et al. · 2007', 'curated'),
        (urls[1], 'No impact at the Younger Dryas boundary', CRITIQUE, 'Holliday et al. · 2014', 'curated'),
        (urls[2], 'Lake Agassiz and the Younger Dryas', MELTWATER, 'Independent author', 'independent'))]
    base = dict(kind='interpretation', place=site, part='general', young=-1, old=-1, glyph='',
                flagshipValid=True, origin='model', topic='cause')
    accepted = [dict(base, doc=0, quote=SUPPORT, note='A cosmic impact triggered the Younger Dryas cooling.', stance='supports'),
                dict(base, doc=1, quote=CRITIQUE, note='No reproducible impact markers support a cosmic impact cause.', stance='disputes'),
                dict(base, doc=2, quote=MELTWATER, note='Lake Agassiz meltwater weakened ocean overturning and caused the cooling.',
                     stance='alternative'),
                dict(base, doc=0, quote=SUPPORT, note='A claim without a stance is not an event claim.', stance=''),
                dict(base, doc=1, quote=CRITIQUE, note='A claim that failed the quote check is dropped.', stance='disputes',
                     flagshipValid=False)]
    out = dict(site=site, version='curiosity_v3', accepted=accepted, sourceDocuments=docs, photos=[],
               merged=dict(photos=[]), budget=dict(max_calls=6), usage=dict(wallSeconds=3.0, passages=5, calls=0),
               tokens=dict(cost=0.004))
    out.update(extra)
    return out


class ExploreEvent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.events = root / 'data/events.json'
        self.local, self.home, self.reports = root / 'local/research', root / 'flagship', root / 'curiosity_v3'
        self.seeds = root / 'public-seeds.json'
        self.seeds.write_text('{}\n')
        dataset.write(self.events, dict(events=[YD_EVENT]))
        self.original = self.events.read_bytes()
        self.home.mkdir()
        (self.home / 'Younger Dryas.json').write_text('[]')
        self.addCleanup(patch.stopall)
        self.prepare = patch.object(flagship, 'prepare').start()
        self.db_import = patch.object(explore.curiosity_v3, 'db_import').start()
        self.run = patch.object(explore.curiosity_v3, 'run', side_effect=lambda site, **kw: event_report(site)).start()
        for p in (patch.object(dataset, 'DATA', root / 'data/research'), patch.object(dataset, 'LOCAL', self.local),
                  patch.object(dataset, 'EVENTS', self.events), patch.object(dataset, 'SEEDS', self.seeds),
                  patch.object(flagship, 'HOME', self.home), patch.object(flagship, 'fetch', event_fetch()),
                  patch.object(explore, 'REPORTS', self.reports),
                  patch.object(r, 'api_key', side_effect=ValueError('no key'))):
            p.start()

    def local_events(self):
        return dataset.read(self.local / 'events.json')['events']

    def test_event_claims_attach_to_existing_event(self):
        out = explore.explore_event('younger dryas', topic='impact', send=True)
        self.assertEqual(self.run.call_args.args, ('Younger Dryas',))
        kw = self.run.call_args.kwargs
        self.assertEqual((kw['event'], kw['send'], kw['discover'], kw['vision']), (True, True, True, False))
        self.assertEqual([e['id'] for e in self.local_events()], ['younger-dryas-onset'])
        self.assertEqual(self.events.read_bytes(), self.original)
        events = dataset.load_events(local=True)
        self.assertEqual([(e['id'], e['bp']) for e in events], [('younger-dryas-onset', 12900)])
        self.assertEqual(len(events[0]['claims']), 3)
        self.assertTrue(all(c['local'] and c['author'] == 'researcher' for c in events[0]['claims']))
        self.assertEqual((out['event'], out['claims_added'], out['new']), ('younger-dryas-onset', 3, False))
        self.assertEqual(out['path'], str(self.local / 'events.json'))
        self.assertTrue(Path(out['report']).exists())
        again = explore.explore_event('Younger Dryas onset', topic='impact', send=True)
        self.assertEqual(again['claims_added'], 0)
        self.assertEqual(len(self.local_events()[0]['claims']), 3)

    def test_event_keeps_disputing_and_alternative_claims(self):
        explore.explore_event('Younger Dryas', topic='impact', send=True)
        claims = self.local_events()[0]['claims']
        self.assertEqual(sorted(c['stance'] for c in claims), ['alternative', 'disputes', 'supports'])
        self.assertEqual({c['topic'] for c in claims}, {'cause'})
        for c in claims:
            self.assertIsNone(dataset.validate_event_claim(c))
            self.assertEqual(c['id'], dataset.claim_id('younger-dryas-onset', c['source']['url'], c['note']))
        by_stance = {c['stance']: c for c in claims}
        self.assertEqual(by_stance['disputes']['quote'], CRITIQUE)
        self.assertEqual(by_stance['alternative']['source']['class'], 'independent')

    def test_event_dataset_write_refreshes_seed(self):
        out = explore.explore_event('Younger Dryas', topic='impact', send=True, dataset=True)
        self.assertFalse((self.local / 'events.json').exists())
        events = dataset.read(self.events)['events']
        self.assertEqual(len(events[0]['claims']), 3)
        self.assertEqual(events[0]['map'], YD_EVENT['map'])
        self.assertEqual(json.loads(self.seeds.read_text())['events.json'], dataset.seed_hash(self.events.read_bytes()))
        self.assertEqual(out['path'], str(self.events))

    def test_new_event_outside_range_refused(self):
        with self.assertRaisesRegex(ValueError, '24000'):
            explore.explore_event('Toba catastrophe theory', send=True)
        self.run.assert_not_called()
        self.prepare.assert_not_called()
        self.assertFalse(self.local.exists())
        self.assertFalse(self.reports.exists())

    def test_new_event_without_any_date_refused_after_run(self):
        self.run.side_effect = lambda site, **kw: event_report(site)
        with patch.object(explore, 'match_event', return_value=None), \
                self.assertRaisesRegex(ValueError, 'date'):
            explore.explore_event('Younger Dryas', send=True)
        self.assertFalse(self.local.exists())

    def unwritable_reports(self):
        self.reports.parent.mkdir(parents=True, exist_ok=True)
        self.reports.write_text('a file where the report folder should be')
        scratch = Path(self.tmp.name) / 'scratch'
        scratch.mkdir()
        return scratch

    def test_refused_new_event_names_a_fallback_copy_of_the_paid_claims(self):
        scratch = self.unwritable_reports()
        self.run.side_effect = lambda site, **kw: event_report(site)
        with patch.object(explore, 'match_event', return_value=None), \
                patch.object(explore.tempfile, 'tempdir', str(scratch)), \
                self.assertLogs('paleoscope.explore', 'WARNING'), \
                self.assertRaises(ValueError) as refused:
            explore.explore_event('Younger Dryas', send=True)
        kept = list(scratch.glob('paleoscope-younger-dryas-*.json'))
        self.assertEqual(len(kept), 1)
        self.assertIn(f'report kept at {kept[0]}', str(refused.exception))
        self.assertNotIn('None', str(refused.exception))
        self.assertEqual(json.loads(kept[0].read_text())['accepted'], event_report('Younger Dryas')['accepted'])
        self.assertEqual(kept[0].stat().st_mode & 0o777, 0o600)

    def test_refused_new_event_says_plainly_when_the_claims_are_lost(self):
        self.unwritable_reports()
        self.run.side_effect = lambda site, **kw: event_report(site)
        with patch.object(explore, 'match_event', return_value=None), \
                patch.object(explore.tempfile, 'mkstemp', side_effect=OSError('disk full')), \
                self.assertLogs('paleoscope.explore', 'WARNING') as logs, \
                self.assertRaises(ValueError) as refused:
            explore.explore_event('Younger Dryas', send=True)
        self.assertIn('could not be saved anywhere, so its claims were lost', str(refused.exception))
        self.assertNotIn('None', str(refused.exception))
        self.assertTrue(any('claims are lost' in line for line in logs.output))

    def test_new_event_takes_infobox_date_then_phase_claims(self):
        out = explore.explore_event('Laacher See', send=True)
        new = [e for e in self.local_events() if e['id'] == 'laacher-see'][0]
        self.assertEqual((new['bp'], new['title'], new['source']), (12900, 'Laacher See', 'https://en.wikipedia.org/wiki/Laacher_See'))
        self.assertIn('caldera lake', new['summary'])
        self.assertNotIn('map', new)
        self.assertIsNone(dataset.validate_event(new))
        self.assertTrue(out['new'])
        self.prepare.assert_called_once_with('Laacher See', slug='Laacher_See')
        phase = dict(event_report()['accepted'][0], kind='phase', young=13000, old=13100, topic='date',
                     note='The cooling dates to about 13,050 years before 2000.')
        self.assertEqual(explore.new_event_bp(event_report(accepted=[phase]), 12000), 13000)
        self.run.side_effect = lambda site, **kw: event_report(site, accepted=[phase])
        with patch.object(explore, 'match_event', return_value=None):
            explore.explore_event('Younger Dryas', send=True)
        dated = [e for e in self.local_events() if e['id'] == 'younger-dryas'][0]
        self.assertEqual((dated['bp'], [c['topic'] for c in dated['claims']]), (13000, ['date']))

    def test_new_event_is_described_by_the_writer_in_event_mode(self):
        text = 'A volcano blew out and collapsed into a caldera now filled by a lake.'
        with patch.object(explore.describe, 'draft', return_value=dict(text=text, problems=[], input={})) as draft:
            explore.explore_event('Laacher See', send=True)
        new = [e for e in self.local_events() if e['id'] == 'laacher-see'][0]
        self.assertEqual(new['summary'], text)
        self.assertEqual(draft.call_args.kwargs['kind'], 'event')

    def test_event_queries_cover_all_sides(self):
        out = explore.explore_event('Younger Dryas', topic='impact')
        terms = self.run.call_args.kwargs['terms']
        self.assertIn('impact', terms)
        self.assertIn('impact evidence', terms)
        self.assertIn('impact criticism', terms)
        self.assertIn('impact alternative explanation', terms)
        self.assertFalse(self.run.call_args.kwargs['send'])
        self.assertFalse(self.local.exists())
        self.assertEqual(self.events.read_bytes(), self.original)
        self.assertEqual((out['site'], out['event'], out['bp'], out['new']), ('Younger Dryas onset', 'younger-dryas-onset', 12900, False))
        self.assertEqual(out['planned_calls'], 5)
        self.assertEqual(explore.event_terms(''), ['evidence', 'criticism', 'alternative explanation', 'independent researcher'])

    def test_date_bp_reads_common_infobox_dates(self):
        for text, bp in (('{{circa}} 74,000 years ago<ref>Rampino</ref>', 74000), ('12,900–11,700 cal BP', 12900),
                         ('c. 10,950 BCE', 12900), ('8.2 ka', 8200), ('66 million years ago', 66000000),
                         ('[[AD]] 536', 1414), ('26 August 1883', 67), ('unknown', None)):
            self.assertEqual(explore.date_bp(text), bp, text)

    def test_event_cli_dry_run(self):
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            explore.main(['--event', 'Younger Dryas', '--topic', 'impact'])
        text = buf.getvalue()
        self.assertIn('Younger Dryas onset', text)
        self.assertIn('impact criticism', text)
        self.assertIn('no paid calls', text)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            explore.main(['--topic', 'impact', 'Baalbek'])


class Backoff(unittest.TestCase):
    def error(self, code, retry_after=None):
        from email.message import Message
        from urllib.error import HTTPError
        h = Message()
        if retry_after is not None:
            h['Retry-After'] = retry_after
        return HTTPError('https://x', code, 'err', h, None)

    def run_with(self, outcomes, quota=False):
        seq = list(outcomes)
        def fake(req, timeout):
            o = seq.pop(0)
            if isinstance(o, Exception):
                raise o
            return o
        with patch.object(r, 'urlopen', side_effect=fake) as op, patch.object(r.time, 'sleep') as nap:
            try:
                return r.open_with_backoff('req', 5, quota), op, nap
            except Exception as e:
                return e, op, nap

    def test_retries_429_then_succeeds_with_exponential_waits(self):
        got, op, nap = self.run_with([self.error(429), self.error(503), 'ok'])
        self.assertEqual(got, 'ok')
        self.assertEqual([c.args[0] for c in nap.call_args_list], [2, 4])

    def test_honours_retry_after_and_caps_it(self):
        got, op, nap = self.run_with([self.error(429, '7'), self.error(429, '30'), 'ok'])
        self.assertEqual(got, 'ok')
        self.assertEqual([c.args[0] for c in nap.call_args_list], [7, 30])

    def test_spent_quota_is_raised_without_waiting(self):
        got, op, nap = self.run_with([self.error(429, '64279'), 'ok'], quota=True)
        self.assertIsInstance(got, r.QuotaSpent)
        self.assertNotIsInstance(got, OSError)   # the per-search handlers catch OSError; this must pass them
        self.assertIn('17.9 h', str(got))
        self.assertEqual((op.call_count, nap.call_count), (1, 0))

    def test_seed_packet_lets_a_spent_quota_through(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(flagship, 'HOME', Path(tmp)), \
                patch.object(flagship, 'article', return_value=dict(url='https://en.wikipedia.org/wiki/X', title='X', body='b' * 400)), \
                patch.object(flagship.r, 'paper_search', side_effect=r.QuotaSpent('spent')), \
                patch.object(flagship.time, 'sleep'):
            with self.assertRaises(r.QuotaSpent):
                flagship.prepare('Avebury', slug='Avebury')
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_openalex_key_is_sent_only_when_set(self):
        seen = []
        def fake(url, *a, **k):
            seen.append(url)
            return dict(results=[])
        with patch.object(r, 'request', side_effect=fake):
            with patch.dict(os.environ, {'OPENALEX_API_KEY': 'k123'}):
                list(r.openalex_papers('Avebury', 'Avebury x'))
            with patch.dict(os.environ, {'OPENALEX_API_KEY': '', 'OPENALEX': 'short9'}):
                list(r.openalex_papers('Avebury', 'Avebury x'))
            with patch.dict(os.environ, {'OPENALEX_API_KEY': '', 'OPENALEX': ''}), patch.object(r, 'ENV', Path('/nonexistent/.env')):
                list(r.openalex_papers('Avebury', 'Avebury x'))
        self.assertIn('api_key=k123', seen[0])
        self.assertIn('api_key=short9', seen[1])
        self.assertNotIn('api_key', seen[2])

    def test_gives_up_after_three_retries(self):
        got, op, nap = self.run_with([self.error(429)] * 5)
        self.assertEqual(getattr(got, 'code', None), 429)
        self.assertEqual((op.call_count, nap.call_count), (4, 3))

    def test_other_errors_are_not_retried(self):
        got, op, nap = self.run_with([self.error(404), 'ok'])
        self.assertEqual(getattr(got, 'code', None), 404)
        self.assertEqual((op.call_count, nap.call_count), (1, 0))

    def test_openalex_request_and_wikipedia_fetch_share_the_backoff(self):
        for call in (lambda: r.request('https://api.openalex.org/works?q=x'), lambda: flagship.fetch('https://en.wikipedia.org/wiki/X')):
            got, op, nap = None, None, None
            with patch.object(r, 'open_with_backoff', side_effect=OSError('seen')) as shared:
                with self.assertRaises(OSError):
                    call()
            shared.assert_called_once()


class QuotaOnlyForPaperSources(unittest.TestCase):
    """QuotaSpent means a paper-search source is spent; model, vision and Wikipedia calls keep failing as HTTPError."""
    def spent(self):
        from email.message import Message
        from urllib.error import HTTPError
        h = Message()
        h['Retry-After'] = '3600'
        return HTTPError('https://x', 429, 'err', h, None)

    def test_a_long_retry_after_on_a_model_call_is_a_failed_call_not_quota_spent(self):
        with patch.object(r, 'urlopen', side_effect=self.spent()), patch.object(r.time, 'sleep'), \
                patch.object(r, 'api_key', return_value='k'):
            with self.assertRaises(OSError) as got:
                r.request('https://openrouter.ai/api/v1/chat/completions', dict(a=1), 'OPENROUTER_API_KEY')
        self.assertNotIsInstance(got.exception, r.QuotaSpent)
        self.assertEqual(got.exception.code, 429)

    def test_a_long_retry_after_is_waited_at_most_the_cap_on_unpaid_calls(self):
        with patch.object(r, 'urlopen', side_effect=[self.spent(), 'ok']), patch.object(r.time, 'sleep') as nap:
            self.assertEqual(r.open_with_backoff('req', 5), 'ok')
        self.assertEqual([c.args[0] for c in nap.call_args_list], [r.RETRY_CAP])

    def test_the_paper_fetchers_still_raise_quota_spent(self):
        with patch.object(r, 'urlopen', side_effect=self.spent()):
            with self.assertRaises(r.QuotaSpent):
                r._fetch('https://export.arxiv.org/api/query?x=1')
            with self.assertRaises(r.QuotaSpent):
                r.request('https://api.openalex.org/works?q=x', quota=True)

    def test_vision_passes_a_spent_openrouter_as_a_failed_call(self):
        from unittest.mock import MagicMock
        from paleoscope import curiosity_v3 as v3
        resp = MagicMock()
        resp.__enter__.return_value = resp
        resp.headers = {'Content-Type': 'image/jpeg'}
        resp.read.return_value = b'x' * 100
        with patch.object(v3, 'urlopen', return_value=resp), patch.object(r, 'urlopen', side_effect=self.spent()), \
                patch.object(r.time, 'sleep'), patch.object(r, 'api_key', return_value='k'):
            v3.inspect_images('Giza', [dict(url='https://upload.wikimedia.org/a.jpg')], send=True)

    def test_keys_are_not_forwarded_on_a_redirect(self):
        seen = []
        def grab(req, timeout, quota=False):
            seen.append(req)
            raise OSError('stop')
        with patch.object(r, 'open_with_backoff', side_effect=grab):
            for name in ('x-api-key', 'Authorization'):
                with self.assertRaises(OSError):
                    r._fetch('https://example.org/q', headers={name: 'secret', 'Accept': 'text/x'})
        for req in seen:
            self.assertEqual(req.headers.get('Accept'), 'text/x')
            self.assertNotIn('secret', req.headers.values())
            self.assertIn('secret', req.unredirected_hdrs.values())


class QuotaMidRun(unittest.TestCase):
    """A paper allowance spent after the paid calls must not throw the paid work away."""
    def docs(self):
        from tests.test_curiosity_v3 import source
        return [source(f'https://example.org/derinkuyu-{n}', f'Derinkuyu study {n}',
                       f'Derinkuyu contains ventilation shaft {n} that connects several levels and may be unclear. ' * 8)
                for n in range(3)]

    def model(self, site, passage, probe_name='', prior=(), event=False):
        return [dict(kind='observation', claim='Derinkuyu has a ventilation shaft that is possibly unclear in date.',
                     quote=passage['text'][:60], place='Derinkuyu')]

    def run_v3(self, tmp):
        from paleoscope import curiosity_v3 as v3
        spent = r.QuotaSpent('every free paper search has used up its daily allowance')
        with patch.object(v3.c2, 'request_model', side_effect=self.model) as paid, \
                patch.object(r, 'paper_search', side_effect=spent):
            rep = v3.run('Derinkuyu', send=True, discover=True, docs=self.docs(), flagship_home=tmp, cache_home=tmp,
                         budget=v3.c2.Budget(max_sources=6, max_passages=8, max_calls=4, max_claims=8))
        return rep, paid

    def test_discovery_stops_and_the_run_still_returns_its_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            rep, paid = self.run_v3(Path(tmp))
        self.assertGreater(paid.call_count, 0)
        self.assertTrue(rep['paperQuota'])
        self.assertTrue(rep['accepted'])

    def test_discover_sources_keeps_what_it_found_and_flags_the_quota(self):
        from paleoscope import curiosity as c2
        row = dict(url='https://doi.org/10.1/a', title='A', body='b' * 80)
        def search(site, query, **kw):
            if query.endswith('two'):
                raise r.QuotaSpent('spent')
            r.last_source = 'openalex'
            return [row]
        state = {}
        with tempfile.TemporaryDirectory() as tmp, patch.object(r, 'paper_search', side_effect=search):
            got = c2.discover_sources('Avebury', [], cache_home=tmp, queries=['Avebury one', 'Avebury two', 'Avebury three'],
                                      state=state)
            cached = json.loads((Path(tmp) / 'Avebury.openalex.json').read_text())
        self.assertEqual([d['url'] for d in got], [row['url']])
        self.assertTrue(state['quota'])
        self.assertEqual(list(cached), ['Avebury one'])

    def test_a_site_whose_discovery_hit_the_quota_is_still_written(self):
        from paleoscope import curiosity_v3 as v3
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / 'flagship'
            home.mkdir()
            local = root / 'local'
            seeds = root / 'seeds.json'
            seeds.write_text('{}\n')
            (home / 'Baalbek.json').write_text(json.dumps([
                dict(d, url=d['url'].replace('derinkuyu', 'baalbek'), title=d['title'].replace('Derinkuyu', 'Baalbek'),
                     body=d['body'].replace('Derinkuyu', 'Baalbek')) for d in self.docs()]))
            packet = json.loads((home / 'Baalbek.json').read_text())
            packet[0].update(url=flagship.wiki('Baalbek'), kind='article')
            (home / 'Baalbek.json').write_text(json.dumps(packet))
            spent = r.QuotaSpent('every free paper search has used up its daily allowance')
            def model(site, passage, probe_name='', prior=(), event=False):
                return [dict(kind='observation', claim='Baalbek has a ventilation shaft that is possibly unclear in date.',
                             quote=passage['text'][:60], place='Baalbek')]
            with patch.object(flagship, 'HOME', home), patch.object(dataset, 'LOCAL', local), \
                    patch.object(dataset, 'DATA', root / 'data'), patch.object(dataset, 'SEEDS', seeds), \
                    patch.object(explore, 'REPORTS', root / 'reports'), patch.object(explore, 'known_sites', return_value=list(SITES)), \
                    patch.object(v3, 'HOME', root / 'cache'), \
                    patch.object(r, 'api_key', side_effect=ValueError('no key')), \
                    patch.object(v3, 'db_import', return_value=dict(runId=1)), \
                    patch.object(v3.c2, 'request_model', side_effect=model), \
                    patch.object(r, 'paper_search', side_effect=spent):
                out = explore.explore_site('Baalbek', send=True, vision=False)
            self.assertTrue((root / 'cache' / 'Baalbek.openalex.json').exists())
            self.assertTrue(list((root / 'reports').glob('baalbek.*.report.json')))
            kept = json.loads(next((root / 'reports').glob('baalbek.*.report.json')).read_text())
            self.assertTrue(kept['paperQuota'])
            self.assertTrue(kept['accepted'])
            self.assertTrue((local / 'baalbek.json').exists())
        self.assertGreater(out['calls'], 0)


class FallbackPacket(unittest.TestCase):
    """A seed packet built from fallback papers is rebuilt on the next run; OpenAlex papers are kept."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(patch.stopall)
        self.page = lambda slug: dict(url=flagship.wiki(slug), title=slug, body='x' * 400, kind='article')
        patch.object(flagship, 'HOME', Path(self.tmp.name)).start()
        self.article = patch.object(flagship, 'article', side_effect=self.page).start()
        patch.object(flagship.time, 'sleep').start()
        self.source = 'europepmc'
        paper = dict(url='https://doi.org/10.1/x', title='Paper', body='b' * 200)
        def search(site, query, **kw):
            r.last_source = self.source
            return [paper]
        patch.object(flagship.r, 'paper_search', side_effect=search).start()
        self.addCleanup(setattr, r, 'last_source', None)

    def test_a_fallback_packet_is_marked_and_rebuilt_once_openalex_answers(self):
        self.assertTrue(flagship.prepare('Carn', slug='Carn_stones'))
        self.assertTrue(flagship.is_fallback('Carn'))
        self.assertEqual(self.article.call_count, 1)
        self.assertTrue(flagship.prepare('Carn', slug='Carn_stones'))      # still fallback: asked again
        self.assertEqual(self.article.call_count, 2)
        self.source = 'openalex'
        self.assertTrue(flagship.prepare('Carn', slug='Carn_stones'))
        self.assertFalse(flagship.is_fallback('Carn'))
        self.assertEqual(self.article.call_count, 3)
        self.assertTrue(flagship.prepare('Carn', slug='Carn_stones'))      # now cached for good
        self.assertEqual(self.article.call_count, 3)

    def test_explore_site_prepares_again_when_the_cached_packet_is_a_fallback(self):
        (Path(self.tmp.name) / 'Baalbek.json').write_text(json.dumps([self.page('Baalbek')]))
        (Path(self.tmp.name) / 'Baalbek.fallback').write_text('')
        with patch.object(flagship, 'prepare', return_value=True) as prep, \
                patch.object(explore, 'known_sites', return_value=list(SITES)), \
                patch.object(explore.curiosity_v3, 'run', side_effect=lambda site, **kw: report(site)):
            explore.explore_site('Baalbek')
        prep.assert_called_once_with('Baalbek', slug='Baalbek')


class CampaignFallback(unittest.TestCase):
    def setUp(self):
        from paleoscope import atlas, campaign
        self.c = campaign
        self.db = atlas.database(':memory:')
        self.addCleanup(self.db.close)
        campaign.setup(self.db)
        self.addCleanup(setattr, r, 'last_source', None)
        self.paper = dict(url='https://doi.org/10.000/example', title='Giza survey',
                          body='A test statement about a Giza pyramid.', kind='abstract', credit='Team', weight='lead')

    def test_a_fallback_answer_does_not_mark_the_query_done(self):
        def search(site, query):
            r.last_source = 'europepmc'
            return [self.paper]
        with patch.object(self.c, 'papers', side_effect=search) as asked:
            self.c.discover(self.db, 'Giza', {'Khufu': 'Khufu'})
            self.c.discover(self.db, 'Giza', {'Khufu': 'Khufu'})
        self.assertEqual(asked.call_count, 2)
        self.assertEqual(self.db.execute('select count(*) from field_search').fetchone()[0], 0)

    def test_an_openalex_answer_marks_it_done(self):
        def search(site, query):
            r.last_source = 'openalex'
            return [self.paper]
        with patch.object(self.c, 'papers', side_effect=search) as asked:
            self.c.discover(self.db, 'Giza', {'Khufu': 'Khufu'})
            self.c.discover(self.db, 'Giza', {'Khufu': 'Khufu'})
        self.assertEqual(asked.call_count, 1)

    def test_a_spent_quota_ends_the_search_without_a_crash(self):
        with patch.object(self.c, 'papers', side_effect=r.QuotaSpent('spent')) as asked:
            self.c.discover(self.db, 'Giza', {'Khufu': 'Khufu', 'Plateau': 'plateau'})
        self.assertEqual(asked.call_count, 1)


class QuotaCli(unittest.TestCase):
    def cli(self, *args, fail):
        import io, contextlib
        err = io.StringIO()
        with patch.object(explore, 'explore_site', side_effect=fail), patch.object(explore, 'explore_event', side_effect=fail), \
                contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as stop:
            explore.main(list(args))
        return str(stop.exception.code) + err.getvalue()

    def test_single_site_and_event_runs_print_the_quota_message(self):
        spent = r.QuotaSpent('api.openalex.org daily allowance is used up; it resets in about 17.9 h')
        for args in (('Baalbek', '--send'), ('--event', 'Storegga', '--send')):
            text = self.cli(*args, fail=spent)
            self.assertIn('17.9 h', text)
            self.assertIn('again after the reset', text)


if __name__ == '__main__':
    unittest.main()
