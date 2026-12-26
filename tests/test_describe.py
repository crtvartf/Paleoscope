"""Site and catastrophe descriptions: the physical-features rule, its checker, the writer and apply."""
import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from paleoscope import describe, dataset

SERAPEUM = ('Long galleries cut into the bedrock open into side chambers whose floors lie 2 to 3 m below the gallery. '
            'In these sit huge stone boxes, each carved from a single block, about 40 tonnes without their lids.')


def claim(cid, note, kind='observation'):
    return dict(id=cid, kind=kind, note=note, quote=note, source=dict(url='https://example.org/' + cid))


class Check(unittest.TestCase):
    def test_clean_physical_description_passes(self):
        self.assertEqual(describe.check(SERAPEUM), dict(errors=[], warnings=[]))

    def test_research_process_wording_is_an_error(self):
        for text in ('Wikipedia gives the open part as about 850 m of passages.',
                     'The ministry reports collapses that closed the site.',
                     'The marker position is approximate, and the catalogue has no date.'):
            self.assertTrue(describe.check(text)['errors'], text)

    def test_up_to_five_sentences_pass_and_six_fail(self):
        five = ' '.join(f'Wall {n} is of stone.' for n in range(5))
        self.assertEqual(describe.check(five)['errors'], [])
        self.assertTrue(describe.check(five + ' Wall 6 is of stone.')['errors'])

    def test_empty_or_too_long_is_an_error(self):
        self.assertTrue(describe.check('  ')['errors'])
        self.assertTrue(describe.check('A wall. ' + 'x' * 700)['errors'])

    def test_use_word_without_evidence_warns_but_does_not_block(self):
        out = describe.check('A tunnel leads to burial chambers used for ritual.')
        self.assertEqual(out['errors'], [])
        self.assertTrue(any('ritual' in w for w in out['warnings']))
        self.assertTrue(any('burial chamber' in w for w in out['warnings']))

    def test_use_word_backed_by_an_observation_does_not_warn(self):
        facts = [claim('a', 'Twenty graves of adults and children lie in the church floor.')]
        out = describe.check('A large church has twenty graves in its floor.', claims=facts)
        self.assertEqual(out['warnings'], [])

    def test_use_word_backed_only_by_an_interpretation_still_warns(self):
        facts = [claim('a', 'The excavators read the galleries as burial chambers.', kind='interpretation')]
        out = describe.check('Galleries open into burial chambers.', claims=facts)
        self.assertTrue(out['warnings'])

    def test_sarcophagus_is_a_use_word_unless_a_burial_was_found_inside(self):
        self.assertTrue(describe.check('Huge stone sarcophagi sit in the chambers.')['warnings'])
        found = [claim('a', 'One sarcophagus held a mummy wrapped in linen.')]
        self.assertEqual(describe.check('A stone sarcophagus holds a mummy.', claims=found)['warnings'], [])

    def test_builder_possessives_warn_but_possessive_site_names_do_not(self):
        self.assertTrue(describe.check("Teti's pyramid is a rubble hill.")['warnings'])
        self.assertEqual(describe.check("A long mound stands at Wayland's Smithy.", names=["Wayland's Smithy"])['warnings'], [])

    def test_words_that_only_name_a_belief_always_warn(self):
        facts = [claim('a', 'The ritual area lies beside the mortuary temple.')]
        out = describe.check('A ritual area lies beside the mortuary temple.', claims=facts)
        self.assertTrue(any('ritual' in w and 'mortuary' in w for w in out['warnings']))

    def test_proper_names_are_exempt(self):
        out = describe.check('A sandstone court lined with columns stands inside the Temple of Edfu enclosure.',
                             names=['Temple of Edfu'])
        self.assertEqual(out['warnings'], [])

    def test_place_names_and_the_sites_own_name_are_not_flagged(self):
        out = describe.check('A sandstone temple stands near the Moche River mouth.', names=['Temple of Seti I at Abydos'])
        self.assertEqual(out['warnings'], [])

    def test_culture_labels_and_age_superlatives_warn(self):
        out = describe.check('A Jōmon settlement with some of the oldest pottery in Japan.')
        self.assertEqual(len(out['warnings']), 2)

    def test_measurable_size_superlative_and_access_are_allowed(self):
        out = describe.check('A ring of stones about 330 m across, the largest stone circle in Britain. '
                             'The area is a military zone and cannot be visited.')
        self.assertEqual(out, dict(errors=[], warnings=[]))

    def test_a_number_missing_from_the_site_data_is_reported(self):
        facts = 'The sarcophagi are massive, weighing around 40 tonnes excluding lids.'
        lenient = describe.check('Boxes of about 70 tonnes.', facts=facts)
        self.assertEqual(lenient['errors'], [])
        self.assertTrue(any('70' in w for w in lenient['warnings']))
        strict = describe.check('Boxes of about 70 tonnes.', facts=facts, strict=True)
        self.assertTrue(any('70' in e for e in strict['errors']))
        self.assertEqual(describe.check('Boxes of about 40 tonnes.', facts=facts, strict=True)['errors'], [])

    def test_unit_changes_and_rounding_count_as_grounded(self):
        facts = 'One reassembled pillar is 152 cm long; the dwelling is 13.77 by 12.8 m; walls 3,300 post holes.'
        text = 'A pillar 1.52 m long, a dwelling about 13.8 m across and 3,300 post holes.'
        self.assertEqual(describe.ungrounded(text, facts), [])


