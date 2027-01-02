"""Private Agent Canvas profiles, explicit project grants and transactional memory."""
from collections import Counter
import re
import secrets

import mesa_engine
from orchard_hub import check
from orchard_language import tr


ACTIONS = {'mesaTeamList', 'mesaTeamSave', 'mesaTeamRecall', 'mesaTeamForget', 'mesaTeamDelete'}
MAX_MEMBERS = 64
MAX_MEMORY = 2000
_FIELDS = {'id', 'revision', 'name', 'job', 'instructions', 'model', 'memory', 'library', 'vision',
           'projects', 'maxInput', 'maxCalls'}
_MISSING = ('O agente já não está disponível neste projeto. Revê a equipa.',
            'This agent is no longer available in this project. Check your team.')
_CHANGED = ('O agente, a memória ou o projeto mudou. Revê a equipa e tenta de novo.',
            'The agent, memory or project changed. Check your team and try again.')
_INVALID = ('Revê os campos do agente.', 'Check the agent settings.')


def schema(db):
    # Both tables belong to the local vault. Only references belong in circuit designs.
    db.execute("""CREATE TABLE IF NOT EXISTS orchard_mesa_team (
        id TEXT PRIMARY KEY, revision TEXT NOT NULL, name TEXT NOT NULL, job TEXT NOT NULL,
        instructions TEXT NOT NULL, model TEXT NOT NULL, memory INTEGER NOT NULL,
        library INTEGER NOT NULL, vision INTEGER NOT NULL, maxInput INTEGER NOT NULL, maxCalls INTEGER NOT NULL)""")
    # Removing a project also erases its memory. A profile without grants remains editable.
    db.execute("""CREATE TABLE IF NOT EXISTS orchard_mesa_grants (
        member TEXT NOT NULL REFERENCES orchard_mesa_team(id) ON DELETE CASCADE,
        pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        value TEXT NOT NULL, epoch TEXT NOT NULL, PRIMARY KEY(member,pid))""")


def _token():
    return secrets.token_hex(16)


def _id(value):
    check(isinstance(value, str) and re.fullmatch('[a-f0-9]{32}', value), tr(*_INVALID))
    return value


def _projects(db):
    # A user can create multiple projects with the same name. Match the picker to the review.
    labels = {}
    for pid, name in db.execute('SELECT id,name FROM projects ORDER BY name,id'):
        if pid == 'personal' and name == 'Pessoal':
            name = tr('Pessoal', 'Personal')
        labels[pid] = ''.join(c for c in name if c.isprintable()).strip()
    counts = Counter(labels.values())
    return {pid: (name if name and counts[name] == 1 else f'{name} · {pid}') for pid, name in labels.items()}


def _profile(db, member):
    row = db.execute('SELECT * FROM orchard_mesa_team WHERE id=?', (_id(member),)).fetchone()
    check(row, tr(*_MISSING))
    profile = dict(row)
    for field in ('memory', 'library', 'vision'):
        profile[field] = bool(profile[field])
    profile['projects'] = [pid for pid, in db.execute(
        'SELECT pid FROM orchard_mesa_grants WHERE member=? ORDER BY pid', (member,))]
    return profile


def get(app, pid, member):
    """Runtime lookup is always scoped. A roster entry alone never grants access."""
    profile = _profile(app.db, member)
    check(pid in profile['projects'], tr(*_MISSING))
    return profile


def _epoch(db, pid, member):
    row = db.execute('SELECT epoch FROM orchard_mesa_grants WHERE member=? AND pid=?', (member, pid)).fetchone()
    check(row, tr(*_CHANGED))
    return row[0]


def recall(db, pid, member):
    row = db.execute("""SELECT value,memory FROM orchard_mesa_grants g JOIN orchard_mesa_team t ON g.member=t.id
                        WHERE g.member=? AND g.pid=?""", (_id(member), pid)).fetchone()
    check(row, tr(*_MISSING))
    return mesa_engine._string(row[0], MAX_MEMORY) if row[1] else ''


