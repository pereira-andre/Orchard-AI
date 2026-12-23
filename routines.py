"""Rotinas locais. Só o serviço escreve na base e só a interface concede autorizações."""
import hashlib
import json
import os
import secrets
import stat
import threading
import time
import unicodedata
import uuid
from datetime import datetime, timedelta

import files
import monitor


SCHEMA = """
CREATE TABLE IF NOT EXISTS routines(
    rid TEXT PRIMARY KEY, pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    config TEXT NOT NULL, revision TEXT NOT NULL, enabled INTEGER NOT NULL,
    due INTEGER NOT NULL, last INTEGER NOT NULL DEFAULT 0,
    failures INTEGER NOT NULL DEFAULT 0, marker TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'new', message TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS routine_history(
    id INTEGER PRIMARY KEY, rid TEXT NOT NULL REFERENCES routines(rid) ON DELETE CASCADE,
    at INTEGER NOT NULL, status TEXT NOT NULL, message TEXT NOT NULL, unread INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS routine_entries ON routine_history(rid,id);
"""
MAX_ROUTINES = 32
HISTORY = 20
REVIEW_SECONDS = 180
TIMEOUT = 35
MINUTE = 60_000
_EXPIRED = 'A autorização expirou ou os dados mudaram. Revê a tarefa novamente.'
_FOLDER = 'A pasta mudou. Edita a tarefa e volta a autorizar a leitura.'


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _text(value, limit, required=False, lines=False):
    _check(isinstance(value, str), 'O texto é inválido.')
    value = value.strip()
    _check(not required or value, 'Preenche os campos necessários.')
    _check(len(value) <= limit, f'Usa no máximo {limit} caracteres.')
    plain = value.replace('\n', ' ') if lines else value
    _check(plain.isprintable() and not files.HIDDEN.search(plain)
           and not files.CREDENTIAL.search(value),
           'Retira credenciais e caracteres ocultos.')
    return value


def _stamp():
    return uuid.uuid4().hex


def _when(config):
    schedule = config['schedule']
    if schedule == 'interval':
        return f"Agora e depois de {config['minutes']} em {config['minutes']} minutos."
    first = datetime.fromtimestamp(config['at'] / 1000)
    label = dict(once='Uma vez', daily='Diariamente', weekly='Semanalmente')[schedule]
    return f"{label} · {first:%d/%m/%Y às %H:%M} (hora local)."


