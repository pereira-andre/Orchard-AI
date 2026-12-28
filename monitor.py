"""Verificação pontual de uma página pública. Sem cookies, proxy, JS ou saltos."""
import http.client
from html.parser import HTMLParser
import ipaddress
import json
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import time
from urllib.parse import quote, unquote, unquote_plus, urlsplit, urlunsplit

# O processo isolado de leitura não inclui a pasta da aplicação em sys.path.
if __name__ == '__main__' and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from orchard_language import tr

MAX_BYTES = 1024 * 1024
DEADLINE = 20
INVALID = ('Usa um endereço HTTPS público, sem credenciais, fragmentos ou portas alternativas.',
             'Use a public HTTPS URL without credentials, fragments or custom ports.')
DENIED = ('O destino não é um site público permitido.', 'This destination is not an allowed public website.')
FAILED = ('Não foi possível verificar a página. Confirma o endereço e a ligação.',
            'Could not check the page. Verify the URL and your connection.')
CANCELLED = ('Verificação interrompida.', 'Check interrupted.')
HOST_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
SECRET = re.compile(r'token|pass(word|wd)?|secret|signature|session|api[_-]?key|auth|^key$|^code$|^sig$', re.I)
# Prefixos de transição ou tradução que podem representar endereços não públicos.
EXCLUDED6 = tuple(ipaddress.ip_network(n) for n in ('64:ff9b::/96','64:ff9b:1::/48','2001::/32','2002::/16'))


def validate_url(url):
    # A pré-visualização é puramente local. Só resolver DNS após autorização.
    if not isinstance(url, str) or not 1 <= len(url) <= 2048 or any(
            c.isspace() or ord(c) < 32 or ord(c) == 127 or c in '#\\' for c in url):
        raise ValueError(tr(*INVALID))
    try:
        parts = urlsplit(url)
        host = parts.hostname or ''
        tld = host.rpartition('.')[2]
        if (parts.scheme != 'https' or not parts.netloc.isascii() or
                parts.netloc.lower() not in (host, host+':443') or len(host) > 253 or
                '.' not in host or not (tld.isalpha() or tld.startswith('xn--')) or
                any(not HOST_LABEL.fullmatch(v) for v in host.split('.')) or
                host.endswith(('.internal', '.local', '.localhost', '.home.arpa', '.onion', '.lan'))):
            raise ValueError
        if re.search(r'%(?![\da-fA-F]{2})', url) or any(
                ord(c) < 32 or ord(c) == 127 for c in unquote(url)):
            raise ValueError
        for item in re.split('[&;]', parts.query):
            if SECRET.search(unquote_plus(item.partition('=')[0])):
                raise ValueError
        path = quote(parts.path or '/', safe="/%:@!$&'()*+,;=-._~")
        query = quote(parts.query, safe="/%:@!$&'()*+,;=-._~?")
        safe = urlunsplit(('https', host, path, query, ''))
        if len(safe) > 2048:
            raise ValueError
        return safe
    except ValueError:
        raise ValueError(tr(*INVALID)) from None


