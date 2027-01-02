"""Circuitos da Mesa. Só a fila do serviço acede ao cofre e altera autorizações."""
import json
import os
import stat
from pathlib import Path
import secrets
import time

from orchard_language import tr
import files
import mesa_data
import mesa_engine
import mesa_delivery
import mesa_library
import mesa_state
import mesa_team
import monitor
import orchard_hub as hub
import routines


_DRAFTS = {'mesaDraftLoad', 'mesaDraftSave', 'mesaDraftClear'}
_DATA = {'mesaDataList', 'mesaDataClear'}
ACTIONS = mesa_library.ACTIONS | _DRAFTS | _DATA | {
    'mesaCheck', 'mesaSimulate', 'mesaList', 'mesaSave', 'mesaDelete',
    'mesaSchedule', 'mesaReview', 'mesaImport', 'mesaExport'}
MAX_JSON = 2 * 1024 * 1024
MAX_IMAGE = 8 * 1024 * 1024
_IMAGE_FORMATS = {'png', 'jpg', 'jpeg'}
_INVALID_JSON = ('Escolhe um ficheiro JSON da Mesa do Orchard, versão 1, 2, 3, 4 ou 5, até 2 MiB.',
                'Choose an Orchard Agent Canvas JSON file, version 1, 2, 3, 4 or 5, up to 2 MiB.')
_STALE = ('O circuito mudou. Volta a abri-lo antes de continuar.', 'The circuit changed. Open it again before continuing.')
_EXPIRED = ('A autorização expirou ou o pedido mudou. Volta a rever os acessos.',
           'Permission expired or the request changed. Review access again.')
_INCOMPATIBLE = ('Este circuito é incompatível ou está danificado.', 'This circuit is incompatible or damaged.')
_FOLDER = ('A pasta mudou. Revê os acessos antes de voltar a agendar.', 'The folder changed. Review access before scheduling again.')
_INTERVALS = {60: ('de hora a hora', 'every hour'), 360: ('a cada 6 horas', 'every 6 hours'), 1440: ('a cada 24 horas', 'every 24 hours')}
_CIRCUITS = """SELECT c.*, (SELECT minutes FROM orchard_mesa_intervals WHERE circuit=c.id) AS suggested,
                           (SELECT status FROM orchard_circuit_history WHERE circuit=c.id AND status!='stopped'
                           ORDER BY id DESC LIMIT 1) AS lastStatus FROM orchard_circuits c"""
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
    # Retain only the suggested frequency, outside grants and portable exports.
    db.execute("""CREATE TABLE IF NOT EXISTS orchard_mesa_intervals (
        circuit TEXT PRIMARY KEY NOT NULL REFERENCES orchard_circuits(id) ON DELETE CASCADE,
        minutes INTEGER NOT NULL CHECK(minutes IN (60,360,1440)))""")
    db.execute("""INSERT OR REPLACE INTO orchard_mesa_intervals(circuit,minutes)
                  SELECT id,minutes FROM orchard_circuits WHERE minutes IN (60,360,1440)
                  AND NOT EXISTS (SELECT 1 FROM orchard_mesa_intervals i
                                  WHERE i.circuit=orchard_circuits.id AND i.minutes=orchard_circuits.minutes)""")
    mesa_library.schema(db)
    mesa_state.schema(db)
    # Private working copies live only in this vault, outside the portable backup allowlist.
    db.execute("""
        CREATE TABLE IF NOT EXISTS orchard_mesa_drafts (
            pid TEXT PRIMARY KEY NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            circuit TEXT REFERENCES orchard_circuits(id) ON DELETE CASCADE,
            revision TEXT NOT NULL, name TEXT NOT NULL, spec TEXT NOT NULL, updated INTEGER NOT NULL
        )""")
    db.execute("""
        CREATE TABLE IF NOT EXISTS orchard_circuit_history (
            id INTEGER PRIMARY KEY, circuit TEXT REFERENCES orchard_circuits(id) ON DELETE CASCADE,
            at INTEGER NOT NULL, status TEXT NOT NULL
        )""")
    db.execute('CREATE INDEX IF NOT EXISTS circuit_entries ON orchard_circuit_history(circuit,id)')


def _record(app, row, status):
    # Existing grants allow only the latest output. Retain dates and states alone.
    cid = row['id']
    app.db.execute('INSERT INTO orchard_circuit_history(circuit,at,status) VALUES(?,?,?)',
                   (cid, _now(), status))
    # Keep the status that belongs to the saved result even after many cancellations.
    app.db.execute("""DELETE FROM orchard_circuit_history WHERE circuit=? AND id NOT IN
                      (SELECT id FROM orchard_circuit_history WHERE circuit=?
                       ORDER BY id=(SELECT MAX(id) FROM orchard_circuit_history
                                    WHERE circuit=? AND status!='stopped') DESC, id DESC LIMIT 10)""",
                   (cid, cid, cid))


def _now():
    return int(time.time() * 1000)


def _revision():
    return secrets.token_hex(16)


def _clip(text, limit):
    suffix = tr('\n[Excerto]', '\n[Excerpt]')
    return text if len(text) <= limit else text[:limit - len(suffix)] + suffix


