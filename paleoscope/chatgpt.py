"""ChatGPT plan access for the local open-source client. The browser holds the key to its local session."""
from hashlib import sha256
import json
from http.client import HTTPException
from pathlib import Path
import secrets
from tempfile import NamedTemporaryFile
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import uuid

from .atlas import BASE

REGISTRY = BASE/'local/ai/chatgpt/accounts.json'
AUTH = 'https://auth.openai.com'
API = 'https://api.openai.com/v1'
TOKEN = AUTH+'/api/accounts/oauth/token'
NEW = 'dynamic_agent_client'
registry_lock = threading.Lock()


class Error(RuntimeError):
    """Safe to display, even if an upstream error contains the request or credentials."""


def failure(data, status=None):
    error = data.get('error',data) if isinstance(data,dict) else {}
    code = error.get('code') if isinstance(error,dict) else error
    if code == 'invalid_grant':
        return Error('ChatGPT authorization expired. Disconnect and sign in again.')
    if code == 'subscription_sharing_usage_limit_exceeded' or status == 429:
        return Error('ChatGPT usage limit reached. Check usage in ChatGPT settings or try later.')
    if code == 'subscription_sharing_usage_unavailable':
        return Error('ChatGPT plan usage is unavailable. Try again later.')
    if status in (401,403):
        return Error('ChatGPT access denied. Disconnect and sign in again to check plan permissions.')
    return Error('ChatGPT request failed. Check your connection and ChatGPT plan, then retry.')


def read_stream(lines):
    chunks = []
    for line in lines:
        if not line.startswith(b'data:'):
            continue
        data = line[5:].strip()
        if data == b'[DONE]':
            break
        event = json.loads(data)
        kind = event.get('type')
        response = event.get('response') or {}
        if kind in ('error','response.failed','response.incomplete'):
            raise failure(response or event)
        if kind == 'response.output_text.delta':
            chunks.append(event['delta'])
        if kind == 'response.completed':
            text = ''.join(chunks) or ''.join(part['text'] for item in response.get('output',[])
                for part in item.get('content',[]) if part.get('type')=='output_text')
            if not text:
                raise Error('ChatGPT returned no readable result.')
            usage = response.get('usage') or {}
            return dict(model=response.get("model"),choices=[dict(message=dict(content=text))],usage=dict(
                prompt_tokens=usage.get('input_tokens'),completion_tokens=usage.get('output_tokens'),
                total_tokens=usage.get('total_tokens')))
    raise Error('ChatGPT stopped before the response was complete. Try again.')


def request(url, *, form=None, body=None, bearer=None):
    req = Request(url)
    if bearer:
        req.add_unredirected_header('Authorization','Bearer '+bearer)
    if form:
        req.data = urlencode(form).encode()
    if body:
        req.add_header('Content-Type','application/json')
        req.add_header('Accept','text/event-stream')
        req.data = json.dumps(body).encode()
    try:
        with urlopen(req,timeout=90 if body else 15) as res:
            if res.geturl()!=url:
                raise Error('Unexpected redirect from OpenAI.')
            if body:
                return read_stream(res)
            if not url.endswith('/revoke'):
                return json.load(res)
    except HTTPError as exc:
        try:
            data = json.loads(exc.read(65536))
        except (ValueError,OSError,HTTPException):
            data = {}
        raise failure(data,exc.code) from None
    except (OSError,HTTPException,ValueError,TypeError,KeyError,AttributeError):
        raise Error('Unable to read the OpenAI response. Try again.') from None


def registry():
    if REGISTRY.exists():
        return json.loads(REGISTRY.read_text())
    return dict(host=uuid.uuid4().urn, accounts={})


def write_private(path, content):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=path.parent,delete=False) as file:
        file.write(content)
    Path(file.name).replace(path)


def save(data):
    write_private(REGISTRY,json.dumps(data).encode())


def accounts():
    return [dict(id=k,label=v['label']) for k,v in registry()['accounts'].items()]


def authorize(item, port, challenge, account):
    try:
        import jwt.algorithms
        if not jwt.algorithms.has_crypto:
            raise ImportError
    except ImportError:
        raise ValueError('Install PyJWT[crypto] in the preview server environment to use ChatGPT.') from None
    with registry_lock:
        data = registry()
        if not REGISTRY.exists():
            save(data)
    if not isinstance(account,str) or (account and account not in data['accounts']):
        raise ValueError('Choose a saved ChatGPT account or add another.')
    item.update(account=account,nonce=secrets.token_urlsafe(32),redirect=f'http://127.0.0.1:{port}/auth/callback')
    query = dict(client_id=account or NEW,ext_agent_host_id=data['host'],response_type='code',
                 redirect_uri=item['redirect'],state=item['state'],nonce=item['nonce'],resource=API,
                 scope='openid profile email offline_access resource.invoke chatgpt.tokens.use.direct',
                 code_challenge=challenge,code_challenge_method='S256')
    if not account:
        query['agent_name_hint']='Paleoscope'
    return AUTH+'/api/accounts/authorize?'+urlencode(query)