class Session:
    """One budget per member, shared across every occurrence and subcircuit in a run."""

    def __init__(self, app, pid):
        self.app, self.db, self.pid = app, app.db, pid
        self._seen = {}
        self._calls = {}
        self._changes = {}

    @property
    def dirty(self):
        return bool(self._changes)

    def _current(self, member):
        check(self.db is not None and self.app.db is self.db, tr(*_CHANGED))
        profile = get(self.app, self.pid, member)
        snapshot = (profile['revision'], _epoch(self.db, self.pid, member))
        check(self._seen.setdefault(member, snapshot) == snapshot, tr(*_CHANGED))
        return profile

    def begin(self, member, text):
        profile = self._current(member)
        name, size, limit = profile['name'], profile['maxInput'], profile['maxCalls']
        check(isinstance(text, str) and len(text) <= size, tr(
            f'«{name}» aceita até {size} caracteres de entrada.', f'“{name}” accepts up to {size} input characters.'))
        count = self._calls.get(member, 0)
        check(count < limit, tr(f'«{name}» atingiu o limite de chamadas nesta execução ({limit}).',
                                f'“{name}” reached the call limit for this run ({limit}).'))
        self._calls[member] = count + 1
        return profile

    def recall(self, member):
        check(member in self._calls, tr(*_INVALID))
        if not self._current(member)['memory']:
            return ''
        if member in self._changes:
            return self._changes[member]
        return recall(self.db, self.pid, member)

    def remember(self, member, text):
        check(member in self._calls, tr(*_INVALID))
        if self._current(member)['memory']:
            self._changes[member] = mesa_engine.checked_value(text)[-MAX_MEMORY:]

    def validate(self):
        for member in self._seen:
            self._current(member)

    def commit(self):
        # Caller owns one transaction with the run's other effects and scheduled status.
        self.validate()
        for member, value in self._changes.items():
            row = self.db.execute("""UPDATE orchard_mesa_grants SET value=?,epoch=?
                                     WHERE member=? AND pid=? AND epoch=?""",
                                  (value, _token(), member, self.pid, self._seen[member][1]))
            check(row.rowcount == 1, tr(*_CHANGED))
        self._changes.clear()


def _settings(raw, projects, catalog):
    check(isinstance(raw, dict) and raw.keys() <= _FIELDS, tr(*_INVALID))
    data = {}
    for key, size in (('name', 80), ('job', 160), ('instructions', 2000), ('model', 256)):
        data[key] = mesa_engine._string(raw.get(key, ''), size, key != 'instructions').strip()
        check(data[key] or key == 'model', tr('Indica o nome, a função e as instruções do agente.',
                                              'Enter the agent’s name, role and instructions.'))
    check(not data['model'] or catalog.installed(data['model']),
          tr('Escolhe um modelo instalado ou o modelo atual.', 'Choose an installed model or the current model.'))
    for flag in ('memory', 'library', 'vision'):
        data[flag] = raw.get(flag, False)
        check(type(data[flag]) is bool, tr(*_INVALID))
    for key, default, limit in (('maxInput', 12000, 12000), ('maxCalls', 4, 32)):
        data[key] = raw.get(key, default)
        check(type(data[key]) is int and 1 <= data[key] <= limit,
              tr('Usa 1 a 12 000 caracteres e 1 a 32 chamadas por execução.',
                 'Use 1 to 12,000 characters and 1 to 32 calls per run.'))
    allowed = raw.get('projects')
    check(isinstance(allowed, list) and 0 < len(allowed) <= len(projects)
          and all(isinstance(p, str) and p in projects for p in allowed)
          and len(set(allowed)) == len(allowed),
          tr('Escolhe pelo menos um projeto disponível.', 'Choose at least one available project.'))
    data['projects'] = sorted(allowed)
    return data


def _project_names(projects, ids):
    return ', '.join(projects[pid] for pid in ids)


def _same_settings(old, data):
    return old is not None and all(old[key] == value for key, value in data.items())


def _details(data, old, projects):
    enabled = [label for key, label in (
        ('library', tr('pesquisa na biblioteca do projeto', 'project library search')),
        ('vision', tr('imagens ligadas ao agente', 'images connected to the agent'))) if data[key]]
    lines = [tr('Atualizar agente', 'Update agent') if old else tr('Criar agente', 'Create agent'),
             data['name'] + ' · ' + data['job'],
             tr('Projetos autorizados', 'Allowed projects') + ' · ' + _project_names(projects, data['projects']),
             tr('Modelo', 'Model') + ' · ' + (data['model'] or tr('atual', 'current')),
             tr('Ferramentas', 'Tools') + ' · ' + (', '.join(enabled) or tr('nenhuma', 'none')),
             tr('Memória', 'Memory') + ' · ' +
             (tr('últimos 2 000 caracteres do resultado do bloco por projeto', 'last 2,000 characters of the block result per project')
              if data['memory'] else tr('desligada', 'off')),
             tr('Caracteres por entrada', 'Characters per input') + ' · ' + str(data['maxInput']),
             tr('Chamadas por execução', 'Calls per run') + ' · ' + str(data['maxCalls'])]
    if old:
        removed = sorted(set(old['projects']) - set(data['projects']))
        if removed:
            lines.append(tr('Remover acesso e apagar a memória', 'Remove access and erase memory') +
                         ' · ' + _project_names(projects, removed))
        if old['memory'] and not data['memory']:
            lines.append(tr('Desligar a memória apaga as respostas guardadas em todos os projetos.',
                            'Turning memory off erases saved responses in all projects.'))
        if _same_settings(old, data):
            lines.append(tr('Sem alterações. Os agendamentos mantêm-se.', 'No changes. Schedules stay active.'))
        else:
            lines.append(tr('Revê os agendamentos que usam este agente.', 'Review schedules that use this agent.'))
    lines += [tr('Instruções', 'Instructions'), '    ' + data['instructions'].replace('\n', '\n    ')]
    return '\n'.join(lines)