def _encode(graph):
    spec = json.dumps(dict(version=1, graph=graph), ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    check(len(spec) <= 2_000_000, tr('O desenho é demasiado grande. Reduz os subcircuitos.',
                                    'The design is too large. Reduce the embedded circuits.'))
    return spec


def _decode(spec, *, strict=False):
    check(isinstance(spec, str) and len(spec) <= 2_000_000, tr(*_INCOMPATIBLE))
    try:
        payload = json.loads(spec)
    except (ValueError, RecursionError):
        raise ValueError(tr(*_INCOMPATIBLE)) from None
    check(type(payload) is dict and payload.keys() == {'version', 'graph'}
          and type(payload['version']) is int and payload['version'] == 1, tr(*_INCOMPATIBLE))
    return mesa_engine.validate(payload.get('graph'), strict=strict)


def _unique_fields(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), tr(*_INVALID_JSON))
    return obj


def _portable(data):
    """Rever só o desenho, sem resolver endereços, abrir ficheiros ou atribuir acessos."""
    name = routines._text(data.get('name'), 80, True)
    graph = mesa_engine.validate(data.get('graph'))
    # Nonempty nested designs already pass strict path and URL validation inside validate().
    for node in graph['nodes']:
        cfg = node['config']
        if node['type'] in ('file', 'image') and cfg['path']:
            cfg['path'] = '/'.join(files._parts(cfg['path']))
            if node['type'] == 'image':
                _image_path(cfg['path'])
        if node['type'] == 'site' and cfg['url']:
            monitor.validate_url(cfg['url'])
    _encode(graph)  # Ensure an imported design fits the local storage format after normalization.
    return dict(name=name, graph=graph)


def _team_links(graph, *, detach=False):
    """Walk normalized snapshots. Cross-installation designs never select a local agent."""
    linked = False
    for node in graph['nodes']:
        cfg = node['config']
        if cfg.get('member'):
            linked = True
            if detach:
                cfg['member'] = 'unbound'
        if node['type'] == 'subcircuit' and cfg['design']:
            child = json.loads(cfg['design'])
            if _team_links(child, detach=detach):
                linked = True
                if detach:
                    cfg['design'] = json.dumps(child, ensure_ascii=False, separators=(',',':'), allow_nan=False)
    return linked


def _restored_spec(spec):
    graph = _decode(spec)
    _team_links(graph, detach=True)
    return _encode(graph)


def _format_version(graph):
    if _team_links(graph):
        return 5
    if any(n['type'] in mesa_data.FIELDS or
           (n['type'] == 'condition' and n['config'].get('op') in mesa_data.REPORTS)
           for n in graph['nodes']):
        return 4
    if graph.get('groups') or graph.get('notes') or any(
            n['type'] == 'condition' and 'op' in n['config'] for n in graph['nodes']):
        return 3
    return 2 if any(n['type'] in mesa_engine.REVIEWERS for n in graph['nodes']) else 1


