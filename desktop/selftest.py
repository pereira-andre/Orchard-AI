"""Verificação do executável distribuído numa pasta descartável, sem usar o perfil."""
import base64
import http.client
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import time

import ollama_local


def run(shell):
    ok = []
    discover, stream = ollama_local.discover, ollama_local.stream
    ollama_local.discover = lambda: {'qwen3.5:4b':dict(label='4B',detail='Ensaio')}

    def simulate(model,request,emit,stop):
        assert request['library'][0]['text']=='Garantia até maio de 2029.'
        emit(dict(type='library',count=1))
        emit(dict(type='delta',text='Maio de 2029 [D1].'))
        emit(dict(type='done',tokens=7,tps=4))
    ollama_local.stream = simulate
    try:
        with tempfile.TemporaryDirectory() as folder, shell.session(Path(folder)):
            base=Path(folder)
            with shell.Server(base) as server:
                def request(path, data=None, expected=200, **custom):
                    conn=http.client.HTTPConnection(server.host, timeout=16)
                    headers={'Content-Type':'application/json','Authorization':'Bearer '+server.token,
                             'Origin':server.origin,**custom}
                    try:
                        conn.request('GET' if data is None else 'POST',path,
                                     None if data is None else json.dumps(data).encode(),headers)
                        res=conn.getresponse()
                        body=res.read()
                        assert res.status==expected,(res.status,expected)
                        return body
                    finally:
                        conn.close()

                def exercise():
                    try:
                        assert b'bridge.js' in request('/')
                        assert b'sessionStorage' in request('/bridge.js')
                        request('/../service.py',expected=404)
                        request('/',Host='example.org',expected=403)
                        request('/rpc',{},403,Authorization='Bearer invalid')
                        request('/rpc',{},403,Origin='https://example.org')
                        request('/rpc',[],400)
                        def rpc(action, **kw):
                            request('/rpc',dict(id='client:'+action,action=action,**kw),202)
                        def wait(key, value):
                            end=time.monotonic()+15
                            while time.monotonic()<end:
                                for row in json.loads(request('/events',{'client':'client:'})):
                                    if row.get(key)==value:
                                        return row
                            raise RuntimeError(value)
                        rpc('init',newWindow=True)
                        state=wait('id','client:init')['result']
                        assert state['platform']=='desktop' and state['models']==['qwen3.5:4b']
                        rpc('project',name='Ensaio',folder='/tmp',notes='')
                        assert wait('id','client:project').get('error')
                        rpc('send',pid='personal',agent=True,model='qwen3.5:4b',text='Teste')
                        assert wait('id','client:send').get('error')
                        rpc('restoreApp')
                        assert wait('id','client:restoreApp').get('error')
                        rpc('shelfImport',pid='personal',name='Nota.txt',
                            data=base64.b64encode('Garantia até maio de 2029.'.encode()).decode())
                        assert wait('id','client:shelfImport')['result']['parts']==1
                        rpc('send',pid='personal',model='qwen3.5:4b',text='Quando termina a garantia?')
                        answer=wait('event','end')['turn']
                        assert '[D1]' in answer['text'] and answer['meta']['references'][0]['name']=='Nota.txt'
                        rpc('init',newWindow=True)
                        assert len(wait('id','client:init')['result']['chats'])==1
                        request('/quit',{})
                        ok.append(True)
                    finally:
                        server.close_app()
                        server.shutdown()
                web=threading.Thread(target=server.serve_forever)
                web.start()
                worker=threading.Thread(target=exercise)
                worker.start()
                server.app.process_inbox()
                worker.join()
                web.join()
            assert ok
            db=sqlite3.connect(base/'Orchard.sqlite')
            try:
                assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
                assert db.execute('select count(*) from turns').fetchone()[0]==2
            finally:
                db.close()
    finally:
        ollama_local.discover,ollama_local.stream = discover,stream
    print('PASS | Orchard AI | local session, library, chat and persistent sources')
