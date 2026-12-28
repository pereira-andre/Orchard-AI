"""Pesquisa pública após autorização. Só consulta os motores identificados no diálogo."""
import base64
import http.client
from html.parser import HTMLParser
import ipaddress
import queue
import re
from orchard_language import english, tr
import socket
import ssl
import threading
import time
import unicodedata
from urllib.parse import parse_qs, quote_plus, unquote, urlsplit

BING = "www.bing.com"
NAVER = "search.naver.com"
def provider():
    return tr("Bing (www.bing.com) · Se necessário, Naver (search.naver.com)", 'Bing (www.bing.com) · Naver (search.naver.com) if needed')
MAX_BYTES = 1_500_000
TIMEOUT = 8.0
HEADERS = {"User-Agent": "OrchardAI/1.1 (macOS, pt-PT)", "Accept": "text/html",
           "Accept-Language": "pt-PT,pt;q=0.9,en;q=0.7"}
CREDENTIAL = re.compile(
    r"(?i)\b(?:api[_-]?key|token|password|credential|secret|palavra.passe|senha)\s*[:=]\s*\S+"
    r"|-----BEGIN [^-]*PRIVATE KEY|\b(?:sk-[\w-]{20,}|gh[pousr]_[\w-]{25,}|AKIA[A-Z\d]{16})"
    r"|https?://[^/\s]+:[^/\s]+@|\bBearer\s+[\w.-]{10,}"
)
LOCAL = (".local", ".lan", ".internal", ".invalid", ".example", ".localhost", ".test",
         ".home.arpa", ".localdomain", ".onion", ".arpa")


def _hidden(ch):
    return unicodedata.category(ch) in {"Cf", "Cc", "Cs", "Zl", "Zp"}


def prepare_search(query: str) -> dict:
    """Não estabelece ligações. A cadeia devolvida é exatamente a que será pesquisada."""
    if not isinstance(query, str) or not query.strip() or len(query) > 400:
        raise ValueError(tr("Escreve uma pesquisa de 1 a 400 caracteres.", 'Enter a search query of 1 to 400 characters.'))
    if any(_hidden(c) for c in query):
        raise ValueError(tr("A pesquisa deve ocupar uma linha, sem caracteres de controlo.", 'Use a single line without control characters.'))
    if CREDENTIAL.search(query):
        raise ValueError(tr("A pesquisa parece conter credenciais. Remove-as antes de continuar.", 'The search may contain credentials. Remove them before continuing.'))
    return {"query": query.strip(), "provider": provider()}


def _public_link(url):
    """Descodifica localmente os links do Bing. Nunca contacta os destinos."""
    try:
        if not url or len(url) > 5000 or any(c.isspace() or _hidden(c) for c in url):
            return ""
        p = urlsplit(url)
        if p.hostname == BING and p.path == "/ck/a":
            code = parse_qs(p.query, max_num_fields=50).get("u", [""])[0]
            if not code.startswith("a1"):
                return ""
            code = code[2:]
            url = base64.b64decode(code + "=" * (-len(code) % 4), altchars=b"-_", validate=True).decode()
            p = urlsplit(url)
        host = p.hostname or ""
        if (p.scheme != "https" or p.username is not None or p.password is not None
                or p.port not in (443, None) or host.endswith(LOCAL)
                or host in {BING, NAVER} or len(url) > 2000 or len(host) > 253
                or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host)
                or any(c in '\\<>"' or c.isspace() or _hidden(c) for c in url)
                or any(_hidden(c) for c in unquote(url)) or CREDENTIAL.search(unquote(url))):
            return ""
        return url
    except (ValueError, UnicodeError):
        return ""


def _text(s, n):
    t = " ".join("".join(c if not _hidden(c) else " " for c in s).split())
    return t[:n-1].rstrip() + "…" if len(t) > n else t