def _import_json(text):
    try:
        check(isinstance(text, str) and len(text.encode('utf-8')) <= MAX_JSON, tr(*_INVALID_JSON))
        obj = json.loads(text.removeprefix('\ufeff'), object_pairs_hook=_unique_fields)
        check(type(obj) is dict and obj.keys() == {'format', 'version', 'name', 'graph'}
              and obj['format'] == 'orchard-mesa' and type(obj['version']) is int
              and obj['version'] in (1, 2, 3, 4, 5), tr(*_INVALID_JSON))
        # Também rejeitar valores não finitos e substitutos Unicode isolados escritos com escapes.
        json.dumps(obj, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (ValueError, RecursionError, OverflowError):
        raise ValueError(tr(*_INVALID_JSON)) from None
    data = _portable(obj)
    _team_links(data['graph'], detach=True)
    check(_format_version(data['graph']) == obj['version'], tr(*_INVALID_JSON))
    return data


def restore_record(record):
    """Importar só o desenho validado, nunca o aval, resultados ou pastas da origem."""
    check(record['id'] and record['pid'], tr(*_INCOMPATIBLE))
    record.update(name=routines._text(record['name'], 80, True), spec=_restored_spec(record['spec']),
                  revision=_revision(), minutes=0, due=0, scope='', failures=0, last='', lastAt=0)


def last_result(row, status):
    """Translate a fixed review notice at display time. User output stays verbatim."""
    if status == 'rejected':
        return tr('O supervisor recusou a entrada.', 'The supervisor rejected the input.')
    return row['last']


def _item(row):
    status = row['lastStatus'] or (('error' if row['failures'] else 'ok') if row['lastAt'] else '')
    return dict(id=row['id'], name=row['name'], graph=_decode(row['spec']), revision=row['revision'],
                minutes=row['minutes'], suggestedMinutes=row['suggested'] or 0, due=row['due'], failures=row['failures'],
                last=last_result(row, status), lastAt=row['lastAt'], lastStatus=status)


def _find(app, pid, cid):
    check(isinstance(cid, str) and cid, tr(*_STALE))
    row = app.db.execute(_CIRCUITS + ' WHERE id=? AND pid=?', (cid, pid)).fetchone()
    check(row, tr(*_STALE))
    return row


def clear_drafts(app):
    """Disabling autosave removes working copies for every project in this transaction."""
    app.db.execute('DELETE FROM orchard_mesa_drafts')


def _draft(app, op, d, pid):
    db = app.db
    if op == 'mesaDraftClear':
        db.execute('DELETE FROM orchard_mesa_drafts WHERE pid=?', (pid,))
        return dict(deleted=True)
    enabled = app.prefs.get('mesaAutosave') is True
    if op == 'mesaDraftLoad':
        if not enabled:
            return dict(draft=None)
        row = db.execute("""SELECT d.*, c.revision AS current FROM orchard_mesa_drafts d
                            LEFT JOIN orchard_circuits c ON c.id=d.circuit AND c.pid=d.pid
                            WHERE d.pid=?""", (pid,)).fetchone()
        if not row:
            return dict(draft=None)
        stale = bool(row['circuit'] and row['current'] != row['revision'])
        return dict(draft=dict(name=row['name'], graph=_decode(row['spec']), updated=row['updated'],
                               circuit='' if stale else row['circuit'] or '',
                               revision='' if stale else row['revision'], stale=stale))
    check(enabled, tr('Ativa a gravação automática na Mesa.', 'Turn on autosave in Agent Canvas.'))
    name = routines._text(d.get('name', ''), 80)
    spec = _encode(mesa_engine.validate(d.get('graph')))
    cid, revision = d.get('circuit', ''), d.get('revision', '')
    if cid:
        row = _find(app, pid, cid)
        check(row['revision'] == revision, tr(*_STALE))
    else:
        check(cid in ('', None) and revision in ('', None), tr(*_STALE))
    db.execute("""INSERT OR REPLACE INTO orchard_mesa_drafts(pid,circuit,revision,name,spec,updated)
                  VALUES(?,?,?,?,?,?)""", (pid, cid or None, revision or '', name, spec, _now()))
    return dict(saved=True)


def _expanded(graph):
    """Nested snapshots contribute all their capabilities. The original graph remains the run plan."""
    if any(n['type'] == 'subcircuit' for n in graph['nodes']):
        flat = mesa_engine.expand(graph)
    else:
        flat = graph
    if any(n['type'] == 'image' for n in flat['nodes']):
        return dict(flat, imageInputs=mesa_engine.image_inputs(graph))
    return flat


def parallel_reads(graph):
    """Only independent roots. Never speculate across a gate or a nested design."""
    if any(n['type'] in {'approval','supervisor','wait','subcircuit'} for n in graph['nodes']):
        return []
    incoming = {e['to'] for e in graph['edges']}
    ids = [n['id'] for n in graph['nodes']
           if n['type'] in {'site','file','image'} and n['id'] not in incoming]
    return ids if len(ids) > 1 else []


def _execution_scope(graph, app, catalog, project, parallel):
    check(type(parallel) is bool, tr(*_EXPIRED))
    scope = _run_scope(graph, app, catalog, project)
    if parallel:
        reads = parallel_reads(graph)
        if reads:
            scope['parallelReads'] = reads
    return scope


def _run_scope(graph, app, catalog, project):
    """Check all agents in the requested run before a website, model or file can be read."""
    team = {}
    for node in graph['nodes']:
        if node['type'] not in mesa_engine.MODELS:
            continue
        cfg = node['config']
        member = cfg.get('member')
        if member:
            try:
                check(member != 'unbound', tr('Escolhe um agente da equipa para esta cópia.',
                                              'Choose a team member for this copy.'))
                profile = mesa_team.get(app, project['id'], member)
            except ValueError as exc:
                raise mesa_engine.StepError(node, str(exc)) from None
            # A change in model, permissions or instructions requires fresh consent.
            # Do not put prompts or memory values in the saved schedule.
            team[member] = {key:profile[key] for key in ('name','job','revision','library','vision',
                                                          'memory','maxInput','maxCalls')}
            model = team[member]['model'] = profile['model'] or app.prefs.get('model')
            if node['id'] in graph.get('imageInputs', ()) and not profile['vision']:
                name = profile['name']
                raise mesa_engine.StepError(node, tr(
                    f'Abre Equipa → {name} e revê a opção Visão antes de enviar uma imagem.',
                    f'Open Team → {name} and review Vision before sending an image.'))
        else:
            model = cfg['model'] or app.prefs.get('model')
        if not (model and getattr(catalog, 'installed', None) and catalog.installed(model)):
            raise mesa_engine.StepError(node, tr('Escolhe um modelo instalado.', 'Choose an installed model.'))

    scope = _access(project, graph)
    if team:
        scope['team'] = team
    return scope


def _check_file(fd, filename, node):
    """Metadata only. Windows locks the containing path and POSIX keeps a directory fd."""
    try:
        info = ((fd / filename).lstat() if isinstance(fd, Path)
                else os.stat(filename, dir_fd=fd, follow_symlinks=False))
    except FileNotFoundError:
        raise mesa_engine.StepError(node, tr('Não encontrei o ficheiro no projeto.', 'File not found in the project.')) from None
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or files._hidden(info)
            or info.st_dev != (fd.lstat().st_dev if isinstance(fd, Path) else os.fstat(fd).st_dev)):
        raise mesa_engine.StepError(node, tr('Escolhe um ficheiro visível sem ligações.', 'Choose a visible file without links.'))
    if node['type'] == 'image' and info.st_size > MAX_IMAGE:
        raise mesa_engine.StepError(node, tr('Escolhe uma imagem até 8 MiB.', 'Choose an image up to 8 MiB.'))
    if info.st_size > files.MAX_INPUT:
        raise mesa_engine.StepError(node, tr('O ficheiro é demasiado grande.', 'The file is too large.'))


