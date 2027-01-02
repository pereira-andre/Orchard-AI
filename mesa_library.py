"""Private project templates, design revisions and visual annotations."""
import files
from orchard_language import tr
from orchard_hub import check
import routines


VERSIONS = 12
TEMPLATES = 32
COLORS = {'green', 'blue', 'amber', 'purple', 'red', 'gray'}
ACTIONS = {'mesaClearVersions', 'mesaVersions', 'mesaRestoreDraft', 'mesaTemplates', 'mesaMakeTemplate',
           'mesaTemplate', 'mesaDeleteTemplate'}
_MISSING = ('O desenho já não está disponível. Volta a abrir a lista.',
            'That design is no longer available. Reopen the list.')


def visuals(graph, nodes):
    """Validate annotations against the complete set of block IDs before slicing a run."""
    import mesa_engine
    groups, notes = graph.get('groups', []), graph.get('notes', [])
    check(isinstance(groups, list) and len(groups) <= 16 and isinstance(notes, list) and len(notes) <= 32,
          tr('Usa até 16 grupos e 32 notas por circuito.', 'Use up to 16 groups and 32 notes per circuit.'))
    used, assigned = set(nodes), set()

    def annotation(obj, fields):
        check(isinstance(obj, dict) and obj.keys() == fields and isinstance(obj['color'], str)
              and obj['color'] in COLORS, tr('Confirma o grupo ou a nota.', 'Check the group or note.'))
        key = mesa_engine._identifier(obj['id'])
        check(key not in used, tr('Há identificadores repetidos no circuito.', 'Duplicate IDs in this circuit.'))
        used.add(key)
        return dict(id=key, color=obj['color'])

    result = {}
    for group in groups:
        clean = annotation(group, {'id', 'name', 'color', 'nodes'})
        members = group['nodes']
        check(isinstance(members, list) and 1 <= len(members) <= len(nodes),
              tr('Escolhe os blocos do grupo.', 'Select the blocks in the group.'))
        for key in members:
            check(isinstance(key, str) and key in nodes,
                  tr('O grupo inclui um bloco inexistente.', 'The group includes a missing block.'))
            check(key not in assigned,
                  tr('Cada bloco só pode pertencer a um grupo.', 'Each block can belong to only one group.'))
            assigned.add(key)
        clean.update(name=routines._text(group['name'], 80, True), nodes=list(members))
        result.setdefault('groups', []).append(clean)
    for note in notes:
        clean = annotation(note, {'id', 'text', 'x', 'y', 'color'})
        check(all(type(note[k]) in (int, float) and -100000 <= note[k] <= 100000 for k in ('x', 'y')),
              tr('Posição de nota inválida.', 'Invalid note position.'))
        text = mesa_engine._string(note['text'], 2000)
        check(not files.HIDDEN.search(text.replace('\n', '')) and not files.CREDENTIAL.search(text),
              tr('Retira credenciais e caracteres ocultos da nota.', 'Remove credentials and hidden characters from the note.'))
        clean.update(text=text, x=note['x'], y=note['y'])
        result.setdefault('notes', []).append(clean)
    return result


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS orchard_circuit_versions (
        id TEXT PRIMARY KEY NOT NULL, circuit TEXT NOT NULL REFERENCES orchard_circuits(id) ON DELETE CASCADE,
        name TEXT NOT NULL, spec TEXT NOT NULL, created INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS orchard_mesa_templates (
        id TEXT PRIMARY KEY NOT NULL, pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        name TEXT NOT NULL, spec TEXT NOT NULL, created INTEGER NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS previous_circuits ON orchard_circuit_versions(circuit)")
    db.execute("CREATE INDEX IF NOT EXISTS project_templates ON orchard_mesa_templates(pid)")


def snapshot(db, row):
    import mesa_store as store
    db.execute('INSERT INTO orchard_circuit_versions VALUES (?,?,?,?,?)',
               (store._revision(), row['id'], row['name'], row['spec'], store._now()))
    db.execute("""DELETE FROM orchard_circuit_versions WHERE circuit=? AND rowid NOT IN
               (SELECT rowid FROM orchard_circuit_versions WHERE circuit=? ORDER BY rowid DESC LIMIT ?)""",
               (row['id'], row['id'], VERSIONS))


def restore_record(record):
    import mesa_store as store
    check(type(record['created']) is int and 0 <= record['created'] < 253402300800000, tr(*store._INCOMPATIBLE))
    record.update(name=routines._text(record['name'], 80, True),
                  spec=store._encode(store._decode(record['spec'])))


def handle(app, op, d, pid):
    import mesa_store as store
    db = app.db
    if op in ('mesaVersions', 'mesaRestoreDraft', 'mesaClearVersions'):
        circuit = store._find(app, pid, d.get('circuit'))
        check(circuit['revision'] == d.get('revision'), tr(*store._STALE))
        query, owner = ' FROM orchard_circuit_versions WHERE circuit=?', circuit['id']
    else:
        query, owner = ' FROM orchard_mesa_templates WHERE pid=?', pid
    if op in ('mesaVersions', 'mesaTemplates'):
        rows = db.execute('SELECT id,name,created' + query + ' ORDER BY rowid DESC', (owner,))
        return dict(items=[dict(row) for row in rows])
    if op == 'mesaClearVersions':
        check(d.get('confirmed') is True, tr('Confirma a eliminação das versões.', 'Confirm deletion of previous versions.'))
        db.execute('DELETE FROM orchard_circuit_versions WHERE circuit=?', (owner,))
        return dict(deleted=True)
    if op == 'mesaMakeTemplate':
        check(db.execute('SELECT COUNT(*)' + query, (pid,)).fetchone()[0] < TEMPLATES,
              tr('Já tens 32 modelos de circuito neste projeto. Remove um primeiro.',
                 'This project already has 32 templates. Remove one first.'))
        design = store._portable(d)
        check(design['graph']['nodes'], tr('Adiciona pelo menos um bloco.', 'Add at least one block.'))
        db.execute('INSERT INTO orchard_mesa_templates VALUES (?,?,?,?,?)',
                   (store._revision(), pid, design['name'], store._encode(design['graph']), store._now()))
        return dict(saved=True)
    key = d.get('design')
    check(isinstance(key, str) and key, tr(*_MISSING))
    row = db.execute('SELECT name,spec' + query + ' AND id=?', (owner, key)).fetchone()
    check(row, tr(*_MISSING))
    if op == 'mesaDeleteTemplate':
        db.execute('DELETE FROM orchard_mesa_templates WHERE id=? AND pid=?', (key, pid))
        return dict(deleted=True)
    check(op in ('mesaTemplate', 'mesaRestoreDraft'), tr(*_MISSING))
    return dict(name=row['name'], graph=store._decode(row['spec']))
