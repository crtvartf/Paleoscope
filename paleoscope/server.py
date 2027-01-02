"""Local Paleoscope preview server. Run with python3 atlas.py."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit, parse_qs

from . import core
from .atlas import BASE, DB, MEDIA, areas, attach_support, catalogue, database, library_page, open_queue


class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(BASE/'web'),**kwargs)

    def parse_request(self):
        if not super().parse_request():
            return False
        host=self.headers.get('Host','').lower()
        if host not in {h+suffix for h in ('127.0.0.1','localhost')
                        for suffix in ('',f':{self.server.server_port}')}:
            self.send_error(403)
            return False
        return True

    def list_directory(self,path):
        self.send_error(404)

    def send_head(self):
        path=Path(self.translate_path(self.path))
        root=BASE/'web'
        if not path.resolve().is_relative_to(root) or any(
                part.startswith('.') for part in path.relative_to(root).parts):
            return self.send_error(404)
        return super().send_head()

    def end_headers(self):
        # Revalidate local modules together after the preview is updated.
        self.send_header("Cache-Control", "no-cache")
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        player=getattr(self.server,'player',None) or "'none'"
        self.send_header('Content-Security-Policy',
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; "
            f"form-action 'none'; frame-src {player}; media-src 'self' blob:; "
            "img-src 'self' data: https://upload.wikimedia.org; "
            "connect-src 'self' https://tiles.maps.eox.at https://s3.amazonaws.com")
        super().end_headers()

    def log_request(self,*args,**kwargs):
        if not getattr(self,'path','').startswith(('/ai/return/','/auth/callback')):
            super().log_request(*args,**kwargs)

    def do_GET(self):
        url=urlsplit(self.path)
        if url.path.startswith('/ai/return/') or url.path=='/auth/callback':
            from .ai_connection import connections
            query=parse_qs(url.query)
            def value(key):
                values=query.get(key,[])
                return values[0] if len(values)==1 else ''
            if url.path=='/auth/callback':
                valid=connections.callback(value('state'),value('code'),'chatgpt',value('client_id'),'error' in query)
            else:
                valid=connections.callback(url.path.split('/')[-1],value('code'),error='error' in query)
            self.send_response(303)
            self.send_header('Location','/ai/received' if valid else '/ai/expired')
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            return
        if url.path in ('/ai/received','/ai/expired'):
            self.send_response(200)
            self.send_header('Content-Type','text/plain; charset=utf-8')
            self.end_headers()
            self.wfile.write(b'Return to Paleoscope to finish connecting. You can close this tab.'
                             if url.path=='/ai/received' else b'Sign-in expired. Return to Paleoscope and try again.')
            return
        if url.path=='/api/thumbnail':
            frame=parse_qs(url.query).get('frame',[''])[0]
            if (Path(frame).name!=frame or frame.startswith('.') or not frame.lower().endswith('.jpg')
                    or not (MEDIA/frame).resolve().is_relative_to(BASE/'web') or not (MEDIA/frame).is_file()):
                return self.send_error(404)
            try:
                from PIL import Image
                from io import BytesIO
                with Image.open(MEDIA/frame) as image:
                    image.thumbnail((460,320))
                    out=BytesIO()
                    image.convert('RGB').save(out,'JPEG',quality=78)
            except (ImportError,OSError):
                return self.send_error(404)
            self.send_response(200)
            self.send_header('Content-Type','image/jpeg')
            self.send_header('Content-Length',str(out.tell()))
            self.end_headers()
            self.wfile.write(out.getvalue())
            return
        if url.path=='/api/research-export':
            # Private layer: same custom-header guard as the other private endpoints, and the Host check above.
            if self.headers.get('X-Paleoscope')!='research':
                return self.send_error(403)
            from . import dataset
            return self.send_json(dataset.export_local())
        if url.path not in ('/api/atlas','/api/library','/api/video-search','/api/doggerland'):
            return super().do_GET()
        params=dict((k,v[0]) for k,v in parse_qs(url.query).items())
        query=params.get('q','').strip()
        with open_queue(DB) as db:
            core.attach(db,DB)
            if url.path=='/api/doggerland':
                payload=core.doggerland(db)
            elif url.path=='/api/library':
                page=params.get('page','1')
                if not page.isdecimal() or len(page)>9 or int(page)<1:
                    return self.send_error(400,'Invalid page')
                from . import dataset
                site,kind=params.get('site',''),params.get('kind','References')
                payload=library_page(db,site,kind,query,int(page))
                images=db.execute("select url from library where site=? and kind='Images'",(site,))
                dataset.extra_library(payload,site,kind,query,int(page),dataset.load(local=True),
                                      existing=(dict(url=url) for url, in images))
            elif url.path=='/api/video-search':
                payload=[r[0] for r in db.execute(
                    '''select distinct site from library where (kind='Videos' or (frame!='' and url like 'https://www.youtube.com/%'))
                       and instr(lower(label||' '||credit||' '||url||' '||notes),lower(?))''',(query,))]
            else:
                payload=dict(sites=catalogue(db))
                attach_support(db,payload['sites'])
                from . import dataset, eras
                dataset.attach(payload['sites'],dataset.load(local=True))
                eras.align_sites(payload['sites'])
                payload['events']=dataset.load_events(local=True)
                payload['areas']=areas()
        self.send_json(payload)

    def send_json(self,payload,status=200):
        data=json.dumps(payload,separators=(',',':')).encode()
        self.send_response(status)
        if self.path=='/api/doggerland' and 'gzip' in self.headers.get('Accept-Encoding','').split(', '):
            import gzip
            data=gzip.compress(data,compresslevel=5)
            self.send_header('Content-Encoding','gzip')
            self.send_header('Vary','Accept-Encoding')
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        video=self.path=='/api/video'
        if not video and self.path!='/api/research':
            return self.send_error(404)
        if (self.headers.get('Origin')!='http://'+self.headers['Host'] or
                self.headers.get('X-Paleoscope')!=('video' if video else 'research') or
                self.headers.get_content_type()!='application/json' or
                self.headers.get('Transfer-Encoding')):
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length',0))
            # Area previews contain a list of site names or opaque lead IDs.
            if not 0<size<=(12288 if video else 131072):return self.send_error(413)
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):raise ValueError('Expected an object')
            if video:
                from .video_study import handle
                payload=handle(data)
                if data.get('action')=='open':payload['player']=getattr(self.server,'player','')
                return self.send_json(payload)
            from .workspace import workspace
            action=data.get('action')
            if action=='coverage':payload={'report':workspace.coverage(data.get('site'))}
            elif action=='area':payload=workspace.area(data.get('lat'),data.get('lon'),data.get('radius'))
            else:
                from .ai_connection import handle
                payload=handle(workspace,data,self.server.server_port)
        except (json.JSONDecodeError,UnicodeError):
            return self.send_json(dict(error='Invalid JSON'),400)
        except ValueError as exc:
            return self.send_json(dict(error=str(exc)),400)
        except (sqlite3.Error,OSError):
            return self.send_json(dict(error='Local research storage is unavailable'),503)
        self.send_json(payload)


def port(argv, env):
    """The local port: --port N, else the PORT environment variable, else 8765."""
    import argparse
    parser=argparse.ArgumentParser(prog='atlas.py', description='Serve the Paleoscope atlas on 127.0.0.1.')
    parser.add_argument('--port', help='port to listen on (default: $PORT or 8765)')
    value=parser.parse_args(argv).port or env.get('PORT') or '8765'
    if not value.isdigit() or not 0<int(value)<65536:
        parser.error(f'port must be a number from 1 to 65535, not {value!r}')
    return int(value)


def main(argv=None):
    import os, sys
    chosen=port(sys.argv[1:] if argv is None else argv, os.environ)
    database().close()
    print(f'Paleoscope at http://127.0.0.1:{chosen}', flush=True)
    from .video_study import player_server
    with ThreadingHTTPServer(('127.0.0.1',chosen),Handler) as server, player_server(server.server_port) as player:
        server.player=player
        server.serve_forever()


if __name__ == '__main__':
    main()
