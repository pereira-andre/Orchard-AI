"""Executar a janela real, só com dados temporários e um simulador do Ollama."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

MODEL = 'qwen3.5:4b'


class Ollama(BaseHTTPRequestHandler):
    def reply(self, **data):
        raw = json.dumps(data).encode()+b'\n'
        self.send_response(200)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        assert self.path=='/api/tags'
        self.reply(models=[dict(name=MODEL,size=2400000000)])

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert request['model']==MODEL+':local'
        if self.path=='/api/show':
            self.reply(capabilities=['completion','tools','vision'],model_info={'qwen.context_length':16384})
            return
        assert self.path=='/api/chat'
        assert 'setembro de 2029' in request['messages'][-1]['content']
        self.reply(message=dict(content='A garantia da chaleira termina em setembro de 2029 [D1].'),done=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',11434),Ollama) as server:
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        folder=Path(tmp).resolve()
        env=dict(os.environ,XDG_DATA_HOME=str(folder),XDG_CONFIG_HOME=str(folder),LOCALAPPDATA=str(folder),
                 APPDATA=str(folder),ORCHARD_PYTHON=sys.executable)
        try:
            subprocess.run(['node',str(Path(__file__).with_name('uitest.cjs')),str(folder),*sys.argv[1:]],
                           check=True,env=env,timeout=125)
        finally:
            server.shutdown()
            worker.join()
