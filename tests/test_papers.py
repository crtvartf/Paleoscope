"""The free paper search chain: OpenAlex first, then the free fallbacks when its daily allowance is spent."""
import json, os, unittest
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError
from paleoscope import research as r

ABSTRACT = ('Excavations at Avebury henge recovered Neolithic pottery and antler picks from the ditch, '
            'dating the earthwork and its stone circles to the third millennium BC.')


def quota():
    return r.QuotaSpent('api.openalex.org daily allowance is used up; it resets in about 17.9 h', wait=64279)


def europepmc_payload(abstract=ABSTRACT):
    return dict(resultList=dict(result=[dict(title='Avebury ditch', abstractText='<p>' + abstract + '</p>',
                                             doi='10.1/epmc', authorString='Smith J, Jones K.', pubYear='2019',
                                             source='MED', id='123')]))


def epmc_only(url, *a, **k):
    if 'europepmc' not in url:
        raise OSError('no network in tests')
    return europepmc_payload()


class Chain(unittest.TestCase):
    def setUp(self):
        r.spent.clear()
        r.used.clear()
        self.keys = patch.dict(os.environ, {'SEMANTIC_SCHOLAR_API_KEY': '', 'CORE_API_KEY': ''})
        self.keys.start()
        self.addCleanup(self.keys.stop)
        # No test reaches the network: sources a test does not stand in for fail as if offline.
        for target in ('_fetch', 'request'):
            guard = patch.object(r, target, side_effect=OSError('no network in tests'))
            guard.start()
            self.addCleanup(guard.stop)
        self.addCleanup(r.spent.clear)
        self.addCleanup(r.used.clear)

    def test_openalex_is_used_while_it_has_allowance(self):
        row = dict(url='https://doi.org/10.1/oa', title='T', body=ABSTRACT, kind='abstract', credit='A', weight='lead')
        with patch.object(r, 'openalex_papers', return_value=iter([row])) as oa, \
                patch.object(r, 'europepmc_papers') as epmc:
            got = r.paper_search('Avebury', 'Avebury henge')
        self.assertEqual(got, [row])
        oa.assert_called_once()
        epmc.assert_not_called()
        self.assertEqual((r.last_source, dict(r.used)), ('openalex', {'openalex': 1}))

    def test_a_spent_openalex_falls_back_and_is_not_asked_again_until_reset(self):
        with patch.object(r, 'openalex_papers', side_effect=quota()) as oa, \
                patch.object(r, 'request', side_effect=epmc_only):
            first = r.paper_search('Avebury', 'Avebury henge')
            second = r.paper_search('Avebury', 'Avebury stones')
        self.assertEqual(oa.call_count, 1)
        self.assertEqual(first[0]['url'], 'https://doi.org/10.1/epmc')
        self.assertNotIn('via', first[0]['credit'])
        self.assertEqual(len(second), 1)
        self.assertEqual(r.last_source, 'europepmc')
        self.assertIn('openalex', r.spent)

    def test_a_passing_error_falls_back_for_that_query_only(self):
        blip = HTTPError('https://api.openalex.org', 500, 'err', Message(), None)
        with patch.object(r, 'openalex_papers', side_effect=blip) as oa, \
                patch.object(r, 'request', side_effect=epmc_only):
            got = r.paper_search('Avebury', 'Avebury henge')
        self.assertEqual(len(got), 1)
        self.assertNotIn('openalex', r.spent)
        oa.assert_called_once()

    def test_every_source_spent_raises_quota_spent(self):
        names = [name for name, _, _ in r.PAPER_SOURCES]
        patches = [patch.object(r, fn.__name__, side_effect=quota()) for _, fn, _ in r.PAPER_SOURCES]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        with self.assertRaises(r.QuotaSpent):
            r.paper_search('Avebury', 'Avebury henge')
        self.assertTrue({'openalex', 'europepmc', 'crossref', 'arxiv'} <= set(r.spent))
        self.assertFalse({'semanticscholar', 'core'} & set(r.spent))   # no key: never asked
        self.assertIn('semanticscholar', names)

    def test_every_source_failing_raises_an_os_error_the_search_handlers_skip(self):
        for _, fn, _ in r.PAPER_SOURCES:
            p = patch.object(r, fn.__name__, side_effect=OSError('offline'))
            p.start()
            self.addCleanup(p.stop)
        with self.assertRaises(OSError):
            r.paper_search('Avebury', 'Avebury henge')
        self.assertEqual(r.spent, {})

    def test_sources_needing_a_key_are_skipped_without_one_and_used_with_one(self):
        with patch.object(r, 'openalex_papers', side_effect=quota()), \
                patch.object(r, 'europepmc_papers', side_effect=quota()), \
                patch.object(r, 'crossref_papers', side_effect=quota()), \
                patch.object(r, 'semanticscholar_papers', return_value=iter([])) as s2, \
                patch.object(r, 'arxiv_papers', return_value=iter([])):
            r.paper_search('Avebury', 'Avebury henge')
            s2.assert_not_called()
            r.spent.clear()
            with patch.dict(os.environ, {'SEMANTIC_SCHOLAR_API_KEY': 'k1'}):
                r.paper_search('Avebury', 'Avebury henge')
            s2.assert_called_once()

    def test_empty_openalex_continues_to_fallback(self):
        with patch.object(r, 'openalex_papers', return_value=iter([])), \
                patch.object(r, 'europepmc_papers', return_value=[dict(title=str(i),url=str(i)) for i in range(4)]) as epmc:
            self.assertEqual(len(r.paper_search('Avebury', 'Avebury henge')), 4)
        epmc.assert_called_once()
        self.assertEqual(r.last_source,'europepmc')

    def test_fallbacks_pool_until_enough_papers_and_skip_repeats(self):
        def rows(*urls):
            return [dict(url=u, title=u, body=ABSTRACT, kind='abstract', credit='c', weight='lead') for u in urls]
        with patch.object(r, 'openalex_papers', side_effect=quota()), \
                patch.object(r, 'europepmc_papers', return_value=iter(rows('https://doi.org/1'))), \
                patch.object(r, 'crossref_papers', return_value=iter(rows('https://doi.org/1', 'https://doi.org/2', 'https://doi.org/3', 'https://doi.org/4'))), \
                patch.object(r, 'arxiv_papers') as arxiv:
            got = r.paper_search('Avebury', 'Avebury henge')
        self.assertEqual([g['url'] for g in got], ['https://doi.org/1', 'https://doi.org/2', 'https://doi.org/3', 'https://doi.org/4'])
        arxiv.assert_not_called()
        self.assertEqual(dict(r.used), {'europepmc': 1, 'crossref': 3})
        self.assertEqual(r.last_source, 'europepmc')

    def test_quota_spent_resets_after_its_wait(self):
        r.spent['openalex'] = 0   # a reset time in the past
        with patch.object(r, 'openalex_papers', return_value=iter([])) as oa:
            r.paper_search('Avebury', 'Avebury henge')
        oa.assert_called_once()