def _resolve(host):
    addresses = []
    # O ponto final impede sufixos DNS do domínio local.
    for family, _, _, _, addr in socket.getaddrinfo(host+'.', 443, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(addr[0])
        if (family not in (socket.AF_INET, socket.AF_INET6) or addr[1] != 443 or
                not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified or
                ip.is_loopback or ip.is_link_local or (ip.version == 6 and
                (ip.ipv4_mapped or ip.is_site_local or ip.scope_id or any(ip in p for p in EXCLUDED6)))):
            raise ValueError(tr(*DENIED))
        if (family, addr) not in addresses:
            addresses.append((family, addr))
    if not addresses:
        raise ValueError(tr(*FAILED))
    return addresses


class _PublicConnection(http.client.HTTPSConnection):
    def connect(self):
        # Manter o nome para o SNI, Host e certificado. Ligar apenas ao IP já verificado.
        for family, addr in _resolve(self.host)[:3]:
            raw = socket.socket(family, socket.SOCK_STREAM)
            try:
                raw.settimeout(self.timeout)
                raw.connect(addr)
                self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
                return
            except ssl.SSLError:
                raw.close()
                raise
            except OSError:
                raw.close()
        raise ValueError(tr(*FAILED))


class _Text(HTMLParser):
    skip = {'head','style','script','noscript','iframe','svg','template','canvas','object'}
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = None

    def handle_starttag(self, tag, attrs):
        if not self.hidden and tag in self.skip:
            self.hidden = tag

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = None

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _extract(response):
    if 300 <= response.status < 400:
        raise ValueError(tr('O site redirecionou a consulta. Autoriza diretamente o endereço final.',
                            'The website redirected this request. Authorize the final URL directly.'))
    if response.status != 200:
        raise ValueError(tr(f'O site respondeu com HTTP {response.status}.', f'The website returned HTTP {response.status}.'))
    media = response.headers.get_content_type()
    if (media not in ('text/plain', 'text/html', 'application/xhtml+xml') or
            not response.headers.get('Content-Type') or response.headers.get('Content-Encoding','identity').lower() != 'identity'):
        raise ValueError(tr('O site não devolveu texto ou HTML simples.',
                            'The website did not return plain text or simple HTML.'))
    if response.length is not None and response.length > MAX_BYTES:
        raise ValueError(tr('Página demasiado grande. O limite é 1 MiB.', 'Page too large. The limit is 1 MiB.'))
    expected = response.length
    raw = response.read(MAX_BYTES+1)
    if len(raw) > MAX_BYTES:
        raise ValueError(tr('Página demasiado grande. O limite é 1 MiB.', 'Page too large. The limit is 1 MiB.'))
    if expected is not None and len(raw) != expected:
        raise ValueError(tr('Resposta incompleta do site.', 'Incomplete website response.'))
    charset = response.headers.get_content_charset() or 'utf-8'
    if charset not in ('utf-8','utf8','us-ascii','windows-1252','iso-8859-1'):
        raise ValueError(tr('Codificação de texto não suportada.', 'Unsupported text encoding.'))
    source = raw.decode(charset, errors='replace')
    if media != 'text/plain':
        parser = _Text()
        parser.feed(source)
        parser.close()
        source = ' '.join(parser.parts)
    text = ' '.join(source.split())
    if not text:
        raise ValueError(tr('A página não tem texto legível sem scripts.', 'The page has no readable text without scripts.'))
    return text


def _request(url):
    parts = urlsplit(validate_url(url))
    conn = _PublicConnection(parts.hostname, port=443, timeout=6, context=ssl.create_default_context())
    try:
        conn.request('GET', parts.path + ('?'+parts.query if parts.query else ''), headers={
            'User-Agent':'Orchard-AI/2.1 (public page monitor)', 'Accept-Encoding':'identity',
            'Accept':'text/html,text/plain,application/xhtml+xml', 'Connection':'close'})
        return _extract(conn.getresponse())
    finally:
        conn.close()


def fetch(url, cancel):
    # Isolar até a resolução de nomes para conseguir interromper servidores lentos.
    data = validate_url(url).encode('ascii')
    if cancel.is_set():
        raise ValueError(tr(*CANCELLED))
    until = time.monotonic() + DEADLINE
    with subprocess.Popen([sys.executable,'-I','-B',str(Path(__file__).resolve())],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, close_fds=True,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as child:
        try:
            while True:
                if cancel.is_set():
                    raise ValueError(tr(*CANCELLED))
                if time.monotonic() >= until:
                    raise ValueError(tr('O site não respondeu a tempo.', 'The website did not respond in time.'))
                try:
                    output, _ = child.communicate(data, timeout=0.15)
                    break
                except subprocess.TimeoutExpired:
                    data = None
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    if cancel.is_set():
        raise ValueError(tr(*CANCELLED))
    if child.returncode:
        raise ValueError(tr(*FAILED))
    result = json.loads(output)
    if 'error' in result:
        raise ValueError(result['error'])
    return result['text']


if __name__ == '__main__':
    try:
        answer = {'text': _request(sys.stdin.buffer.read(2049).decode('ascii'))}
    except (UnicodeError, json.JSONDecodeError):
        answer = {'error': tr(*FAILED)}
    except ValueError as exc:
        answer = {'error': str(exc)[:160]}
    except Exception:
        answer = {'error': tr(*FAILED)}
    print(json.dumps(answer, ensure_ascii=True))