def _image_path(path):
    check(files._kind(path) in _IMAGE_FORMATS, tr('Escolhe uma imagem PNG ou JPEG.', 'Choose a PNG or JPEG image.'))


def _private_access(node):
    """Capability descriptors only. No inputs, previous results, or queued messages."""
    kind, cfg = node['type'], node['config']
    if kind == 'memory' or (kind == 'compare' and cfg['op'] == 'previous'):
        return [kind, cfg['op'], cfg['key']]
    if kind == 'database':
        return [kind, cfg['op'], cfg['table'], '' if cfg['op'] == 'list' else cfg['key']]
    if kind == 'library':
        return [kind, cfg['limit']]
    if kind == 'wait' and cfg['mode'] == 'alert':
        return [kind, cfg['seconds']]
    if kind == 'document':
        return [kind, cfg['format'], cfg['name']]
    if kind == 'notify':
        return [kind, cfg['title']]


def _access(project, graph):
    """Autoriza caminhos relativos, sem ler conteúdo nem resolver endereços de rede."""
    scope = dict(root=project['folder'], chains={}, sites=[])
    for node in graph['nodes']:
        cfg = node['config']
        if node['type'] in ('file', 'image'):
            path = cfg['path']
            parts = files._parts(path)
            check(scope['root'], tr('Associa uma pasta local ao projeto antes de ler ficheiros.', 'Link a local folder to the project before reading files.'))
            check(scope['root'].isprintable(), tr('Escolhe uma pasta sem caracteres ocultos.', 'Choose a folder without hidden characters.'))
            if node['type'] == 'image':
                _image_path(path)
                scope.setdefault('images', []).append(path)
            else:
                check(files._kind(parts[-1]) in files.READABLE, tr('Escolhe um formato de ficheiro suportado.', 'Choose a supported file format.'))
            with files._directory(scope['root'], parts[:-1]) as (fd, chain):
                _check_file(fd, parts[-1], node)
                scope['chains'][path] = chain
        elif node['type'] == 'site':
            scope['sites'].append(monitor.validate_url(cfg['url']))
        else:
            access = _private_access(node)
            if access:
                scope.setdefault('private', []).append(access)
    return scope


def _read(scope, path, *, image=False):
    """Leitura pelo descritor da própria pasta revista. Também usa o adaptador de PC."""
    check(scope and isinstance(path, str) and path in scope['chains'], tr(*_EXPIRED))
    check((path in scope.get('images', ())) == image, tr(*_EXPIRED))
    parts = files._parts(path)
    with files._directory(scope['root'], parts[:-1]) as (fd, chain):
        check(chain == scope['chains'][path], tr(*_FOLDER))
        data, _ = files._file(fd, parts[-1], MAX_IMAGE if image else files.MAX_INPUT)
    check(data is not None, tr('Não encontrei o ficheiro na pasta do projeto.', 'File not found in the project folder.'))
    return data


def read_file(scope, path):
    return _clip(files._extract(_read(scope, path), files._kind(path)), files.MAX_READ)


def read_image(scope, path):
    data = _read(scope, path, image=True)
    _image_path(path)
    signature = b'\x89PNG\r\n\x1a\n' if files._kind(path) == 'png' else b'\xff\xd8\xff'
    check(len(data) <= MAX_IMAGE and data.startswith(signature),
          tr('A imagem não corresponde ao formato indicado.', 'The image does not match the selected format.'))
    return data


def _detail(project, graph, scope, interval=0, name=''):
    project_name = ''.join(c for c in project['name'] if c.isprintable())
    lines = [tr(f"Projeto «{project_name}»", f"Project “{project_name}”")]
    if scope.get('parallelReads'):
        lines.append(tr('Ler até três origens independentes em simultâneo. Uma pode começar antes de outra falhar.',
                        'Read up to three independent sources at once. One may start before another fails.'))
    if interval:
        lines.extend([tr(f"Executar «{name}» {tr(*_INTERVALS[interval])}. A primeira execução será daqui a {interval // 60} h.",
                      f"Run “{name}” {tr(*_INTERVALS[interval])}. The first run starts in {interval // 60} h."),
                      tr('Requer o Orchard aberto e o cofre desbloqueado. A execução em segundo plano depende das definições.',
                      'Keep Orchard running and the vault unlocked. Background runs depend on your settings.'),
                      tr('Guardar o último resultado na Mesa. Podes pausar o circuito a qualquer momento.',
                      'Save the latest result in Agent Canvas. You can pause the circuit at any time.')])
    else:
        lines.append(tr('Autorizar apenas esta execução.', 'Allow this run only.'))
    return '\n'.join(lines + [describe_access(graph, scope)]).rstrip()


