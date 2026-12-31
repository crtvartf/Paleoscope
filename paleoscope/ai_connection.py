"""Loopback research sessions. Provider keys stay in server memory."""
from base64 import urlsafe_b64encode
from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPException
import json
import re
import secrets
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import research as r

PROVIDERS = {'openrouter': r.ROUTER, 'openai': 'https://api.openai.com/v1'}
DEFAULT = 'gpt-5.4-mini'


def exchange(code, verifier):
    body = json.dumps(dict(code=code, code_verifier=verifier, code_challenge_method='S256')).encode()
    req = Request(r.ROUTER+'/auth/keys', data=body, headers={'Content-Type':'application/json'})
    try:
        with urlopen(req, timeout=20) as res:
            return json.load(res)['key']
    except (OSError, HTTPException, ValueError, TypeError, KeyError) as exc:
        raise ValueError('Sign-in failed. Try connecting again.') from exc


def verify(provider, key):
    # Check credentials without submitting any prompt or generating tokens.
    req = Request(PROVIDERS[provider]+('/key' if provider=='openrouter' else '/models'))
    req.add_unredirected_header('Authorization', 'Bearer '+key)
    try:
        with urlopen(req, timeout=12) as res:
            if res.geturl()!=req.full_url:
                raise ValueError('Unexpected provider redirect')
    except (OSError, HTTPException) as exc:
        raise ValueError('Could not verify the API key. Check the provider, key and connection.') from exc


def profile(data, key):
    provider = data.get('provider')
    if not isinstance(provider,str) or provider not in PROVIDERS:
        raise ValueError('Choose a supported provider')
    if not isinstance(key,str) or not re.fullmatch(r'[!-~]{1,2048}',key):
        raise ValueError('Enter an API key')
    model = data.get('model') or ('openai/' if provider=='openrouter' else '')+DEFAULT
    settings = {}
    for role, name in [('TEXT',model),('VISION',data.get('vision') or model)]:
        if not isinstance(name,str) or not re.fullmatch(r'[\w.:/-]{1,150}', name) or (role=='TEXT' and name=='off'):
            raise ValueError('Check the model name')
        prefix = 'PALEOSCOPE_'+role+'_'
        settings[prefix+'MODEL'] = name
        settings[prefix+'BASE_URL'] = PROVIDERS[provider]
        settings[prefix+'API_KEY'] = key
    return settings


class Connections:
    def __init__(self):
        self.lock = threading.Lock()
        self.sessions = {}
        self.pending = {}

    def prune(self):
        now = time.monotonic()
        for store in (self.sessions,self.pending):
            for token in [k for k,v in store.items() if v['until']<=now]:
                del store[token]

    def begin(self, port):
        ticket, state, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip('=')
        with self.lock:
            self.prune()
            self.pending[ticket] = dict(state=state,verifier=verifier,until=time.monotonic()+600)
        query = urlencode(dict(callback_url=f'http://localhost:{port}/ai/return/{state}',
                               code_challenge=challenge,code_challenge_method='S256'))
        return dict(ticket=ticket,url='https://openrouter.ai/auth?'+query)

    def callback(self, state, code):
        with self.lock:
            self.prune()
            for item in self.pending.values():
                if item['state']==state and 'code' not in item and code and len(code)<=2048:
                    item['code'] = code
                    return True
        return False

    def finish(self, ticket):
        with self.lock:
            self.prune()
            if not isinstance(ticket,str) or ticket not in self.pending:
                raise ValueError('Sign-in expired. Start again.')
            item = self.pending[ticket]
            if 'code' not in item:
                return None
            del self.pending[ticket]
        key = exchange(item['code'],item['verifier'])
        return self.save('openrouter',profile(dict(provider='openrouter'),key))

    def connect(self, data):
        if data.get('provider')=='server':
            r.model_summary(check=True)
            return self.save('server',None)
        settings = profile(data,data.get('key'))
        verify(data['provider'],data['key'])
        return self.save(data['provider'],settings)

    def save(self, provider, settings):
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.prune()
            self.sessions[token] = dict(until=time.monotonic()+28800,settings=settings,provider=provider)
        return dict(session=token,provider=provider)

    @contextmanager
    def use(self, token):
        with self.lock:
            self.prune()
            if not isinstance(token,str) or token not in self.sessions:
                raise ValueError('Connect AI to continue.')
            entry = self.sessions[token]
        current = r.session_settings.set(entry['settings'])
        try:
            yield entry['provider']
        finally:
            r.session_settings.reset(current)

    def disconnect(self, token):
        if isinstance(token,str):
            with self.lock:
                self.sessions.pop(token,None)


connections = Connections()


def handle(workspace, data, port):
    action = data.get('action')
    token = data.get('session')
    if action=='authorize':
        return connections.begin(port)
    if action=='finish':
        return connections.finish(data.get('ticket')) or dict(waiting=True)
    if action=='connect':
        return connections.connect(data)
    if action=='disconnect':
        connections.disconnect(token)
        return {}
    if action=='connection':
        try:
            with connections.use(token) as provider:
                return dict(provider=provider)
        except ValueError:
            try:
                return dict(configured=r.model_summary(check=True))
            except ValueError:
                return {}
    if action=='status' and not token:
        return dict(phase='idle')
    if action=='survey':
        # Network discovery must not block status polling, cancellation or another selection.
        with connections.use(token):
            return workspace.survey(data.get('view'),data.get('offline',False))
    with connections.use(token), workspace.lock:
        if action=='discover':
            return workspace.discover(data.get('view'))
        if action=='preview':
            result=workspace.preview(data.get('targets'),topic=data.get('topic',''),offline=data.get('offline',False))
            workspace.owner=token
            return result
        if getattr(workspace,'owner',None)!=token:
            if action=='status':
                return dict(phase='idle')
            raise ValueError('Find papers in this session first.')
        if action=='status':
            return workspace.state()
        if action=='run':
            return workspace.start(data.get('id'))
        if action=='cancel':
            return workspace.cancel(data.get('id'))
        raise ValueError('Unknown research action')
