"""Preparação do PC. O único pedido que pode instalar recebe um token de uso único."""
from orchard_language import tr
from dataclasses import dataclass
import http.client
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import threading
import time

import ollama_local
import pc_extras
import pc_recommend
import pc_runtime


_GIB = 1024**3


def _cancelled():
    return tr('Configuração cancelada. Os componentes já concluídos ficam disponíveis.', 'Setup canceled. Completed components are still available.')


def _changed():
    return tr('O estado da instalação mudou. Volta a verificar antes de autorizar.', 'The installation changed. Check again before authorizing.')


def _bad_model():
    return tr('O modelo não ficou disponível no Ollama local. Atualiza o Ollama e tenta novamente.', 'The model is not available in local Ollama. Update Ollama and try again.')


def _expired():
    return tr('A autorização expirou. Revê novamente a configuração.', 'Authorization expired. Review your setup again.')


def _check(cancel):
    if cancel.is_set():
        raise ValueError(_cancelled())


def _size(n):
    return f'{n/1e9:.2f} GB'.replace('.', tr(',', '.'))


def _known_binary():
    """Nunca aceitar da janela um caminho de executável, argumento ou URL."""
    if sys.platform == 'win32':
        roots = [Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData/Local') / 'Programs',
                 Path(os.environ.get('ProgramFiles',r'C:\Program Files'))]
        choices = [root / 'Ollama/ollama.exe' for root in roots]
    elif sys.platform == 'linux':
        choices = [Path('/usr/local/bin/ollama'), Path('/usr/bin/ollama')]
    else:
        return None
    for path in choices:
        try:
            if path.is_absolute() and path.is_file() and os.access(path, os.X_OK):
                exe = path.resolve(strict=True)
                if os.name == 'nt' or (exe.stat().st_uid == 0 and not exe.stat().st_mode & 0o022):
                    return exe
        except OSError:
            continue
    return None


def _probe(timeout=5):
    """São permitidas apenas consultas GET locais antes da confirmação."""
    conn = http.client.HTTPConnection('127.0.0.1',11434,timeout=timeout)
    try:
        conn.connect()
        if conn.sock:
            conn.sock.settimeout(min(timeout,2))
        conn.request('GET','/api/version')
        with conn.getresponse() as res:
            if res.status == 200:
                data = ollama_local._decode(res.read(4096))
                version = data.get('version')
                if isinstance(version,str) and version and len(version) <= 64 and version.isprintable():
                    return version
    except ConnectionRefusedError:
        return ''
    except (OSError,ValueError,http.client.HTTPException):
        pass
    finally:
        conn.close()
    raise ValueError(tr('A porta local 11434 está ocupada ou o Ollama não respondeu. Verifica o serviço e tenta novamente.', 'Local port 11434 is busy or Ollama did not respond. Check the service and try again.'))


def _pull(model, cancel, progress):
    if model not in pc_recommend.MODELS:
        raise ValueError(tr('Modelo não autorizado.', 'Model not authorized.'))
    _check(cancel)
    completed = {}
    success = False
    try:
        with ollama_local._response('/api/pull',dict(model=model,stream=True),cancel) as response:
            while True:
                _check(cancel)
                raw = response.readline(65537)
                if not raw or len(raw)>65536:
                    break
                msg = json.loads(raw)
                if not isinstance(msg,dict) or msg.get('error'):
                    raise ValueError(_bad_model())
                if msg.get('status')=='success':
                    success = True
                    break
                digest, count = msg.get('digest'), msg.get('completed')
                if isinstance(digest,str) and len(digest)<128 and type(count)==int and count>=0:
                    if len(completed)>256:
                        raise ValueError(_bad_model())
                    completed[digest] = count
                    progress(tr('A transferir ', 'Downloading ')+model, sum(completed.values()), pc_recommend.MODELS[model])
                elif msg.get('status') in ('verifying sha256 digest','writing manifest'):
                    progress(tr('A verificar o modelo…', 'Verifying the model…'))
    except (ValueError,OSError,http.client.HTTPException,RecursionError) as exc:
        _check(cancel)
        raise ValueError(tr('O Ollama não concluiu a transferência de ', 'Ollama could not finish downloading ')+model+tr('. Verifica a ligação, o espaço disponível e a versão do Ollama. Podes tentar novamente.', '. Check your connection, available disk space and Ollama version. You can try again.')) from exc
    _check(cancel)
    if not success or model not in ollama_local.discover():
        raise ValueError(_bad_model())


def _stop(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=2)
    except OSError:
        pass