def _describe_private(access):
    kind, *fields = access
    if kind == 'memory':
        action = {'remember': tr('Guardar na memória', 'Write to memory'),
                  'recall': tr('Ler a memória', 'Read memory'),
                  'exchange': tr('Ler e atualizar a memória', 'Read and update memory')}
        return action[fields[0]] + ' · ' + fields[1]
    if kind == 'compare':
        return tr('Ler e atualizar o valor de comparação', 'Read and update comparison baseline') + ' · ' + fields[1]
    if kind == 'database':
        action = {'get': tr('Ler registo', 'Read record'), 'put': tr('Guardar registo', 'Write record'),
                  'list': tr('Listar chaves', 'List keys'), 'delete': tr('Apagar registo', 'Delete record')}
        return action[fields[0]] + ' · ' + ' · '.join(field for field in fields[1:] if field)
    if kind == 'library':
        return tr('Pesquisar na biblioteca deste projeto. Limite de resultados · ',
                  'Search this project’s library. Result limit · ') + fields[0]
    if kind == 'wait':
        return tr('Aguardar um alerta das automatizações deste projeto sem ler a mensagem · ',
                  'Wait for a project automation alert without reading the message · ') + fields[0] + ' s'
    if kind == 'document':
        return tr('Guardar o documento na caixa de entrada local da Mesa · ',
                  'Save the document in the local canvas inbox · ') + fields[0].upper() + ' · ' + fields[1]
    if kind == 'notify':
        return (tr('Guardar um aviso na caixa de entrada local da Mesa · ',
                   'Save a notification in the local canvas inbox · ') + fields[0] +
                tr('. O aviso de sistema é genérico e segue as tuas preferências.',
                   '. System alerts are generic and follow your preferences.'))
    raise ValueError(tr(*_INCOMPATIBLE))


def describe_access(graph, scope):
    graph = _expanded(graph)
    lines = []
    for node in graph['nodes']:
        if node['type'] == 'subcircuit':
            lines.append(tr('Incluir os acessos do subcircuito · ', 'Include access for subcircuit · ') +
                         (node['config']['name'] or node['name']))
    if any(n['type'] == 'project' for n in graph['nodes']):
        lines.append(tr('Ler a descrição do projeto.', 'Read the project description.'))
    for path in scope['chains']:
        label = tr('Ler imagem · ', 'Read image · ') if path in scope.get('images', ()) else tr('Ler ficheiro · ', 'Read file · ')
        lines.append(label + str(Path(scope['root']) / path))
    private = [access for n in graph['nodes'] if (access := _private_access(n))]
    check(private == scope.get('private', []), tr(*_INCOMPATIBLE))
    lines.extend(_describe_private(access) for access in private)
    if scope['sites']:
        lines.append(tr('Consultar páginas HTTPS públicas. Cada site recebe o teu IP e o endereço pedido.',
                     'Read public HTTPS pages. Each website receives your IP address and the requested URL.'))
        lines.extend(scope['sites'])
    for node in graph['nodes']:
        if node['type'] in mesa_engine.MODELS:
            label = tr('Supervisor local', 'Local supervisor') if node['type'] == 'supervisor' else tr('Agente local', 'Local agent')
            member = node['config'].get('member')
            if not member:
                lines.append(f"{label} · {node['name']} · " + (node['config']['model'] or tr('modelo atual', 'current model')))
                continue
            profile = scope.get('team', {}).get(member)
            check(profile, tr(*_INCOMPATIBLE))
            lines.append(f"{label} · {node['name']} → {profile['name']} · {profile['job']} · {profile['model']}")
            limits = tr('caracteres por entrada · chamadas por execução', 'characters per input · calls per run')
            lines.append(f"  {limits} · {profile['maxInput']} / {profile['maxCalls']}")
            if profile['memory']:
                lines.append(tr('  Ler e atualizar a memória individual neste projeto.',
                                '  Read and update individual memory in this project.'))
            if profile['library']:
                lines.append(tr('  Pesquisar na biblioteca deste projeto com a entrada do bloco.',
                                '  Search this project’s library using the block input.'))
            if profile['vision'] and node['type']=='agent':
                lines.append(tr('  Enviar a imagem ligada ao modelo local.', '  Send the connected image to the local model.'))
    return '\n'.join(lines)


def _preview(app, plan, detail):
    token = secrets.token_urlsafe(24)
    app.mesa_pending = (token, time.monotonic() + 180, plan)
    return dict(token=token, detail=detail)


def _confirm(app, token, plan):
    pending = getattr(app, 'mesa_pending', None)
    app.mesa_pending = None
    check(pending and pending[0] == token and time.monotonic() < pending[1] and pending[2] == plan, tr(*_EXPIRED))


def _diagnose(app, project, d, catalog):
    """Report every incomplete or unavailable block without reading any content."""
    target = d.get('target', '')
    graph = mesa_engine.validate(d.get('graph'), target=target)
    problems = list(mesa_engine.issues(graph, target, automatic=d.get('automatic') is True))
    incomplete = {getattr(e, 'node_id', '') for e in problems}
    flat = _expanded(graph)
    parents = flat.get('parents', {})
    for node in graph['nodes']:
        if node['id'] in incomplete:
            continue
        try:
            # Keep the IDs used in the full plan so a picture can cross nested boundaries.
            part = dict(nodes=[node] + [n for n in flat['nodes'] if parents.get(n['id']) == node['id']],
                        edges=[], imageInputs=flat.get('imageInputs', ()))
            _run_scope(part, app, catalog, project)
        except mesa_engine.StepError as exc:
            problems.append(exc if exc.node_id == node['id'] else mesa_engine.StepError(node, str(exc)))
        except (ValueError, OSError) as exc:
            message = str(exc) if isinstance(exc, ValueError) else tr('Verifica o acesso à pasta.', 'Check folder access.')
            problems.append(mesa_engine.StepError(node, message))
    return dict(issues=[dict(node=getattr(e, 'node_id', ''), message=str(e)) for e in problems],
                parallelReads=parallel_reads(graph) if d.get('parallel',True) is True and not target else [])


