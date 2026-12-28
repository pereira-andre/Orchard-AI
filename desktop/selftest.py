"""Verificar o serviço distribuído sem tocar no perfil, abrir portas ou usar modelos reais."""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import queue
import sqlite3
import sys
import tempfile
import time

import backend
import ollama_local
import pc_speech


MODEL = 'qwen3.5:4b'
NOTE = 'Garantia até maio de 2029.'


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def simulate(model, request, emit, stop):
    check(model == MODEL and request['library'][0]['text'] == NOTE, 'Conteúdo da biblioteca')
    emit(dict(type='library', count=1))
    emit(dict(type='delta', text='Maio de 2029 [D1].'))
    emit(dict(type='done', tokens=7, tps=4))


def exercise_mesa(rpc, wait, project, pid):
    source = project / 'Dados da Mesa' / 'Notas.txt'
    source.parent.mkdir()
    source.write_text('Laranja e limão', encoding='utf-8')
    graph = dict(nodes=[
        dict(id='a', type='file', config=dict(path=str(source.relative_to(project)))),
        dict(id='b', type='fn', config=dict(op='upper')),
        dict(id='c', type='output'),
    ], edges=[{'from':'a', 'to':'b', 'port':'out'}, {'from':'b', 'to':'c', 'port':'out'}])
    item = rpc('mesaSave', pid=pid, graph=graph, name='Leitura local')['item']
    check(rpc('mesaList', pid=pid)['items'] == [item], 'Guardar circuito no projeto')
    check(not rpc('mesaList', pid='personal')['items'], 'Isolamento entre projetos da Mesa')
    exported = rpc('mesaExport', pid=pid, graph=item['graph'], name=item['name'])['text']
    draft = rpc('mesaImport', pid='personal', text=exported)
    check(draft['graph']['nodes'][0]['config']['path'] == 'Dados da Mesa/Notas.txt',
          'Caminho relativo portátil no JSON')
    check(not rpc('mesaList', pid='personal')['items'], 'Importar não grava o rascunho')
    args = dict(pid=pid, graph=item['graph'])
    rpc('mesaRun', **args, rejected=True)
    review = rpc('mesaReview', **args)
    check(str(source) in review['detail'], 'Caminho completo na autorização da Mesa')
    job = rpc('mesaRun', **args, token=review['token'])['job']
    while True:
        event = wait(event='mesa', job=job)
        if event['state'] != 'node':
            break
    check(event['state'] == 'done' and event['text'] == 'LARANJA E LIMÃO',
          f"Execução sem modelo na Mesa. {event.get('error', '')}")
    rpc('mesaRun', **args, token=review['token'], rejected=True)


