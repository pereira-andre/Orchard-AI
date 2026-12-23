"""Os testes normais da pesquisa não consultam serviços externos."""
import base64
import os
from pathlib import Path
import socket
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import websearch as ws
import operations


def hit(n, name="Belém"):
    return {"title": name, "snippet": f"Em Lisboa {n}", "url": f"https://site{n}.pt/"}


class Search(unittest.TestCase):
    def test_summary_requires_sources(self):
        rows=[hit(1),hit(2)]
        raw="Sem fonte.\nEm Lisboa 7 [1].\nEm Lisboa 2 [3].\nEm Lisboa 1 [1]."
        self.assertEqual(operations.checked_summary(raw,rows), "Em Lisboa 1 [1].")
        self.assertIn("não permitem",operations.checked_summary("INSUFICIENTE",rows))

    def setUp(self):
        self.cancel = threading.Event()
        self.proposal = ws.prepare_search("Torre de Belém")

    def test_preview_offline(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            for bad in (None, "", " ", "v" * 401, "a\x00b", "linha\ndois", "a\u202eb",
                        "token=abc1234", "https://root:secret@abc.pt/"):
                with self.assertRaises(ValueError):
                    ws.prepare_search(bad)
            self.assertEqual(ws.prepare_search("  Torre de Belém ")["query"], "Torre de Belém")
            self.assertIn(ws.BING, self.proposal["provider"])
            self.assertIn(ws.NAVER, self.proposal["provider"])
            for p in (dict(self.proposal, provider="Troca"), dict(self.proposal, callback="https://foo.pt")):
                with self.assertRaises(ValueError):
                    ws.search(p, self.cancel)
            self.cancel.set()
            with self.assertRaisesRegex(ValueError, "interrompida"):
                ws.search(self.proposal, self.cancel)

    def test_https_links(self):
        for bad in ["http://go.pt", "file:///etc/hosts", "javascript:void()", "//site.pt", "https://localhost",
                    "https://intranet.local", "https://127.0.0.1/x", "https://[::1]", "https://0x7f000001",
                    "https://abc.pt:3000", "https://u:pw@abc.pt", "https://foo.pt/p%0aevil", "https://[",
                    "https://u\\@site.pt/", "https://abc.pt/?api_key=abcdefgh", "https://www.bing.com/ck/a?u=a1x"]:
            self.assertEqual(ws._public_link(bad), "", bad)
        u = "https://www.museusemonumentos.pt/pt/?x=1&z=2#h"
        encoded = base64.urlsafe_b64encode(u.encode()).decode().rstrip("=")
        html = (f'<li class="b_algo"><h2><a href="https://www.bing.com/ck/a?!&amp;u=a1{encoded}">'
                'Torre de <strong>Bel&#233;m</strong></a></h2><div class="b_caption">'
                '<p>Monumento &amp; museu. <a>Ler mais</a></p></div></li>')
        self.assertEqual(ws._parse(ws.BING, html),
                         [dict(url=u, title="Torre de Belém", snippet="Monumento & museu.")])
        self.assertFalse(ws._parse(ws.BING, '<p>CAPTCHA</p><a href="https://web.pt/">Olá</a>'))

    def test_second_parser(self):
        anchor = '<a data-nlog-area="a.w.link" href="https://abc.pt"><span class="sds-comps-text-type-'
        html = (anchor + 'headline1">Torre de <mark>Belém</mark></span><span>새 창 열림</span></a>'
                + anchor + 'body1">Em Lisboa</span><span>새 창 열림</span></a>')
        self.assertEqual(ws._parse(ws.NAVER, html),
                         [dict(url="https://abc.pt",title="Torre de Belém",snippet="Em Lisboa")])

    def test_private_dns(self):
        for ip in ("127.0.0.1", "192.168.10.1", "169.254.169.254"):
            with patch("socket.getaddrinfo",return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,"",(ip,443))]), \
                 patch("socket.socket",side_effect=AssertionError):
                self.assertEqual(ws._fetch(ws.BING,"teste",self.cancel),[])

    def test_order_and_backup(self):
        with patch("websearch._fetch",return_value=[hit(n, "Torre de Belem") for n in range(10)]) as fetch:
            self.assertEqual(len(ws.search(self.proposal,self.cancel)),6)
            fetch.assert_called_once_with(ws.BING,"Torre de Belém",self.cancel)
        with patch("websearch._fetch",side_effect=[[hit(1,"Irrelevante")],[hit(2),hit(2),hit(3),hit(4)]]) as fetch:
            self.assertEqual(len(ws.search(self.proposal,self.cancel)),3)
            self.assertEqual(fetch.call_args_list[-1].args,(ws.NAVER,"Torre de Belém",self.cancel))
        with patch("websearch._fetch",return_value=[]):
            with self.assertRaisesRegex(ValueError,"Sem resultados"):
                ws.search(self.proposal,self.cancel)

    def test_cancel_before_backup(self):
        def stop(*args):
            self.cancel.set()
            return []
        with patch("websearch._fetch",side_effect=stop) as fetch:
            with self.assertRaises(ValueError):
                ws.search(self.proposal,self.cancel)
            self.assertEqual(fetch.call_count,1)

    @unittest.skipUnless(os.getenv("ORCHARD_TEST_WEB") == "1", "Só com autorização explícita de rede")
    def test_live(self):
        rows = ws.search(self.proposal,self.cancel)
        self.assertGreaterEqual(len(rows),3)
        self.assertTrue(any("belém" in r["title"].lower() for r in rows))


if __name__ == "__main__":
    unittest.main()