def _retry_graph(graph, failed=None):
    """Ordered execution plan, excluding presentation and optionally the failed step's settings."""
    return ([(n['id'], n['type'], {} if n['id'] == failed else n['config'])
             for n in graph['nodes']], graph['edges'])


def _check_retry(app, retry, project, graph, target, scope):
    cached = getattr(app, 'mesa_retry', None)
    check(not scope.get('team') and cached and cached['job'] == retry and cached['expires'] > time.monotonic()
          and cached['project'] == project and cached['target'] == target
          and cached['model'] == app.prefs.get('model')
          and cached['graph'] == _retry_graph(graph, cached['failed'])
          and all(scope['chains'].get(k) == v for k,v in cached['chains'].items()),
          tr('O circuito mudou ou a repetição expirou. Executa de novo desde o início.',
             'The circuit changed or retry expired. Run again from the beginning.'))


def _manual(app, d, review, catalog):
    app.mesa_access = None
    if review:
        app.mesa_pending = None
    pid, target = d['pid'], d.get('target', '')
    project = app.get('projects', pid)
    graph = mesa_engine.validate(d.get('graph'), strict=True, target=target)
    expanded = _expanded(graph)
    scope = _execution_scope(expanded, app, catalog, project,
                             False if target or d.get('stepwise') or d.get('retry') else d.get('parallel', False))
    needs_access = bool(scope['chains'] or scope['sites'] or scope.get('private') or scope.get('team'))
    stepwise, retry = d.get('stepwise', False), d.get('retry', '')
    check(type(stepwise) is bool and type(retry) is str, tr(*_EXPIRED))
    if retry:
        _check_retry(app, retry, project, graph, target, scope)
    plan = ('manual', project, target, mesa_engine.validate(d['graph']), scope,
            stepwise, retry, app.prefs.get('model'))
    if review:
        if not needs_access:
            return {}
        detail = _detail(project, graph, scope)
        if retry:
            detail += tr('\nReutilizar leituras e respostas de agentes anteriores à falha. Repetir todas as revisões.',
                         '\nReuse earlier reads and agent responses up to the failure. Repeat all reviews.')
        return _preview(app, plan, detail)
    if needs_access or d.get('token'):
        _confirm(app, d.get('token'), plan)
    app.mesa_access = scope
    return graph


def approve(app, d, catalog=None):
    return _manual(app, d, False, catalog)


def _cancel(app, pid=None, cid=None):
    running = getattr(app, 'mesa_running', None)
    if running and (pid is None or running[0] == pid) and (cid is None or running[1] == cid):
        app.mesa_running = None
        job = getattr(app, 'mesa_job', None)
        if job and job.automatic and job.pid == running[0]:
            job.cancel()


def suspend(app):
    app.mesa_pending = app.mesa_access = app.mesa_retry = None
    _cancel(app)


def pause_all(app):
    """Revoke all automatic circuit runs and their grants in the caller's transaction."""
    suspend(app)
    return app.db.execute("""UPDATE orchard_circuits SET minutes=0, due=0, scope='', failures=0,
                              revision=lower(hex(randomblob(16))) WHERE minutes>0""").rowcount


def project_changed(app, pid):
    app.mesa_pending = app.mesa_access = app.mesa_retry = None
    _cancel(app, pid)
    app.db.execute("""UPDATE orchard_circuits SET minutes=0, due=0, scope='', failures=0,
                      revision=lower(hex(randomblob(16))) WHERE pid=? AND minutes>0""", (pid,))


def _authorization(row):
    # A legacy revision is already a grant ID. Only a visual edit adds/replaces the
    # suffix. Editors compare the full value, running schedules bind to the prefix.
    return row['revision'].partition('.')[0]


def _save(app, d, pid, row=None):
    name = routines._text(d.get('name'), 80, True)
    graph = mesa_engine.validate(d.get('graph'))
    spec = _encode(graph)
    previous = _decode(row['spec']) if row else None
    visual = row is not None and _retry_graph(graph) == _retry_graph(previous)
    if not visual:
        check(not getattr(app, 'mesa_job', None),
              tr('Para primeiro a execução da Mesa.', 'Stop the canvas run first.'))
    # A stale working copy reopens as a new circuit. Never discard an unrelated
    # draft just because another editor saved a different design in this project.
    cid = row['id'] if row else None
    app.db.execute("""DELETE FROM orchard_mesa_drafts WHERE pid=? AND name=? AND spec=? AND
                      (circuit IS ? OR (? IS NULL AND revision !=
                       (SELECT revision FROM orchard_circuits WHERE id=orchard_mesa_drafts.circuit)))""",
                   (pid, name, spec, cid, cid))
    if row:
        if row['name'] == name and graph == previous:
            return dict(item=_item(row))
        if visual:
            revision = _authorization(row) + '.' + _revision()
            changed = app.db.execute("""UPDATE orchard_circuits SET name=?, spec=?, revision=?
                                        WHERE id=? AND pid=? AND revision=?""",
                                     (name, spec, revision, cid, pid, row['revision']))
        else:
            changed = app.db.execute("""UPDATE orchard_circuits SET name=?, spec=?, revision=?, minutes=0, due=0,
                                        scope='', failures=0, last='', lastAt=0 WHERE id=? AND pid=? AND revision=?""",
                                     (name, spec, _revision(), cid, pid, row['revision']))
        check(changed.rowcount == 1, tr(*_STALE))
        mesa_library.snapshot(app.db, row)
        if not visual:
            _cancel(app, pid, cid)
            app.db.execute('DELETE FROM orchard_circuit_history WHERE circuit=?', (cid,))
    else:
        cid = _revision()
        app.db.execute('INSERT INTO orchard_circuits(id,pid,name,spec,revision) VALUES(?,?,?,?,?)',
                       (cid, pid, name, spec, _revision()))
    app.mesa_pending = None
    return dict(item=_item(_find(app, pid, cid)))


