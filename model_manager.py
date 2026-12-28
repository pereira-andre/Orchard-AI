"""Gestão de modelos locais. Só a fila principal altera a seleção e o catálogo."""
import json
from pathlib import Path
import secrets
import threading
import time

import orchard_ollama
import lmx_catalog

ACTIONS = frozenset(('managerList', 'managerReview', 'managerApply', 'managerCancel', 'managerFlag', 'managerLmxReview', 'managerLmxDisable'))
PREFIX = 'ollama:'
_REVIEW = 'Revê a operação no gestor de modelos antes de continuar.'
_BUSY = 'Aguarda o fim da tarefa em curso.'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def ollama_entries(items, prefix=''):
    return {prefix + name: dict(entry, engine='Ollama', name=name,
                                removable=entry.get('removable',bool(entry.get('digest'))))
            for name, entry in items.items()}


class MacCatalog:
    """Manter o namespace do MLX separado mesmo com etiquetas idênticas."""
    def __init__(self, mlx):
        self.mlx = mlx
        self.PATHS = mlx.PATHS
        self.CATALOG = dict(mlx.CATALOG)
        self.lmx_enabled = ''

    def update(self, items, lmx=None, permission=''):
        self.mlx.refresh_mlx()
        self.PATHS = self.mlx.PATHS
        self.CATALOG = {key:dict(item, engine='MLX', name=key) for key,item in self.mlx.CATALOG.items()}
        self.CATALOG.update(ollama_entries(items, PREFIX))
        self.set_lmx(lmx, permission)

    def set_lmx(self, scan, permission):
        self.lmx_enabled = ''
        self.CATALOG = {k:v for k,v in self.CATALOG.items() if not k.startswith('lmx:')}
        if not scan or not permission or scan['fingerprint'] != permission:
            return
        self.lmx_enabled = permission
        for key, entry in scan['items'].items():
            self.CATALOG[key] = dict(entry, engine='LocalMaxxer', textOnly=True, name=entry['model'],
                                     capabilities=['completion'], removable=False)

    def installed(self, model):
        if not isinstance(model, str) or model not in self.CATALOG:
            return False
        if model.startswith('lmx:'):
            return bool(self.lmx_enabled)
        return model.startswith(PREFIX) or self.mlx.installed(model)

    def available(self):
        return [model for model in self.CATALOG if self.installed(model)]


def flags(app):
    def names(key):
        value = app.prefs.get(key, [])
        return [v for v in value if isinstance(v,str)][:1024] if isinstance(value,list) else []
    return dict(favorites=names('modelFavorites'), hidden=names('modelHidden'))


def unhide(app, model):
    hidden = flags(app)['hidden']
    if model in hidden:
        app.preferences(modelHidden=[m for m in hidden if m != model])


def idle_seconds(app):
    seconds = app.prefs.get('idleMinutes', 5) * 60
    return seconds if app.manager.mac or app.prefs.get('preloadModel') else min(90, seconds)


def start_ollama(app, model, *, preload=False):
    """Só a fila do serviço publica o modelo ativo e submete pedidos."""
    manager = app.manager
    if preload:
        check(app.prefs.get('preloadModel') is True, 'Ativa a preparação do modelo nas definições.')
    check(manager.catalog.installed(model), 'Atualiza a lista de modelos nas definições.')
    if app.model == model and isinstance(app.proc, threading.Event) and not app.proc.is_set():
        # A primeira pergunta pode chegar durante o pré-carregamento. O
        # evento ready prossegue o pedido uma só vez na fila principal.
        if app.ready and not preload:
            app.submit()
        elif not preload and app.active is not None:
            app.active['awaitingModel']=True
        return
    app.release()
    name = model.removeprefix(PREFIX) if manager.mac else model
    stop = orchard_ollama.client.Session(name, manager.catalog.CATALOG[model].get('digest'))
    app.proc, app.model, app.ready = stop, model, not preload
    app.last = time.monotonic()
    if not preload:
        app.submit()
        return
    seconds, inbox = idle_seconds(app), app.inbox

    def load():
        try:
            stop.preload(seconds)
            event = dict(type='ready')
        except Exception:
            event = dict(type='error', id=None, error='Não consegui pré-carregar o modelo. Verifica o Ollama e a memória disponível.')
        if not stop.is_set():
            inbox.put(('engine', stop, event))

    threading.Thread(target=load, daemon=True).start()


def stream_ollama(app, request):
    """O adaptador Ollama partilha o protocolo de eventos com o MLX."""
    model = app.model.removeprefix(PREFIX) if app.manager.mac else app.model
    stop = app.proc
    inbox = app.inbox
    request['desktopMode'] = True
    request.pop('warmSeconds', None)
    # A conversa temporária não prolonga a reserva. No Mac sem pré-carga
    # libertar logo o Ollama para deixar a memória disponível para o MLX.
    if app.active and not app.active.get('private') and (not app.manager.mac or app.prefs.get('preloadModel')):
        request['warmSeconds'] = idle_seconds(app)
    app.last = time.monotonic()

    def emit(event):
        if not stop.is_set():
            inbox.put(('engine',stop,dict(event,id=request['id'])))

    def run():
        try:
            orchard_ollama.client.stream(model, request, emit, stop)
        except ValueError as exc:
            emit(dict(type='error',error=str(exc)))
        except Exception:
            emit(dict(type='error',error='O modelo local parou. Verifica o Ollama e tenta novamente.'))

    threading.Thread(target=run, daemon=True).start()


