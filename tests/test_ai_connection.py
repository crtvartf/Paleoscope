import json
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

from paleoscope import ai_connection as ai, research as r


class Connections(unittest.TestCase):
    def setUp(self):
        self.auth=ai.Connections()

    def test_api_key_stays_in_session_only(self):
        with patch.object(ai,'verify') as check:
            data=self.auth.connect(dict(provider='openai',key='test-secret',model='reader',vision='eyes'))
        check.assert_called_once()
        self.assertNotIn('test-secret',json.dumps(data))
        with self.auth.use(data['session']):
            self.assertEqual(r.model_summary(check=True)['text'],dict(model='reader',host='api.openai.com'))
            self.assertEqual(r.model_config('vision')[1],'eyes')
            self.assertEqual(r.api_key('PALEOSCOPE_TEXT_API_KEY'),'test-secret')
        self.assertNotEqual(r.setting('PALEOSCOPE_TEXT_API_KEY'),'test-secret')
        self.auth.disconnect(data['session'])
        with self.assertRaises(ValueError), self.auth.use(data['session']):pass

    def test_unsupported_destinations_and_missing_credentials(self):
        for data in [dict(provider='http://remote',key='secret'),dict(provider='openai',key=''),
                     dict(provider='openai',key='header\nvalue')]:
            with self.assertRaises(ValueError):self.auth.connect(data)
        with self.assertRaises(ValueError), self.auth.use(None):pass

    def test_oauth_single_use(self):
        pending=self.auth.begin(8765)
        url=urlsplit(pending['url'])
        query=parse_qs(url.query)
        self.assertEqual(url.hostname,'openrouter.ai')
        self.assertEqual(query['code_challenge_method'],['S256'])
        callback=urlsplit(query['callback_url'][0])
        self.assertEqual(callback.netloc,'localhost:8765')
        self.assertNotIn(pending['ticket'],pending['url'])
        self.assertIsNone(self.auth.finish(pending['ticket']))
        self.assertFalse(self.auth.callback('wrong','code'))
        state=callback.path.split('/')[-1]
        self.assertTrue(self.auth.callback(state,'code'))
        self.assertFalse(self.auth.callback(state,'another'))
        with patch.object(ai,'exchange',return_value='key-from-provider') as redeem:
            connection=self.auth.finish(pending['ticket'])
        self.assertEqual(redeem.call_args.args[0],'code')
        self.assertNotIn(redeem.call_args.args[1],pending['url'])
        self.assertNotIn('key-from-provider',json.dumps(connection))
        with self.auth.use(connection['session']):
            self.assertEqual(r.api_key('PALEOSCOPE_TEXT_API_KEY'),'key-from-provider')
        with self.assertRaises(ValueError):self.auth.finish(pending['ticket'])

    def test_expired_session(self):
        with patch.object(ai,'verify'):
            data=self.auth.connect(dict(provider='openrouter',key='test-secret'))
        with patch.object(ai.time,'monotonic',return_value=1e20), self.assertRaises(ValueError), self.auth.use(data['session']):pass

    def test_preview_stays_bound_to_the_connected_reader(self):
        from paleoscope import workspace as w
        from pathlib import Path
        import tempfile
        import time
        with tempfile.TemporaryDirectory() as tmp, patch.object(ai,'connections',self.auth), patch.object(ai,'verify'):
            work=w.Workspace(home=Path(tmp))
            session=self.auth.connect(dict(provider='openai',key='test-key',model='my-reader'))['session']
            other=self.auth.connect(dict(provider='openai',key='other'))['session']
            def plan(site,**kw):
                self.assertEqual(r.api_key('PALEOSCOPE_TEXT_API_KEY'),'test-key')
                self.assertEqual(r.model_config('text')[1],'my-reader')
                return dict(sources=['https://example.org'],planned_calls=2,packet={})
            with patch.object(work,'resolve',side_effect=lambda t:t),patch.object(w.explore,'explore_site',side_effect=plan):
                data=ai.handle(work,dict(action='preview',session=session,targets=[dict(site='Giza')]),8765)
                for _ in range(100):
                    if work.state()['phase']!='searching':break
                    time.sleep(.01)
                self.assertEqual(work.state()['phase'],'ready',work.state())
                self.assertNotIn(session,json.dumps(work.state()))
                with self.assertRaises(ValueError):
                    ai.handle(work,dict(action='run',session=other,id=data['id']),8765)
                with self.assertRaises(ValueError):
                    ai.handle(work,dict(action='preview',targets=[dict(site='Giza')]),8765)
