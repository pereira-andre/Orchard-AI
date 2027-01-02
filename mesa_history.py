"""Bounded local run metadata. Playback never invokes the execution engine."""
from contextlib import contextmanager
import json
import re
import sqlite3
import time
import uuid

import mesa_engine
from orchard_language import tr


ACTIONS = {'mesaHistoryList', 'mesaHistoryRead', 'mesaHistoryClear'}
LIMIT = 30
_RUN = {'done', 'error', 'stopped', 'rejected'}
_PORTS = {'out', 'yes', 'no'}
_MAX_BYTES = 64 * 1024
_SELECT = """SELECT h.id,h.started,h.elapsed,h.automatic,h.status,h.steps,c.name
             FROM orchard_mesa_runs h LEFT JOIN orchard_circuits c ON c.id=h.circuit AND c.pid=h.pid
             WHERE h.pid=? ORDER BY h.rowid DESC LIMIT ?"""


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS orchard_mesa_runs (
        id TEXT PRIMARY KEY NOT NULL, pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        circuit TEXT REFERENCES orchard_circuits(id) ON DELETE CASCADE,
        started INTEGER NOT NULL, elapsed INTEGER NOT NULL, automatic INTEGER NOT NULL,
        status TEXT NOT NULL, steps INTEGER NOT NULL, trace TEXT NOT NULL)""")
    db.execute('CREATE INDEX IF NOT EXISTS orchard_mesa_run_project ON orchard_mesa_runs(pid)')
    db.execute('CREATE INDEX IF NOT EXISTS orchard_mesa_run_circuit ON orchard_mesa_runs(circuit)')


@contextmanager
def _transaction(db):
    # A standalone SAVEPOINT only commits SQLite's in-memory state. The vault
    # publishes its encrypted snapshot through the connection's commit hook.
    if not db.in_transaction:
        with db:
            yield
        return
    db.execute('SAVEPOINT mesa_run_metadata')
    try:
        yield
    except sqlite3.Error:
        db.execute('ROLLBACK TO mesa_run_metadata')
        raise
    finally:
        db.execute('RELEASE mesa_run_metadata')


def _layout(graph):
    # Use ephemeral indexes, never persist user-supplied node IDs, names or options.
    children = mesa_engine._children(graph)
    index, nodes, edges = {}, [], []
    for parent, sub in [(None, graph), *children.items()]:
        for node in sub['nodes']:
            kind = node['type']
            if kind not in mesa_engine.LABELS:
                raise ValueError('Unknown block')
            index[node['id']] = len(nodes)
            nodes.append(dict(kind=kind, nested=bool(parent)))
    # Draw subcircuits inline. The child's input replaces the incoming connection
    # and its output rejoins the parent's node, which still records completion.
    inputs = {k:next(n['id'] for n in v['nodes'] if n['type']=='text') for k,v in children.items()}
    for parent, sub in [(None, graph), *children.items()]:
        for edge in sub['edges']:
            dest = edge['to']
            port = edge['port']
            if port not in _PORTS:
                raise ValueError('Unknown port')
            edges.append([index[edge['from']],index[inputs.get(dest, dest)],port])
        if parent:
            for n in sub['nodes']:
                if n['type']=='output':
                    edges.append([index[n['id']],index[parent],'out'])
    return index, nodes, edges


class Trace:
    """One per run. These callbacks run on the service queue, including parallel completions."""
    def __init__(self, run):
        self.db = None
        self.circuit = None
        if not run.graph or run.prompt:
            return
        try:
            self.index, self.nodes, self.edges = _layout(run.graph)
        except (KeyError, TypeError, ValueError, StopIteration, RecursionError):
            return  # Diagnostics must not change the outcome of an otherwise valid run.
        self.db = run.app.db
        self.pid = run.pid
        scheduled = getattr(run.app, 'mesa_running', None)
        if run.automatic and scheduled and scheduled[0] == run.pid:
            self.bind(scheduled[1])
        self.started = int(time.time()*1000)
        self.start = time.monotonic()
        self.pending = {}
        self.visited = set()
        self.events = []
        self.last = 0

    def bind(self, circuit):
        if isinstance(circuit, str) and re.fullmatch('[a-f0-9]{32}',circuit):
            self.circuit = circuit

    def elapsed(self):
        return max(0, round((time.monotonic()-self.start)*1000))

    def event(self, state, *, node='', status='', port=None, **_):
        if self.db is None or state not in ('waiting','node') or node not in self.index:
            return
        i = self.index[node]
        if i in self.visited:
            return
        status = 'waiting' if state=='waiting' else status
        if status in ('waiting','running'):
            start = self.pending.setdefault(i, [self.elapsed(),False])
            start[1] |= status=='waiting'
        elif status in ('done','skipped'):
            self._record(i,status,port)

    def _record(self, i, status, port=None):
        end = self.elapsed()
        start, waited = self.pending.pop(i, (self.last, False))
        event = dict(node=i, status=status, at=end, duration=max(0,end-start))
        if self.nodes[i]['kind']=='condition' and port in ('yes','no'):
            event['port'] = port
        if waited:
            event['waited'] = True
        self.events.append(event)
        self.visited.add(i)
        self.last = end

    def finish(self, run, status):
        db, self.db = self.db, None
        if db is None or db is not run.app.db or status not in _RUN:
            return
        if status != 'done':
            failed = self.index.get(getattr(run,'failure_origin',None) or (run.step or {}).get('node',{}).get('id'))
            if failed is not None and failed not in self.visited:
                self._record(failed, status)
            for i in list(self.pending):
                self._record(i, 'stopped')
        raw = json.dumps(dict(nodes=self.nodes,edges=self.edges,events=self.events,partial=bool(getattr(run,'target',''))),separators=(',',':'))
        if len(raw)>_MAX_BYTES:
            return
        try:
            with _transaction(db):
                # The current title is resolved by a project-scoped join at read time.
                db.execute("""INSERT INTO orchard_mesa_runs
                              (id,pid,circuit,started,elapsed,automatic,status,steps,trace)
                              VALUES(?,?,(SELECT id FROM orchard_circuits WHERE id=? AND pid=?),?,?,?,?,?,?)""",
                           (uuid.uuid4().hex,self.pid,self.circuit,self.pid,self.started,self.elapsed(),
                            int(run.automatic),status,len(self.events),raw))
                db.execute("""DELETE FROM orchard_mesa_runs WHERE pid=? AND rowid NOT IN
                              (SELECT rowid FROM orchard_mesa_runs WHERE pid=? ORDER BY rowid DESC LIMIT ?)""",
                           (self.pid,self.pid,LIMIT))
        except (sqlite3.Error, ValueError):
            # The actual run has priority, including during vault shutdown or low disk space.
            return


def handle(app, d):
    import mesa_store as store
    op, pid, db = d.get('action'), d.get('pid'), app.db
    if op not in ACTIONS or not isinstance(pid,str) or not db.execute(
            'SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone():
        raise ValueError(tr('Escolhe um projeto.', 'Choose a project.'))
    if op == 'mesaHistoryRead':
        rid = d.get('run')
        row = db.execute('SELECT trace FROM orchard_mesa_runs WHERE pid=? AND id=?',
                         (pid,rid)).fetchone() if isinstance(rid,str) else None
        if not row or len(row[0])>_MAX_BYTES:
            raise ValueError(tr('A execução já não está disponível.', 'The run is no longer available.'))
        return json.loads(row[0])
    items = [dict(r) for r in db.execute(_SELECT,(pid,LIMIT))]
    if op == 'mesaHistoryList':
        return dict(items=items,limit=LIMIT)
    if getattr(app,'mesa_job',None) or not getattr(app,'window_visible',False):
        raise ValueError(tr('Volta à Mesa após a execução.', 'Return to the canvas when the run finishes.'))
    plan = (op,pid,tuple(v['id'] for v in items))
    if not d.get('token'):
        return store._preview(app,plan,tr(
            'Eliminar o histórico de reprodução deste projeto? Os circuitos, horários e entregas mantêm-se.',
            'Delete the playback history of this project? Circuits, schedules and deliveries will be kept.'))
    store._confirm(app,d['token'],plan)
    db.execute('DELETE FROM orchard_mesa_runs WHERE pid=?',(pid,))
    return dict(cleared=True)
