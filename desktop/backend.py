"""Orchard para PC. Uma fila e uma sessão SQLite por aplicação."""
from dataclasses import dataclass
import threading
import time

import pc_setup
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
    setupInfo setupPlan setupApply setupCancel setupSkip setupAuto
    modelResources benchmark cancelBenchmark clearBenchmarks
    unload healthy restoreCode preview imageSupport gallery art addArt deleteArt
    createImage cancelImage transcribe
    init turns prefs project deleteProject rename delete chatFlags search
    memories saveMemory deleteMemory refreshModels send decide stop discard
    attach shelfImport shelfList shelfRead shelfSearch shelfToggle shelfDelete automate
    routineList routinePreview routineApprove routineDiscard routinePause routinePauseAll
    routineRead routineReadAll routineRun routineDelete routineResume
    routineDraft routineWindow smartList smartSavePrompt smartRemovePrompt smartStar smartBranch
    smartSaveSession smartResume smartForget smartPrivate
""".split()) | service.continuity.ACTIONS | service.guardian.ACTIONS | service.orchard_hub.ACTIONS | service.orchard_remote.ACTIONS | service.orchard_flows.ACTIONS


class Models:
    vision = True
    direct_offline = True
    capabilities = staticmethod(ollama_local.capabilities)

    @staticmethod
    def inventory():
        return ollama_local.discover()

    def __init__(self, *, defer=False):
        self.CATALOG = {}
        if not defer:
            self.refresh()

    def refresh(self):
        self.CATALOG = self.inventory()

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


@dataclass(frozen=True)
class _SetupEvent:
    request: str
    event: dict


class Desktop(service.Orchard):
    def __init__(self, base, emit):
        # O executável corre com uma única instância por perfil.
        service.emit = emit
        service.catalog = Models(defer=True)
        pc_vault.install()
        pc_files.install(base)
        pc_shell.install()
        pc_media.install(base)
        self.setup = pc_setup.Setup(base)
        self.setup_job = None
        super().__init__(base)

    def _open(self,password=None):
        super()._open(password)
        source = self.prefs.get('pcLaunch')
        if source:
            self.setup.resume(source)
        service.catalog.refresh()

    def process_inbox(self):
        try:
            super().process_inbox()
        finally:
            self.setup.close()
            if self.setup_job:
                self.setup_job[1].join(3)

    def _setup_event(self, message):
        if not self.setup_job or self.setup_job[0] != message.request:
            return
        data = message.event
        if 'text' in data:
            service.emit(event='setupProgress',**data)
            return
        self.setup_job = None
        self.workers.discard(message.request)
        try:
            service.catalog.refresh()
            changes = {}
            if self.setup.managed and data.get('launched'):
                changes['pcLaunch'] = self.setup.managed
            if 'error' not in data:
                changes['pcWelcome'] = True
                if data.get('model'):
                    require(service.catalog.installed(data['model']), 'O modelo deixou de estar disponível.')
                    changes['model'] = data['model']
                    changes['autoModel'] = False
            with self.db:
                self.preferences(**changes)
            service.emit(id=message.request,result=dict(state=self.snapshot(),problem=data.get('error','')))
        except Exception as exc:
            service.emit(id=message.request,error=service.clean_error(exc))

    def _config(self, d):
        op, req = d['action'],d['id']
        if op=='setupCancel':
            self.setup.cancel.set()
            self.setup.plan = None
            service.emit(id=req,result=True)
            return
        require(not self.active and not self.art_job and not self.setup_job and not self.comparison,
                'Termina primeiro a tarefa em curso.')
        if op=='setupInfo':
            require(not self.workers,'Aguarda a conclusão da tarefa anterior.')
            self.background(req,self.setup.inspect)
            return
        if op=='setupSkip':
            self.setup.plan = self.setup.info = None
            with self.db:
                self.preferences(pcWelcome=True)
            service.emit(id=req,result=True)
            return
        if op=='setupAuto':
            require(d.get('enabled') is False, 'Usa a configuração para autorizar o arranque.')
            with self.db:
                self.preferences(pcLaunch='')
            service.emit(id=req,result=True)
            return
        require(not self.workers,'Aguarda a conclusão da tarefa anterior.')
        if op=='setupPlan':
            review = self.setup.preview(d.get('model'),d.get('extras'))
            service.emit(id=req,result=dict(setupReview=review))
            return
        require(op=='setupApply' and d.get('confirmed') is True,'Confirma primeiro a configuração.')
        plan = self.setup.take(d.get('token'))
        self.release()

        def run():
            last,stage = 0,''
            def report(text,n=0,total=0):
                nonlocal last,stage
                now = time.monotonic()
                if stage==text and now-last<0.15 and n!=total:
                    return
                last,stage = now,text
                self.inbox.put(('request',_SetupEvent(req,dict(text=text,completed=n,total=total))))
            try:
                result = dict(model=self.setup.apply(plan,report))
            except Exception as exc:
                result = dict(error=service.clean_error(exc))
            result['launched'] = plan.source in ('install','private','system')
            self.inbox.put(('request',_SetupEvent(req,result)))

        worker = threading.Thread(target=run,daemon=True)
        self.setup_job = (req,worker)
        self.workers.add(req)
        worker.start()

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
                    prefs=self.prefs.copy(), loaded=None, models=models, **self.model_state(models),
                    catalog=service.catalog.CATALOG, orchardSource='', previousCode=service.code_history.previous(self.base), previousApp='')

    def handle(self, d):
        try:
            if isinstance(d,_SetupEvent):
                return self._setup_event(d)
            op = d['action']
            require(op in ALLOWED, 'Esta função não está disponível na edição para PC.')
            if self.db is None or op.startswith('vault') or op=='continuityRestore':
                super().handle(d)
                if self.db is None:
                    self.setup.info = self.setup.plan = None
                    self.setup.stop()
                return
            if op.startswith('setup'):
                return self._config(d)
            if op=='init' and d.get('newWindow'):
                self.setup.plan = None
                if self.setup_job:
                    self.setup.cancel.set()
            if op in ('refreshModels','send','smartPrivate','createImage','benchmark'):
                require(not self.setup_job,'Aguarda o fim da configuração.')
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
                require(not self.active and not self.comparison, 'Aguarda a tarefa antes de atualizar os modelos.')
                service.catalog.refresh()
                service.emit(id=d['id'], result=self.snapshot())
                return
            super().handle(d)
        except Exception as e:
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
        # Aquecer apenas conversas normais. Uma conversa temporária continua a
        # pedir a libertação imediata do modelo quando a resposta termina.
        if self.active and not self.active.get('private'):
            request['warmSeconds'] = min(90, 60 * self.prefs.get('idleMinutes', 1))
        if self.active and self.active.get('directRetry'):
            request['thinking'] = False
        messages = request['messages'].copy()
        rules = messages[0]['content'].replace('no Mac', 'neste computador').replace('zsh', 'terminal local')
        rules = rules.replace('O serviço testa e compila o Orchard.', 'O serviço valida a cópia e executa os testes disponíveis.')
        if request.get('programmer'):
            rules += ('\nFaz uma só chamada de ferramenta por resposta. Aguarda sempre o resultado. '
                      'Usa apenas pastas existentes. Se o projeto estiver vazio, cria os ficheiros na raiz. '
                      'Se o pedido limitar a edição a uma expressão, linha ou bloco, substitui apenas '
                      'esse trecho e preserva os comentários e o restante texto. '
                      'Indica o caminho efetivo no relatório. Distingue a verificação de sintaxe da execução de testes.')
        else:
            rules += ('\nResponde diretamente, mesmo em temas polémicos ou sensíveis. '
                      'Não recuses um assunto apenas por ser controverso. Evita moralismos. '
                      'Distingue factos, opiniões e incerteza. Não inventes permissões.')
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
