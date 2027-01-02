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

from orchard_language import tr
import files
import monitor
import routine_details as details
import mesa_delivery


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
CREATE TABLE IF NOT EXISTS routine_samples(
    rid TEXT PRIMARY KEY REFERENCES routines(rid) ON DELETE CASCADE,
    value TEXT NOT NULL, cropped INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS routine_observations(
    entry INTEGER PRIMARY KEY REFERENCES routine_history(id) ON DELETE CASCADE,
    price INTEGER, old_text TEXT, new_text TEXT, cropped INTEGER
);
CREATE TABLE IF NOT EXISTS routine_follow(
    rid TEXT PRIMARY KEY REFERENCES routines(rid) ON DELETE CASCADE, due INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS routine_counts(
    digest TEXT REFERENCES routines(rid) ON DELETE CASCADE,
    source TEXT REFERENCES routines(rid) ON DELETE CASCADE,
    checks INTEGER, matches INTEGER, failed INTEGER, reminders INTEGER,
    PRIMARY KEY(digest,source)
);
"""
MAX_ROUTINES = 32
HISTORY = 20
REVIEW_SECONDS = 180
TIMEOUT = 35
MINUTE = 60_000
_EXPIRED = ('A autorização expirou ou os dados mudaram. Revê a tarefa novamente.',
           'Permission expired or the data changed. Review the task again.')
_FOLDER = ('A pasta mudou. Edita a tarefa e volta a autorizar a leitura.', 'The folder changed. Edit the task to allow reading again.')


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _text(value, limit, required=False, lines=False):
    _check(isinstance(value, str), tr('O texto é inválido.', 'Invalid text.'))
    value = value.strip()
    _check(not required or value, tr('Preenche os campos necessários.', 'Fill in the required fields.'))
    _check(len(value) <= limit, tr(f'Usa no máximo {limit} caracteres.', f'Use up to {limit:,} characters.'))
    plain = value.replace('\n', ' ') if lines else value
    _check(plain.isprintable() and not files.HIDDEN.search(plain)
           and not files.CREDENTIAL.search(value),
           tr('Retira credenciais e caracteres ocultos.', 'Remove credentials and hidden characters.'))
    return value


def _stamp():
    return uuid.uuid4().hex


def _encoded(config):
    # Uma versão anterior só conhece os três tipos originais. Ao abrir o mesmo
    # histórico nessa versão, uma regra avançada é apenas um aviso local.
    if config['kind'] == 'digest' or any(config.get(k) for k in ('keepDiff','priceBelow','followMinutes')):
        config = dict(config, _advanced=config, kind='reminder', path='', url='', term='',
                      note=tr('Abre o Orchard 2.6 ou posterior para executar esta automatização.', 'Open Orchard 2.6 or later to run this automation.'))
    return json.dumps(config, ensure_ascii=False)


def _config(row):
    config = json.loads(row['config'])
    return config.get('_advanced',config)


def permissions(config):
    """Describe the same scope during creation, review and reauthorization."""
    kind = config['kind']
    keep, target, follow = config.get('keepDiff'), config.get('priceBelow'), config.get('followMinutes')
    if kind == 'site':
        permission = (tr('Consultar apenas este endereço HTTPS, sem redirecionamentos nem sessão. '
                      'O site recebe o pedido e o teu IP. O Orchard compara o texto localmente '
                      'e ignora instruções da página.\n',
                      'Check only this HTTPS URL, without redirects or a signed-in session. The site receives your request and IP address. Orchard compares text locally and ignores instructions on the page.\n') + config['url'])
        if target:
            permission += (tr('\nGuardar no histórico o preço observado em euros. Avisar na primeira leitura abaixo de ',
                           '\nSave the observed price in euros in the history. Alert on the first reading below ')
                           + details.euros(target) + tr(' e sempre que o preço volte a descer abaixo desse limite.', ' and whenever the price drops below that limit again.'))
            if config['term']:
                permission += tr(' Procurar o preço até 80 caracteres após a expressão «', ' Look for the price within 80 characters after “') + config['term'] + tr('».', '”.')
    elif kind == 'file':
        folder = config['_scope']['folder']
        privacy = tr('sem enviar o conteúdo para fora do computador.', 'without sending content off this computer.') if keep else tr('sem guardar nem enviar o conteúdo.', 'without saving or sending its contents.')
        permission = (tr('Ler apenas este caminho para detetar alterações, ', 'Read only this path to detect changes, ') + privacy
                      + '\n' + os.path.join(folder, config['path']))
    elif kind == 'digest':
        permission = (tr('Contar as verificações, os avisos, as falhas e os lembretes das automatizações deste projeto '
                      'desde a ativação ou o último resumo. Sem consultar páginas ou ficheiros.',
                      'Count checks, alerts, failures and reminders from automations in this project since activation or the previous summary. No pages or files will be accessed.'))
    else:
        permission = tr('Mostrar o lembrete neste computador. Sem acesso a ficheiros nem à Internet.',
                     'Show the reminder on this computer. No file or Internet access.')
    if keep:
        permission += (tr('\nGuardar localmente até 4096 caracteres da referência e até 320 de cada versão '
                       'por alteração nas últimas 20 entradas. Os excertos podem incluir dados pessoais.',
                       '\nSave up to 4,096 baseline characters and up to 320 characters of each version per change in the last 20 entries on this computer. Excerpts may contain personal data.'))
    if follow:
        permission += (tr(f'\nApós um aviso de alteração ou condição atingida, lembrar novamente daqui a {follow} minutos. '
                       'Apenas um lembrete pendente. Colocar em pausa cancela-o.',
                       f'\nAfter an alert about a change or a condition being met, remind me again in {follow} minutes. Only one reminder can be pending. Pausing cancels it.'))
    return permission


def _when(config):
    schedule = config['schedule']
    if schedule == 'interval':
        return tr(f"Agora e depois de {config['minutes']} em {config['minutes']} minutos.", f"Run now, then every {config['minutes']} minutes.")
    first = datetime.fromtimestamp(config['at'] / 1000)
    label = dict(once=tr('Uma vez', 'Once'), daily=tr('Diariamente', 'Daily'), weekly=tr('Semanalmente', 'Weekly'))[schedule]
    return tr(f"{label} · {first:%d/%m/%Y às %H:%M} (hora local).", f"{label} · {first:%Y-%m-%d at %H:%M} (local time).")


def _following(config, now):
    """Após repouso, uma só execução vencida. Dias e semanas usam a hora local."""
    schedule = config['schedule']
    if schedule == 'once':
        return 0
    if schedule == 'interval':
        return now + config['minutes'] * MINUTE
    _check(schedule in ('daily', 'weekly'), tr('Periodicidade inválida.', 'Invalid frequency.'))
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
           tr('Escolhe um ficheiro de texto ou código.', 'Choose a text or code file.'))
    return parts


def _file_scope(folder, path):
    """Inspeção dos metadados para identificar a pasta, sem ler o ficheiro antes da autorização."""
    parts = _text_path(path)
    with files._directory(folder, parts[:-1]) as (fd, chain):
        info = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
        _check(stat.S_ISREG(info.st_mode) and not files._hidden(info) and info.st_nlink == 1
               and info.st_dev == os.fstat(fd).st_dev and info.st_size <= files.MAX_INPUT,
               tr('Escolhe um ficheiro regular, sem atalhos, até 20 MiB.', 'Choose a regular file up to 20 MiB, without shortcuts.'))
    return dict(folder=folder, chain=chain)


def _marker(config, cancel, fetch):
    """O texto só sai da tarefa em excertos limitados e previamente autorizados."""
    if cancel.is_set():
        return None
    if config['kind'] == 'file':
        parts = _text_path(config['path'])
        scope = config['_scope']
        with files._directory(scope['folder'], parts[:-1]) as (fd, chain):
            _check(chain == scope['chain'], tr(*_FOLDER))
            if cancel.is_set():
                return None
            raw, _ = files._file(fd, parts[-1], files.MAX_INPUT)
        _check(raw is not None, tr('Ficheiro indisponível.', 'File unavailable.'))
        text = files._extract(raw, files._kind(parts[-1]))
        value = hashlib.sha256(raw).hexdigest()
    else:
        _check(config['kind'] == 'site', tr('Tarefa inválida.', 'Invalid task.'))
        text = unicodedata.normalize('NFC', ' '.join(fetch(config['url'], cancel).split()))
        _check(text, tr('A página não tem texto visível.', 'The page has no visible text.'))
        if config.get('priceBelow'):
            price = details.price(text,config['term'])
            if price is None:
                return None
            value = str(price)
        elif config['term']:
            term = unicodedata.normalize('NFC', ' '.join(config['term'].split()))
            value = 'yes' if term.casefold() in text.casefold() else 'no'
        else:
            value = hashlib.sha256(text.encode('utf-8')).hexdigest()
    return details.observe(value,text) if config.get('keepDiff') else value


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
            return 'error', tr('Não foi possível ler o ficheiro de texto. Confere a pasta e o caminho.', 'Could not read the text file. Check the folder and path.')
        if config.get('priceBelow'):
            return 'error', tr('Não consegui confirmar um preço único em euros. Verifica a página e a expressão.',
                            'Could not identify a single price in euros. Check the page and phrase.')
        return 'error', tr('Não foi possível ler a página em segurança. Confere a ligação e o endereço.',
                        'Could not safely read the page. Check the connection and URL.')
    if config.get('priceBelow'):
        amount = int(marker)
        threshold = config['priceBelow']
        price = details.euros(amount)
        if amount < threshold:
            if not old or int(old) >= threshold:
                return 'alert', tr(f'{price} · abaixo de {details.euros(threshold)}.', f'{price} · below {details.euros(threshold)}.')
            return 'ok', tr(f'{price} · continua abaixo do limite.', f'{price} · still below the limit.')
        return 'ok', tr(f'{price} · o preço ainda não está abaixo do limite.', f'{price} · price is not yet below the limit.')
    if config['term']:
        present = marker == 'yes'
        if marker == old:
            return 'ok', tr('O termo continua presente.', 'The phrase is still present.') if present else tr('O termo continua ausente.', 'The phrase is still absent.')
        if present:
            return 'alert', tr('O termo foi encontrado.', 'The phrase was found.')
        if old:
            return 'changed', tr('O termo deixou de aparecer.', 'The phrase disappeared.')
        return 'ok', tr('O termo está ausente.', 'The phrase is absent.')
    if not old:
        return 'ok', tr('Referência inicial guardada.', 'Initial baseline saved.')
    if old == marker:
        return 'ok', tr('Sem alterações.', 'No changes.')
    return 'changed', (tr('O ficheiro mudou.', 'The file changed.') if config['kind'] == 'file'
                       else tr('O texto visível da página mudou.', 'The visible text on the page changed.'))


class Scheduler:
    def __init__(self, host, *, clock=time.time, monotonic=time.monotonic, fetch=None):
        self.host = host
        self.clock = clock
        self.monotonic = monotonic
        self.fetch = fetch or monitor.fetch
        self.pending = self.job = self.control_review = None
        self.closed = False
        # The scheduler also runs standalone with only the routines schema.
        self.tables = {r[0] for r in self.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('orchard_circuits','orchard_rules')")}

    @property
    def db(self):
        # Ao ativar ou trocar o cofre, o serviço substitui a ligação.
        return self.host.db

    def now(self):
        return int(self.clock() * 1000)

    def reset_preview(self):
        self.pending = self.control_review = None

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
        _check(isinstance(rid, str), tr('Escolhe uma tarefa.', 'Choose a task.'))
        row = self.db.execute('SELECT * FROM routines WHERE rid=?', (rid,)).fetchone()
        _check(row, tr('Esta tarefa já não existe.', 'This task no longer exists.'))
        return row

    def _folder(self, pid):
        row = self.db.execute('SELECT folder FROM projects WHERE id=?', (pid,)).fetchone()
        _check(row, tr('O projeto já não existe.', 'The project no longer exists.'))
        return row[0]

    def _capacity(self):
        count = self.db.execute('SELECT count(*) FROM routines').fetchone()[0]
        _check(count < MAX_ROUTINES, tr('Mantém até 32 tarefas. Apaga uma antes de criar outra.', 'You can have up to 32 tasks. Delete one before creating another.'))

    def _preview(self, item):
        self.reset_preview()
        _check(isinstance(item, dict), tr('Indica uma tarefa.', 'Specify a task.'))
        rid = item.get('rid')
        row = self._get(rid) if rid else None
        if not row:
            self._capacity()
        pid = _text(item.get('pid', row['pid'] if row else ''), 64, True)
        _check(not row or row['pid'] == pid, tr('Mantém o projeto da tarefa.', 'Keep the task in its original project.'))
        folder = self._folder(pid)
        kind, schedule = item.get('kind'), item.get('schedule')
        _check(kind in ('site', 'file', 'reminder', 'digest'), tr('Tipo de tarefa inválido.', 'Invalid task type.'))
        _check(schedule in ('interval', 'daily', 'weekly', 'once'), tr('Periodicidade inválida.', 'Invalid frequency.'))
        enabled = kind in ('site','file')
        keep = item.get('keepDiff',False)
        target = item.get('priceBelow',0)
        follow = item.get('followMinutes',0)
        _check(type(keep) is bool and (not keep or enabled), tr('Escolhe uma página ou ficheiro para guardar diferenças.', 'Choose a page or file to save changes.'))
        _check(type(target) is int and (not target or kind=='site' and 1 <= target <= details.MAX_PRICE),
               tr('Indica um preço válido em euros para o site.', 'Enter a valid website price in euros.'))
        _check(type(follow) is int and (not follow or enabled and schedule!='once' and 15 <= follow <= 10080),
               tr('O lembrete adicional requer uma verificação recorrente e um prazo entre 15 e 10 080 minutos.',
               'An additional reminder requires a recurring check and a delay between 15 and 10,080 minutes.'))
        _check(kind!='digest' or schedule in ('daily','weekly'), tr('Escolhe um resumo diário ou semanal.', 'Choose a daily or weekly summary.'))
        config = dict(kind=kind, schedule=schedule, name=_text(item.get('name'), 64, True),
                      url='', path='', note='', term='', minutes=0, at=0,
                      keepDiff=keep,priceBelow=target,followMinutes=follow)
        if schedule == 'interval':
            minutes = item.get('minutes')
            _check(type(minutes) is int and 15 <= minutes <= 10080,
                   tr('Escolhe um intervalo entre 15 e 10 080 minutos.', 'Choose an interval between 15 and 10,080 minutes.'))
            config['minutes'] = minutes
        else:
            at = item.get('at')
            _check(type(at) is int and self.now() < at < 253370764800000,
                   tr('Escolhe uma data e hora futuras.', 'Choose a date and time in the future.'))
            config['at'] = at
            config['_local'] = datetime.fromtimestamp(at / 1000).isoformat()
        if kind == 'site':
            config['url'] = monitor.validate_url(_text(item.get('url'), 2048, True))
            config['term'] = _text(item.get('term', ''), 100)
        elif kind == 'file':
            config['path'] = '/'.join(files._parts(_text(item.get('path'), 512, True)))
            config['_scope'] = _file_scope(folder, config['path'])
        elif kind == 'reminder':
            config['note'] = _text(item.get('note', ''), 320, lines=True)
        permission = permissions(config)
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
               and self.monotonic() < pending['expires'], tr(*_EXPIRED))
        _check(not (set(d) - {'action', 'id', 'token'}), tr(*_EXPIRED))
        rid, pid, config = pending['rid'], pending['pid'], pending['config']
        folder = self._folder(pid)
        if config['kind'] == 'file':
            _check(config['_scope'] == _file_scope(folder, config['path']), tr(*_FOLDER))
        now = self.now()
        if config['at']:
            _check(config['at'] > now and
                   datetime.fromtimestamp(config['at'] / 1000).isoformat() == config['_local'],
                   tr('Confirma novamente a data e a hora.', 'Confirm the date and time again.'))
        if rid:
            current = self._get(rid)
            _check(current['revision'] == pending['revision'], tr(*_EXPIRED))
            self._cancel(rid)
            self.db.execute('DELETE FROM routines WHERE rid=?', (rid,))
        else:
            self._capacity()
        self.db.execute('''INSERT INTO routines(rid,pid,config,revision,enabled,due)
                           VALUES (?,?,?,?,1,?)''',
                        (rid or _stamp(), pid, _encoded(config), _stamp(), config['at'] or now))

    def _public(self, row):
        config = _config(row)
        rid = row['rid']
        history = []
        for h in self.db.execute('''SELECT at,status,message,unread,price,old_text,new_text,cropped
            FROM routine_history LEFT JOIN routine_observations ON id=entry WHERE rid=? ORDER BY id DESC''', (rid,)):
            item = dict(at=h['at'],status=h['status'],message=h['message'],unread=bool(h['unread']))
            if h['price'] is not None:
                item['price'] = h['price']
            if h['old_text'] is not None:
                item['diff'] = dict(before=h['old_text'], after=h['new_text'], truncated=bool(h['cropped']))
            history.append(item)
        follow = self.db.execute('SELECT due FROM routine_follow WHERE rid=?',(rid,)).fetchone()
        running = self._running(rid)
        public = dict(keepDiff=False, priceBelow=0, followMinutes=0)
        public.update({k: v for k, v in config.items() if not k.startswith('_')})
        if config['schedule'] in ('daily', 'weekly'):
            # Apresentar a hora de parede escolhida, mesmo após uma mudança de fuso.
            public['at'] = round(datetime.fromisoformat(config['_local']).timestamp() * 1000)
        return dict(public, rid=rid, pid=row['pid'], enabled=bool(row['enabled'] or running),
                    running=running, next=row['due'], last=row['last'], history=history, followAt=follow[0] if follow else 0,
                    status='new' if running else row['status'],
                    message=tr('A verificar…', 'Checking…') if running else row['message'],
                    unread=sum(h['unread'] for h in history))

    def _active_agent(self):
        active = getattr(self.host, 'active', None) or {}
        return bool(active.get('agent') or active.get('team') or active.get('program'))

    def _others(self):
        host = self.host
        circuits = flows = 0
        if 'orchard_circuits' in self.tables:
            circuits = self.db.execute('SELECT count(*) FROM orchard_circuits WHERE minutes>0').fetchone()[0]
        if 'orchard_rules' in self.tables:
            flows = self.db.execute('SELECT count(*) FROM orchard_rules WHERE enabled=1').fetchone()[0]
        job = getattr(host, 'flow_job', None)
        flow_running = bool(job and not job[1].is_set())
        if flow_running and self.db.execute('SELECT 1 FROM orchard_rules WHERE id=? AND enabled=0',(job[0],)).fetchone():
            flows += 1  # A single run reserves its slot before doing any work.
        canvas = getattr(host, 'mesa_job', None)
        running = int(flow_running) + int(bool(canvas)) + int(self._active_agent())
        return dict(circuits=circuits, flows=flows, running=running)

    def pause_all(self):
        """One queue and one transaction for schedules, approvals and in-flight work."""
        self.reset_preview()
        for row in self.db.execute('SELECT * FROM routines').fetchall():
            self._pause(row)
        if 'orchard_rules' in self.tables:
            import orchard_flows
            orchard_flows.pause_all(self.host)
        if 'orchard_circuits' in self.tables:
            import mesa_store, mesa_run
            mesa_store.pause_all(self.host)
            if getattr(self.host, 'mesa_job', None):
                mesa_run.suspend(self.host)
        # A plain conversation, background monitoring and backups are independent.
        if self._active_agent():
            self.host.stop()

    def summary(self):
        total, active = self.db.execute('SELECT count(*),coalesce(sum(enabled),0) FROM routines').fetchone()
        unread = self.db.execute('SELECT count(*) FROM routine_history WHERE unread=1').fetchone()[0]
        running = int(self._running())
        if running and self.job['config']['schedule'] == 'once':
            active += 1
        other = self._others()
        scheduled = other['flows'] + other['circuits']
        result = dict(total=total+scheduled, active=active+scheduled, running=running+other['running'], unread=unread)
        canvas = mesa_delivery.unread(self.db)
        if canvas:
            result['canvas'] = canvas
            result['unread'] += sum(entry['count'] for entry in canvas)
        if scheduled or other['running']:
            result['other'] = other
        return result

    def _list(self):
        rows = self.db.execute('SELECT * FROM routines ORDER BY rowid DESC')
        return dict(items=[self._public(row) for row in rows], summary=self.summary())

    def _notify(self, alert=None):
        payload = dict(summary=self.summary())
        if alert:
            payload['alert'] = alert
        self.host.routine_event(payload)

    def _pause(self, row, message=None):
        if message is None:
            message = tr('Tarefa em pausa.', 'Task paused.')
        rid = row['rid']
        if not row['enabled'] and not self._running(rid):
            return
        self._cancel(rid)
        self._clear_pending(rid)
        self.db.execute("""UPDATE routines SET enabled=0,revision=?,status='paused',message=?,due=?
                           WHERE rid=?""", (_stamp(), message, row['due'] or self.now(), rid))

    def project_changed(self, pid):
        if self.pending and self.pending['pid'] == pid:
            self.reset_preview()
        if self.job and self.job['pid'] == pid:
            if not self.db.execute('SELECT 1 FROM routines WHERE rid=?', (self.job['rid'],)).fetchone():
                self._cancel()
        for row in self.db.execute('SELECT * FROM routines WHERE pid=?', (pid,)).fetchall():
            if _config(row)['kind'] == 'file':
                self._pause(row, tr(*_FOLDER))

    def _resume(self, row):
        _check(row['status'] == 'paused' and not self._running(row['rid']), tr('Esta tarefa não está em pausa.', 'This task is not paused.'))
        config = _config(row)
        if config['kind'] == 'file':
            folder = self._folder(row['pid'])
            _check(config['_scope']['folder'] == folder and
                   config['_scope'] == _file_scope(folder, config['path']), tr(*_FOLDER))
        now = self.now()
        due = row['due']
        self._clear_pending(row['rid'])
        if due < now and config['schedule'] in ('daily', 'weekly'):
            due = _following(config, now)
        self.db.execute("""UPDATE routines SET enabled=1,revision=?,status='new',message='',failures=0,due=?
                           WHERE rid=?""", (_stamp(), max(now, due), row['rid']))

    def action(self, d):
        _check(not self.closed, tr('As tarefas estão indisponíveis.', 'Tasks are unavailable.'))
        op = d['action']
        if op.startswith('routineControl'):
            import control_center
            return control_center.action(self, d)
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
            _check(row['enabled'] or row['due'] == 0, tr('Retoma primeiro a tarefa.', 'Resume the task first.'))
            _check(not self.job or _config(row)['kind'] in ('reminder','digest'),
                   tr('Espera que a verificação em curso termine.', 'Wait for the current check to finish.'))
            self._start(row, self.now(), manual=True)
            return self._list()
        with self.db:
            if op == 'routineApprove':
                self._approve(d)
            elif op == 'routinePauseAll':
                self.pause_all()
            elif op == 'routineReadAll':
                self.db.execute('UPDATE routine_history SET unread=0 WHERE unread=1')
                if mesa_delivery.unread(self.db):
                    self.db.execute('UPDATE orchard_mesa_inbox SET unread=0 WHERE unread=1')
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
                    raise ValueError(tr('Pedido de tarefa desconhecido.', 'Unknown task request.'))
        self._notify()
        return self._list()

    def tick(self):
        if self.closed:
            return
        if self._running() and self.monotonic() >= self.job['deadline']:
            self.job['timeout'] = True
            self._cancel()
        now = self.now()
        if self._follow(now):
            return
        due = self.db.execute("""SELECT * FROM routines WHERE enabled=1 AND due<=?
                                 ORDER BY due,rowid""", (now,)).fetchall()
        # As verificações podem ser lentas. Um lembrete não depende da fila de rede.
        for row in due:
            if _config(row)['kind'] in ('reminder','digest'):
                self._start(row, now)
                return
        if due and not self.job:
            self._start(due[0], now)

    def _start(self, row, now, manual=False):
        config = _config(row)
        rid = row['rid']
        if config['kind'] == 'file' and self._folder(row['pid']) != config['_scope']['folder']:
            _check(row['enabled'], tr(*_FOLDER))
            with self.db:
                self._pause(row, tr(*_FOLDER))
            self._notify()
            return
        revision = _stamp()
        extra = manual and config['schedule'] != 'once' and row['due'] > now
        due = row['due'] if extra else _following(config, now)
        # Reservar a execução antes de tocar na rede. Uma reabertura não repete o mesmo pedido.
        with self.db:
            claimed = self.db.execute("""UPDATE routines SET last=?,due=?,enabled=?,revision=?,
                                         status='error',message=?
                                         WHERE rid=? AND revision=?""",
                                      (now, due, int(bool(due)), revision, tr('Verificação interrompida.', 'Check interrupted.'),
                                       rid, row['revision']))
            if not claimed.rowcount:
                return
            local = config['kind'] in ('reminder','digest')
            if local:
                alert = self._record(self._get(rid), config, '')
        if local:
            self._notify(alert)
            return
        cancel = threading.Event()
        self.job = dict(revision=revision, rid=rid, pid=row['pid'], config=config,
                        cancel=cancel, deadline=self.monotonic()+TIMEOUT, extra=extra)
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
            alert = self._record(row, config, marker, extra=job['extra'])
        self._notify(alert)

    def _clear_pending(self, rid):
        self.db.execute('DELETE FROM routine_follow WHERE rid=?',(rid,))
        self.db.execute('DELETE FROM routine_counts WHERE digest=?',(rid,))

    def _count(self, row, status, reminder=False):
        # Os totais não dependem das 20 entradas visíveis por automatização. Revogar
        # uma origem apaga também a sua contribuição para o próximo resumo.
        values = (int(not reminder), int(not reminder and status in ('alert','changed')),
                  int(status=='error'), int(reminder))
        for digest in self.db.execute('SELECT rid,config FROM routines WHERE enabled=1 AND pid=?',(row['pid'],)):
            if _config(digest)['kind'] == 'digest':
                self.db.execute('''INSERT INTO routine_counts VALUES (?,?,?,?,?,?)
                    ON CONFLICT(digest,source) DO UPDATE SET checks=checks+excluded.checks,
                    matches=matches+excluded.matches,failed=failed+excluded.failed,
                    reminders=reminders+excluded.reminders''',(digest['rid'], row['rid'], *values))

    def _digest(self, rid):
        totals = self.db.execute('''SELECT sum(checks),sum(matches),sum(failed),sum(reminders)
            FROM routine_counts WHERE digest=?''',(rid,)).fetchone()
        self.db.execute('DELETE FROM routine_counts WHERE digest=?',(rid,))
        if not any(totals):
            return tr('Sem atividade das outras automatizações deste projeto desde o último resumo ou a ativação.',
                   'No activity from other automations in this project since the previous summary or activation.')
        labels = tr((('verificação','verificações'),('aviso','avisos'),('falha','falhas'),('lembrete','lembretes')),
                    (('check','checks'),('alert','alerts'),('failure','failures'),('reminder','reminders')))
        return ' · '.join(f'{n} {pair[n!=1]}' for n,pair in zip(totals,labels))

    def _history(self, rid, status, message, unread, *, price=None, diff=None):
        entry = self.db.execute('INSERT INTO routine_history(rid,at,status,message,unread) VALUES (?,?,?,?,?)',
                                (rid, self.now(), status, message, int(unread))).lastrowid
        if diff or price is not None:
            self.db.execute('INSERT INTO routine_observations VALUES (?,?,?,?,?)',
                            (entry,price,*(diff or (None,None,None))))
        self.db.execute('''DELETE FROM routine_history WHERE rid=? AND id NOT IN
                           (SELECT id FROM routine_history WHERE rid=? ORDER BY id DESC LIMIT ?)''',
                        (rid, rid, HISTORY))

    def _follow(self, now):
        row = self.db.execute('''SELECT r.* FROM routines r JOIN routine_follow f ON r.rid=f.rid
            WHERE f.due<=? AND r.enabled=1 ORDER BY f.due,r.rowid LIMIT 1''',(now,)).fetchone()
        if not row:
            return False
        config = _config(row)
        rid = row['rid']
        message = tr('Lembrete · Revê o aviso desta automatização.', 'Reminder · Review the alert for this automation.')
        with self.db:
            self.db.execute('DELETE FROM routine_follow WHERE rid=?',(rid,))
            self._history(rid,'alert',message,True)
            self._count(row,'alert',reminder=True)
            self.db.execute('UPDATE routines SET message=? WHERE rid=?',(message,rid))
        self._notify(dict(rid=rid,name=config['name'],message=message,status='alert'))
        return True

    def _record(self, row, config, marker, *, extra=False):
        rid = row['rid']
        value = marker.marker if isinstance(marker,details.Observation) else marker
        if config['kind']=='digest':
            status, message = 'alert', self._digest(rid)
        else:
            status, message = _outcome(config, row['marker'], value)
            self._count(row,status,reminder=config['kind']=='reminder')
        diff = price = None
        if isinstance(marker,details.Observation):
            diff, caution = details.compare(self.db,rid,marker)
            if caution:
                message += ' ' + caution
            elif status=='changed' and not diff:
                message += tr(' Sem diferença visível nos excertos disponíveis.', ' No visible difference in the available excerpts.')
        if config.get('priceBelow') and value:
            price = int(value)
        if config.get('followMinutes') and status in ('alert','changed'):
            self.db.execute('INSERT OR IGNORE INTO routine_follow VALUES(?,?)',
                            (rid,self.now()+config['followMinutes']*MINUTE))
        failures = row['failures'] + 1 if status == 'error' else 0
        # Notificar a primeira falha e a pausa automática, sem repetir o mesmo aviso no meio.
        unread = status != 'ok' and failures != 2
        enabled, due = row['enabled'], row['due']
        result = 'done' if not enabled and status != 'error' else status
        if enabled and failures >= 3:
            enabled, result = 0, 'paused'
            message += tr(' Tarefa em pausa após três falhas.', ' Task paused after three failures.')
            self._clear_pending(rid)
        elif failures and config['schedule'] == 'interval' and not extra:
            due = self.now() + config['minutes'] * MINUTE * (2 ** failures)
        self.db.execute('''UPDATE routines SET enabled=?,due=?,marker=?,failures=?,status=?,message=?
                           WHERE rid=?''', (enabled, due, value or row['marker'], failures,
                                            result, message, rid))
        self._history(rid,status,message,unread,price=price,diff=diff)
        if unread:
            return dict(rid=rid, name=config['name'], message=message, status=status)