def _schedule(app, d, project, row, catalog):
    minutes = d.get('minutes')
    check(type(minutes) is int and (minutes == 0 or minutes in _INTERVALS), tr('Escolhe um intervalo válido.', 'Choose a valid interval.'))
    pid, cid = row['pid'], row['id']
    due, saved = 0, ''
    if minutes:
        graph = _decode(row['spec'], strict=True)
        expanded = _expanded(graph)
        for node in graph['nodes']:
            mesa_engine.unattended(node)
        scope = _execution_scope(expanded, app, catalog, project, d.get('parallel', False))
        plan = ('schedule', project, cid, row['revision'], minutes, graph, scope, app.prefs.get('model'))
        if not d.get('token'):
            return _preview(app, plan, _detail(project, graph, scope, minutes, row['name']))
        _confirm(app, d['token'], plan)
        due = _now() + minutes * 60_000
        saved = json.dumps(scope)
    app.mesa_pending = None
    changed = app.db.execute("""UPDATE orchard_circuits SET minutes=?, due=?, revision=?, scope=?, failures=0
                                WHERE id=? AND pid=? AND revision=?""",
                             (minutes, due, _revision(), saved, cid, pid, row['revision']))
    check(changed.rowcount == 1, tr(*_STALE))
    if minutes:
        app.db.execute('INSERT OR REPLACE INTO orchard_mesa_intervals(circuit,minutes) VALUES (?,?)', (cid, minutes))
    _cancel(app, pid, cid)
    hub.event(app, pid, tr('Mesa · ', 'Agent Canvas · ') + row['name'], tr(*_INTERVALS[minutes]) if minutes else tr('Agendamento removido', 'Schedule removed'),
              tr('Autorizada', 'Allowed') if minutes else tr('Pausada', 'Paused'))
    return dict(item=_item(_find(app, pid, cid)))


def handle(app, op, d, catalog=None):
    check(op in ACTIONS, tr('Pedido desconhecido.', 'Unknown request.'))
    if op == 'mesaReview':
        return _manual(app, d, True, catalog)
    pid, cid = d['pid'], d.get('circuit', '')
    if op == 'mesaSimulate':
        check(app.db.execute('SELECT 1 FROM projects WHERE id=?', (pid,)).fetchone(),
              tr('O projeto já não está disponível.', 'The project is no longer available.'))
        return mesa_engine.simulate(d.get('graph'), d.get('samples'), d.get('target', ''))
    project = app.get('projects', pid)
    if op in _DATA:
        return mesa_state.handle(app, op, d, project)
    if op in _DRAFTS:
        return _draft(app, op, d, pid)
    if op == 'mesaCheck':
        return _diagnose(app, project, d, catalog)
    if op in mesa_library.ACTIONS:
        return mesa_library.handle(app, op, d, pid)
    if op == 'mesaImport':
        return _import_json(d.get('text'))
    if op == 'mesaExport':
        data = _portable(d)
        _team_links(data['graph'], detach=True)
        text = json.dumps(dict(format='orchard-mesa', version=_format_version(data['graph']), **data),
                          ensure_ascii=False, allow_nan=False, indent=2) + '\n'
        check(len(text.encode('utf-8')) <= MAX_JSON, tr(*_INVALID_JSON))
        return dict(text=text, name=data['name'])
    if op == 'mesaList':
        rows = app.db.execute(_CIRCUITS + ' WHERE pid=? ORDER BY c.rowid DESC', (pid,))
        return dict(items=[_item(row) for row in rows])
    if op == 'mesaSave' and not cid:
        check(cid in ('', None) and not d.get('revision'), tr(*_STALE))
        return _save(app, d, pid)
    row = _find(app, pid, cid)
    check(row['revision'] == d.get('revision'), tr(*_STALE))
    if op == 'mesaSave':
        return _save(app, d, pid, row)
    if op == 'mesaSchedule':
        return _schedule(app, d, project, row, catalog)
    deleted = app.db.execute('DELETE FROM orchard_circuits WHERE pid=? AND id=? AND revision=?',
                             (pid, cid, row['revision']))
    check(deleted.rowcount == 1, tr(*_STALE))
    _cancel(app, pid, cid)
    app.mesa_pending = None
    return dict(deleted=True)


