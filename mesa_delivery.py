"""Private, project-scoped canvas outputs. Creation never chooses a filesystem destination."""
import base64
import json
import re
import secrets
import time

import bookshelf
import orchard_docs
from orchard_language import tr

ACTIONS = {'mesaInboxList', 'mesaInboxOpen', 'mesaInboxDelete'}
MAX_ENTRIES = 30
MAX_BATCH = 4 * 1024**2
MAX_BYTES = 16 * 1024**2


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS orchard_mesa_inbox (
        id TEXT PRIMARY KEY, pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        created INTEGER NOT NULL, title TEXT NOT NULL, format TEXT NOT NULL,
        message TEXT NOT NULL, payload BLOB NOT NULL, unread INTEGER NOT NULL)""")
    db.execute('CREATE INDEX IF NOT EXISTS mesa_inbox_project ON orchard_mesa_inbox(pid,created)')


def unread(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='orchard_mesa_inbox'").fetchone():
        return []
    return [dict(pid=pid,count=count) for pid,count in db.execute(
        'SELECT pid,COUNT(*) FROM orchard_mesa_inbox WHERE unread=1 GROUP BY pid')]


def search(db, pid, text, limit):
    if not text.strip():
        raise ValueError(tr('Indica os termos a procurar.', 'Provide search terms.'))
    results = bookshelf.retrieve(db, pid, text, limit=limit)
    if not results:
        return tr('Sem resultados na biblioteca deste projeto.', 'No matches in this project library.')
    blocks = []
    # Keep one excerpt per selected passage. The combined result also fits an Agent input.
    budget = 11700 // len(results)
    for i, row in enumerate(results, 1):
        where = tr('página ', 'page ') + str(row['page']) if row['page'] else tr('passagem ', 'passage ') + str(row['part'])
        source = f"[{i}] {row['name']} · {where}\n"
        excerpt = row['text'].strip()
        n = max(1, budget - len(source))
        blocks.append(source + (excerpt if len(excerpt) <= n else excerpt[:n-1] + '…'))
    return '\n\n'.join(blocks)


def _filename(name, fmt):
    name = re.sub(r'\.(?:pdf|md|xlsx)$', '', name.strip(), flags=re.I)
    if (not name or name.startswith('.') or name.endswith(('.', ' ')) or
            re.search(r'[\\/:<>"|?*]', name) or not name.isprintable() or
            re.match(r'^(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³]) *(?:\.|$)', name, re.I) or
            len(name.encode('utf-8')) > 245 or fmt not in ('md','pdf','xlsx')):
        raise ValueError(tr('Escolhe um nome de documento simples, sem pastas.', 'Choose a simple document name without folders.'))
    return name + '.' + fmt


class Outbox:
    """Stage outputs until the whole run and its access checks have succeeded."""
    def __init__(self):
        self.items = []
        self.size = 0

    def add(self, node, text):
        cfg = node['config']
        source = text
        if node['type'] == 'notify':
            title, fmt, data = cfg['title'].strip(), 'alert', b''
        else:
            fmt = cfg['format']
            title = _filename(cfg['name'], fmt)
            # A repeated JSON string list becomes one printable item per line.
            if text.lstrip().startswith('['):
                try:
                    items = json.loads(text)
                    if isinstance(items, list) and all(isinstance(item,str) for item in items):
                        source = '\n'.join(items)
                except (ValueError, RecursionError):
                    pass
            data = orchard_docs.export(fmt, source)
        self.size += len(data)
        if self.size > MAX_BATCH or len(self.items) >= MAX_ENTRIES:
            raise ValueError(tr('Usa até 30 entregas e 4 MiB por execução.', 'Use up to 30 deliveries and 4 MiB per run.'))
        message = source if len(source) <= 1000 else source[:999] + '…'
        self.items.append((secrets.token_hex(16), title, fmt, message, data))
        return text

    def commit(self, db, pid):
        for ident, title, fmt, message, data in self.items:
            db.execute('INSERT INTO orchard_mesa_inbox VALUES (?,?,?,?,?,?,?,?)',
                       (ident, pid, int(time.time()*1000), title, fmt, message, data, int(fmt == 'alert')))
        total = 0
        for index, (ident, size) in enumerate(db.execute(
                'SELECT id,length(payload) FROM orchard_mesa_inbox WHERE pid=? ORDER BY rowid DESC', (pid,)).fetchall()):
            total += size
            if index >= MAX_ENTRIES or total > MAX_BYTES:
                db.execute('DELETE FROM orchard_mesa_inbox WHERE pid=? AND id=?', (pid, ident))

    def announce(self, app, pid):
        scheduler = getattr(app, 'scheduler', None)
        if scheduler and self.items:
            # Notifications sent to the OS are generic. Never put document contents in an alert.
            alert = any(item[2] == 'alert' for item in self.items)
            scheduler._notify(dict(canvas=True, pid=pid) if alert else None)


def handle(app, d):
    import mesa_store
    db, pid, op = app.db, d['pid'], d['action']
    app.get('projects', pid)
    if op == 'mesaInboxList':
        rows = db.execute("""SELECT id,title,format,created,length(payload) AS size,unread FROM orchard_mesa_inbox
                             WHERE pid=? ORDER BY rowid DESC""", (pid,))
        return dict(items=[dict(row) for row in rows])
    ident = d.get('entry')
    if not isinstance(ident, str) or not re.fullmatch('[a-f0-9]{32}', ident):
        raise ValueError(tr('Seleciona uma entrega.', 'Choose a delivery.'))
    row = db.execute('SELECT * FROM orchard_mesa_inbox WHERE pid=? AND id=?', (pid, ident)).fetchone()
    if not row:
        raise ValueError(tr('A entrega já não está disponível.', 'The delivery is no longer available.'))
    if op == 'mesaInboxDelete':
        plan = (op, pid, ident)
        if not d.get('token'):
            return mesa_store._preview(app, plan, tr('Apagar da caixa da Mesa?', 'Delete from the canvas inbox?')+'\n'+row['title'])
        mesa_store._confirm(app, d['token'], plan)
        db.execute('DELETE FROM orchard_mesa_inbox WHERE pid=? AND id=?', (pid, ident))
        return dict(deleted=True)
    if op != 'mesaInboxOpen':
        raise ValueError(tr('Pedido inválido.', 'Invalid request.'))
    db.execute('UPDATE orchard_mesa_inbox SET unread=0 WHERE pid=? AND id=?', (pid, ident))
    return dict(name=row['title'], format=row['format'], message=row['message'],
                bytes=base64.b64encode(row['payload']).decode('ascii'))