def _save(db, member, data, old):
    values = (data['name'], data['job'], data['instructions'], data['model'], data['memory'],
              data['library'], data['vision'], data['maxInput'], data['maxCalls'])
    previous = set(old['projects']) if old else set()
    allowed = set(data['projects'])
    if old:
        db.execute("""UPDATE orchard_mesa_team SET revision=?,name=?,job=?,instructions=?,model=?,memory=?,
                      library=?,vision=?,maxInput=?,maxCalls=? WHERE id=?""", (_token(), *values, member))
        for pid in previous - allowed:
            db.execute('DELETE FROM orchard_mesa_grants WHERE member=? AND pid=?', (member, pid))
        if not data['memory']:
            db.execute("UPDATE orchard_mesa_grants SET value='',epoch=? WHERE member=?", (_token(), member))
    else:
        member = _token()
        db.execute('INSERT INTO orchard_mesa_team VALUES (?,?,?,?,?,?,?,?,?,?,?)', (member, _token(), *values))
    for pid in allowed - previous:
        db.execute("INSERT INTO orchard_mesa_grants VALUES (?,?,'',?)", (member, pid, _token()))
    return dict(item=_profile(db, member))


def handle(app, d, catalog):
    import mesa_store as store
    op, pid, db = d.get('action'), d.get('pid'), app.db
    projects = _projects(db)
    check(isinstance(pid, str) and pid in projects and op in ACTIONS, tr(*_INVALID))
    if op == 'mesaTeamList':
        all_projects = d.get('all', False)
        check(type(all_projects) is bool, tr(*_INVALID))
        ids = db.execute('SELECT id FROM orchard_mesa_team') if all_projects else db.execute(
            'SELECT member FROM orchard_mesa_grants WHERE pid=?', (pid,))
        items = [_profile(db, member) for member, in ids]
        items.sort(key=lambda item: (item['name'].casefold(), item['id']))
        return dict(items=items, projects=[dict(id=k, name=v) for k, v in projects.items()])

    old = data = None
    if op == 'mesaTeamSave':
        raw = d.get('profile')
        data = _settings(raw, projects, catalog)
        member, revision = raw.get('id', ''), raw.get('revision', '')
        if member == '':
            check(revision == '', tr(*_CHANGED))
            check(db.execute('SELECT COUNT(*) FROM orchard_mesa_team').fetchone()[0] < MAX_MEMBERS,
                  tr('A equipa aceita até 64 agentes.', 'The team supports up to 64 agents.'))
        else:
            old = _profile(db, member)
    else:
        member, revision = d.get('member'), d.get('revision')
        old = _profile(db, member)
    if old:
        check(old['revision'] == revision, tr(*_CHANGED))
    if op == 'mesaTeamRecall':
        return dict(text=recall(db, pid, member))

    check(not getattr(app, 'mesa_job', None) and not getattr(app, 'mesa_running', None),
          tr('Aguarda o fim da execução para editar a equipa.', 'Wait for the run to finish before editing the team.'))
    if op == 'mesaTeamSave':
        detail = _details(data, old, projects)
    elif op == 'mesaTeamDelete':
        detail = (tr('Apagar o agente e toda a sua memória?', 'Delete the agent and all its memory?') +
                  '\n' + old['name'] + ' · ' + old['job'] + '\n' +
                  _project_names(projects, old['projects']) + '\n' +
                  tr('Os circuitos ligados vão precisar de outro agente.',
                     'Linked circuits will need another agent.'))
    else:
        check(recall(db, pid, member), tr('Não há memória guardada.', 'There is no saved memory.'))
        detail = tr('Apagar a memória deste agente neste projeto?', 'Erase this agent’s memory in this project?')
        detail += '\n' + old['name'] + ' · ' + _project_names(projects, [pid])
    # Never include memory contents in the approval detail or in a serialized profile.
    epochs = tuple(db.execute('SELECT pid,epoch FROM orchard_mesa_grants WHERE member=? ORDER BY pid',
                              (member,))) if old else ()
    plan = (op, pid, member, revision, data, detail, epochs)
    if not d.get('token'):
        return store._preview(app, plan, detail)
    store._confirm(app, d['token'], plan)
    if op == 'mesaTeamSave' and _same_settings(old, data):
        return dict(item=old)
    app.mesa_retry = None
    if op == 'mesaTeamSave':
        return _save(db, member, data, old)
    if op == 'mesaTeamDelete':
        db.execute('DELETE FROM orchard_mesa_team WHERE id=?', (member,))
    else:
        db.execute("UPDATE orchard_mesa_grants SET value='',epoch=? WHERE member=? AND pid=?", (_token(), member, pid))
    return dict(deleted=True)