class _Results(HTMLParser):
    """Lê apenas títulos e excertos dos resultados orgânicos, sem executar scripts."""
    def __init__(self, host):
        super().__init__()
        self.bing = host == BING
        self.results = {}
        self.active = self.heading = False
        self.link = self.field = ""
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("li", "h2", "a", "p", "span"):
            return
        attrs = dict(attrs)
        if self.bing:
            if tag == "li":
                self.active = "b_algo" in (attrs.get("class") or "").split()
                self.heading = False
                self.link = self.field = ""
            if not self.active:
                return
            if tag == "h2":
                self.heading = True
            if tag == "a" and self.heading:
                self.link = _public_link(attrs.get("href"))
                self.field, self.parts = "title", []
            if tag == "p" and self.link:
                self.field, self.parts = "snippet", []
        else:
            if tag == "a":
                self.link = self.field = ""
                if (attrs.get("data-nlog-area") or "").endswith(".w.link"):
                    self.link = _public_link(attrs.get("href"))
                    self.parts = []
            if tag == "span" and self.link and not self.field:
                cls = attrs.get("class") or ""
                if "sds-comps-text-type-headline" in cls:
                    self.field = "title"
                elif "sds-comps-text-type-body" in cls:
                    self.field = "snippet"

    def handle_data(self, data):
        if self.field and self.link:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "li" and self.bing:
            self.active = False
            self.link = self.field = ""
        if tag == "h2":
            self.heading = False
        if not self.field or not self.link:
            return
        if self.bing and tag != ("a" if self.field == "title" else "p"):
            return
        if not self.bing and tag != "a":
            return
        text = _text("".join(self.parts), 150 if self.field == "title" else 360)
        text = re.sub(r"(?:새 창 열림|Ler mais|Read more)\s*$", "", text).strip()
        if text:
            self.results.setdefault(self.link, {"url": self.link}).setdefault(self.field, text)
        self.field = ""


def _parse(host, html):
    parser = _Results(host)
    parser.feed(html)
    parser.close()
    return [v for v in parser.results.values() if v.get("title") and v.get("snippet")]


def _check(cancel):
    if cancel.is_set():
        raise ValueError(tr("Pesquisa interrompida.", 'Search canceled.'))


def _fetch(host, query, cancel):
    """O prazo inclui a resolução DNS. Não usa proxies, cookies ou redirecionamentos."""
    _check(cancel)
    if host not in (BING, NAVER):
        raise ValueError(tr("Motor de pesquisa desconhecido.", 'Unknown search engine.'))
    deadline = time.monotonic() + TIMEOUT
    stop = threading.Event()
    result = queue.Queue()
    path = ("/search?q=" + quote_plus(query) + tr("&setlang=pt-PT&cc=PT","&setlang=en-US") if host == BING
            else "/search.naver?query=" + quote_plus(query))

    def remaining():
        _check(cancel)
        left = deadline - time.monotonic()
        if left <= 0 or stop.is_set():
            raise TimeoutError()
        return left

    def request():
        connection = None
        try:
            # Fixa o endereço da ligação depois de verificar que é público.
            infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            context = ssl.create_default_context()
            for fam, kind, proto, _, addr in infos:
                ip = ipaddress.ip_address(addr[0])
                if not ip.is_global or ip.is_multicast or ip.is_reserved:
                    continue
                try:
                    with socket.socket(fam, kind, proto) as raw:
                        raw.settimeout(min(3, remaining()))
                        raw.connect(addr)
                        raw.settimeout(remaining())
                        secured = context.wrap_socket(raw, server_hostname=host)
                    break
                except ssl.SSLError:
                    raise
                except OSError:
                    continue
            else:
                raise OSError()
            connection = http.client.HTTPSConnection(host, context=context)
            connection.sock = secured
            secured.settimeout(remaining())
            headers=HEADERS if not english() else {**HEADERS, "Accept-Language":"en-US,en;q=0.9", "User-Agent":"OrchardAI/3.4 (en)"}
            connection.request("GET", path, headers=headers)
            with connection.getresponse() as r:
                if r.status != 200 or r.getheader("Content-Encoding","identity") != "identity":
                    raise ValueError(tr("O serviço não disponibilizou resultados.", 'The service returned no results.'))
                if r.length is not None and r.length > MAX_BYTES:
                    raise ValueError(tr("Resposta demasiado grande.", 'Response too large.'))
                buf = bytearray()
                while len(buf) <= MAX_BYTES:
                    remaining()
                    chunk = r.read1(min(65536, MAX_BYTES + 1 - len(buf)))
                    if not chunk:
                        break
                    buf.extend(chunk)
                if len(buf) > MAX_BYTES:
                    raise ValueError(tr("Resposta demasiado grande.", 'Response too large.'))
            result.put(bytes(buf).decode("utf-8", "replace"))
        except (OSError, ValueError, http.client.HTTPException):
            result.put(None)
        finally:
            if connection:
                connection.close()

    threading.Thread(target=request, daemon=True).start()
    try:
        while True:
            try:
                html = result.get(timeout=min(.12, remaining()))
                _check(cancel)
                if html is None:
                    return []
                return _parse(host, html)
            except queue.Empty:
                continue
    except TimeoutError:
        return []
    finally:
        stop.set()


