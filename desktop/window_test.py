"""Executar a janela real, só com dados temporários e um simulador do Ollama."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from pc_recommend import MODELS


class Ollama(BaseHTTPRequestHandler):
    def reply(self, **data):
        raw = json.dumps(data).encode()+b'\n'
        self.send_response(200)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path=='/api/version':
            return self.reply(version='0.40.26')
        assert self.path=='/api/tags'
        self.reply(models=[dict(name=name,size=MODELS[name]) for name in self.server.pulled])

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path=='/api/pull':
            assert request['model'] in MODELS and not self.server.pulled
            assert set(request)=={'model','stream'} and request['stream'] is True
            self.server.pulled.append(request['model'])
            return self.reply(status='success')
        assert request['model']==self.server.pulled[0]+':local'
        if self.path=='/api/show':
            self.reply(capabilities=['completion','tools','vision'],model_info={'qwen.context_length':16384})
            return
        assert self.path=='/api/chat'
        assert 'setembro de 2029' in request['messages'][-1]['content']
        self.reply(message=dict(content='A garantia da chaleira termina em setembro de 2029 [D1].'),done=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',11434),Ollama) as server:
        server.pulled=[]
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        folder=Path(tmp).resolve()
        env=dict(os.environ,XDG_DATA_HOME=str(folder),XDG_CONFIG_HOME=str(folder),LOCALAPPDATA=str(folder),
                 APPDATA=str(folder),ORCHARD_PYTHON=sys.executable)
        try:
            subprocess.run(['node',str(Path(__file__).with_name('uitest.cjs')),str(folder),*sys.argv[1:]],
                           check=True,env=env,timeout=125)
            assert len(server.pulled)==1
        finally:
            server.shutdown()
            worker.join()