def _spawn(exe, base, private):
    # As instalações já existentes mantêm os respetivos modelos e configuração.
    env = os.environ.copy()
    for key in ('OLLAMA_ORIGINS','OLLAMA_REMOTES','OLLAMA_SERVER_PRIVATE_KEY'):
        env.pop(key,None)
    env.update(OLLAMA_HOST='127.0.0.1:11434', OLLAMA_NO_CLOUD='1', OLLAMA_NOPRUNE='1', OLLAMA_KEEP_ALIVE='0')
    if private:
        folder = base / 'Models'
        if folder.is_symlink() or folder.is_junction():
            raise ValueError(tr('A pasta privada dos modelos foi alterada.', 'The private models folder changed.'))
        folder.mkdir(mode=0o700,exist_ok=True)
        env['OLLAMA_MODELS'] = str(folder)
    if getattr(sys,'frozen',False) and os.name!='nt':
        # Isolar as bibliotecas do executável externo das incluídas pelo PyInstaller.
        env.pop('LD_LIBRARY_PATH',None)
        if env.get('LD_LIBRARY_PATH_ORIG'):
            env['LD_LIBRARY_PATH'] = env['LD_LIBRARY_PATH_ORIG']
    return subprocess.Popen([str(exe),'serve'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,cwd=exe.parent,env=env,
                            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))


@dataclass(frozen=True)
class Plan:
    token: str
    expires: float
    source: str
    exe: Path | None
    model: str
    pull: bool
    extras: tuple
    required: int
    detail: str


