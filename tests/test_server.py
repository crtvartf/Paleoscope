"""Local preview boundaries, tested on an ephemeral loopback port."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import threading
import unittest

from paleoscope.server import Handler


class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.port=server.server_port
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()

    def request(self,path,method='GET',host='127.0.0.1'):
        conn=HTTPConnection('127.0.0.1',self.port,timeout=3)
        self.addCleanup(conn.close)
        conn.request(method,path,headers={'Host':f'{host}:{self.port}'})
        response=conn.getresponse()
        response.read()
        return response

    def test_local_preview(self):
        page=self.request('/',host='localhost')
        self.assertEqual(page.status,200)
        self.assertEqual(page.getheader('Referrer-Policy'),'no-referrer')
        self.assertIn("frame-ancestors 'none'",page.getheader('Content-Security-Policy',''))
        self.assertEqual(self.request('/assets/').status,404)
        self.assertEqual(self.request('/.env').status,404)
        self.assertEqual(self.request('/assets/relief.jpg','HEAD').status,200)

    def test_host(self):
        for method in ('GET','HEAD'):
            self.assertEqual(self.request('/',method,'other.invalid').status,403)
