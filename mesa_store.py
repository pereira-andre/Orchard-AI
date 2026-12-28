"""Circuitos da Mesa. Só a fila do serviço acede ao cofre e altera autorizações."""
import json
from pathlib import Path
import secrets
import time

import files
import mesa_engine
import monitor
import orchard_hub as hub
import routines


ACTIONS = {'mesaList', 'mesaSave', 'mesaDelete', 'mesaSchedule', 'mesaReview', 'mesaImport', 'mesaExport'}
MAX_JSON = 2 * 1024 * 1024
_INVALID_JSON = 'Escolhe um ficheiro JSON da Mesa do Orchard, versão 1, até 2 MiB.'
_STALE = 'O circuito mudou. Volta a abri-lo antes de continuar.'
_EXPIRED = 'A autorização expirou ou o pedido mudou. Volta a rever os acessos.'
_INCOMPATIBLE = 'Este circuito é incompatível ou está danificado.'
_FOLDER = 'A pasta mudou. Revê os acessos antes de voltar a agendar.'
_INTERVALS = {60: 'de hora a hora', 360: 'a cada 6 horas', 1440: 'a cada 24 horas'}
check = hub.check


def schema(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS orchard_circuits (
            id TEXT NOT NULL PRIMARY KEY, pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            name TEXT NOT NULL, spec TEXT NOT NULL, revision TEXT NOT NULL,
            minutes INTEGER NOT NULL DEFAULT 0, due INTEGER NOT NULL DEFAULT 0,
            scope TEXT NOT NULL DEFAULT '', failures INTEGER NOT NULL DEFAULT 0,
            last TEXT NOT NULL DEFAULT '', lastAt INTEGER NOT NULL DEFAULT 0
        )""")


def _now():
    return int(time.time() * 1000)


def _revision():
    return secrets.token_hex(16)


def _clip(text, limit):
    suffix = '\n[Excerto]'
    return text if len(text) <= limit else text[:limit - len(suffix)] + suffix


def _encode(graph):
    return json.dumps(dict(version=1, graph=graph), ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def _decode(spec, *, strict=False):
    check(isinstance(spec, str) and len(spec) <= 2_000_000, _INCOMPATIBLE)
    try:
        payload = json.loads(spec)
    except (ValueError, RecursionError):
        raise ValueError(_INCOMPATIBLE) from None
    check(type(payload) is dict and payload.keys() == {'version', 'graph'}
          and type(payload['version']) is int and payload['version'] == 1, _INCOMPATIBLE)
    return mesa_engine.validate(payload.get('graph'), strict=strict)


def _unique_fields(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), _INVALID_JSON)
    return obj


def _portable(data):
    """Rever só o desenho, sem resolver endereços, abrir ficheiros ou atribuir acessos."""
    name = routines._text(data.get('name'), 80, True)
    graph = mesa_engine.validate(data.get('graph'))
    for node in graph['nodes']:
        cfg = node['config']
        if node['type'] == 'file' and cfg['path']:
            cfg['path'] = '/'.join(files._parts(cfg['path']))
        if node['type'] == 'site' and cfg['url']:
            monitor.validate_url(cfg['url'])
    return dict(name=name, graph=graph)


def _import_json(text):
    try:
        check(isinstance(text, str) and len(text.encode('utf-8')) <= MAX_JSON, _INVALID_JSON)
        obj = json.loads(text.removeprefix('\ufeff'), object_pairs_hook=_unique_fields)
        check(type(obj) is dict and obj.keys() == {'format', 'version', 'name', 'graph'}
              and obj['format'] == 'orchard-mesa' and type(obj['version']) is int
              and obj['version'] == 1, _INVALID_JSON)
        # Também rejeitar valores não finitos e substitutos Unicode isolados escritos com escapes.
        json.dumps(obj, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (ValueError, RecursionError, OverflowError):
        raise ValueError(_INVALID_JSON) from None
    return _portable(obj)


def restore_record(record):
    """Importar só o desenho validado, nunca o aval, resultados ou pastas da origem."""
    check(record['id'] and record['pid'], _INCOMPATIBLE)
    record.update(name=routines._text(record['name'], 80, True), spec=_encode(_decode(record['spec'])),
                  revision=_revision(), minutes=0, due=0, scope='', failures=0, last='', lastAt=0)


def _item(row):
    return dict(id=row['id'], name=row['name'], graph=_decode(row['spec']), revision=row['revision'],
                minutes=row['minutes'], due=row['due'], failures=row['failures'], last=row['last'], lastAt=row['lastAt'])


def _find(app, pid, cid):
    check(isinstance(cid, str) and cid, _STALE)
    row = app.db.execute('SELECT * FROM orchard_circuits WHERE id=? AND pid=?', (cid, pid)).fetchone()
    check(row, _STALE)
    return row


def _access(project, graph):
    """Autoriza caminhos relativos, sem ler conteúdo nem resolver endereços de rede."""
    scope = dict(root=project['folder'], chains={}, sites=[])
    for node in graph['nodes']:
        cfg = node['config']
        if node['type'] == 'file':
            path = cfg['path']
            parts = files._parts(path)
            check(scope['root'], 'Associa uma pasta local ao projeto antes de ler ficheiros.')
            check(scope['root'].isprintable(), 'Escolhe uma pasta sem caracteres ocultos.')
            check(files._kind(parts[-1]) in files.READABLE, 'Escolhe um formato de ficheiro suportado.')
            with files._directory(scope['root'], parts[:-1]) as (_, chain):
                scope['chains'][path] = chain
        elif node['type'] == 'site':
            scope['sites'].append(monitor.validate_url(cfg['url']))
    return scope


def read_file(scope, path):
    """Leitura pelo descritor da própria pasta revista. Também usa o adaptador de PC."""
    check(scope and isinstance(path, str) and path in scope['chains'], _EXPIRED)
    parts = files._parts(path)
    with files._directory(scope['root'], parts[:-1]) as (fd, chain):
        check(chain == scope['chains'][path], _FOLDER)
        data, _ = files._file(fd, parts[-1], files.MAX_INPUT)
    check(data is not None, 'Não encontrei o ficheiro na pasta do projeto.')
    return _clip(files._extract(data, files._kind(parts[-1])), files.MAX_READ)


def _detail(project, graph, scope, interval=0, name=''):
    project_name = ''.join(c for c in project['name'] if c.isprintable())
    lines = [f"Projeto «{project_name}»"]
    if interval:
        lines.extend([f"Executar «{name}» {_INTERVALS[interval]}. A primeira execução será daqui a {interval // 60} h.",
                      'Requer o Orchard aberto e o cofre desbloqueado. A execução em segundo plano depende das definições.',
                      'Guardar o último resultado na Mesa. Podes pausar o circuito a qualquer momento.'])
    else:
        lines.append('Autorizar apenas esta execução.')
    if any(n['type'] == 'project' for n in graph['nodes']):
        lines.append('Ler a descrição do projeto.')
    for path in scope['chains']:
        lines.append('Ler ficheiro · ' + str(Path(scope['root']) / path))
    if scope['sites']:
        lines.append('Consultar páginas HTTPS públicas. Cada site recebe o teu IP e o endereço pedido.')
        lines.extend(scope['sites'])
    for node in graph['nodes']:
        if node['type'] == 'agent':
            lines.append(f"Agente local · {node['name']} · {node['config']['model'] or 'modelo atual'}")
    return '\n'.join(lines)


def _preview(app, plan, detail):
    token = secrets.token_urlsafe(24)
    app.mesa_pending = (token, time.monotonic() + 180, plan)
    return dict(token=token, detail=detail)


def _confirm(app, token, plan):
    pending = getattr(app, 'mesa_pending', None)
    app.mesa_pending = None
    check(pending and pending[0] == token and time.monotonic() < pending[1] and pending[2] == plan, _EXPIRED)


def _manual(app, d, review):
    app.mesa_access = None
    if review:
        app.mesa_pending = None
    pid, target = d['pid'], d.get('target', '')
    project = app.get('projects', pid)
    graph = mesa_engine.validate(d.get('graph'), strict=True, target=target)
    scope = _access(project, graph)
    needs_access = any(n['type'] in ('site', 'file') for n in graph['nodes'])
    plan = ('manual', pid, target, graph, scope)
    if review:
        return _preview(app, plan, _detail(project, graph, scope)) if needs_access else {}
    if needs_access or d.get('token'):
        _confirm(app, d.get('token'), plan)
    app.mesa_access = scope
    return graph


def approve(app, d):
    return _manual(app, d, False)


def _cancel(app, pid=None, cid=None):
    running = getattr(app, 'mesa_running', None)
    if running and (pid is None or running[0] == pid) and (cid is None or running[1] == cid):
        app.mesa_running = None
        job = getattr(app, 'mesa_job', None)
        if job and job.automatic and job.pid == running[0]:
            job.cancel()


def suspend(app):
    app.mesa_pending = app.mesa_access = None
    _cancel(app)


def project_changed(app, pid):
    app.mesa_pending = app.mesa_access = None
    _cancel(app, pid)
    app.db.execute("""UPDATE orchard_circuits SET minutes=0, due=0, scope='', failures=0,
                      revision=lower(hex(randomblob(16))) WHERE pid=? AND minutes>0""", (pid,))


def _save(app, d, pid, row=None):
    name = routines._text(d.get('name'), 80, True)
    graph = mesa_engine.validate(d.get('graph'))
    spec = _encode(graph)
    if row:
        if row['name'] == name and graph == _decode(row['spec']):
            return dict(item=_item(row))
        cid = row['id']
        _cancel(app, pid, cid)
        app.db.execute("""UPDATE orchard_circuits SET name=?, spec=?, revision=?, minutes=0, due=0,
                          scope='', failures=0, last='', lastAt=0 WHERE id=? AND pid=?""",
                       (name, spec, _revision(), cid, pid))
    else:
        cid = _revision()
        app.db.execute('INSERT INTO orchard_circuits(id,pid,name,spec,revision) VALUES(?,?,?,?,?)',
                       (cid, pid, name, spec, _revision()))
    app.mesa_pending = None
    return dict(item=_item(_find(app, pid, cid)))


def _schedule(app, d, project, row):
    minutes = d.get('minutes')
    check(type(minutes) is int and (minutes == 0 or minutes in _INTERVALS), 'Escolhe um intervalo válido.')
    pid, cid = row['pid'], row['id']
    due, saved = 0, ''
    if minutes:
        graph = _decode(row['spec'], strict=True)
        scope = _access(project, graph)
        plan = ('schedule', pid, cid, row['revision'], minutes, graph, scope)
        if not d.get('token'):
            return _preview(app, plan, _detail(project, graph, scope, minutes, row['name']))
        _confirm(app, d['token'], plan)
        due = _now() + minutes * 60_000
        saved = json.dumps(scope)
    app.mesa_pending = None
    _cancel(app, pid, cid)
    app.db.execute("""UPDATE orchard_circuits SET minutes=?, due=?, revision=?, scope=?, failures=0
                      WHERE id=? AND pid=?""", (minutes, due, _revision(), saved, cid, pid))
    hub.event(app, pid, 'Mesa · ' + row['name'], _INTERVALS.get(minutes, 'Agendamento removido'),
              'Autorizada' if minutes else 'Pausada')
    return dict(item=_item(_find(app, pid, cid)))


def handle(app, op, d):
    check(op in ACTIONS, 'Pedido desconhecido.')
    if op == 'mesaReview':
        return _manual(app, d, True)
    pid, cid = d['pid'], d.get('circuit', '')
    project = app.get('projects', pid)
    if op == 'mesaImport':
        return _import_json(d.get('text'))
    if op == 'mesaExport':
        data = _portable(d)
        text = json.dumps(dict(format='orchard-mesa', version=1, **data),
                          ensure_ascii=False, allow_nan=False, indent=2) + '\n'
        check(len(text.encode('utf-8')) <= MAX_JSON, _INVALID_JSON)
        return dict(text=text, name=data['name'])
    if op == 'mesaList':
        rows = app.db.execute('SELECT * FROM orchard_circuits WHERE pid=? ORDER BY rowid DESC', (pid,))
        return dict(items=[_item(row) for row in rows])
    if op == 'mesaSave' and not cid:
        check(cid in ('', None) and not d.get('revision'), _STALE)
        return _save(app, d, pid)
    row = _find(app, pid, cid)
    check(row['revision'] == d.get('revision'), _STALE)
    if op == 'mesaSave':
        return _save(app, d, pid, row)
    if op == 'mesaSchedule':
        return _schedule(app, d, project, row)
    _cancel(app, pid, cid)
    app.mesa_pending = None
    app.db.execute('DELETE FROM orchard_circuits WHERE pid=? AND id=?', (pid, cid))
    return dict(deleted=True)


def _pause(app, row, message, failures=0):
    with app.db:
        app.db.execute("""UPDATE orchard_circuits SET minutes=0, due=0, scope='', failures=?, revision=?, last=?, lastAt=?
                          WHERE id=? AND pid=? AND revision=?""",
                       (failures, _revision(), _clip(message, 12000), _now(), row['id'], row['pid'], row['revision']))
        hub.event(app, row['pid'], 'Mesa · ' + row['name'], message, 'Pausada')


def tick(app, start):
    """No máximo um circuito. Adiantar o prazo antes de arrancar evita repetir após repouso."""
    if (app.db is None or getattr(app, 'mesa_running', None) or getattr(app, 'mesa_job', None)
            or not app.window_visible and not app.prefs.get('routineBackground')):
        return
    now = _now()
    row = app.db.execute("""SELECT * FROM orchard_circuits WHERE minutes>0 AND due<=?
                            ORDER BY due, rowid LIMIT 1""", (now,)).fetchone()
    if not row:
        return
    pid, cid = row['pid'], row['id']
    try:
        check(row['minutes'] in _INTERVALS, _INCOMPATIBLE)
        graph = _decode(row['spec'], strict=True)
        scope = _access(app.get('projects', pid), graph)
        check(scope == json.loads(row['scope']), _FOLDER)
    except (OSError, ValueError, TypeError, RecursionError):
        _pause(app, row, 'Agendamento em pausa. Revê o circuito e os acessos.')
        app.notice_extension('mesa', state='scheduled', pid=pid, error='Agendamento em pausa. Revê os acessos.')
        return

    with app.db:
        app.db.execute('UPDATE orchard_circuits SET due=? WHERE id=? AND pid=?',
                       (now + row['minutes'] * 60_000, cid, pid))
    running = app.mesa_running = (pid, cid)
    app.mesa_access = scope

    def done(text, error):
        # A fila do serviço chama esta função mesmo quando o utilizador cancelou.
        if getattr(app, 'mesa_running', None) is not running:
            return
        app.mesa_running = app.mesa_access = None
        if app.db is None:
            return
        current = app.db.execute('SELECT * FROM orchard_circuits WHERE id=? AND pid=?', (cid, pid)).fetchone()
        if not current or current['revision'] != row['revision'] or not current['minutes']:
            return
        try:
            check(_access(app.get('projects', pid), graph) == scope, _FOLDER)
        except (ValueError, OSError):
            _pause(app, row, _FOLDER)
            return
        failures = row['failures'] + 1 if error else 0
        message = _clip('Erro · ' + error if error else text, 12000)
        if failures >= 3:
            _pause(app, row, 'Pausa após três falhas. ' + message, failures)
            return
        with app.db:
            app.db.execute("""UPDATE orchard_circuits SET last=?, lastAt=?, failures=?
                              WHERE id=? AND pid=? AND revision=?""",
                           (message, _now(), failures, cid, pid, row['revision']))
            hub.event(app, pid, 'Mesa · ' + row['name'], 'Execução agendada', 'Erro' if error else 'Concluída')

    try:
        start(pid, graph, done)
    except Exception as exc:
        if app.mesa_running is not running:
            raise
        done('', str(exc) if isinstance(exc, ValueError) else 'Não consegui iniciar a execução agendada.')
        app.notice_extension('mesa', state='scheduled', pid=pid, error='Não consegui iniciar a execução agendada.')
