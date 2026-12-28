"""Observação local, apenas durante a sessão. Nunca abre uma ligação nem lê argumentos."""
from collections import deque
import csv
from dataclasses import dataclass
import os
from pathlib import Path
import queue
import re
import stat
import subprocess
import sys
import threading
import time

from orchard_language import tr, english

ACTIONS=frozenset(('guardianState','guardianStart','guardianCheck','guardianReset','guardianStop','guardianRead'))
INTERVAL=300
MAX_ENTRIES=8192
MAX_BYTES=4*1024*1024


def _label(name):
    value=re.sub(r'[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]','',name)
    return ' '.join(value.split())[:90]


def _windows(name):
    # Não procurar executáveis na pasta do projeto nem no PATH da pessoa.
    import ctypes
    buf=ctypes.create_unicode_buffer(32768)
    length=ctypes.windll.kernel32.GetSystemDirectoryW(buf,len(buf))
    if not 0<length<len(buf):
        raise OSError
    return str(Path(buf.value)/name)


def _output(command):
    result=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                          timeout=5,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if not result.stdout or len(result.stdout)>MAX_BYTES:
        raise ValueError
    return result.stdout.decode('oem' if os.name=='nt' else 'utf8','replace')


def _processes():
    if os.name=='nt':
        text=_output([_windows('tasklist.exe'),'/fo','csv','/nh'])
        names=[row[0] for row in csv.reader(text.splitlines()) if len(row)>1 and row[1].isdigit()]
    elif sys.platform=='darwin':
        # -c devolve o nome do executável e omite a linha de comandos.
        names=_output(['/bin/ps','-acx','-o','comm=']).splitlines()
    else:
        names=_output(['/bin/ps','-e','-o','comm=']).splitlines()
    if not names or len(names)>MAX_ENTRIES:
        raise ValueError
    return {name for row in names if (name:=_label(os.path.basename(row)))}


def _network_text(text, windows):
    # Guardar apenas a contagem de pares TCP e portas locais em escuta.
    # Os endereços de ambas as pontas são descartados.
    count,ports,seen=0,set(),False
    for line in text.splitlines():
        bits=line.split()
        if not bits or bits[0].lower() not in ('tcp','tcp4','tcp6'):
            continue
        if windows and len(bits)>=4:
            local,remote,state=bits[1:4]
            port=local.rsplit(':',1)[-1]
            # O endereço remoto com porta 0 identifica a escuta mesmo em idiomas diferentes.
            listening=remote.endswith(':0')
            linked=not listening and state.upper() not in ('TIME_WAIT','CLOSE_WAIT','CLOSED')
        elif not windows and len(bits)>=6:
            local,state=bits[3],bits[5]
            port=local.rsplit('.',1)[-1]
            listening=state=='LISTEN'
            linked=state=='ESTABLISHED'
        else:
            continue
        if not port.isdecimal() or not 1<=int(port)<=65535:
            continue
        seen=True
        if listening:
            ports.add(int(port))
        if linked:
            count+=1
    if not seen and re.search(r'(?im)^\s*tcp[46]?\s+',text):
        raise ValueError
    return count,ports


def _linux_tcp(text):
    count,ports=0,set()
    for line in text.splitlines()[1:]:
        fields=line.split()
        if len(fields)<4:
            raise ValueError
        if fields[3]=='0A':
            ports.add(int(fields[1].rsplit(':',1)[-1],16))
        elif fields[3]=='01':
            count+=1
    return count,ports


def _network():
    if os.name=='nt':
        return _network_text(_output([_windows('netstat.exe'),'-an']),True)
    if sys.platform=='darwin':
        return _network_text(_output(['/usr/sbin/netstat','-an','-p','tcp']),False)
    count,ports=0,set()
    for name in ('tcp','tcp6'):
        path=Path('/proc/net')/name
        if name=='tcp6' and not path.exists():
            continue
        with path.open('rb') as stream:
            raw=stream.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:
            raise ValueError
        total,open_ports=_linux_tcp(raw.decode('ascii'))
        count+=total
        ports.update(open_ports)
    return count,ports


