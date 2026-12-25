"""Orchard para PC. Uma fila e uma sessão SQLite por aplicação."""
import json
import queue
from pathlib import Path
import sqlite3
import threading
import time

import documents
import ollama_local
import routines
import service
from service import require


# Não há RPC para caminhos, consola, instalações, execução de código ou modelos remotos.
ALLOWED = frozenset("""
    init turns prefs project deleteProject rename delete chatFlags search
    memories saveMemory deleteMemory refreshModels send decide stop discard
    attach shelfImport shelfList shelfRead shelfSearch shelfToggle shelfDelete automate
    routineList routinePreview routineApprove routineDiscard routinePause routinePauseAll
    routineRead routineReadAll routineRun routineDelete routineResume
""".split())


class Models:
    def __init__(self):
        self.refresh()

    def refresh(self):
        self.CATALOG = ollama_local.discover()

    def installed(self, model):
        return isinstance(model, str) and model in self.CATALOG

    def available(self):
        return list(self.CATALOG)


def upload(request):
    library = request['action'] == 'shelfImport'
    result = documents.extract(request, library=library)
    if not library:
        result['id'] = service.uid()
    return result


class Desktop(service.Orchard):
    def __init__(self, base, emit):
        # O executável corre com uma única instância por perfil.
        service.emit = emit
        service.catalog = Models()
        self.base = base
        self.inbox = queue.Queue()
        self.pending = {}
        self.workers = set()
        self.art_job = self.proc = self.active = self.model = None
        self.ready = False
        self.last = 0
        path = base / 'Orchard.sqlite'
        if path.is_symlink() or path.exists() and not path.is_file():
            raise ValueError('O ficheiro da base local é inválido.')
        self.db = sqlite3.connect(path)
        try:
            self._schema(self.db)
            self.db.commit()
            self.prefs = {**service.DEFAULT, **{k:json.loads(v) for k,v in self.db.execute('SELECT * FROM prefs')}}
            self.scheduler = routines.Scheduler(self)
        except Exception:
            self.db.close()
            raise

    def snapshot(self):
        models = service.catalog.available()
        if self.prefs.get('model') not in models:
            self.prefs['model'] = models[0] if models else ''
        return dict(platform='desktop', bookCounts=service.bookshelf.counts(self.db),
                    routines=self.scheduler.summary(),
                    projects=self.rows('SELECT * FROM projects ORDER BY rowid'),
                    chats=service.library_local.conversations(self.db),
                    prefs=self.prefs.copy(), loaded=None, models=models,
                    catalog=service.catalog.CATALOG, orchardSource='', previousCode='', previousApp='')

    def handle(self, d):
        try:
            op = d['action']
            require(op in ALLOWED, 'Esta função não está disponível na edição para PC.')
            if op in ('shelfImport','attach'):
                if op == 'shelfImport':
                    self.get('projects', d['pid'])
                require(len(self.workers) < 3, 'Aguarda a conclusão da importação.')
                self.background(d['id'], upload, d)
                return
            if op == 'routinePreview':
                require(d['item']['kind'] in ('site','reminder'), 'Tipo de agente indisponível.')
            if op == 'project':
                require(not d.get('folder'), 'As pastas locais estão desativadas nesta edição.')
                d['folder'] = ''
            if op == 'send':
                require(not d.get('programmer') and not d.get('agent') and d.get('entry','') in ('','web_search'),
                        'Usa a conversa ou a pesquisa na Internet.')
            if op == 'refreshModels':
                require(not self.active, 'Aguarda a resposta antes de atualizar os modelos.')
                service.catalog.refresh()
                service.emit(id=d['id'], result=self.snapshot())
                return
            super().handle(d)
        except (ValueError, KeyError, TypeError) as e:
            service.emit(id=d.get('id'), error=str(e) if isinstance(e, ValueError) else 'Pedido inválido.')

    def build_context(self, project, cid, agent, query):
        rows, notes = super().build_context(project,cid,agent,query)
        rows[0]['content'] = rows[0]['content'].replace('um assistente pessoal no Mac','um assistente pessoal local',1).replace(
            service.CHAT, 'Estás em modo Conversa. Usa o texto, os documentos e as referências fornecidas. '
            'Para pesquisar na Internet indica + → Pesquisar na Internet. Não tens acesso direto a pastas, programas ou comandos.',1)
        return rows, notes

    def release(self):
        if self.proc is not None:
            self.proc.set()
        self.proc = self.model = None
        self.ready = False

    def start_model(self, model):
        self.release()
        require(service.catalog.installed(model), 'Atualiza a lista de modelos nas definições.')
        self.proc = threading.Event()
        self.model = model
        self.ready = True
        self.submit()

    def request_engine(self, request):
        require(not request['agent'] and not request['programmer'], 'Modo indisponível.')
        model, stop = self.model, self.proc
        self.last = time.monotonic()

        def emit(event):
            if not stop.is_set():
                self.inbox.put(('engine',stop,dict(event,id=request['id'])))

        def run():
            try:
                ollama_local.stream(model,request,emit,stop)
            except ValueError as exc:
                emit(dict(type='error',error=str(exc)))
            except Exception:
                emit(dict(type='error',error='O modelo local parou. Verifica o Ollama e tenta novamente.'))

        threading.Thread(target=run, daemon=True).start()