class Manager:
    def __init__(self, app, catalog):
        self.app = app
        self.catalog = catalog
        self.mac = isinstance(catalog, MacCatalog)
        self.pending = self.job = None
        self.online = False
        self.lmx = None

    def startup(self):
        # Sem consultas ao Ollama no Mac até o utilizador abrir o gestor.
        if self.mac:
            prefs = self.app.prefs
            items = {}
            if prefs.get('useLocalOllama') or str(prefs.get('model','')).startswith(PREFIX):
                try:
                    items = orchard_ollama.inventory()
                except ValueError:
                    pass
            permission = prefs.get('localMaxxerApproval','')
            self.lmx = lmx_catalog.scan() if permission else None
            self.catalog.update(items, self.lmx, permission)

    def close(self):
        self.pending = None
        if self.job:
            self.job[1].set()

    def _view(self, notice=''):
        snapshot = self.app.snapshot()
        # Tamanhos só são calculados aqui, não a cada mensagem.
        if self.mac:
            import model_choice
            snapshot['catalog'] = {k:v.copy() for k,v in snapshot['catalog'].items()}
            for k in snapshot['models']:
                if not snapshot['catalog'][k].get('size'):
                    try:
                        snapshot['catalog'][k]['size'] = (model_choice._size(self.catalog,k) or 0) * 1024**2
                    except (OSError, KeyError):
                        pass
        info = None
        if self.mac and self.lmx is not None:
            volume = self.lmx['root']
            default = Path.home() / 'Library/Application Support/LocalMaxxer/models'
            if volume == str(default) and not default.exists():
                volume = default.parent if default.parent.exists() else Path.home()
            elif not volume:
                volume = self.app.base
            stats = model_choice.resources(self.catalog, volume)
            info = {k:self.lmx[k] for k in ('options','notice','version','root')}
            info.update(enabled=bool(self.catalog.lmx_enabled), ready=bool(self.lmx['items']),
                        approved=bool(self.app.prefs.get('localMaxxerApproval')),
                        ramMiB=stats['ramMiB'], freeMiB=stats['freeMiB'])
        return dict(state=snapshot, lmx=info, online=self.online, suggestions=orchard_ollama.SUGGESTIONS,
                    mlxFolder=str(self.catalog.mlx.EXTRA) if self.mac else '', notice=notice,
                    **flags(self.app))

    def _local_maxxer(self, fingerprint):
        app = self.app
        if (app.model or '').startswith('lmx:'):
            app.release()
        previous = (self.catalog.CATALOG, self.catalog.lmx_enabled, app.prefs.copy())
        try:
            self.catalog.set_lmx(self.lmx, fingerprint)
            with app.db:
                changes = {'localMaxxerApproval':fingerprint}
                if not self.catalog.installed(app.prefs['model']):
                    changes['model'] = next(iter(self.catalog.available()), '')
                app.preferences(**changes)
        except Exception:
            self.catalog.CATALOG, self.catalog.lmx_enabled, app.prefs = previous
            raise
        return self._view('LocalMaxxer ativo. Escolhe um modelo para o usar.' if fingerprint
                          else 'Ligação desativada. Os modelos continuam na pasta do LocalMaxxer.')

    def _flag(self, d):
        model, flag, value = d.get('model'), d.get('flag'), d.get('value')
        check(isinstance(model,str) and self.catalog.installed(model), 'Atualiza a lista de modelos.')
        check(flag in ('hidden','favorite') and type(value) is bool, 'Preferência inválida.')
        if flag == 'hidden' and value:
            check(model != self.app.prefs.get('model') or self.app.prefs.get('autoModel'),
                  'Escolhe primeiro outro modelo para ocultares este.')
        current = flags(self.app)
        key = 'favorites' if flag == 'favorite' else 'hidden'
        for attr in current:
            if attr == key or value:
                current[attr] = [k for k in current[attr] if k != model]
        if value:
            current[key].insert(0,model)
        with self.app.db:
            self.app.preferences(modelFavorites=current['favorites'][:1024], modelHidden=current['hidden'][:1024])
        return self._view()

    def start(self, d, emit):
        """Validar o pedido antes de criar a tarefa. Nunca confiar num plano da janela."""
        app, action, req = self.app, d['action'], d['id']
        if action == 'managerCancel':
            self.close()
            return emit(id=req,result=True)
        check(app.db is not None and app.window_visible,'Abre e desbloqueia o Orchard.')
        check(not self.job and not app.active and not app.comparison and not app.art_job
              and not getattr(app,'setup_job',None), _BUSY)
        pending,self.pending = self.pending,None
        if action == 'managerLmxDisable':
            check(self.mac and app.prefs.get('localMaxxerApproval'), _REVIEW)
            return emit(id=req, result=self._local_maxxer(''))
        if action == 'managerLmxReview':
            scan = self.lmx
            check(self.mac and scan and scan['fingerprint'] and scan['items'], _REVIEW)
            token = secrets.token_urlsafe(24)
            self.pending = (token, time.monotonic()+180, dict(op='lmx',fingerprint=scan['fingerprint']))
            detail = ('Permitir ao Orchard iniciar este motor externo quando escolheres um modelo '
                      'LocalMaxxer, incluindo preparação, testes e agendamentos autorizados?\n\n'
                      'Motor · ' + scan['exe'] + '\nModelos · ' + scan['root'] +
                      '\n\nO motor recebe o texto e contexto de cada pedido. Pode gravar estatísticas de uso '
                      'na pasta do modelo. Não recebe as ferramentas do Orchard. '
                      'Podes desativar a ligação em Gerir modelos.')
            return emit(id=req, result=dict(title='Ativar o LocalMaxxer?', token=token, detail=detail))
        if action == 'managerFlag':
            return emit(id=req,result=self._flag(d))
        if action == 'managerReview':
            op, name = d.get('op'), d.get('name')
            check(op in ('pull','delete') and isinstance(name,str), _REVIEW)
        elif action == 'managerApply':
            check(pending and pending[0]==d.get('token') and pending[1]>time.monotonic()
                  and d.get('confirmed') is True, _REVIEW)
            plan = pending[2]
            if plan['op'] == 'lmx':
                check(self.mac, _REVIEW)
                self.lmx = lmx_catalog.scan()
                check(self.lmx['items'] and self.lmx['fingerprint'] == plan['fingerprint'],
                      'O motor ou a pasta mudou. Atualiza a lista e revê a autorização.')
                return emit(id=req, result=self._local_maxxer(plan['fingerprint']))
            if plan['op'] == 'delete' and app.model:
                item = self.catalog.CATALOG.get(app.model,{})
                if item.get('engine')=='Ollama' or not self.mac:
                    app.release()
        else:
            check(action=='managerList', _REVIEW)
        stop = threading.Event()
        self.job = (req,stop,action)
        app.workers.add(req)

        def progress(percent, message):
            if not stop.is_set():
                app.inbox.put(('managerProgress',stop,percent,message))

        def work():
            result = error = None
            try:
                if action == 'managerReview':
                    result = orchard_ollama.review(op,name)
                else:
                    notice = ''
                    if action == 'managerApply':
                        notice = orchard_ollama.execute(plan,stop,progress)
                    try:
                        items = orchard_ollama.inventory()
                    except ValueError:
                        items = None
                    result = (items,notice,lmx_catalog.scan() if self.mac else None)
            except ValueError as exc:
                error = str(exc)
            except Exception:
                error = 'Não foi possível concluir o pedido. Verifica o Ollama e atualiza os modelos.'
            app.inbox.put(('managerComplete',stop,result,error))

        try:
            threading.Thread(target=work,daemon=True).start()
        except Exception:
            self.job = None
            app.workers.discard(req)
            raise

    def complete(self, stop, result, error, emit):
        if not self.job or self.job[1] is not stop:
            return
        req, _, action = self.job
        self.job = None
        app = self.app
        app.workers.discard(req)
        if app.db is None or stop.is_set():
            return emit(id=req,error='Pedido interrompido. Atualiza a lista para confirmar o estado local.')
        if error:
            return emit(id=req,error=error)
        if action == 'managerReview':
            check(app.window_visible, _REVIEW)
            token = secrets.token_urlsafe(24)
            self.pending = (token, time.monotonic()+180, result)
            title = 'Transferir modelo?' if result['op']=='pull' else 'Remover modelo do Ollama?'
            return emit(id=req,result=dict(token=token,title=title,detail=result['detail']))
        items,notice,self.lmx = result
        self.online = items is not None
        if self.mac:
            self.catalog.update(items or {}, self.lmx, app.prefs.get('localMaxxerApproval',''))
        else:
            self.catalog.CATALOG = ollama_entries(items or {})
        if app.model and (not self.catalog.installed(app.model) or
                          self.mac and app.model.startswith(('mlx:', 'lmx:'))):
            app.release()
        with app.db:
            if self.mac and self.online and not app.prefs.get('useLocalOllama'):
                app.preferences(useLocalOllama=True)
            # Recuperar a escolha explícita se o motor estava desligado ao arrancar.
            row = app.db.execute("SELECT value FROM prefs WHERE key='model'").fetchone()
            if row:
                previous = json.loads(row[0])
                if self.catalog.installed(previous):
                    app.prefs['model'] = previous
            if action=='managerApply' and self.online and not self.catalog.installed(app.prefs['model']):
                available = self.catalog.available()
                app.preferences(model=available[0] if available else '')
            if self.online and app.prefs.get('autoModel') and not app.model_state(self.catalog.available())['autoCandidates']:
                app.preferences(autoModel=False)
            view = self._view(notice)
        return emit(id=req,result=view)