class Parsers(unittest.TestCase):
    """Each fallback maps its own answer to the packet row shape and keeps only on-topic abstracts."""

    def run_parser(self, fn, payload, raw=False):
        target = '_fetch' if raw else 'request'
        with patch.object(r, target, return_value=payload) as call, \
                patch.dict(os.environ, {'SEMANTIC_SCHOLAR_API_KEY': 'k1', 'CORE_API_KEY': 'k2'}):
            return list(fn('Avebury', 'Avebury henge')), call

    def check(self, rows, url, label):
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row['url'], url)
        self.assertTrue(row['url'].startswith('https://'))
        self.assertIn('Avebury', row['body'])
        self.assertNotIn('<', row['body'])
        self.assertNotIn(label, row['credit'])   # which index found a paper is not part of its citation
        self.assertEqual((row['kind'], row['weight']), ('abstract', 'lead'))

    def test_europepmc(self):
        payload = europepmc_payload()
        payload['resultList']['result'].append(dict(title='Unrelated', abstractText='Cardiac outcomes ' * 20))
        rows, _ = self.run_parser(r.europepmc_papers, payload)
        self.check(rows, 'https://doi.org/10.1/epmc', 'Europe PMC')
        self.assertIn('2019', rows[0]['credit'])

    def test_europepmc_without_doi_links_the_record(self):
        payload = europepmc_payload()
        del payload['resultList']['result'][0]['doi']
        rows, _ = self.run_parser(r.europepmc_papers, payload)
        self.assertEqual(rows[0]['url'], 'https://europepmc.org/article/MED/123')

    def test_crossref(self):
        payload = dict(message=dict(items=[
            dict(DOI='10.1/cr', title=['Avebury'], abstract='<jats:p>' + ABSTRACT + '</jats:p>',
                 author=[dict(given='Ann', family='Lee')], issued={'date-parts': [[2008, 1]]}),
            dict(DOI='10.1/none', title=['Avebury'], abstract=''),
        ]))
        rows, call = self.run_parser(r.crossref_papers, payload)
        self.check(rows, 'https://doi.org/10.1/cr', 'Crossref')
        self.assertIn('Ann Lee', rows[0]['credit'])
        self.assertIn('has-abstract', call.call_args.args[0])

    def test_semanticscholar_sends_its_key_as_a_header(self):
        payload = dict(data=[dict(title='Avebury', abstract=ABSTRACT, year=2015, authors=[dict(name='B Cole')],
                                  externalIds=dict(DOI='10.1/s2'), url='https://www.semanticscholar.org/paper/x')])
        with patch.object(r, '_fetch', return_value=json.dumps(payload).encode()) as call, \
                patch.dict(os.environ, {'SEMANTIC_SCHOLAR_API_KEY': 'k1'}):
            rows = list(r.semanticscholar_papers('Avebury', 'Avebury henge'))
        self.check(rows, 'https://doi.org/10.1/s2', 'Semantic Scholar')
        self.assertEqual(call.call_args.kwargs['headers'].get('x-api-key'), 'k1')
        self.assertNotIn('k1', call.call_args.args[0])

    def test_core(self):
        payload = dict(results=[dict(id=42, title='Avebury', abstract=ABSTRACT, doi=None, yearPublished=2020,
                                     authors=[dict(name='C Dee')])])
        with patch.object(r, '_fetch', return_value=json.dumps(payload).encode()) as call, \
                patch.dict(os.environ, {'CORE_API_KEY': 'k2'}):
            rows = list(r.core_papers('Avebury', 'Avebury henge'))
        self.check(rows, 'https://core.ac.uk/works/42', 'CORE')
        self.assertEqual(call.call_args.kwargs['headers'].get('Authorization'), 'Bearer k2')

    def test_arxiv(self):
        atom = ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2101.00001v1</id>'
                '<title>Avebury survey</title><summary>' + ABSTRACT + '</summary><published>2021-01-01T00:00:00Z'
                '</published><author><name>D Fox</name></author></entry></feed>').encode()
        with patch.object(r, '_fetch', return_value=atom) as call:
            rows = list(r.arxiv_papers('Avebury', 'Avebury henge'))
        self.check(rows, 'https://arxiv.org/abs/2101.00001v1', 'arXiv')
        self.assertIn('Avebury', call.call_args.args[0])

    def test_off_topic_and_short_abstracts_are_dropped_by_every_parser(self):
        short, off = 'Avebury.', 'Cardiac outcomes after surgery were measured in a trial of patients. ' * 4
        atom = lambda title, summary: ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/1</id>'
                                       f'<title>{title}</title><summary>{summary}</summary></entry></feed>').encode()
        js = lambda d: json.dumps(d).encode()
        cases = {
            'europepmc': (r.europepmc_papers, False, lambda t, a: dict(resultList=dict(result=[dict(title=t, abstractText=a, doi='10.1/x')]))),
            'crossref': (r.crossref_papers, False, lambda t, a: dict(message=dict(items=[dict(DOI='10.1/x', title=[t], abstract=a)]))),
            'semanticscholar': (r.semanticscholar_papers, True, lambda t, a: js(dict(data=[dict(title=t, abstract=a, externalIds=dict(DOI='10.1/x'))]))),
            'core': (r.core_papers, True, lambda t, a: js(dict(results=[dict(id=1, title=t, abstract=a)]))),
            'arxiv': (r.arxiv_papers, True, lambda t, a: atom(t, a)),
        }
        for name, (fn, raw, make) in cases.items():
            with self.subTest(name):
                keep, _ = self.run_parser(fn, make('Avebury', ABSTRACT), raw)
                self.assertEqual(len(keep), 1, 'the on-topic abstract is kept, so the parser really ran')
                for title, text in (('Avebury', short), ('Heart', off), ('Avebury', off)):
                    rows, _ = self.run_parser(fn, make(title, text), raw)
                    self.assertEqual(rows, [])


if __name__ == '__main__':
    unittest.main()
