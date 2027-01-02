"""Private, project-scoped canvas records. Tables and keys are values, never SQL identifiers."""
import json
import secrets
import time

from orchard_language import tr
from orchard_hub import check
import mesa_engine


MAX_ENTRIES = 256
MAX_BYTES = 2 * 1024**2
KINDS = {'memory', 'compare', 'database'}
_MISSING = ('O registo já não existe neste projeto.', 'This record no longer exists in this project.')
_INVALID = ('Escolhe um registo válido da Mesa.', 'Choose a valid canvas record.')
_EXPIRED = ('O projeto ou os dados mudaram. Executa de novo.', 'The project or its data changed. Run again.')


def schema(db):
    # The vault owns these rows. Designs, versions, templates and portable backups never carry them.
    db.execute("""CREATE TABLE IF NOT EXISTS orchard_mesa_data (
        pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        kind TEXT NOT NULL, bucket TEXT NOT NULL, entry TEXT NOT NULL,
        value TEXT NOT NULL, updated INTEGER NOT NULL, revision TEXT NOT NULL,
        PRIMARY KEY(pid,kind,bucket,entry))""")


def _identity(kind, table, key):
    check(isinstance(kind, str) and kind in KINDS, tr(*_INVALID))
    for label in (table, key):
        mesa_engine._string(label, 64, True)
        check(label.strip() == label, tr(*_INVALID))
    check(key and bool(table) == (kind == 'database'), tr(*_INVALID))
    return kind, table, key


def _metadata(db, pid):
    return db.execute("""SELECT kind,bucket,entry,length(CAST(value AS BLOB)) AS size,updated,revision
                         FROM orchard_mesa_data WHERE pid=? ORDER BY kind,bucket,entry""", (pid,)).fetchall()


def _value(db, pid, identity):
    row = db.execute("""SELECT value FROM orchard_mesa_data
                        WHERE pid=? AND kind=? AND bucket=? AND entry=?""", (pid, *identity)).fetchone()
    return None if row is None else mesa_engine.checked_value(row[0])


def _size(text):
    return len(text.encode('utf-8'))


class State:
    """One run, including its subcircuits. Nothing writes until the final success transaction."""

    def __init__(self, app, pid):
        self.app, self.pid, self.db = app, pid, app.db if app is not None else None
        self._changes = {}
        self._initial = None

    @classmethod
    def simulated(cls):
        """Apply the same rules to an isolated set of sample values."""
        state = cls(None, None)
        state._initial = {}
        return state

    @property
    def dirty(self):
        return bool(self._changes)

    def _index(self):
        check(self.db is not None and self.db is self.app.db, tr(*_EXPIRED))
        return {(kind, table, key): (size, revision)
                for kind, table, key, size, _, revision in _metadata(self.db, self.pid)}

    def _keys(self):
        return (set(self._initial) | set(self._changes)) - {k for k, v in self._changes.items() if v is None}

    def _stage(self, identity, value):
        keys = self._keys() - {identity}
        size = sum(_size(self._changes[k]) if k in self._changes else self._initial[k][0] for k in keys)
        if value is not None:
            size += _size(value)
            keys.add(identity)
        check(len(keys) <= MAX_ENTRIES and size <= MAX_BYTES, tr(
            'Os dados da Mesa atingiram o limite de 256 registos ou 2 MiB por projeto. Elimina registos antigos.',
            'Canvas data is limited to 256 records or 2 MiB per project. Remove old records.'))
        self._changes[identity] = value

    def apply(self, node, text):
        kind, cfg = node['type'], node['config']
        op = cfg['op']
        text = mesa_engine.checked_value(text)
        if kind == 'compare' and op == 'literal':
            return mesa_engine.compare(cfg['value'], text)
        if self._initial is None:
            self._initial = self._index()
        if kind == 'database' and op == 'list':
            keys = sorted(key for k, table, key in self._keys() if k == kind and table == cfg['table'])
            return mesa_engine.checked_value(json.dumps(keys, ensure_ascii=False))
        identity = _identity(kind, cfg.get('table', ''), cfg['key'])
        if (kind, op) in (('memory', 'remember'), ('database', 'put')):
            self._stage(identity, text)
            return text
        if kind == 'database' and op == 'delete':
            self._stage(identity, None)
            return text
        previous = self._changes.get(identity)
        if identity not in self._changes and identity in self._initial:
            previous = _value(self.db, self.pid, identity)
        if kind == 'database' and op == 'get':
            check(previous is not None, tr(*_MISSING))
            return previous
        if kind == 'memory' and op in ('exchange', 'recall'):
            if op == 'exchange':
                self._stage(identity, text)
            return text if previous is None else previous
        if kind == 'compare' and op == 'previous':
            result = mesa_engine.compare(previous, text)
            self._stage(identity, text)
            return result
        raise ValueError(tr(*_INVALID))

    def commit(self):
        """The caller owns the transaction, together with scheduled status or notification writes."""
        if not self.dirty:
            return
        check(self._initial == self._index(), tr(*_EXPIRED))
        check(self.db.execute('SELECT 1 FROM projects WHERE id=?', (self.pid,)).fetchone(), tr(*_EXPIRED))
        now = int(time.time() * 1000)
        for identity, value in self._changes.items():
            if value is None:
                self.db.execute("""DELETE FROM orchard_mesa_data
                                   WHERE pid=? AND kind=? AND bucket=? AND entry=?""", (self.pid, *identity))
            else:
                self.db.execute("""INSERT OR REPLACE INTO orchard_mesa_data
                                   (pid,kind,bucket,entry,value,updated,revision) VALUES(?,?,?,?,?,?,?)""",
                                (self.pid, *identity, value, now, secrets.token_hex(16)))
        self._changes.clear()