def _startup_paths():
    home=Path.home()
    if os.name=='nt':
        import winreg
        # A lista de ficheiros é complementada abaixo pelos nomes das entradas Run.
        suffix='Microsoft/Windows/Start Menu/Programs/Startup'
        for var,group in [('APPDATA','Iniciar'),('PROGRAMDATA','Iniciar geral')]:
            folder=os.environ.get(var,'')
            if folder and Path(folder).is_absolute() and not folder.startswith(('\\\\','//')):
                yield group,Path(folder)/suffix
    elif sys.platform=='darwin':
        yield 'Utilizador',home/'Library/LaunchAgents'
        yield 'Agentes',Path('/Library/LaunchAgents')
        yield 'Serviços',Path('/Library/LaunchDaemons')
    else:
        yield 'Sessão',home/'.config/autostart'
        yield 'Sistema',Path('/etc/xdg/autostart')
        yield 'Serviços',home/'.config/systemd/user'


def _startup():
    entries={}
    for group,folder in _startup_paths():
        try:
            if folder.is_symlink() or (os.name=='nt' and folder.is_junction()):
                continue
            with os.scandir(folder) as directory:
                for file in directory:
                    if file.name.startswith('.'):
                        continue
                    info=file.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode):
                        entries[group+' · '+_label(file.name)]=(info.st_size,info.st_mtime_ns)
                    if len(entries)>MAX_ENTRIES:
                        raise ValueError
        except FileNotFoundError:
            continue
    if os.name=='nt':
        import winreg
        for hive,group in ((winreg.HKEY_CURRENT_USER,'Conta'),(winreg.HKEY_LOCAL_MACHINE,'Sistema')):
            for name in ('Run','RunOnce'):
                try:
                    with winreg.OpenKey(hive,r'Software\Microsoft\Windows\CurrentVersion'+'\\'+name) as key:
                        _,total,changed=winreg.QueryInfoKey(key)
                        # Só metadados. O valor pode conter argumentos privados.
                        entries[group+' · '+name]=(total,changed)
                except FileNotFoundError:
                    continue
    return entries


@dataclass
class Reading:
    processes: set | None
    network: tuple | None
    startup: dict | None
    at: int

    def summary(self):
        return dict(at=self.at,processes=None if self.processes is None else len(self.processes),
                    connections=None if not self.network else self.network[0],
                    listeners=None if not self.network else len(self.network[1]),
                    startup=None if self.startup is None else len(self.startup))


def _probe(cancel, output):
    values=[]
    for reader in (_processes,_network,_startup):
        if cancel.is_set():
            return
        try:
            values.append(reader())
        except Exception:
            # Nunca apresentar caminhos, argumentos ou erros brutos.
            values.append(None)
    if not cancel.is_set():
        output.put(Reading(*values,int(time.time()*1000)))


def _few(items):
    values=sorted(str(x) for x in items)
    return ', '.join(values[:6])+(tr(' e mais '+str(len(values)-6), ' and '+str(len(values)-6)+' more') if len(values)>6 else '')


def _startup_label(entry):
    # Os grupos fazem parte da referência. Só traduzir a etiqueta depois da comparação.
    if not english():
        return entry
    group, separator, name = entry.partition(' · ')
    groups = {'Iniciar':'Startup', 'Iniciar geral':'All users startup', 'Utilizador':'User',
              'Agentes':'Agents', 'Serviços':'Services', 'Sessão':'Session',
              'Sistema':'System', 'Conta':'Account'}
    return groups.get(group, group)+separator+name if separator else entry


def _changes(reference, latest):
    changes=[]
    if reference.processes is not None and latest.processes is not None:
        added=latest.processes-reference.processes
        if added:
            changes.append(dict(title=tr('Programas novos em execução', 'New running programs'),items=_few(added),
                why=tr('Podem ser aplicações ou serviços que entretanto abriste. Se não os reconheceres, confirma a origem no gestor de processos do sistema.',
                       'These may be apps or services you opened recently. If you do not recognize '
                       'one, check its origin in the system process manager.')))
    if reference.network is not None and latest.network is not None:
        total,ports=latest.network
        old,previous=reference.network
        if ports-previous:
            changes.append(dict(title=tr('Novas portas TCP em escuta', 'New listening TCP ports'),items=_few(ports-previous),
                why=tr('Uma aplicação passou a aceitar ligações. A escuta pode ser apenas local. Confere se ativaste partilha ou um serviço.',
                       'An application started accepting connections. It may be listening locally '
                       'only. Check whether you enabled sharing or a service.')))
        if total>=max(25,old*2) and total-old>=15:
            changes.append(dict(title=tr('Subida de ligações TCP', 'Increase in TCP connections'),items=f'{old} → {total}',
                why=tr('Vários separadores ou sincronizações podem explicar a subida. Verifica a atividade de rede das aplicações.',
                       'Open browser tabs or sync activity may explain the increase. Check network '
                       'activity in your applications.')))
    if reference.startup is not None and latest.startup is not None:
        a,b=reference.startup,latest.startup
        changed={name for name in a.keys()|b.keys() if a.get(name)!=b.get(name)}
        if changed:
            changes.append(dict(title=tr('Alterações no arranque', 'Startup changes'),items=_few(_startup_label(entry) for entry in changed),
                why=tr('Uma instalação ou atualização pode ter mudado estes itens. Consulta as definições de arranque do sistema antes de decidir o que fazer.',
                       'An installation or update may have changed these entries. Check the system '
                       'startup settings before taking action.')))
    return changes


