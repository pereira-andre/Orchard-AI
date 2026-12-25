"""Orchard para PC. Uma fila e uma sessão SQLite por aplicação."""
import threading
import time

import pc_files
import pc_shell
import pc_media
import pc_vault
import pc_speech
import documents
import ollama_local
import service
from service import require


# As ações nativas da janela e o instalador do macOS não fazem parte deste protocolo.
ALLOWED = frozenset("""
    vaultStatus vaultEnable vaultDisable vaultChange vaultLock vaultUnlock
    unload healthy restoreCode preview imageSupport gallery art addArt deleteArt
    createImage cancelImage transcribe
    init turns prefs project deleteProject rename delete chatFlags search
    memories saveMemory deleteMemory refreshModels send decide stop discard
    attach shelfImport shelfList shelfRead shelfSearch shelfToggle shelfDelete automate
    routineList routinePreview routineApprove routineDiscard routinePause routinePauseAll
    routineRead routineReadAll routineRun routineDelete routineResume
""".split())


class Models:
    vision = True
    direct_offline = True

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
        pc_vault.install()
        pc_files.install(base)
        pc_shell.install()
        pc_media.install(base)
        super().__init__(base)

    def snapshot(self):
        if self.db is None:
            return dict(vault=self._vault_state())
        models = service.catalog.available()
        if self.prefs.get('model') not in models:
            self.prefs['model'] = models[0] if models else ''
        return dict(platform='desktop', vault=self._vault_state(), bookCounts=service.bookshelf.counts(self.db),
                    routines=self.scheduler.summary() if self.scheduler else None,
                    projects=self.rows('SELECT * FROM projects ORDER BY rowid'),
                    chats=service.library_local.conversations(self.db),
                    prefs=self.prefs.copy(), loaded=None, models=models,
                    catalog=service.catalog.CATALOG, orchardSource='', previousCode=service.code_history.previous(self.base), previousApp='')

    def handle(self, d):
        try:
            op = d['action']
            require(op in ALLOWED, 'Esta função não está disponível na edição para PC.')
            if self.db is None or op.startswith('vault'):
                return super().handle(d)
            if op == 'healthy':
                service.emit(id=d['id'], result=True)
                return
            if op == 'transcribe':
                require(len(self.workers) < 3, 'Aguarda a conclusão da tarefa anterior.')
                self.background(d['id'], pc_speech.transcribe, d['audio'])
                return
            if op == 'imageSupport':
                support = pc_media.support()
                support['translate'] = bool(self.prefs.get('model'))
                service.emit(id=d['id'], result=support)
                return
            if op == 'createImage':
                d['model'] = self.prefs.get('model')
            if op in ('shelfImport','attach'):
                if op == 'shelfImport':
                    self.get('projects', d['pid'])
                require(len(self.workers) < 6, 'Aguarda a conclusão da importação.')
                self.background(d['id'], upload, d)
                return
            if op == 'project' and d.get('folder'):
                d['folder'] = pc_files.project_root(d['folder'])
            if op == 'prefs' and not service.catalog.CATALOG:
                d['prefs'].pop('model', None)
            if op == 'refreshModels':
                require(not self.active, 'Aguarda a resposta antes de atualizar os modelos.')
                service.catalog.refresh()
                service.emit(id=d['id'], result=self.snapshot())
                return
            super().handle(d)
        except (ValueError, KeyError, TypeError, OSError) as e:
            service.emit(id=d.get('id'), error=str(e) if isinstance(e, ValueError) else 'Pedido inválido.')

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
        request['desktopMode'] = True
        messages = request['messages'].copy()
        rules = messages[0]['content'].replace('no Mac', 'neste computador').replace('zsh', 'terminal local')
        rules = rules.replace('O serviço testa e compila o Orchard.', 'O serviço valida a cópia e executa os testes disponíveis.')
        messages[0] = dict(messages[0], content=rules)
        request['messages'] = messages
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
