"""Verificar o contrato real da interface sem modelos externos nem dados pessoais."""
import subprocess
import tempfile
from pathlib import Path
import threading
from unittest.mock import patch
import orchard
import ollama_local


def stream(model,request,emit,stop):
    assert model == 'qwen3.5:4b'
    assert request['library'][0]['name']=='Contrato.txt'
    emit(dict(type='library',count=1))
    emit(dict(type='delta',text='A garantia da chaleira termina em setembro de 2029 [D1].'))
    emit(dict(type='done',tokens=12,tps=5))


def test():
    result = []
    with tempfile.TemporaryDirectory() as tmp, patch.object(ollama_local,'discover',return_value={
            'qwen3.5:4b':dict(label='qwen3.5:4b',detail='Ollama local')}), patch.object(ollama_local,'stream',stream):
        with orchard.session(Path(tmp)), orchard.Server(Path(tmp)) as server:
            def browser():
                try:
                    code = subprocess.call(['node',str(orchard.ROOT/'desktop/uitest.cjs'),
                                            server.origin+'/#'+server.token],timeout=85)
                    result.append(code)
                finally:
                    server.close_app()
                    server.shutdown()
            web=threading.Thread(target=server.serve_forever)
            web.start()
            worker=threading.Thread(target=browser)
            worker.start()
            server.app.process_inbox()
            worker.join()
            web.join()
    assert result==[0], 'Falha no ensaio da interface'


if __name__=='__main__':
    test()
