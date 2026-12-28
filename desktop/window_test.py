"""Executar a janela real, só com dados temporários e um simulador do Ollama."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pc_recommend import MODELS


EXTRA = 'gemma3:1b'


class Ollama(BaseHTTPRequestHandler):
    def reply(self, **data):
        self.records(data)

    def records(self, *rows):
        raw = b''.join(json.dumps(row).encode()+b'\n' for row in rows)
        self.send_response(200)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path=='/api/version':
            return self.reply(version='0.40.26')
        if self.path=='/api/ps':
            if self.server.measuring:
                self.server.measuring = False
                return self.reply(models=[dict(model=name,size=3*1024**3) for name in self.server.pulled])
            return self.reply(models=[self.server.resident] if self.server.resident else [])
        assert self.path=='/api/tags'
        self.reply(models=[dict(name=name, model=name, size=806_000_000 if name==EXTRA else MODELS[name],
                                digest=hashlib.sha256(name.encode()).hexdigest(),
                                details=dict(family='gemma3' if name==EXTRA else 'qwen35'))
                           for name in self.server.pulled])

    def do_DELETE(self):
        assert self.path=='/api/delete'
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert request=={'model':EXTRA}
        assert len(self.server.pulled)==2 and self.server.pulled[-1]==EXTRA
        self.server.pulled.remove(EXTRA)
        self.server.manager_actions.append('delete')
        self.records()

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path=='/api/pull':
            assert set(request)=={'model','stream'} and request['stream'] is True
            if request['model']==EXTRA:
                assert len(self.server.pulled)==1 and self.server.pulled[0] in MODELS
                self.server.pulled.append(EXTRA)
                self.server.manager_actions.append('pull')
                return self.records(dict(status='pulling', digest='test', total=806_000_000, completed=403_000_000),
                                    dict(status='success'))
            assert request['model'] in MODELS and not self.server.pulled
            self.server.pulled.append(request['model'])
            return self.reply(status='success')
        if request['model']==EXTRA+':local':
            assert EXTRA in self.server.pulled
            if self.path=='/api/show':
                return self.reply(capabilities=['completion'],model_info={'gemma3.context_length':8192})
            assert self.path=='/api/chat' and 'Teste de escolha local' in request['messages'][-1]['content']
            self.server.manager_actions.append('chat')
            return self.reply(message=dict(content='Resposta da outra família.'),done=True)
        assert request['model']==self.server.pulled[0]+':local'
        if self.path=='/api/show':
            self.reply(capabilities=['completion','tools','vision'],model_info={'qwen.context_length':16384})
            return
        assert self.path=='/api/chat'
        if request.get('messages')==[]:
            name=self.server.pulled[0]
            empty=dict(model=name+':local',stream=False,messages=[])
            if request['keep_alive']==0:
                assert self.server.resident and request==dict(empty,keep_alive=0)
                self.server.resident=None
                action='unload'
            else:
                assert not self.server.resident
                assert request==dict(empty,keep_alive='600s',options=dict(num_ctx=16384))
                self.server.resident=dict(model=name,digest=hashlib.sha256(name.encode()).hexdigest(),
                                          expires_at='2030-01-01T10:00:00Z',size=3*1024**3)
                action='load'
            self.server.preload_actions.append(action)
            return self.reply(done=True,done_reason=action)
        if request['options']['num_predict']==48:
            assert request['keep_alive']==0 and 'tools' not in request
            assert len(request['messages'])==1 and request['messages'][0]['role']=='user'
            self.server.benchmarks+=1
            if self.server.benchmarks==2:
                # A janela deve conseguir interromper um teste antes da primeira resposta.
                self.server.loading.touch()
                self.connection.settimeout(10)
                try:
                    self.connection.recv(1)
                except (ConnectionError,TimeoutError):
                    pass
                return
            self.server.measuring=True
            return self.reply(message=dict(content='1, 2, 3'),done=True,eval_duration=250_000_000,eval_count=6)
        if 'Resume os prazos da Mesa' in request['messages'][0]['content']:
            assert [row['role'] for row in request['messages']]==['system','user']
            assert 'A Marta envia o orçamento' in request['messages'][-1]['content']
            assert request['keep_alive']==0 and 'tools' not in request
            self.server.mesa_requests+=1
            return self.reply(message=dict(content='Orçamento até sexta-feira.'),done=True)
        assert 'setembro de 2029' in request['messages'][-1]['content']
        self.reply(message=dict(content='A garantia da chaleira termina em setembro de 2029 [D1].'),done=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',11434),Ollama) as server:
        server.pulled=[]
        server.manager_actions=[]
        server.mesa_requests=0
        server.benchmarks=0
        server.measuring=False
        server.preload_actions=[]
        server.resident=None
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        folder=Path(tmp).resolve()
        server.loading=folder / 'test-loading'
        env=dict(os.environ,XDG_DATA_HOME=str(folder),XDG_CONFIG_HOME=str(folder),LOCALAPPDATA=str(folder),
                 APPDATA=str(folder),ORCHARD_PYTHON=sys.executable,ORCHARD_LANGUAGE='pt')
        try:
            subprocess.run(['node',str(Path(__file__).with_name('uitest.cjs')),str(folder),*sys.argv[1:]],
                           check=True,env=env,timeout=125)
            assert server.preload_actions==['load','unload'],server.preload_actions
            assert server.mesa_requests==1,server.mesa_requests
            assert len(server.pulled)==1
            assert server.pulled[0] in MODELS and server.manager_actions==['pull','chat','delete']
        finally:
            server.shutdown()
            worker.join()