class Writer(unittest.TestCase):
    CLAIMS = [claim('c1', 'The sarcophagi are massive, weighing around 40 tonnes excluding lids.'),
              claim('c2', 'Some inscriptions are crudely scratched onto polished surfaces.'),
              claim('c3', 'A tunnel with side chambers was excavated for burials.', kind='interpretation')]

    def reply(self, text):
        return dict(choices=[dict(message=dict(content=json.dumps(dict(text=text))))])

    def test_dry_run_makes_no_call_and_returns_the_prompt_input(self):
        with patch.object(describe.r, 'request', side_effect=AssertionError('network')):
            out = describe.draft('Serapeum of Saqqara', claims=self.CLAIMS)
        self.assertIsNone(out['text'])
        self.assertIn('40 tonnes', json.dumps(out['input']))

    def test_draft_returns_plain_text_without_citations(self):
        good = 'Stone boxes of about 40 tonnes sit in rock-cut side chambers. Inscriptions are scratched over their polished faces.'
        with patch.object(describe.r, 'request', return_value=self.reply(good)) as call:
            out = describe.draft('Serapeum of Saqqara', claims=self.CLAIMS, send=True)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(out['text'], good)
        sent = call.call_args[0][1]
        self.assertIn('physical', sent['messages'][0]['content'])
        self.assertEqual(sent['response_format']['json_schema']['schema']['required'], ['text'])
        self.assertNotIn('c1', sent['messages'][1]['content'])

    def test_draft_retries_once_with_the_problems_listed(self):
        bad = 'Boxes of about 70 tonnes fill the chambers.'
        good = 'Stone boxes of about 40 tonnes sit in side chambers.'
        with patch.object(describe.r, 'request', side_effect=[self.reply(bad), self.reply(good)]) as call:
            out = describe.draft('Serapeum of Saqqara', claims=self.CLAIMS, send=True)
        self.assertEqual(call.call_count, 2)
        retry = call.call_args_list[1][0][1]['messages'][-1]['content']
        self.assertIn('70', retry)
        self.assertEqual(out['text'], good)

    def test_a_draft_over_the_length_limit_loses_its_last_sentences_without_another_call(self):
        long = ('Stone boxes of about 40 tonnes sit in rock-cut side chambers ' + 'x' * 250 + '. '
                'Inscriptions are scratched over their polished faces ' + 'y' * 200 + '. '
                'Their polished faces carry scratched inscriptions ' + 'z' * 200 + '.')
        with patch.object(describe.r, 'request', return_value=self.reply(long)) as call:
            out = describe.draft('Serapeum of Saqqara', claims=self.CLAIMS, send=True)
        self.assertEqual(call.call_count, 1)
        self.assertLessEqual(len(out['text']), describe.MAX_CHARS)
        self.assertTrue(out['text'].startswith('Stone boxes'))

    def test_a_draft_failing_twice_returns_no_text(self):
        bad = 'Researchers found boxes of about 70 tonnes.'
        with patch.object(describe.r, 'request', side_effect=[self.reply(bad), self.reply(bad)]):
            out = describe.draft('Serapeum of Saqqara', claims=self.CLAIMS, send=True)
        self.assertIsNone(out['text'])
        self.assertTrue(out['problems'])

    def test_fallback_is_one_clean_observation_sentence(self):
        claims = [claim('a', 'Wikipedia says the site is large.'),
                  claim('b', 'A tunnel was excavated for burials.', kind='interpretation'),
                  claim('c', 'The sarcophagi are massive, weighing around 40 tonnes excluding lids.')]
        self.assertEqual(describe.fallback(claims), 'The sarcophagi are massive, weighing around 40 tonnes excluding lids.')
        self.assertEqual(describe.fallback([]), '')


class Events(unittest.TestCase):
    CLAIMS = [dict(id='e1', stance='supports', note='The sea level step change is approximately 15 m.'),
              dict(id='e2', stance='disputes', note='The Tahiti record shows the pulse as essentially absent.')]

    def test_event_text_that_lists_records_or_the_date_warns(self):
        out = describe.check('Corals off Barbados record 14 m of rise about 11,300 years ago.', kind='event')
        self.assertEqual(len(out['warnings']), 2)
        self.assertEqual(describe.check('Global sea level rose by about 15 m in a few centuries.', kind='event'),
                         dict(errors=[], warnings=[]))

    def test_event_draft_uses_the_catastrophe_rules_and_every_claim(self):
        text = 'A sudden global sea-level step of about 15 m; whether it happened at all is disputed.'
        reply = dict(choices=[dict(message=dict(content=json.dumps(dict(text=text))))])
        with patch.object(describe.r, 'request', return_value=reply) as call:
            out = describe.draft('Meltwater pulse 1B', claims=self.CLAIMS, send=True, kind='event')
        self.assertEqual(out['text'], text)
        sent = call.call_args[0][1]['messages']
        self.assertEqual(sent[0]['content'], describe.EVENT_RULES)
        self.assertIn('essentially absent', sent[1]['content'])


