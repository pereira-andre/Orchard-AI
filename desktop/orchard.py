"""Orchard AI para Windows e Linux. Sessão privada, limitada ao loopback IPv4."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import runpy
import secrets
import sys
import threading
import time
import webbrowser

ROOT = Path(sys._MEIPASS) if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
if not getattr(sys,'frozen',False):
    sys.path.insert(0,str(ROOT))

import backend

TYPES = {'.css':'text/css', '.svg':'image/svg+xml', '.js':'text/javascript'}
MAX_UPLOAD = 28 * 1024**2
IDLE = 120


def data_folder():
    if os.name == 'nt':
        root = Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData/Local')
        return root/'Orchard AI'
    root = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')
    return (root if root.is_absolute() else Path.home()/'.local/share')/'orchard-ai'


@contextmanager
def session(base):
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    if base.is_symlink() or not base.is_dir():
        raise ValueError('Pasta de dados inválida.')
    lock = base / '.session'
    if lock.is_symlink():
        raise ValueError('Ficheiro de sessão inválido.')
    with lock.open('a+b') as handle:
        try:
            if os.name == 'nt':
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(),fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError('Já existe uma sessão do Orchard. Fecha-a antes de voltar a abrir.') from None
        yield


def assets(root):
    # Tabela estática. Nenhum caminho enviado pelo browser é aberto no disco.
    ui = root/'ui'
    resources = {}
    for p in [*ui.iterdir(),root/'desktop/bridge.js',root/'desktop/desktop.css']:
        if p.suffix in TYPES and not p.is_symlink() and p.is_file():
            resources['/'+p.name] = (TYPES[p.suffix],p.read_bytes())
    for name in ('/bridge.js','/desktop.css','/app.js'):
        if name not in resources:
            raise FileNotFoundError(name)
    html = (ui/'index.html').read_text(encoding='utf-8')
    html = html.replace("default-src 'none';", "default-src 'none'; connect-src 'self';",1)
    html = html.replace('<script defer', '<link rel="stylesheet" href="desktop.css">\n  '
                        '<script defer src="bridge.js"></script>\n  <script defer',1)
    resources['/'] = ('text/html',html.encode())
    return resources


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(35)

    def reply(self,code,content=b'',mime='text/plain'):
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"frame-ancestors 'none'; object-src 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Permissions-Policy','microphone=(), camera=(), geolocation=()')
        self.end_headers()
        if content:
            self.wfile.write(content)

    def do_GET(self):
        if self.headers.get('Host') != self.server.host:
            return self.reply(403)
        if self.path not in self.server.assets:
            return self.reply(404)
        mime,data = self.server.assets[self.path]
        self.reply(200,data,mime)

    def do_POST(self):
        s = self.server
        if (self.headers.get('Host') != s.host or self.headers.get('Origin') != s.origin
                or not secrets.compare_digest(self.headers.get('Authorization','').encode(),
                                              ('Bearer '+s.token).encode())):
            return self.reply(403)
        if self.headers.get_content_type() != 'application/json' or self.headers.get('Transfer-Encoding'):
            return self.reply(415)
        if self.path not in ('/rpc','/events','/quit'):
            return self.reply(404)
        try:
            length = int(self.headers.get('Content-Length',''))
            if not 0 < length <= MAX_UPLOAD:
                return self.reply(413)
            d = json.loads(self.rfile.read(length).decode('utf-8'))
            if not isinstance(d,dict):
                return self.reply(400)
        except (ValueError,RecursionError):
            return self.reply(400)
        s.touched = time.monotonic()
        if self.path == '/quit':
            self.reply(200,b'{}','application/json')
            s.close_app()
        elif self.path == '/rpc':
            if not (isinstance(d.get('id'),str) and 0 < len(d['id']) <= 128 and isinstance(d.get('action'),str)):
                return self.reply(400)
            client = d['id'].partition(':')[0]+':'
            if not re.fullmatch(r'[a-zA-Z0-9-]{1,60}:',client):
                return self.reply(400)
            if d['action']=='init':
                with s.mutex:
                    if s.client and s.client != client:
                        s.events.put(None)
                        s.events = queue.Queue()
                    s.client = client
            if client != s.client:
                return self.reply(403)
            if s.app.inbox.qsize() > 128:
                return self.reply(429)
            s.app.inbox.put(('request',d))
            self.reply(202)
        else:
            client = d.get('client')
            with s.mutex:
                if not client or s.client and client != s.client:
                    # Um novo separador pode iniciar a espera antes de enviar init.
                    return self.reply(409)
                events = s.events
            batch = []
            try:
                item = events.get(timeout=12)
                if item is not None:
                    batch.append(item)
                while len(batch)<128:
                    item = events.get_nowait()
                    if item is not None:
                        batch.append(item)
            except queue.Empty:
                pass
            self.reply(200,json.dumps(batch,allow_nan=False).encode(),'application/json')


class Server(ThreadingHTTPServer):
    allow_reuse_address = False
    def __init__(self, base):
        self.client = None
        self.mutex = threading.Lock()
        self.events = queue.Queue()
        self.closing = threading.Event()
        self.touched = time.monotonic()
        self.token = secrets.token_urlsafe(36)
        self.assets = assets(ROOT)
        super().__init__(('127.0.0.1',0),Handler)
        self.host = '127.0.0.1:'+str(self.server_port)
        self.origin = 'http://'+self.host
        try:
            self.app = backend.Desktop(base,lambda **message:self.events.put(message))
        except BaseException:
            self.server_close()
            raise

    def close_app(self):
        if not self.closing.is_set():
            self.closing.set()
            self.app.inbox.put(('quit',))

    def service_actions(self):
        if time.monotonic() - self.touched > IDLE:
            self.close_app()


def serve(base, open_page):
    with session(base), Server(base) as server:
        web = threading.Thread(target=server.serve_forever,daemon=True)
        web.start()
        try:
            open_page(server.origin+'/#'+server.token)
            server.app.process_inbox()
        finally:
            server.shutdown()
            web.join()


def launch(url):
    print('Orchard AI 2.2.1 | Mantém esta janela aberta. Usa Sair ou Ctrl+C para terminar.',flush=True)
    if not webbrowser.open(url,new=1):
        print('Abre esta ligação privada no navegador deste computador. Não a partilhes.',flush=True)
        print(url,flush=True)


def main():
    os.umask(0o077)
    if getattr(sys,'frozen',False):
        import certifi
        os.environ.setdefault('SSL_CERT_FILE',certifi.where())
    try:
        # monitor.fetch usa o próprio executável com os argumentos de Python
        # isolado. No pacote só é permitido iniciar este módulo fixo.
        import monitor
        if getattr(sys,'frozen',False) and sys.argv[1:] == ['-I','-B',str(Path(monitor.__file__).resolve())]:
            runpy.run_module('monitor', run_name='__main__')
        elif sys.argv[1:] == ['--self-test']:
            from selftest import run
            run(sys.modules[__name__])
        else:
            serve(data_folder(), launch)
    except KeyboardInterrupt:
        return
    except Exception as exc:
        print('Não foi possível iniciar o Orchard.',exc,file=sys.stderr,flush=True)
        if sys.stdin.isatty():
            input('Carrega em Enter para fechar.')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
