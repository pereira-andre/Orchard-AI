"""Orchard para PC. Uma fila e uma sessão SQLite por aplicação."""
from orchard_language import tr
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


# As ações nativas da janela, o LocalMaxxer e o instalador do macOS ficam fora deste protocolo.
MODEL_ACTIONS = service.model_manager.ACTIONS - {'managerLmxReview', 'managerLmxDisable'}
ALLOWED = frozenset("""
    vaultStatus vaultEnable vaultDisable vaultChange vaultLock vaultUnlock
    setupInfo setupPlan setupApply setupCancel setupSkip setupAuto
    modelResources benchmark cancelBenchmark clearBenchmarks
    preload unload healthy restoreCode preview imageSupport gallery art addArt deleteArt
    createImage cancelImage transcribe
    init setLanguage turns prefs project deleteProject rename delete chatFlags search
    memories saveMemory deleteMemory refreshModels send decide stop discard
    attach shelfImport shelfList shelfRead shelfSearch shelfToggle shelfDelete automate
    routineControl routineControlPause routineControlRun routineControlResume
    routineControlReview routineControlCancel routineControlRead
    routineList routinePreview routineApprove routineDiscard routinePause routinePauseAll
    routineRead routineReadAll routineRun routineDelete routineResume
    routineDraft routineWindow smartList smartSavePrompt smartRemovePrompt smartStar smartBranch
    smartSaveSession smartResume smartForget smartPrivate smartSaveWorkspace smartWorkspace
""".split()) | service.continuity.ACTIONS | service.guardian.ACTIONS | service.orchard_hub.ACTIONS | service.orchard_remote.ACTIONS | service.orchard_flows.ACTIONS | MODEL_ACTIONS | service.mesa_run.ACTIONS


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
        self.CATALOG = service.model_manager.ollama_entries(self.inventory())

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
                    require(service.catalog.installed(data['model']), tr('O modelo deixou de estar disponível.', 'The model is no longer available.'))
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
                tr('Termina primeiro a tarefa em curso.', 'Finish the current task first.'))
        if op=='setupInfo':
            require(not self.workers,tr('Aguarda a conclusão da tarefa anterior.', 'Wait for the previous task to finish.'))
            self.background(req,self.setup.inspect)
            return
        if op=='setupSkip':
            self.setup.plan = self.setup.info = None
            with self.db:
                self.preferences(pcWelcome=True)
            service.emit(id=req,result=True)
            return
        if op=='setupAuto':
            require(d.get('enabled') is False, tr('Usa a configuração para autorizar o arranque.', 'Authorize automatic startup in setup.'))
            with self.db:
                self.preferences(pcLaunch='')
            service.emit(id=req,result=True)
            return
        require(not self.workers,tr('Aguarda a conclusão da tarefa anterior.', 'Wait for the previous task to finish.'))
        if op=='setupPlan':
            review = self.setup.preview(d.get('model'),d.get('extras'))
            service.emit(id=req,result=dict(setupReview=review))
            return
        require(op=='setupApply' and d.get('confirmed') is True,tr('Confirma primeiro a configuração.', 'Confirm setup first.'))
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
                    projects=self.project_list(),
                    chats=service.library_local.conversations(self.db),
                    prefs=self.prefs.copy(), models=models, **self.model_state(models),
                    loaded=self.model if self.ready and self.prefs.get('preloadModel') else None,
                    catalog=service.catalog.CATALOG, orchardSource='', previousCode=service.code_history.previous(self.base), previousApp='')

    def handle(self, d):
        try:
            if isinstance(d,_SetupEvent):
                return self._setup_event(d)
            op = d['action']
            require(op in ALLOWED, tr('Esta função não está disponível na edição para PC.', 'This feature is unavailable on Windows and Linux.'))
            if self.db is None or op.startswith('vault') or op=='continuityRestore':
                super().handle(d)
                if self.db is None:
                    self.setup.info = self.setup.plan = None
                    self.setup.stop()
                return
            # Entre dois agentes a Mesa pode estar a ler um ficheiro ou um site sem modelo ativo.
            if op in ('refreshModels', 'setupInfo', 'setupPlan', 'setupApply'):
                require(not getattr(self, 'mesa_job', None), tr('Aguarda a conclusão do circuito na Mesa de agentes.', 'Wait for the circuit on the Agent Canvas to finish.'))
            if op.startswith('setup'):
                require(not self.manager.job,tr('Aguarda a atualização dos modelos.', 'Wait for the model update to finish.'))
                return self._config(d)
            if op=='init' and d.get('newWindow'):
                self.setup.plan = None
                if self.setup_job:
                    self.setup.cancel.set()
            if op in ('refreshModels','send','smartPrivate','createImage','benchmark'):
                require(not self.setup_job,tr('Aguarda o fim da configuração.', 'Wait for setup to finish.'))
            if op == 'healthy':
                service.emit(id=d['id'], result=True)
                return
            if op == 'transcribe':
                require(len(self.workers) < 3, tr('Aguarda a conclusão da tarefa anterior.', 'Wait for the previous task to finish.'))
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
                require(len(self.workers) < 6, tr('Aguarda a conclusão da importação.', 'Wait for the import to finish.'))
                self.background(d['id'], upload, d)
                return
            if op == 'project' and d.get('folder'):
                d['folder'] = pc_files.project_root(d['folder'])
            if op == 'prefs' and not service.catalog.CATALOG:
                d['prefs'].pop('model', None)
            if op == 'refreshModels':
                require(not self.manager.job,tr('Aguarda a atualização dos modelos.', 'Wait for the model update to finish.'))
                require(not self.active and not self.comparison, tr('Aguarda a tarefa antes de atualizar os modelos.', 'Wait for the current task to finish before refreshing models.'))
                service.catalog.refresh()
                service.emit(id=d['id'], result=self.snapshot())
                return
            super().handle(d)
        except Exception as e:
            service.emit(id=d.get('id'), error=str(e) if isinstance(e, ValueError) else tr('Pedido inválido.', 'Invalid request.'))

    def start_model(self, model, *, preload=False):
        service.model_manager.start_ollama(self, model, preload=preload)

    def request_engine(self, request):
        messages = request['messages'].copy()
        rules = messages[0]['content'].replace('no Mac', 'neste computador').replace('zsh', 'terminal local')
        rules = rules.replace('on this Mac', 'on this computer').replace('on the Mac', 'on this computer')
        rules = rules.replace('O serviço testa e compila o Orchard.', 'O serviço valida a cópia e executa os testes disponíveis.')
        messages[0] = dict(messages[0], content=rules)
        request['messages'] = messages
        service.model_manager.stream_ollama(self, request)