class Apply(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / 'data/research').mkdir(parents=True)
        (self.tmp / 'data/sites.psv').write_text(
            'name|country|lat|lon|age|finds|summary|note\n'
            'Stone Ring|UK|51|-1|||Old ring text.|\n', encoding='utf-8')
        (self.tmp / 'data/retired.json').write_text(json.dumps(dict(sites=[], phases=[], renamed=[])), encoding='utf-8')
        dataset.write(self.tmp / 'data/research/serapeum.json',
                      dict(site='Serapeum', claims=[], images=[], record=dict(lat=29.8, lon=31.2, summary='Old research text.')))
        (self.tmp / 'data/events.json').write_text(json.dumps(dict(events=[dict(id='flood', summary='Old event.')])),
                                                   encoding='utf-8')
        self.paths = dict(sites=self.tmp / 'data/sites.psv', retired=self.tmp / 'data/retired.json',
                          research=self.tmp / 'data/research', events=self.tmp / 'data/events.json')

    def run_apply(self, entries):
        src = self.tmp / 'drafts.json'
        src.write_text(json.dumps(entries), encoding='utf-8')
        with patch.object(describe, 'refresh_seeds'):
            return describe.apply(src, paths=self.paths, review=self.tmp / 'review.md')

    def test_apply_writes_sites_research_and_events_and_records_the_old_text(self):
        out = self.run_apply([dict(site='Stone Ring', text='A ring of thirty sarsen stones on a chalk ridge.'),
                              dict(site='Serapeum', text=SERAPEUM),
                              dict(event='flood', text='A layer of marine sand lies inside coastal peat.')])
        self.assertEqual(out, dict(sites=1, research=1, events=1))
        row = self.paths['sites'].read_text(encoding='utf-8').splitlines()[1].split('|')
        self.assertEqual(row[6], 'A ring of thirty sarsen stones on a chalk ridge.')
        retired = json.loads(self.paths['retired'].read_text(encoding='utf-8'))['sites']
        self.assertEqual({r['site'] for r in retired}, {'Stone Ring'})
        self.assertEqual(retired[0]['old'], 'Old ring text.')
        self.assertEqual(dataset.read(self.tmp / 'data/research/serapeum.json')['record']['summary'], SERAPEUM)
        self.assertIn('marine sand', json.loads(self.paths['events'].read_text(encoding='utf-8'))['events'][0]['summary'])
        self.assertIn('Old ring text.', (self.tmp / 'review.md').read_text(encoding='utf-8'))

    def test_earlier_retired_entries_point_at_the_newest_text(self):
        self.paths['retired'].write_text(json.dumps(dict(sites=[dict(site='Stone Ring', column='summary',
                                                                         old='Older text.', new='Old ring text.')])))
        self.run_apply([dict(site='Stone Ring', text='A ring of thirty sarsen stones on a chalk ridge.')])
        retired = json.loads(self.paths['retired'].read_text(encoding='utf-8'))['sites']
        self.assertEqual([(r['old'], r['new']) for r in retired],
                         [('Older text.', 'A ring of thirty sarsen stones on a chalk ridge.'),
                          ('Old ring text.', 'A ring of thirty sarsen stones on a chalk ridge.')])

    def test_one_failing_entry_writes_nothing(self):
        before = self.paths['sites'].read_text(encoding='utf-8')
        with self.assertRaises(ValueError) as e:
            self.run_apply([dict(site='Stone Ring', text='A ring of sarsen stones.'),
                            dict(site='Serapeum', text='Wikipedia calls it a tomb.')])
        self.assertIn('Serapeum', str(e.exception))
        self.assertEqual(self.paths['sites'].read_text(encoding='utf-8'), before)

    def test_site_separator_rejects_the_whole_batch(self):
        before = self.paths["sites"].read_bytes()
        with self.assertRaisesRegex(ValueError, "Stone Ring.*separator"):
            self.run_apply([dict(site="Stone Ring", text="Stone walls enclose a courtyard | a stairway leads down to a chamber.")])
        self.assertEqual(self.paths["sites"].read_bytes(), before)

    def test_unknown_site_is_refused(self):
        with self.assertRaises(ValueError):
            self.run_apply([dict(site='Nowhere', text='A ring of sarsen stones.')])


class Dataset(unittest.TestCase):
    def test_every_description_in_the_default_dataset_has_no_errors(self):
        problems = {name: out['errors'] for name, out in describe.check_dataset().items() if out['errors']}
        self.assertEqual(problems, {})


if __name__ == '__main__':
    unittest.main()