def _words(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    return set(re.findall(r"[^\W_]+", "".join(c for c in folded if not unicodedata.combining(c))))


def _rank(query, rows):
    """Valoriza correspondências no título e domínios em português de Portugal."""
    stop = set("a e o ou de dos das os as que em na no da do por para com um uma se ao nos nas qual quais como quando quem onde sobre pesquisar procura pesquisa encontra internet web mais noticias site pt https www com the in on to is for of at".split())
    terms = _words(query) - stop or _words(query)
    found = {}
    for i, row in enumerate(rows):
        url = row["url"]
        if url in found:
            continue
        heading = _words(row["title"])
        detail = _words(row["snippet"]) | _words(unquote(urlsplit(url).path)) | _words(urlsplit(url).hostname or "")
        coverage = len(terms & (heading | detail)) / max(1, len(terms))
        if terms and not coverage:
            continue
        pt = bool(re.search(r"^https://(?:pt\.|[^/]+\.pt/|[^/]+/pt(?:-pt)?/)", url, re.I))
        score = 8 * coverage + len(terms & heading) / max(1,len(terms)) + (pt and not english()) * .7 + .25 / (i + 1)
        found[url] = (score, coverage, row)
    order = sorted(found.values(), key=lambda item: item[0], reverse=True)
    return [x[2] for x in order], sum(x[1] >= .66 for x in order)


def search(proposal: dict, cancel: threading.Event) -> list:
    """Só invocar após a confirmação explícita da proposta no Orchard AI."""
    if not isinstance(proposal, dict) or prepare_search(proposal.get("query")) != proposal:
        raise ValueError(tr("Revê a pesquisa antes de continuar.", 'Review the search query before continuing.'))
    query = proposal["query"]
    _check(cancel)
    items = _fetch(BING, query, cancel)
    _check(cancel)
    ranked, relevant = _rank(query, items)
    if relevant < 3:
        items.extend(_fetch(NAVER, query, cancel))
        ranked, relevant = _rank(query, items)
    _check(cancel)
    if not ranked:
        raise ValueError(tr("Sem resultados relevantes. Verifica a ligação ou experimenta termos mais específicos.", 'No relevant results. Check the connection or try more specific terms.'))
    selected, counts = [], {}
    for row in ranked:
        host = urlsplit(row["url"]).hostname
        if counts.get(host, 0) >= 2:
            continue
        selected.append(row)
        counts[host] = counts.get(host, 0) + 1
        if len(selected) == 6:
            break
    if len(selected) < 3:
        selected += [r for r in ranked if r not in selected][:3-len(selected)]
    return selected