def handle(app, op, d, project):
    """Listing returns metadata only. Deletion grants are bound to the reviewed row revisions."""
    import mesa_store as store
    pid, db = d['pid'], app.db
    single = any(k in d for k in ('kind', 'key', 'table'))
    identity = _identity(d.get('kind'), d.get('table', ''), d.get('key')) if single else None
    if op == 'mesaDataList':
        if single:
            value = _value(db, pid, identity)
            check(value is not None, tr(*_MISSING))
            return dict(value=value)
        items = [dict(kind=kind, table=table, key=key, size=size, updated=updated)
                 for kind, table, key, size, updated, _ in _metadata(db, pid)]
        return dict(items=items, count=len(items))

    check(op == 'mesaDataClear', tr(*_INVALID))
    check(not getattr(app, 'mesa_job', None) and not getattr(app, 'mesa_running', None),
          tr('Aguarda o fim da execução antes de apagar dados.', 'Wait for the run to finish before clearing data.'))
    rows = [(kind, table, key, revision) for kind, table, key, _, _, revision in _metadata(db, pid)
            if identity is None or identity == (kind, table, key)]
    plan = ('data-clear', pid, project['name'], identity, rows)
    if not d.get('token'):
        check(rows, tr(*_MISSING))
        if single:
            kind, table, key = identity
            name = {'memory': tr('Memória', 'Memory'), 'compare': tr('Comparar', 'Compare'),
                    'database': tr('Base de dados', 'Database')}[kind]
            label = ' · '.join(p for p in (name, table, key) if p)
        else:
            label = tr(f'Todos os registos da Mesa ({len(rows)})', f'All canvas records ({len(rows)})')
        detail = tr('Apagar definitivamente os dados indicados deste projeto?', 'Permanently remove this data from the project?')
        project_name = ''.join(c for c in project['name'] if c.isprintable())
        return store._preview(app, plan, f'{detail}\n{project_name}\n{label}')
    store._confirm(app, d['token'], plan)
    if single:
        db.execute('DELETE FROM orchard_mesa_data WHERE pid=? AND kind=? AND bucket=? AND entry=?', (pid, *identity))
    else:
        db.execute('DELETE FROM orchard_mesa_data WHERE pid=?', (pid,))
    app.mesa_retry = None
    return dict(deleted=len(rows))