def _following(config, now):
    """Após repouso, uma só execução vencida. Dias e semanas usam a hora local."""
    schedule = config['schedule']
    if schedule == 'once':
        return 0
    if schedule == 'interval':
        return now + config['minutes'] * MINUTE
    _check(schedule in ('daily', 'weekly'), 'Periodicidade inválida.')
    first = datetime.fromisoformat(config['_local'])
    today = datetime.fromtimestamp(now / 1000).date()
    delta = 7 if schedule == 'weekly' else 1
    elapsed = max(0, (today - first.date()).days)
    candidate = first + timedelta(days=elapsed // delta * delta)
    if round(candidate.timestamp() * 1000) <= now:
        candidate += timedelta(days=delta)
    return round(candidate.timestamp() * 1000)


def _text_path(path):
    parts = files._parts(path)
    _check(files._kind(parts[-1]) in files.TEXT | files.readers.READ_TEXT,
           'Escolhe um ficheiro de texto ou código.')
    return parts


def _file_scope(folder, path):
    """Inspeção dos metadados para identificar a pasta, sem ler o ficheiro antes da autorização."""
    parts = _text_path(path)
    with files._directory(folder, parts[:-1]) as (fd, chain):
        info = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
        _check(stat.S_ISREG(info.st_mode) and not files._hidden(info) and info.st_nlink == 1
               and info.st_dev == os.fstat(fd).st_dev and info.st_size <= files.MAX_INPUT,
               'Escolhe um ficheiro regular, sem atalhos, até 20 MiB.')
    return dict(folder=folder, chain=chain)


def _marker(config, cancel, fetch):
    """Saem do worker apenas a presença do termo ou o resumo digital do conteúdo."""
    if cancel.is_set():
        return None
    if config['kind'] == 'file':
        parts = _text_path(config['path'])
        scope = config['_scope']
        with files._directory(scope['folder'], parts[:-1]) as (fd, chain):
            _check(chain == scope['chain'], _FOLDER)
            if cancel.is_set():
                return None
            raw, _ = files._file(fd, parts[-1], files.MAX_INPUT)
        _check(raw is not None, 'Ficheiro indisponível.')
        files._extract(raw, files._kind(parts[-1]))
        return hashlib.sha256(raw).hexdigest()
    _check(config['kind'] == 'site', 'Tarefa inválida.')
    text = unicodedata.normalize('NFC', ' '.join(fetch(config['url'], cancel).split()))
    _check(text, 'A página não tem texto visível.')
    if config['term']:
        term = unicodedata.normalize('NFC', ' '.join(config['term'].split()))
        return 'yes' if term.casefold() in text.casefold() else 'no'
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _worker(config, cancel, fetch, inbox, revision):
    try:
        marker = _marker(config, cancel, fetch)
    except Exception:
        # Não propagar texto remoto, dados do ficheiro ou detalhes do sistema.
        marker = None
    inbox.put(('routine', revision, marker))


def _outcome(config, old, marker):
    if config['kind'] == 'reminder':
        return 'alert', config['note'] or config['name']
    if not marker:
        if config['kind'] == 'file':
            return 'error', 'Não foi possível ler o ficheiro de texto. Confere a pasta e o caminho.'
        return 'error', 'Não foi possível ler a página em segurança. Confere a ligação e o endereço.'
    if config['term']:
        present = marker == 'yes'
        if marker == old:
            return 'ok', 'O termo continua presente.' if present else 'O termo continua ausente.'
        if present:
            return 'alert', 'O termo foi encontrado.'
        if old:
            return 'changed', 'O termo deixou de aparecer.'
        return 'ok', 'O termo está ausente.'
    if not old:
        return 'ok', 'Referência inicial guardada.'
    if old == marker:
        return 'ok', 'Sem alterações.'
    return 'changed', ('O ficheiro mudou.' if config['kind'] == 'file'
                       else 'O texto visível da página mudou.')


class Scheduler:
    def __init__(self, host, *, clock=time.time, monotonic=time.monotonic, fetch=None):
        self.host = host
        self.clock = clock
        self.monotonic = monotonic
        self.fetch = fetch or monitor.fetch
        self.pending = self.job = None
        self.closed = False

    @property
    def db(self):
        # Ao ativar ou trocar o cofre, o serviço substitui a ligação.
        return self.host.db

    def now(self):
        return int(self.clock() * 1000)

    def reset_preview(self):
        self.pending = None

    def close(self):
        self.closed = True
        self.reset_preview()
        self._cancel()
        if self.job:
            # O monitor verifica o cancelamento e recolhe o subprocesso antes de sair.
            self.job['thread'].join(timeout=0.6)
            self.job = None

    def _cancel(self, rid=None):
        if self.job and (rid is None or self.job['rid'] == rid):
            self.job['cancel'].set()

    def _running(self, rid=None):
        return bool(self.job and (rid is None or self.job['rid'] == rid)
                    and not self.job['cancel'].is_set())

    def _get(self, rid):
        _check(isinstance(rid, str), 'Escolhe uma tarefa.')
        row = self.db.execute('SELECT * FROM routines WHERE rid=?', (rid,)).fetchone()
        _check(row, 'Esta tarefa já não existe.')
        return row

    def _folder(self, pid):
        row = self.db.execute('SELECT folder FROM projects WHERE id=?', (pid,)).fetchone()
        _check(row, 'O projeto já não existe.')
        return row[0]

    def _capacity(self):
        count = self.db.execute('SELECT count(*) FROM routines').fetchone()[0]
        _check(count < MAX_ROUTINES, 'Mantém até 32 tarefas. Apaga uma antes de criar outra.')

    def _preview(self, item):
        self.reset_preview()
        _check(isinstance(item, dict), 'Indica uma tarefa.')
        rid = item.get('rid')
        row = self._get(rid) if rid else None
        if not row:
            self._capacity()
        pid = _text(item.get('pid', row['pid'] if row else ''), 64, True)
        _check(not row or row['pid'] == pid, 'Mantém o projeto da tarefa.')
        folder = self._folder(pid)
        kind, schedule = item.get('kind'), item.get('schedule')
        _check(kind in ('site', 'file', 'reminder'), 'Tipo de tarefa inválido.')
        _check(schedule in ('interval', 'daily', 'weekly', 'once'), 'Periodicidade inválida.')
        config = dict(kind=kind, schedule=schedule, name=_text(item.get('name'), 64, True),
                      url='', path='', note='', term='', minutes=0, at=0)
        if schedule == 'interval':
            minutes = item.get('minutes')
            _check(type(minutes) is int and 15 <= minutes <= 10080,
                   'Escolhe um intervalo entre 15 e 10 080 minutos.')
            config['minutes'] = minutes
        else:
            at = item.get('at')
            _check(type(at) is int and self.now() < at < 253370764800000,
                   'Escolhe uma data e hora futuras.')
            config['at'] = at
            config['_local'] = datetime.fromtimestamp(at / 1000).isoformat()
        if kind == 'site':
            config['url'] = monitor.validate_url(_text(item.get('url'), 2048, True))
            config['term'] = _text(item.get('term', ''), 100)
            permission = ('Consultar apenas este endereço HTTPS, sem redirecionamentos nem sessão. '
                          'O site recebe o pedido e o teu IP. O Orchard compara o texto no Mac '
                          'e ignora instruções da página.\n' + config['url'])
        elif kind == 'file':
            config['path'] = '/'.join(files._parts(_text(item.get('path'), 512, True)))
            config['_scope'] = _file_scope(folder, config['path'])
            permission = ('Ler apenas este caminho para detetar alterações, sem guardar o conteúdo '
                          'nem o enviar para fora do Mac.\n' + os.path.join(folder, config['path']))
        else:
            config['note'] = _text(item.get('note', ''), 320, lines=True)
            permission = 'Mostrar o lembrete neste Mac. Sem acesso a ficheiros nem à Internet.'
        token = secrets.token_hex(24)
        self.pending = dict(config=config, token=token, rid=rid, pid=pid,
                            expires=self.monotonic()+REVIEW_SECONDS,
                            revision=row['revision'] if row else None)
        public = {k: v for k, v in config.items() if not k.startswith('_')}
        return dict(token=token, item=dict(public, rid=rid, pid=pid), permission=permission,
                    when=_when(config))

    def _approve(self, d):
        pending, self.pending = self.pending, None
        _check(pending and pending['token'] == d.get('token')
               and self.monotonic() < pending['expires'], _EXPIRED)
        _check(not (set(d) - {'action', 'id', 'token'}), _EXPIRED)
        rid, pid, config = pending['rid'], pending['pid'], pending['config']
        folder = self._folder(pid)
        if config['kind'] == 'file':
            _check(config['_scope'] == _file_scope(folder, config['path']), _FOLDER)
        now = self.now()
        if config['at']:
            _check(config['at'] > now and
                   datetime.fromtimestamp(config['at'] / 1000).isoformat() == config['_local'],
                   'Confirma novamente a data e a hora.')
        if rid:
            current = self._get(rid)
            _check(current['revision'] == pending['revision'], _EXPIRED)
            self._cancel(rid)
            self.db.execute('DELETE FROM routines WHERE rid=?', (rid,))
        else:
            self._capacity()
        self.db.execute('''INSERT INTO routines(rid,pid,config,revision,enabled,due)
                           VALUES (?,?,?,?,1,?)''',
                        (rid or _stamp(), pid, json.dumps(config, ensure_ascii=False),
                         _stamp(), config['at'] or now))

    def _public(self, row):
        config = json.loads(row['config'])
        rid = row['rid']
        history = [dict(h) for h in self.db.execute(
            'SELECT at,status,message,unread FROM routine_history WHERE rid=? ORDER BY id DESC', (rid,))]
        for h in history:
            h['unread'] = bool(h['unread'])
        running = self._running(rid)
        public = {k: v for k, v in config.items() if not k.startswith('_')}
        if config['schedule'] in ('daily', 'weekly'):
            # Apresentar a hora de parede escolhida, mesmo após uma mudança de fuso.
            public['at'] = round(datetime.fromisoformat(config['_local']).timestamp() * 1000)
        return dict(public, rid=rid, pid=row['pid'], enabled=bool(row['enabled'] or running),
                    running=running, next=row['due'], last=row['last'], history=history,
                    status='new' if running else row['status'],
                    message='A verificar…' if running else row['message'],
                    unread=sum(h['unread'] for h in history))

    def summary(self):
        total, active = self.db.execute('SELECT count(*),coalesce(sum(enabled),0) FROM routines').fetchone()
        unread = self.db.execute('SELECT count(*) FROM routine_history WHERE unread=1').fetchone()[0]
        running = int(self._running())
        if running and self.job['config']['schedule'] == 'once':
            active += 1
        return dict(total=total, active=active, running=running, unread=unread)

    def _list(self):
        rows = self.db.execute('SELECT * FROM routines ORDER BY rowid DESC')
        return dict(items=[self._public(row) for row in rows], summary=self.summary())

    def _notify(self, alert=None):
        payload = dict(summary=self.summary())
        if alert:
            payload['alert'] = alert
        self.host.routine_event(payload)

    def _pause(self, row, message='Tarefa em pausa.'):
        rid = row['rid']
        if not row['enabled'] and not self._running(rid):
            return
        self._cancel(rid)
        self.db.execute("""UPDATE routines SET enabled=0,revision=?,status='paused',message=?,due=?
                           WHERE rid=?""", (_stamp(), message, row['due'] or self.now(), rid))

    def project_changed(self, pid):
        if self.pending and self.pending['pid'] == pid:
            self.reset_preview()
        if self.job and self.job['pid'] == pid:
            if not self.db.execute('SELECT 1 FROM routines WHERE rid=?', (self.job['rid'],)).fetchone():
                self._cancel()
        for row in self.db.execute('SELECT * FROM routines WHERE pid=?', (pid,)).fetchall():
            if json.loads(row['config'])['kind'] == 'file':
                self._pause(row, _FOLDER)

    def _resume(self, row):
        _check(row['status'] == 'paused' and not self._running(row['rid']), 'Esta tarefa não está em pausa.')
        config = json.loads(row['config'])
        if config['kind'] == 'file':
            folder = self._folder(row['pid'])
            _check(config['_scope']['folder'] == folder and
                   config['_scope'] == _file_scope(folder, config['path']), _FOLDER)
        now = self.now()
        due = row['due']
        if due < now and config['schedule'] in ('daily', 'weekly'):
            due = _following(config, now)
        self.db.execute("""UPDATE routines SET enabled=1,revision=?,status='new',message='',failures=0,due=?
                           WHERE rid=?""", (_stamp(), max(now, due), row['rid']))

    def action(self, d):
        _check(not self.closed, 'As tarefas estão indisponíveis.')
        op = d['action']
        if op == 'routineList':
            return self._list()
        if op == 'routinePreview':
            return self._preview(d.get('item'))
        if op == 'routineDiscard':
            if self.pending and self.pending['token'] == d.get('token'):
                self.reset_preview()
            return self._list()
        if op == 'routineRun':
            row = self._get(d.get('rid'))
            _check(row['enabled'] or row['due'] == 0, 'Retoma primeiro a tarefa.')
            _check(not self.job or json.loads(row['config'])['kind'] == 'reminder',
                   'Espera que a verificação em curso termine.')
            self._start(row, self.now())
            return self._list()
        with self.db:
            if op == 'routineApprove':
                self._approve(d)
            elif op == 'routinePauseAll':
                self.reset_preview()
                for row in self.db.execute('SELECT * FROM routines').fetchall():
                    self._pause(row)
            elif op == 'routineReadAll':
                self.db.execute('UPDATE routine_history SET unread=0 WHERE unread=1')
            else:
                rid = d.get('rid')
                row = self._get(rid)
                if op == 'routineRead':
                    self.db.execute('UPDATE routine_history SET unread=0 WHERE rid=?', (rid,))
                elif op == 'routineDelete':
                    self._cancel(rid)
                    self.db.execute('DELETE FROM routines WHERE rid=?', (rid,))
                elif op == 'routinePause':
                    self._pause(row)
                elif op == 'routineResume':
                    self._resume(row)
                else:
                    raise ValueError('Pedido de tarefa desconhecido.')
        self._notify()
        return self._list()

    def tick(self):
        if self.closed:
            return
        if self._running() and self.monotonic() >= self.job['deadline']:
            self.job['timeout'] = True
            self._cancel()
        now = self.now()
        due = self.db.execute("""SELECT * FROM routines WHERE enabled=1 AND due<=?
                                 ORDER BY due,rowid""", (now,)).fetchall()
        # As verificações podem ser lentas. Um lembrete não depende da fila de rede.
        for row in due:
            if json.loads(row['config'])['kind'] == 'reminder':
                self._start(row, now)
                return
        if due and not self.job:
            self._start(due[0], now)

    def _start(self, row, now):
        config = json.loads(row['config'])
        rid = row['rid']
        if config['kind'] == 'file' and self._folder(row['pid']) != config['_scope']['folder']:
            _check(row['enabled'], _FOLDER)
            with self.db:
                self._pause(row, _FOLDER)
            self._notify()
            return
        revision = _stamp()
        due = _following(config, now)
        # Reservar a execução antes de tocar na rede. Uma reabertura não repete o mesmo pedido.
        with self.db:
            claimed = self.db.execute("""UPDATE routines SET last=?,due=?,enabled=?,revision=?,
                                         status='error',message='Verificação interrompida.'
                                         WHERE rid=? AND revision=?""",
                                      (now, due, int(bool(due)), revision, rid, row['revision']))
            if not claimed.rowcount:
                return
            if config['kind'] == 'reminder':
                alert = self._record(self._get(rid), config, '')
        if config['kind'] == 'reminder':
            self._notify(alert)
            return
        cancel = threading.Event()
        self.job = dict(revision=revision, rid=rid, pid=row['pid'], config=config,
                        cancel=cancel, deadline=self.monotonic()+TIMEOUT)
        thread = threading.Thread(target=_worker, daemon=True,
                                  args=(config, cancel, self.fetch, self.host.inbox, revision))
        self.job['thread'] = thread
        try:
            thread.start()
        except RuntimeError:
            self.complete(revision, None)
            return
        self._notify()

    def complete(self, revision, marker):
        job = self.job
        if not job or job['revision'] != revision:
            return
        self.job = None
        if self.closed or (job['cancel'].is_set() and not job.get('timeout')):
            return
        rid, config = job['rid'], job['config']
        if self.monotonic() >= job['deadline'] or job.get('timeout'):
            marker = None
        with self.db:
            row = self.db.execute('SELECT * FROM routines WHERE rid=? AND revision=?',
                                  (rid, revision)).fetchone()
            if not row:
                return
            alert = self._record(row, config, marker)
        self._notify(alert)

    def _record(self, row, config, marker):
        rid = row['rid']
        status, message = _outcome(config, row['marker'], marker)
        failures = row['failures'] + 1 if status == 'error' else 0
        # Notificar a primeira falha e a pausa automática, sem repetir o mesmo aviso no meio.
        unread = status != 'ok' and failures != 2
        enabled, due = row['enabled'], row['due']
        result = 'done' if not enabled and status != 'error' else status
        if enabled and failures >= 3:
            enabled, result = 0, 'paused'
            message += ' Tarefa em pausa após três falhas.'
        elif failures and config['schedule'] == 'interval':
            due = self.now() + config['minutes'] * MINUTE * (2 ** failures)
        self.db.execute('''UPDATE routines SET enabled=?,due=?,marker=?,failures=?,status=?,message=?
                           WHERE rid=?''', (enabled, due, marker or row['marker'], failures,
                                            result, message, rid))
        self.db.execute('INSERT INTO routine_history(rid,at,status,message,unread) VALUES (?,?,?,?,?)',
                        (rid, self.now(), status, message, int(unread)))
        self.db.execute('''DELETE FROM routine_history WHERE rid=? AND id NOT IN
                           (SELECT id FROM routine_history WHERE rid=? ORDER BY id DESC LIMIT ?)''',
                        (rid, rid, HISTORY))
        if unread:
            return dict(rid=rid, name=config['name'], message=message, status=status)