def exercise(app, events, project):
    pending = []
    serial = 0

    def wait(**match):
        deadline = time.monotonic() + 15
        while True:
            for i, row in enumerate(pending):
                if all(row.get(k) == v for k, v in match.items()):
                    return pending.pop(i)
            try:
                pending.append(events.get(timeout=max(0, deadline - time.monotonic())))
            except queue.Empty:
                raise RuntimeError(f'Sem resposta do serviço para {match}') from None

    def rpc(action, *, rejected=False, **params):
        nonlocal serial
        serial += 1
        rid = f'ensaio:{serial}'
        app.inbox.put(('request', dict(id=rid, action=action, **params)))
        row = wait(id=rid)
        if rejected:
            check(row.get('error'), f'{action} devia ter sido recusado')
            return
        check('result' in row, f'{action} falhou. {row.get("error", "")}')
        return row['result']

    try:
        state = rpc('init', newWindow=True)
        check(state['platform'] == 'desktop' and state['models'] == [MODEL], 'Modelo do PC')
        rpc('managerLmxReview', rejected=True)
        rpc('managerLmxDisable', rejected=True)
        rpc('project', name='Inválido', folder=str(project / 'inexistente'), notes='', rejected=True)
        rpc('send', pid='personal', agent=True, model=MODEL, text='Teste', rejected=True)
        rpc('restoreApp', rejected=True)
        note = rpc('shelfImport', pid='personal', name='Nota.txt', data=base64.b64encode(NOTE.encode()).decode())
        check(note['parts'] == 1, 'Importação de texto')
        cid = rpc('send', pid='personal', model=MODEL, text='Quando termina a garantia?')['cid']
        answer = wait(event='end', cid=cid)['turn']
        check('[D1]' in answer['text'] and answer['meta']['references'][0]['name'] == 'Nota.txt',
              'Referência da resposta')
        check(len(rpc('init', newWindow=True)['chats']) == 1, 'Histórico')
        check(rpc('turns', cid=cid)[-1]['meta']['references'] == answer['meta']['references'],
              'Referências persistentes')

        state = rpc('project', name='Ensaio', folder=str(project), notes='')
        pid = state['prefs']['project']
        check(pid != 'personal', 'Projeto local')
        previous = None
        for accept in (False, True):
            command = 'mkdir Resultado'
            cid = rpc('send', pid=pid, model=MODEL, text='/terminal ' + command)['cid']
            view = wait(event='proposal', cid=cid)['proposal']
            check(view['command'] == command and view['cwd'] == str(project) and view['warning'],
                  'Pré-visualização do comando')
            if previous:
                rpc('decide', cid=cid, token=previous, accept=True, rejected=True)
            check(not (project / 'Resultado').exists(), 'Execução antes da autorização')
            rpc('decide', cid=cid, token=view['token'], accept=accept)
            turn = wait(event='end', cid=cid)['turn']
            check((project / 'Resultado').is_dir() == accept, 'Decisão do terminal')
            if accept:
                terminal = turn['meta']['terminal']
                check(terminal['code'] == 0 and terminal['output'], 'Saída do terminal')
            else:
                check('recusado' in turn['text'], 'Recusa do terminal')
            previous = view['token']

        (project / 'exemplo.py').write_text('raise RuntimeError("Nao executar")', encoding='utf-8')
        ollama_local.discover = lambda: {}
        check(not rpc('refreshModels')['models'], 'Simular PC sem modelos')
        exercise_mesa(rpc, wait, project, pid)
        cid = rpc('send', pid=pid, model='', text='/testar', programmer=True)['cid']
        view = wait(event='proposal', cid=cid)['proposal']
        check(view['kind'] == 'program_start' and view['commands'], 'Plano do Programador')
        rpc('decide', cid=cid, token=view['token'], accept=True)
        checks = wait(event='end', cid=cid)['turn']['meta']['checks']
        check(checks and all(c['ok'] for c in checks), f'Verificação local. {checks}')
    finally:
        app.inbox.put(('quit',))


def run(shell):
    discover, stream = ollama_local.discover, ollama_local.stream
    ollama_local.discover = lambda: {MODEL: dict(label='4B', detail='Ensaio')}
    ollama_local.stream = simulate
    try:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            project = root / 'Projeto local'
            project.mkdir()
            base = root / 'Dados'
            with shell.session(base), ThreadPoolExecutor(max_workers=1) as pool:
                events = queue.Queue()

                def emit(**message):
                    # Atravessar o mesmo formato JSON das pipes e congelar cada evento.
                    events.put(json.loads(json.dumps(message, allow_nan=False)))

                app = backend.Desktop(base, emit)
                client = pool.submit(exercise, app, events, project)
                app.process_inbox()
                client.result()

            db = sqlite3.connect(base / 'Orchard.sqlite')
            try:
                check(db.execute('pragma integrity_check').fetchone()[0] == 'ok', 'Integridade da base')
                check(db.execute('select count(*) from turns').fetchone()[0] == 8, 'Mensagens guardadas')
                spec, scope = db.execute('select spec, scope from orchard_circuits').fetchone()
                check(json.loads(spec)['version'] == 1 and not scope, 'Circuito JSON sem permissão permanente')
            finally:
                db.close()
            if getattr(sys, 'frozen', False):
                check(pc_speech.decode(bytes(32000)) == '', 'O silêncio gerou uma transcrição.')
    finally:
        ollama_local.discover, ollama_local.stream = discover, stream
    print('PASS | Orchard AI | session, library, chat, sources, terminal, Mesa and programmer')
