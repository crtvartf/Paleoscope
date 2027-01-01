import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

from paleoscope import ai_connection as ai, research as r, chatgpt as gpt


try:
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError:
    jwt=None


@unittest.skipUnless(jwt,'Optional PyJWT[crypto] required')
class ChatGPT(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(gpt,'REGISTRY',Path(tmp.name)/'accounts.json'))
        self.auth=ai.Connections()
        self.req=self.enterContext(patch.object(gpt,'request',side_effect=self.request))
        self.tokens=dict(scope='resource.invoke chatgpt.tokens.use.direct',access_token='secret-token',
                         refresh_token='secret-refresh',expires_in=3600,id_token='secret-id')

    def request(self,url,**kw):
        if url.endswith('/token'):return self.tokens
        if url.endswith('/models'):
            return dict(models=[dict(visibility='hide',slug='hidden'),dict(visibility='list',slug='reader',
                         display_name='Reader',input_modalities=['text','image'])])
        if url.endswith('/revoke'):return
        self.fail(url)

    def start(self,account=''):
        data=self.auth.begin(8765,'chatgpt',account)
        url=urlsplit(data['url'])
        self.assertEqual(url.hostname,'auth.openai.com')
        params={k:v[0] for k,v in parse_qs(url.query).items()}
        self.assertEqual(params['redirect_uri'],'http://127.0.0.1:8765/auth/callback')
        self.assertEqual(params['code_challenge_method'],'S256')
        self.assertNotIn(data['ticket'],data['url'])
        self.assertFalse(self.auth.callback(params['state'],'code'))
        self.assertTrue(self.auth.callback(params['state'],'code','chatgpt','app-id'))
        self.assertFalse(self.auth.callback(params['state'],'replay','chatgpt','app-id'))
        return params,data['ticket']

    def test_signin_refresh_inference_and_disconnect(self):
        params,ticket=self.start()
        self.assertEqual(params['client_id'],'dynamic_agent_client')
        with patch.object(gpt,'identity',return_value=dict(sub='person')) as identity:
            data=self.auth.finish(ticket)
            identity.assert_called_once_with('secret-id','app-id',params['nonce'])
        form=self.req.call_args_list[0].kwargs['form']
        self.assertEqual(form['client_id'],'app-id')
        self.assertEqual(form['redirect_uri'],params['redirect_uri'])
        self.assertNotIn('secret',json.dumps(data)+gpt.REGISTRY.read_text())
        with self.auth.use(data['session']):
            self.assertEqual(r.model_summary(check=True)['vision']['model'],'reader')
            r.session_settings.get()['chatgpt'].expires=0
            self.tokens.update(access_token='new-token',refresh_token='new-refresh')
            with patch.object(gpt,'request',return_value={}) as send,patch.object(r,'request') as standard:
                send.side_effect=[self.tokens,{}]
                r.chat('text',dict(messages=[dict(content='instructions'),dict(content='question')],
                                   response_format=dict(json_schema=dict(name='schema'))))
                self.assertEqual(send.call_args.kwargs['bearer'],'new-token')
                self.assertTrue(send.call_args.kwargs['body']['stream'])
                self.assertFalse(send.call_args.kwargs['body']['store'])
                standard.assert_not_called()
        self.auth.disconnect(data['session'])
        self.assertEqual(self.req.call_args.kwargs['form']['token'],'new-refresh')
        again,ticket=self.start('app-id')
        self.assertNotIn('agent_name_hint',again)
        self.assertEqual(params['ext_agent_host_id'],again['ext_agent_host_id'])
        with patch.object(gpt,'identity',return_value=dict(sub='different')), self.assertRaises(ValueError):
            self.auth.finish(ticket)

    def test_resume_after_restart_rotate_and_revoke(self):
        _,ticket=self.start()
        with patch.object(gpt,'identity',return_value=dict(sub='person')):
            token=self.auth.finish(ticket)['session']
        self.req.reset_mock()
        with ai.Connections().use(token):
            session=r.session_settings.get()['chatgpt']
            self.assertEqual(session.access(),'secret-token')
            self.req.assert_not_called()
            session.expires=0
            self.tokens.update(access_token='new-token',refresh_token='new-refresh')
            self.assertEqual(session.access(),'new-token')
        for path in gpt.REGISTRY.parent.iterdir():
            if path.is_file():
                self.assertFalse(path.stat().st_mode & 0o077)
                for secret in (token,'secret-token','secret-refresh','new-refresh','new-token'):
                    self.assertNotIn(secret.encode(),path.read_bytes())
        with self.assertRaises(ValueError), ai.Connections().use('x'*43):pass
        with patch.object(time,'time',return_value=time.time()+31*86400):
            with self.assertRaises(ValueError), ai.Connections().use(token):pass
        ai.Connections().disconnect(token)
        self.assertEqual(self.req.call_args.kwargs['form']['token'],'new-refresh')
        with self.assertRaises(ValueError), ai.Connections().use(token):pass

    def test_identity_verifies_signature_nonce_and_audience(self):
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        public=json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
        claims=dict(sub='person',aud='app-id',iss=gpt.AUTH,nonce='expected',exp=int(time.time())+600)
        token=jwt.encode(claims,key,algorithm='RS256',headers={'kid':'test'})
        with patch.object(gpt,'request',return_value=dict(keys=[dict(public,kid='test')])):
            self.assertEqual(gpt.identity(token,'app-id','expected')['sub'],'person')
            for audience,nonce in [('app-id','wrong'),('wrong','expected')]:
                with self.assertRaises(gpt.Error):gpt.identity(token,audience,nonce)
            with self.assertRaises(gpt.Error):gpt.identity('invalid','app-id','expected')

    def test_denied_consent_never_exchanges_code(self):
        data=self.auth.begin(8765,'chatgpt')
        state=parse_qs(urlsplit(data['url']).query)['state'][0]
        self.assertFalse(self.auth.callback(state,'code','chatgpt','app-id','access_denied'))
        with self.assertRaisesRegex(ValueError,'cancelled'):self.auth.finish(data['ticket'])
        self.req.assert_not_called()

    def test_insufficient_scope(self):
        params,ticket=self.start()
        self.tokens['scope']='openid'
        with patch.object(gpt,'identity',return_value=dict(sub='person')), self.assertRaisesRegex(ValueError,'permission'):
            self.auth.finish(ticket)
        with self.assertRaises(ValueError):self.auth.finish(ticket)

    def test_description_revision_preserves_turns(self):
        session=gpt.Session('app-id',self.tokens)
        turns=[dict(role=role,content=text) for role,text in [('user','Facts'),('assistant','Draft'),('user','Revise')]]
        with patch.object(gpt,'request') as send:
            session.respond('text',dict(messages=[dict(content='Writer'),*turns],response_format=dict(json_schema={})))
            self.assertEqual(send.call_args.kwargs['body']['input'],turns)

    def test_photo_uses_responses_image_input(self):
        session=gpt.Session('app-id',self.tokens)
        payload=dict(messages=[dict(content='Inspect'),dict(content=[dict(type='text',text='Photo'),
                     dict(type='image_url',image_url=dict(url='data:image/png;base64,AA=='))])],
                     response_format=dict(json_schema=dict(name='image_leads',strict=True,schema={})))
        with patch.object(gpt,'request') as send:
            session.respond('vision',payload)
            body=send.call_args.kwargs['body']
            self.assertEqual(send.call_args.args[0],'https://api.openai.com/v1/responses')
            self.assertEqual(body['input'][0]['content'][1],dict(type='input_image',image_url='data:image/png;base64,AA=='))
            self.assertEqual(body['text']['format']['name'],'image_leads')

    def test_campaign_usage_remains_numeric(self):
        amounts={}
        token=r.usage_log.set(amounts)
        try:
            r.usage(dict(model='reader',usage=dict(total_tokens=5)))
        finally:
            r.usage_log.reset(token)
        self.assertEqual(amounts,dict(total_tokens=5))

    def test_stream_requires_completion(self):
        delta=b'data: {"type":"response.output_text.delta","delta":"{}"}'
        done=b'data: {"type":"response.completed","response":{"model":"reader-2026","usage":{"input_tokens":31}}}'
        with self.assertRaises(gpt.Error):gpt.read_stream([delta])
        self.assertEqual(gpt.read_stream([delta,done])['choices'][0]['message']['content'],'{}')
        self.assertEqual(gpt.read_stream([delta,done]).get('model'),'reader-2026')
        with self.assertRaisesRegex(gpt.Error,'limit'):
            gpt.read_stream([b'data: {"type":"error","code":"subscription_sharing_usage_limit_exceeded"}'])