def _pause(app, row, message, failures=0):
    # The inbox may outlive the last run. Do not copy model output, paths or file contents into it.
    reason = tr('O circuito falhou três vezes seguidas. Abre o agendamento para rever o último erro.',
                'Three consecutive runs failed. Open the schedule to review the last error.') if failures else message
    title = tr('Em pausa · ', 'Paused · ') + row['name']
    alert = mesa_delivery.Outbox()
    alert.add(dict(type='notify', config=dict(title=title)), reason)
    with app.db:
        changed = app.db.execute("""UPDATE orchard_circuits SET minutes=0, due=0, scope='', failures=?, revision=?, last=?, lastAt=?
                          WHERE id=? AND pid=? AND revision=?""",
                       (failures, _revision(), _clip(message, 12000), _now(), row['id'], row['pid'], row['revision']))
        if not changed.rowcount:
            return
        _record(app, row, 'error')
        alert.commit(app.db, row['pid'])
        hub.event(app, row['pid'], tr('Mesa · ', 'Agent Canvas · ') + row['name'], message, tr('Pausada', 'Paused'))
    alert.announce(app, row['pid'])
    return title + ' · ' + reason


def _grant_change(current, stored):
    if isinstance(stored, dict) and current.get('team') != stored.get('team'):
        return tr('A equipa ou o modelo mudou. Revê os perfis e autoriza o horário de novo.',
                  'The team or model changed. Review the profiles and approve the schedule again.')
    return tr('O circuito ou os acessos mudaram. Revê o agendamento.', 'The circuit or its permissions changed. Review the schedule.')


def tick(app, start, catalog=None):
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
        check(row['minutes'] in _INTERVALS, tr(*_INCOMPATIBLE))
        graph = _decode(row['spec'], strict=True)
        expanded = _expanded(graph)
        for node in graph['nodes']:
            mesa_engine.unattended(node)
        saved = json.loads(row['scope'])
        check(isinstance(saved, dict), tr(*_INCOMPATIBLE))
        parallel = 'parallelReads' in saved
        scope = _execution_scope(expanded, app, catalog, app.get('projects', pid), parallel)
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        reason = str(exc) if isinstance(exc, mesa_engine.StepError) else tr(
            'Revê o circuito e os acessos.', 'Review the circuit and its permissions.')
    else:
        reason = _grant_change(scope, saved) if scope != saved else None
    if reason is not None:
        message = tr('Agendamento em pausa. ', 'Schedule paused. ') + reason
        _pause(app, row, message)
        app.notice_extension('mesa', state='scheduled', pid=pid, error=message)
        return

    with app.db:
        app.db.execute('UPDATE orchard_circuits SET due=? WHERE id=? AND pid=?',
                       (now + row['minutes'] * 60_000, cid, pid))
    running = app.mesa_running = (pid, cid)
    app.mesa_access = scope

    def done(text, error, *, stopped=False, rejected=False, commit=None):
        # True allows delivery. A short pause notice goes to the UI only.
        # A fila do serviço chama esta função mesmo quando o utilizador cancelou.
        if getattr(app, 'mesa_running', None) is not running:
            return
        app.mesa_running = app.mesa_access = None
        if app.db is None:
            return
        current = app.db.execute('SELECT * FROM orchard_circuits WHERE id=? AND pid=?', (cid, pid)).fetchone()
        if not current or not current['minutes'] or _authorization(current) != _authorization(row):
            return
        try:
            final_scope = _execution_scope(expanded, app, catalog, app.get('projects', pid), parallel)
        except (ValueError, OSError):
            return _pause(app, current, tr('Revê o circuito e os acessos.', 'Review the circuit and its permissions.'))
        if final_scope != scope:
            return _pause(app, current, _grant_change(final_scope, scope))
        label = tr('Mesa · ', 'Agent Canvas · ') + current['name']
        if stopped:
            with app.db:
                _record(app, current, 'stopped')
                hub.event(app, pid, label, tr('Execução agendada', 'Scheduled run'), tr('Interrompida', 'Stopped'))
            return
        if rejected:
            # A review decision is a completed check. Never retain the rejected
            # input, partial outputs, or model feedback which may quote the input.
            status, state = 'rejected', tr('Revisão recusada', 'Review rejected')
            message = last_result(current, status)
        elif error:
            status, state = 'error', tr('Erro', 'Error')
            message = tr('Erro · ', 'Error · ') + error
        else:
            status, state = 'ok', tr('Concluída', 'Completed')
            message = text
        failures = current['failures'] + 1 if status == 'error' else 0
        if failures >= 3:
            return _pause(app, current, tr('Pausa após três falhas. ', 'Paused after three failures. ') + message, failures)
        with app.db:
            app.db.execute("""UPDATE orchard_circuits SET last=?, lastAt=?, failures=?
                              WHERE id=? AND pid=? AND revision=?""",
                           (_clip(message, 12000), _now(), failures, cid, pid, current['revision']))
            _record(app, current, status)
            hub.event(app, pid, label, tr('Execução agendada', 'Scheduled run'), state)
            if status == 'ok' and commit is not None:
                commit()
        return status == 'ok'

    try:
        start(pid, graph, done)
    except Exception as exc:
        if app.mesa_running is not running:
            raise
        message = tr('Não consegui iniciar a execução agendada.', 'Could not start the scheduled run.')
        paused = done('', str(exc) if isinstance(exc, ValueError) else message)
        app.notice_extension('mesa', state='scheduled', pid=pid, error=paused or message)
