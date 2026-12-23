"""Confirma o formato e o destino de um envio opcional sem contactar fluxos existentes."""
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import service

class TestN8n(unittest.TestCase):
    def test_destinations(self):
        for path in ('/rest/workflows','https://example.net','/webhook/..','/webhook/path?ref=2'):
            with self.assertRaises(ValueError):
                service.check_hook(path)

    def test_post(self):
        result = []
        class Echo(BaseHTTPRequestHandler):
            def log_message(self,*a):
                pass
            def do_POST(self):
                result.append((self.path,json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
                self.send_response(200)
                self.end_headers()
        with HTTPServer(('127.0.0.1',0), Echo) as server:
            conn = http.client.HTTPConnection
            def isolated(host,port,**opt):
                self.assertEqual((host,port),('127.0.0.1',5678))
                return conn(host,server.server_port,**opt)
            thread = threading.Thread(target=server.handle_request,daemon=True)
            server.timeout = 3
            thread.start()
            with patch('service.http.client.HTTPConnection',isolated):
                self.assertTrue(service.post_local('/webhook-test/orchard',{'text':'Olá, maçã.'}))
            thread.join(4)
            self.assertEqual(result,[('/webhook-test/orchard',{'text':'Olá, maçã.'})])

