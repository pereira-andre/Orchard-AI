"""Respostas e resolução de nomes simuladas. Nenhum acesso à Internet."""
from email.message import Message
from pathlib import Path
import io
import socket
import ssl
import sys
import threading
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import monitor as m


def response(data, content='text/html', status=200):
    r = Mock(status=status, headers=Message(), length=len(data))
    r.headers['Content-Type'] = content
    r.read.return_value = data
    return r


class PublicMonitor(unittest.TestCase):
    def test_exact_destination(self):
        with patch.object(socket,'getaddrinfo',side_effect=AssertionError):
            self.assertEqual(m.validate_url('https://News.Example.org:443/última?q=A%20B'),
                             'https://news.example.org/%C3%BAltima?q=A%20B')
            for bad in [None, '', 'file:///a', 'http://example.org','https://user@example.org',
                        'https://user:pass@example.org','https://127.0.0.1','https://[::1]',
                        'https://localhost','https://lab.local','https://a.internal','https://a.test:8080',
                        'https://x.test/foo#tab','https://x.test\\a','https://x.test\n/url',
                        'https://x.test/?access_token=123', 'https://x.test/?%6Bey=X','https://x.test/%0D']:
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    m.validate_url(bad)

    def test_mixed_or_restricted_dns_never_connects(self):
        good = (socket.AF_INET,1,6,'',('1.1.1.1',443))
        for ip in ['0.0.0.0','10.1.2.3','127.0.0.1','169.254.169.254','192.168.1.1','224.1.2.3',
                   '::1','::ffff:127.0.0.1','64:ff9b::a00:1','fe80::1','fc00::a','ff02::1']:
            bad = (socket.AF_INET6 if ':' in ip else socket.AF_INET,1,6,'',(ip,443))
            with self.subTest(ip=ip), patch.object(socket,'getaddrinfo',return_value=[good,bad]), \
                    patch.object(socket,'socket',side_effect=AssertionError), self.assertRaises(ValueError):
                m._PublicConnection('example.org').connect()

    def test_pinned_transport(self):
        fake = Mock()
        context = ssl.create_default_context()
        with patch.object(socket,'getaddrinfo',return_value=[(socket.AF_INET,1,6,'',('1.1.1.1',443))]) as dns, \
                patch.object(socket,'socket',return_value=fake), patch.object(context,'wrap_socket') as wrap:
            conn = m._PublicConnection('example.org',context=context)
            conn.connect()
            dns.assert_called_once_with('example.org.',443,type=socket.SOCK_STREAM)
            fake.connect.assert_called_once_with(('1.1.1.1',443))
            wrap.assert_called_once_with(fake, server_hostname='example.org')
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            conn.close()

    def test_static_text_and_get(self):
        page = response(b'<head><title>fora</title></head><body><script>run()</script> Pre&ccedil;o <b>10</b></body>')
        with patch.object(m,'_PublicConnection') as cls:
            conn = cls.return_value
            conn.getresponse.return_value = page
            self.assertEqual(m._request('https://example.org/oferta?q=azul'),'Preço 10')
            self.assertEqual(conn.request.call_args.args, ('GET','/oferta?q=azul'))
            self.assertNotIn('Cookie',conn.request.call_args.kwargs['headers'])
            conn.close.assert_called_once()
        self.assertEqual(m._extract(response('Olá  mundo'.encode(),'text/plain')),'Olá mundo')

    def test_http_request_with_in_memory_tls_stream(self):
        # Exercita http.client e a leitura real dos cabeçalhos, com transporte simulado.
        stream=Mock()
        stream.makefile.return_value=io.BytesIO(
            b'HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=UTF-8\r\n'
            b'Connection: close\r\n\r\n<p>Aberto</p><script>nao enviar</script>')
        def connect(conn):
            conn.sock=stream
        with patch.object(m._PublicConnection,'connect',connect):
            self.assertEqual(m._request('https://example.org/agenda?ano=2027'),'Aberto')
        packet=stream.sendall.call_args.args[0]
        self.assertIn(b'GET /agenda?ano=2027 HTTP/1.1',packet)
        self.assertIn(b'Host: example.org',packet)
        self.assertNotIn(b'Authorization:',packet)
        self.assertNotIn(b'Cookie:',packet)

    def test_failures(self):
        partial = response(b'abc')
        partial.length=5
        for r in [response(b'foo',status=301), response(b'foo',status=403),
                  response(b'x'*(m.MAX_BYTES+1)), response(b'PDF','application/pdf'),
                  response(b'<script>abc</script>'),partial]:
            with self.assertRaises(ValueError):
                m._extract(r)
        cancel=threading.Event()
        cancel.set()
        with patch.object(m.subprocess,'Popen',side_effect=AssertionError), self.assertRaises(ValueError):
            m.fetch('https://example.org',cancel)

    def test_worker_deadline_and_interrupt(self):
        stop=threading.Event()
        with patch.object(m.subprocess,'Popen') as launch:
            child=launch.return_value.__enter__.return_value
            child.poll.return_value=None
            def waiting(*a,**kw):
                stop.set()
                raise m.subprocess.TimeoutExpired('worker',1)
            child.communicate.side_effect=waiting
            with self.assertRaisesRegex(ValueError,'interrompida'):
                m.fetch('https://example.org',stop)
            child.kill.assert_called_once()
            child.wait.assert_called_once()
            self.assertNotIn('example.org',str(launch.call_args))