def identity(token, client, nonce):
    import jwt
    try:
        kid = jwt.get_unverified_header(token)['kid']
        keys = jwt.PyJWKSet.from_dict(request(AUTH+'/.well-known/jwks.json'))
        claims = jwt.decode(token, keys[kid].key, algorithms=['RS256'], issuer=AUTH, audience=client,
                            options={'require':['exp','sub','iss','aud','nonce']})
        if claims['nonce']==nonce and claims['iss']==AUTH and isinstance(claims['sub'],str) and claims['sub']:
            return claims
    except (jwt.PyJWTError,ValueError,KeyError,TypeError):
        pass
    raise Error('Could not verify the OpenAI identity. Sign in again.')


def finish(item):
    client = item['client'] or item['account']
    if not client or client==NEW or (item['account'] and client!=item['account']):
        raise Error('ChatGPT registration was incomplete. Sign in again.')
    tokens = request(TOKEN,form=dict(grant_type='authorization_code',client_id=client,code=item['code'],
                     code_verifier=item['verifier'],redirect_uri=item['redirect'],resource=API))
    claims = identity(tokens.get('id_token',''),client,item['nonce'])
    session = Session(client,tokens)
    with registry_lock:
        data = registry()
        previous = data['accounts'].get(client)
        if previous and previous['sub']!=claims['sub']:
            raise Error('Choose the original ChatGPT account or add a new account.')
        data['accounts'][client]=dict(sub=claims['sub'],label=claims.get('email') or 'Account '+client[-6:])
        save(data)
    catalog = request(API+'/models',bearer=session.access())
    session.models = [m for m in catalog.get('models',[]) if m.get('visibility')=='list' and m.get('slug')
                      and 'text' in (m.get('input_modalities') or ['text'])]
    if not session.models:
        raise Error('No text models are available for this ChatGPT account.')
    return session


LIFETIME = 30*86400


def session_file(key):
    return REGISTRY.with_name(sha256(key.encode()).hexdigest()+'.session')


def resume(key):
    if not isinstance(key,str) or len(key)!=43 or not key.isascii():
        return
    path=session_file(key)
    if not path.is_file():
        return
    from cryptography.fernet import Fernet, InvalidToken
    try:
        data=json.loads(Fernet((key+'=').encode()).decrypt(path.read_bytes(),ttl=LIFETIME))
    except (InvalidToken,ValueError):
        return
    session=Session(data['client'],data['tokens'])
    session.expires=data['expires']
    session.models=data['models']
    session.key=key
    return session


class Session:
    def __init__(self, client, tokens):
        self.lock = threading.Lock()
        self.client = client
        self.key = None
        self.refresh = self.scope = ''
        self.update(tokens)

    def update(self, tokens):
        scope = tokens.get('scope',self.scope)
        if not {'resource.invoke','chatgpt.tokens.use.direct'} <= set(scope.split()):
            raise Error('ChatGPT plan permission is missing. Sign in and allow plan usage.')
        if (not tokens.get('access_token') or not tokens.get('refresh_token',self.refresh)
                or type(tokens.get('expires_in')) is not int or tokens['expires_in']<=0):
            raise Error('Incomplete ChatGPT credentials. Sign in again.')
        self.scope = scope
        self.token = tokens['access_token']
        self.refresh = tokens.get('refresh_token',self.refresh)
        self.expires_in = tokens['expires_in']
        self.expires = time.time()+self.expires_in
        if self.key:
            self.remember(self.key)

    def remember(self,key):
        from cryptography.fernet import Fernet
        if not self.key:
            for path in REGISTRY.parent.glob('*.session'):
                if len(path.stem)==64 and path.stat().st_mtime < time.time()-LIFETIME:
                    path.unlink(missing_ok=True)
        self.key=key
        tokens=dict(access_token=self.token,refresh_token=self.refresh,scope=self.scope,expires_in=self.expires_in)
        data=dict(client=self.client,models=self.models,tokens=tokens,expires=self.expires)
        write_private(session_file(key),Fernet((key+'=').encode()).encrypt(json.dumps(data).encode()))

    def access(self):
        with self.lock:
            if not self.token:
                raise Error('ChatGPT disconnected. Sign in again.')
            if self.expires < time.time()+60:
                self.update(request(TOKEN,form=dict(grant_type='refresh_token',client_id=self.client,
                                                     refresh_token=self.refresh,resource=API)))
            return self.token

    def forget(self):
        with self.lock:
            if self.key:session_file(self.key).unlink(missing_ok=True)
            refresh, self.token, self.refresh = self.refresh, '', ''
            return refresh

    def revoke(self,refresh):
        for delay in (0,1):
            time.sleep(delay)
            try:
                request(AUTH+'/api/accounts/oauth/revoke',form=dict(client_id=self.client,
                        token=refresh,token_type_hint='refresh_token'))
                return
            except Error:
                pass
        raise ValueError('Signed out locally. Confirm disconnection in ChatGPT settings.')

    def respond(self,model,payload):
        system,*turns = payload['messages']
        messages = []
        for turn in turns:
            content = turn['content']
            if isinstance(content,list):
                content = [dict(type='input_text',text=p['text']) if p['type']=='text' else
                           dict(type='input_image',image_url=p['image_url']['url']) for p in content]
            messages.append(dict(role=turn.get('role','user'),content=content))
        body = dict(model=model,store=False,stream=True,instructions=system['content'],
                    input=messages,
                    text=dict(format=dict(type='json_schema',**payload['response_format']['json_schema'])))
        return request(API+'/responses',bearer=self.access(),body=body)
