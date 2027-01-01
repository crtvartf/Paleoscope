"""Loopback research sessions. Manual provider keys stay in server memory."""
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

from . import chatgpt, research as r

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


def chat_settings(session, slug=None):
    model = next((m for m in session.models if slug is None or m['slug']==slug), None)
    if not model:
        raise ValueError('Choose a model available to this ChatGPT account.')
    vision = 'image' in (model.get('input_modalities') or ['text','image'])
    return dict(chatgpt=session,PALEOSCOPE_TEXT_MODEL=model['slug'],PALEOSCOPE_TEXT_BASE_URL=chatgpt.API,
                PALEOSCOPE_VISION_MODEL=model['slug'] if vision else 'off',PALEOSCOPE_VISION_BASE_URL=chatgpt.API)


def details(provider, settings):
    if provider!='chatgpt':
        return dict(provider=provider)
    models = [dict(id=m['slug'],label=m.get('display_name') or m['slug']) for m in settings['chatgpt'].models]
    return dict(provider=provider,models=models,selected=settings['PALEOSCOPE_TEXT_MODEL'])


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

    def begin(self, port, provider='openrouter', account=''):
        if provider not in ('chatgpt','openrouter'):
            raise ValueError('Choose a sign-in provider')
        ticket, state, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip('=')
        item = dict(provider=provider,state=state,verifier=verifier,until=time.monotonic()+600)
        if provider=='chatgpt':
            url = chatgpt.authorize(item,port,challenge,account)
        else:
            query = urlencode(dict(callback_url=f'http://localhost:{port}/ai/return/{state}',
                                   code_challenge=challenge,code_challenge_method='S256'))
            url = 'https://openrouter.ai/auth?'+query
        with self.lock:
            self.prune()
            self.pending[ticket] = item
        return dict(ticket=ticket,url=url)

    def callback(self, state, code, provider='openrouter', client='', error=''):
        with self.lock:
            self.prune()
            for item in self.pending.values():
                if item['provider']!=provider or item['state']!=state or 'code' in item:
                    continue
                if error or not code or len(code)>4096 or len(client)>512:
                    item['code']=''
                    return False
                item.update(code=code,client=client)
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
        if not item['code']:
            raise ValueError('Sign-in was cancelled or incomplete. Try again.')
        if item['provider']=='chatgpt':
            try:
                session = chatgpt.finish(item)
            except chatgpt.Error as exc:
                raise ValueError(str(exc)) from None
            return self.save('chatgpt',chat_settings(session))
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
        if provider=='chatgpt':
            settings['chatgpt'].remember(token)
        with self.lock:
            self.prune()
            self.sessions[token] = dict(until=time.monotonic()+28800,settings=settings,provider=provider)
        return dict(session=token,**details(provider,settings))

    def lookup(self,token):
        if not isinstance(token,str):return
        if token not in self.sessions:
            session=chatgpt.resume(token)
            if not session:return
            self.sessions[token]=dict(until=time.monotonic()+28800,settings=chat_settings(session),provider='chatgpt')
        return self.sessions[token]

    @contextmanager
    def use(self, token):
        with self.lock:
            self.prune()
            entry = self.lookup(token)
            if not entry:raise ValueError('Connect AI to continue.')
        current = r.session_settings.set(entry['settings'])
        try:
            yield entry['provider']
        finally:
            r.session_settings.reset(current)

    def disconnect(self, token):
        if isinstance(token,str):
            with self.lock:
                entry = self.lookup(token)
                self.sessions.pop(token,None)
                if not entry or entry['provider']!='chatgpt':return
                session=entry['settings']['chatgpt']
                refresh=session.forget()
            session.revoke(refresh)


connections = Connections()


def handle(workspace, data, port):
    action = data.get('action')
    token = data.get('session')
    if action=='authorize':
        return connections.begin(port,data.get('provider','openrouter'),data.get('account',''))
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
                return details(provider,r.session_settings.get())
        except ValueError:
            result = {}
            if accounts:=chatgpt.accounts():
                result['accounts']=accounts
            try:
                result['configured']=r.model_summary(check=True)
            except ValueError:
                pass
            return result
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
            settings = r.session_settings.get()
            if settings and 'chatgpt' in settings and data.get('model'):
                if workspace.job['phase'] in ('searching','running','stopping'):
                    raise ValueError('A batch is already active')
                settings.update(chat_settings(settings['chatgpt'],data['model']))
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
            return workspace.start(data.get('id'),data.get('indices',[]))
        if action=='cancel':
            return workspace.cancel(data.get('id'))
        raise ValueError('Unknown research action')