class Setup:
    def __init__(self, base):
        self.base = Path(base)
        self.process = None
        self.managed = ''
        self.info = None
        self.plan = None
        self.cancel = threading.Event()
        self.closed = threading.Event()
        self.lock = threading.Lock()

    def close(self):
        self.closed.set()
        self.cancel.set()
        self.stop()

    def stop(self):
        with self.lock:
            proc, self.process = self.process, None
            self.managed = ''
        _stop(proc)

    def _launch(self, exe, private):
        with self.lock:
            _check(self.closed)
            _check(self.cancel)
            process = _spawn(exe,self.base,private)
            self.process = process
        try:
            deadline = time.monotonic()+12
            while time.monotonic()<deadline:
                _check(self.cancel)
                if process.poll() is not None:
                    break
                try:
                    if _probe(timeout=.4) and process.poll() is None:
                        self.managed = 'private' if private else 'system'
                        return
                except ValueError:
                    pass
                self.cancel.wait(0.16)
        except Exception:
            self.stop()
            raise
        self.stop()
        raise ValueError(tr('Não foi possível iniciar o Ollama. Verifica a instalação e a porta local 11434.', 'Could not start Ollama. Check the installation and local port 11434.'))

    def resume(self, source):
        """Só repor o serviço que o utilizador autorizou a acompanhar o Orchard."""
        if source not in ('private','system') or self.closed.is_set():
            return
        try:
            if not _probe():
                exe = pc_runtime.installed(self.base) if source=='private' else _known_binary()
                if exe:
                    self.cancel.clear()
                    self._launch(exe,source=='private')
        except (ValueError,OSError):
            # A aplicação continua a permitir o uso da biblioteca offline.
            return

    def inspect(self):
        self.plan = self.info = None
        version = _probe()
        exe = None
        if version:
            source = 'active'
        else:
            exe = pc_runtime.installed(self.base)
            if exe:
                source = 'private'
            else:
                exe = _known_binary()
                source = 'system' if exe else 'install'
        package = pc_runtime.package() if source=='install' else {}
        existing = list(ollama_local.discover()) if version else []
        hw = pc_recommend.hardware(self.base)
        reserve = package['requiredBytes']-package['bytes'] if package else 0
        options = pc_recommend.recommend(dict(hw,freeBytes=max(0,hw['freeBytes']-reserve)),existing)
        for option in options:
            required = self._required(package, 0 if option['installed'] else option['bytes'])
            if required>hw['freeBytes']:
                option.update(fits=False, reason=tr('Liberta espaço. A configuração requer até ', 'Free up space. Setup needs up to ')+_size(required)+tr(' livres.', ' free.'))
        info = dict(source=source, version=version, package=package, installed=existing, hardware=hw,
                    options=options, extras=pc_extras.inventory(), reserve=self._required(package,0))
        self.info = (info,exe,time.monotonic()+900)
        return info

    @staticmethod
    def _required(package, model_size):
        # O pacote comprimido é removido antes de começar a transferência do modelo.
        if not package:
            return model_size+_GIB if model_size else 0
        return package['requiredBytes'] + max(0, model_size - package['bytes']) + _GIB

    def preview(self, model, ids):
        self.plan = None
        if not self.info or time.monotonic()>self.info[2]:
            raise ValueError(_expired())
        info, exe, _ = self.info
        if (not isinstance(ids,list) or not all(isinstance(s,str) for s in ids)
                or len(ids)!=len(set(ids)) or not isinstance(model,str)):
            raise ValueError(tr('Seleção inválida.', 'Invalid selection.'))
        extras = [e for e in info['extras'] if e['id'] in ids and e['available'] and not e['installed']]
        if len(extras)!=len(ids):
            raise ValueError(tr('Os componentes selecionados não estão disponíveis.', 'The selected components are unavailable.'))
        # O valor "-" permite preparar apenas os extras. Nunca substitui o modelo atual.
        source = 'extras' if model=='-' else info['source']
        model = '' if source=='extras' else model
        if not model and (source in ('extras','active')) and not extras:
            raise ValueError(tr('Escolhe um modelo ou um componente para continuar.', 'Choose a model or component to continue.'))
        package = info['package'] if source=='install' else {}
        pull = bool(model and model not in info['installed'])
        if pull and not any(o['model']==model and o['fits'] for o in info['options']):
            raise ValueError(tr('Escolhe uma das recomendações disponíveis.', 'Choose one of the available recommendations.'))
        model_size = pc_recommend.MODELS[model] if pull else 0
        required = self._required(package, model_size)
        if required and shutil.disk_usage(self.base).free < required:
            raise ValueError(tr('Liberta espaço antes de continuar. São necessários até ', 'Free up space before continuing. Setup needs up to ')+_size(required)+'.')
        lines = []
        if package:
            lines.append(tr(f"Instalar Ollama {pc_runtime.VERSION} de github.com/ollama/ollama ({_size(package['bytes'])}) na pasta privada do Orchard.", f"Install Ollama {pc_runtime.VERSION} from github.com/ollama/ollama ({_size(package['bytes'])}) in Orchard’s private folder."))
        if source in ('install','private','system'):
            lines.append(tr('Iniciar o Ollama local com o Orchard e pará-lo quando a aplicação fechar.', 'Start local Ollama with Orchard and stop it when the app quits.')+
                         (f'\n{exe}' if exe else ''))
        if model:
            if pull:
                lines.append(tr('Obter ', 'Download ')+model+tr(' pelo Ollama (cerca de ', ' via Ollama (about ')+_size(model_size)+tr(') se ainda não estiver instalado.', ') if it is not already installed.'))
            lines.append(tr('Usar ', 'Use ')+model+tr(' nas conversas. Os outros modelos mantêm-se.', ' for chats. Your other models will be kept.'))
        for e in extras:
            lines.append(e['title']+' — '+e['method'])
        if extras:
            lines.append(tr('O sistema pode pedir autorização de administrador e instalar dependências adicionais.', 'Your system may require administrator approval and install additional dependencies.'))
        if required:
            lines.append(tr('Espaço livre recomendado durante a instalação — ', 'Recommended free space during installation — ')+_size(required)+'.')
        token = secrets.token_urlsafe(32)
        detail = '\n\n'.join(lines)
        self.plan = Plan(token,time.monotonic()+300,source,exe,model,pull,tuple((e['id'],e['method']) for e in extras),required,detail)
        return dict(token=token,detail=detail,install=bool(package or pull or extras))

    def take(self, token):
        plan,self.plan = self.plan,None
        if not plan or not isinstance(token,str) or not token.isascii() or not secrets.compare_digest(plan.token,token) or time.monotonic()>plan.expires:
            raise ValueError(_expired())
        self.info = None
        self.cancel.clear()
        return plan

    def apply(self, plan, progress):
        _check(self.cancel)
        if plan.required and shutil.disk_usage(self.base).free < plan.required:
            raise ValueError(tr('Já não há espaço suficiente. Volta a verificar.', 'There is no longer enough space. Check again.'))
        if plan.source!='extras':
            live = bool(_probe())
            if live != (plan.source=='active'):
                raise ValueError(_changed())
            if not live:
                exe = pc_runtime.installed(self.base)
                if plan.source=='install':
                    if exe or _known_binary():
                        raise ValueError(_changed())
                    def transferred(n,total):
                        progress(tr('A transferir o Ollama', 'Downloading Ollama') if n<total else tr('A verificar e instalar o Ollama…', 'Verifying and installing Ollama…'),n,total)
                    progress(tr('A ligar ao repositório oficial do Ollama…', 'Connecting to the official Ollama repository…'))
                    exe = pc_runtime.install(self.base,self.cancel,transferred)
                else:
                    if plan.source=='system':
                        exe = _known_binary()
                    if not exe or exe!=plan.exe:
                        raise ValueError(_changed())
                _check(self.cancel)
                progress(tr('A iniciar o Ollama…', 'Starting Ollama…'))
                self._launch(exe,plan.source!='system')
            if plan.model and plan.model not in ollama_local.discover(before_pull=plan.model):
                if not plan.pull:
                    raise ValueError(_changed())
                progress(tr('A preparar ', 'Preparing ')+plan.model+'…')
                _pull(plan.model,self.cancel,progress)
            _check(self.cancel)
        if plan.extras:
            inventory = {e['id']:e for e in pc_extras.inventory()}
            ids = []
            for key,method in plan.extras:
                entry=inventory.get(key)
                if entry and entry['installed']:
                    continue
                if not entry or not entry['available'] or method!=entry['method']:
                    raise ValueError(_changed())
                ids.append(key)
            if ids:
                pc_extras.install(ids,self.cancel,progress)
        _check(self.cancel)
        return plan.model