class Guard:
    def __init__(self):
        self.reference=self.last=None
        self.notices=deque(maxlen=20)
        self.unread=0
        self.cancel=threading.Event()
        self.pending=None
        self.due=0
        self.problem=False

    def request(self):
        if self.pending is not None:
            return
        results=queue.Queue(maxsize=1)
        threading.Thread(target=_probe,args=(self.cancel,results),daemon=True).start()
        self.pending=results

    def snapshot(self):
        return dict(enabled=True,busy=self.pending is not None,unread=self.unread,
                    reference=self.reference.summary() if self.reference else None,
                    last=self.last.summary() if self.last else None,problem=self.problem,
                    current=_changes(self.reference,self.last) if self.reference and self.last else [],
                    notices=list(self.notices))

    def receive(self,app):
        if self.pending is None:
            return
        try:
            latest=self.pending.get_nowait()
        except queue.Empty:
            return
        self.pending=None
        self.due=time.monotonic()+INTERVAL
        self.problem=any(value is None for value in (latest.processes,latest.network,latest.startup))
        if self.reference is None:
            self.reference=latest
            self.last=latest
            return
        earlier=self.last
        self.last=latest
        changes=_changes(earlier,latest)
        if changes:
            self.notices.appendleft(dict(at=latest.at,changes=changes))
            self.unread=min(len(self.notices),self.unread+1)
            app.notice_extension('guardianNotice',message=tr('O Guardian detetou alterações. Abre Ferramentas para as rever.',
                                     'Guardian detected changes. Open Tools to review them.'))


def tick(app):
    guard=getattr(app,'_guardian',None)
    if not guard or app.db is None:
        return
    if not app.window_visible and not app.prefs.get('routineBackground'):
        return
    guard.receive(app)
    if guard.pending is None and time.monotonic()>=guard.due:
        try:
            guard.request()
        except RuntimeError:
            guard.problem=True
            guard.due=time.monotonic()+INTERVAL


def close(app):
    guard=getattr(app,'_guardian',None)
    app._guardian=None
    if guard:
        guard.cancel.set()
        guard.reference=guard.last=guard.pending=None
        guard.notices.clear()


def action(app,d):
    op=d['action']
    if app.db is None or op not in ACTIONS:
        raise ValueError(tr('Desbloqueia o Orchard para consultar o Guardian.', 'Unlock Orchard to view Guardian.'))
    guard=getattr(app,'_guardian',None)
    if op=='guardianStop':
        close(app)
        return dict(enabled=False)
    if not app.window_visible:
        raise ValueError(tr('Abre a janela para gerir o Guardian.', 'Open the window to manage Guardian.'))
    if op in ('guardianStart','guardianReset'):
        if d.get('confirmed') is not True:
            raise ValueError(tr('Confirma primeiro a observação local desta sessão.',
                                'Confirm local monitoring for this session first.'))
        if (op=='guardianStart')!=(guard is None):
            raise ValueError(tr('Confere o estado atual do Guardian.', 'Check the current Guardian status.'))
        if guard and guard.pending is not None:
            raise ValueError(tr('Aguarda a leitura em curso.', 'Wait for the current scan to finish.'))
        new=Guard()
        new.request()
        close(app)
        app._guardian=new
        return new.snapshot()
    if not guard:
        return dict(enabled=False)
    guard.receive(app)
    if op=='guardianRead':
        guard.unread=0
    if op=='guardianCheck' and guard.pending is None:
        if guard.due>time.monotonic()+INTERVAL-5:
            raise ValueError(tr('A última leitura foi há menos de cinco segundos.',
                                'The last scan was less than five seconds ago.'))
        guard.request()
    return guard.snapshot()
