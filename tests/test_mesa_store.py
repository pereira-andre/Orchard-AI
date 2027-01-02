"""Mesa no perfil descartável. Sem rede, modelos ou pastas do utilizador."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import continuity
import files
import mesa_store as store
import mesa_state
import orchard_language
import service
import vault


def example(kind='text', **config):
    return dict(nodes=[dict(id='a', type=kind, config=config or {'text': 'Olá'}),
                       dict(id='b', type='output')],
                edges=[{'from': 'a', 'to': 'b', 'port': 'out'}])


def flow(*steps):
    """Connect an input, some transforms and a single result."""
    nodes = [dict(id='x', type='text', config={'text': 'Exemplo'})]
    nodes.extend(dict(id='step' + str(i), type=kind, config=cfg)
                 for i, (kind, cfg) in enumerate(steps))
    nodes.append(dict(id='y', type='output'))
    edges = [{'from':a['id'], 'to':b['id'], 'port':'out'} for a,b in zip(nodes, nodes[1:])]
    return dict(nodes=nodes, edges=edges)


def annotated(**options):
    return dict(example(**options),
                groups=[dict(id='g1', name='Parte A', color='purple', nodes=['a', 'b'])],
                notes=[dict(id='n1', text='Nota\n  com recuo', color='blue', x=-100000, y=8.5)])


def ref(item):
    return dict(circuit=item['id'], revision=item['revision'])


class Mesa(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = base / 'Projeto'
        self.folder = self.root / 'Entrada'
        self.folder.mkdir(parents=True)
        self.doc = self.folder / 'Um.txt'
        self.doc.write_text('Olá, Mesa!', encoding='utf-8')
        self.enterContext(patch.object(service, 'catalog', SimpleNamespace(CATALOG={}, available=lambda: [])))
        self.enterContext(patch.object(service, 'emit'))
        self.enterContext(patch.object(store.monitor, 'fetch', side_effect=AssertionError))
        self.enterContext(patch.object(files, 'BACKUPS', base / 'Perfil' / 'Backups'))
        self.app = service.Orchard(base / 'Perfil')
        self.addCleanup(self.close)
        with self.app.db as db:
            db.execute("INSERT INTO projects VALUES('outro','Outro','','')")
            db.execute("UPDATE projects SET folder=? WHERE id='personal'", (str(self.root),))

    def close(self):
        self.app.suspend_extensions()
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def call(self, operation, pid='personal', **options):
        with self.app.db:
            return self.app.action(dict(action='mesa' + operation, pid=pid, id='rpc', **options))

    def save(self, graph=None, **options):
        return self.call('Save', name='Relatório', graph=graph or example(), **options)['item']

    def items(self, pid='personal'):
        return self.call('List', pid)['items']

    def schedule(self, item, minutes=60):
        d = dict(**ref(item), minutes=minutes)
        preview = self.call('Schedule', **d)
        return self.call('Schedule', **d, token=preview['token'])['item']

    def due(self, item):
        with self.app.db as db:
            db.execute('UPDATE orchard_circuits SET due=1 WHERE id=?', (item['id'],))

    def autosave(self, enabled):
        with self.app.db:
            self.app.action(dict(action='prefs', prefs=dict(mesaAutosave=enabled)))

    def test_autosave_is_opt_in_private_and_cleared_across_projects_on_opt_out(self):
        request = dict(name='', graph=dict(nodes=[dict(id='x', type='file')], edges=[]))
        self.assertIsNone(self.call('DraftLoad')['draft'])
        self.assertRaises(ValueError, self.call, 'DraftSave', **request)
        self.assertRaises(ValueError, self.autosave, 'true')
        self.app.window_visible = False
        self.assertRaises(ValueError, self.autosave, True)
        self.app.window_visible = True
        self.autosave(True)
        with patch.object(store, '_access', side_effect=AssertionError):
            self.call('DraftSave', **request, minutes=60, scope='private', token='bad', last='output')
            draft = self.call('DraftLoad')['draft']
            self.assertEqual(set(draft), {'circuit','revision','stale','graph','name','updated'})
            self.assertFalse(draft['stale'])
            self.assertEqual((draft['circuit'], draft['revision'], draft['name']), ('', '', ''))
            self.assertEqual(draft['graph']['nodes'][0]['config'], {'path':''})
            self.assertFalse(self.items())
            self.assertIsNone(self.call('DraftLoad', 'outro')['draft'])
            self.call('DraftSave', name='Último', graph=annotated())
            self.call('DraftSave', 'outro', name='Externo', graph=example())
            self.assertEqual(self.call('DraftLoad')['draft']['name'], 'Último')
            self.assertEqual(self.call('DraftLoad', 'outro')['draft']['name'], 'Externo')
            self.assertEqual(self.app.db.execute('SELECT count(*) FROM orchard_mesa_drafts').fetchone()[0], 2)
        self.call('DraftClear', 'outro')
        self.assertIsNone(self.call('DraftLoad', 'outro')['draft'])
        self.assertIsNotNone(self.call('DraftLoad')['draft'])
        self.call('DraftSave', 'outro', **request)
        self.autosave(False)
        self.assertFalse(self.app.db.execute('SELECT * FROM orchard_mesa_drafts').fetchall())
        self.assertRaises(ValueError, self.call, 'DraftSave', **request)
        self.autosave(True)
        self.assertIsNone(self.call('DraftLoad')['draft'])
        self.assertIsNone(self.call('DraftLoad', 'outro')['draft'])

    def test_autosave_recovers_the_exact_revision_or_an_unscheduled_copy(self):
        self.autosave(True)
        scheduled = self.schedule(self.save())
        design = dict(name='Não guardado', graph=annotated(text='Alteração local'))
        self.call('DraftSave', **ref(scheduled), **design)
        self.assertEqual(self.items(), [scheduled])
        draft = self.call('DraftLoad')['draft']
        self.assertEqual((draft['circuit'], draft['revision'], draft['stale']),
                         (scheduled['id'], scheduled['revision'], False))
        self.assertNotIn('minutes', draft)
        self.assertRaises(ValueError, self.call, 'DraftSave', 'outro', **ref(scheduled), **design)
        other = self.call('Save', **ref(scheduled), name='Outro título', graph=scheduled['graph'])['item']
        stale = self.call('DraftLoad')['draft']
        self.assertEqual(stale, dict(draft, circuit='', revision='', stale=True))
        self.assertRaises(ValueError, self.call, 'DraftSave', **ref(scheduled), **design)
        copy = self.call('Save', **stale)['item']
        self.assertIsNone(self.call('DraftLoad')['draft'])
        self.assertNotEqual(copy['id'], other['id'])
        self.assertEqual((copy['minutes'], copy['last'], copy['lastStatus']), (0, '', ''))
        self.assertEqual(self.items(), [copy, other])
        self.call('DraftSave', **ref(other), **design)
        exact = self.call('DraftLoad')['draft']
        stored = self.call('Save', **exact)['item']
        self.assertEqual((stored['id'], stored['minutes']), (other['id'], 0))
        self.assertIsNone(self.call('DraftLoad')['draft'])

    def test_project_and_circuit_deletion_remove_working_copy(self):
        self.autosave(True)
        item = self.save()
        self.call('DraftSave', **ref(item), graph=example())
        self.call('DraftSave', 'outro', graph=example())
        self.call('Delete', **ref(item))
        self.assertIsNone(self.call('DraftLoad')['draft'])
        self.assertIsNotNone(self.call('DraftLoad', 'outro')['draft'])
        with self.app.db as db:
            db.execute("DELETE FROM projects WHERE id='outro'")
            self.assertFalse(db.execute('SELECT * FROM orchard_mesa_drafts').fetchall())

    @unittest.skipUnless(vault.available(), 'A proteção requer libsodium')
    def test_autosave_stays_in_the_vault_and_out_of_portable_restore(self):
        password = 'Exemplo local de Mesa 2026'
        secret = 'NOTA DE ENSAIO PRIVADA'
        self.app.db = vault.enable(self.app.db, self.app.base, password)
        self.autosave(True)
        graph = annotated()
        graph['notes'][0]['text'] = secret
        self.call('DraftSave', name='Privado', graph=graph)
        self.app.action(dict(action='vaultLock'))
        self.assertRaises(ValueError, self.app.action, dict(action='mesaDraftLoad', pid='personal'))
        self.assertNotIn(secret.encode(), (self.app.base / 'Orchard.sqlite').read_bytes())
        self.app._open(password)
        self.assertEqual(self.call('DraftLoad')['draft']['graph']['notes'][0]['text'], secret)
        data, _ = continuity._portable(self.app.db.serialize(), self.app)
        with closing(sqlite3.connect(':memory:')) as restored:
            restored.deserialize(data)
            self.assertFalse(restored.execute('SELECT * FROM orchard_mesa_drafts').fetchall())
        self.assertNotIn(secret.encode(), data)

    def test_visual_edits_preserve_access_history_and_latest_result(self):
        source = self.schedule(self.save(example('file', path='Entrada/Um.txt')))
        self.due(source)
        store.tick(self.app, lambda pid, graph, done: done('Lido', ''))
        current, = self.items()
        self.assertEqual((current['last'], current['lastStatus']), ('Lido', 'ok'))
        previous = store._find(self.app, 'personal', source['id'])
        changes = annotated(kind='file', path='Entrada/Um.txt')
        changes['nodes'][0].update(name='Documento', x=9.5, y=10)
        with patch.object(store, '_access', side_effect=AssertionError):
            saved = self.call('Save', **ref(current), graph=changes, name='Novo nome')['item']
        self.assertEqual(saved, dict(current, name='Novo nome', graph=saved['graph'], revision=saved['revision']))
        self.assertNotEqual(current['revision'], saved['revision'])
        row = store._find(self.app, 'personal', saved['id'])
        self.assertEqual(row['scope'], previous['scope'])
        self.assertEqual(store._authorization(previous), store._authorization(row))
        self.assertRaises(ValueError, self.save, changes, **ref(current))
        self.assertRaises(ValueError, self.call, 'Delete', **ref(current))
        self.assertRaises(ValueError, self.call, 'Schedule', minutes=0, **ref(current))
        self.assertEqual(saved['graph']['notes'], changes['notes'])
        self.assertEqual(saved['graph']['groups'], changes['groups'])
        entries = self.call('Versions', **ref(saved))['items']
        draft = self.call('RestoreDraft', **ref(saved), design=entries[0]['id'])
        reverted = self.call('Save', **ref(saved), **draft)['item']
        self.assertNotEqual(reverted['revision'], current['revision'])
        self.assertEqual(dict(reverted, revision=current['revision']), current)
        self.due(reverted)
        store.tick(self.app, lambda pid, graph, done: done('', 'Acesso indisponível'))
        failed, = self.items()
        moved = deepcopy(failed['graph'])
        moved['nodes'][0]['x'] += 10
        edited = self.save(moved, **ref(failed))
        self.assertEqual((edited['failures'], edited['lastStatus'], edited['minutes']), (1, 'error', 60))
        self.assertEqual(self.app.db.execute('SELECT count(*) FROM orchard_circuit_history').fetchone()[0], 2)
        moved['nodes'][0]['config']['path'] = 'Entrada/Outro.txt'
        changed = self.save(moved, **ref(edited))
        self.assertEqual((changed['minutes'], changed['due'], changed['failures'], changed['lastStatus'],
                          changed['last'], changed['lastAt']), (0, 0, 0, '', '', 0))
        self.assertEqual(store._find(self.app, 'personal', changed['id'])['scope'], '')
        self.assertFalse(self.app.db.execute('SELECT * FROM orchard_circuit_history').fetchall())

    def test_order_and_config_changes_require_a_new_authorization(self):
        graph = dict(nodes=[dict(id=k, type='text', config=dict(text=k)) for k in ('a', 'b')] +
                           [dict(id='c', type='merge'), dict(id='d', type='output')],
                     edges=[{'from':a, 'to':b, 'port':'out'} for a,b in [('a','c'), ('b','c'), ('c','d')]])
        for field in ('nodes', 'edges'):
            with self.subTest(field=field):
                initial = self.schedule(self.save(graph))
                changed = deepcopy(graph)
                changed[field].reverse()
                self.assertEqual(self.save(changed, **ref(initial))['minutes'], 0)
        condition = example()
        condition['nodes'].append(dict(id='c', type='condition', config=dict(contains='Olá')))
        condition['edges'] = [{'from':'a','to':'c','port':'out'}, {'from':'c','to':'b','port':'yes'}]
        initial = self.schedule(self.save(condition))
        condition['nodes'][-1]['config']['op'] = 'contains'
        self.assertEqual(self.save(condition, **ref(initial)), initial)
        condition['nodes'][-1]['config']['op'] = 'equals'
        switched = self.save(condition, **ref(initial))
        self.assertEqual(switched['minutes'], 0)
        exported = self.call('Export', name='Condição', graph=condition)['text']
        self.assertEqual(json.loads(exported)['version'], 3)
        self.assertEqual(self.call('Import', text=exported)['graph'], switched['graph'])
        condition['nodes'][-1]['config']['op'] = 'unknown'
        self.assertRaises(ValueError, self.save, condition)

    def test_visual_json_versions_and_templates_are_design_only(self):
        item = self.schedule(self.save(annotated()))
        data = self.call('Export', graph=item['graph'], name=item['name'], **ref(item))
        expected = dict(name=item['name'], graph=item['graph'])
        payload = json.loads(data['text'])
        self.assertEqual(payload, dict(format='orchard-mesa', version=3, **expected))
        self.assertEqual(self.call('Import', text=data['text']), expected)
        for version in (1, 2, 4):
            self.assertRaises(ValueError, self.call, 'Import', text=json.dumps(dict(payload, version=version)))
        self.call('MakeTemplate', **expected)
        template, = self.call('Templates')['items']
        self.assertEqual(self.call('Template', design=template['id']), expected)
        self.assertEqual(self.call('Simulate', graph=item['graph'])['text'], 'Olá')
        run = store.approve(self.app, dict(pid='personal', graph=item['graph']))
        self.assertEqual(set(run), {'nodes', 'edges'})
        empty = dict(example(), groups=[], notes=[])
        v1 = json.loads(self.call('Export', name='Antes', graph=empty)['text'])
        self.assertEqual(v1['version'], 1)
        self.assertEqual(set(v1['graph']), {'nodes', 'edges'})

    def test_visual_annotations_reject_unsafe_fields_and_invalid_references(self):
        graph = annotated()
        group, note = graph['groups'][0], graph['notes'][0]
        bad = [dict(groups={}), dict(notes=None), dict(notes=[note] * 33), dict(groups=[group] * 17),
               dict(groups=[group, dict(group, id='g2')]), dict(notes=[note, note])]
        for field in (dict(id='a'), dict(id='constructor'), dict(nodes=[]), dict(nodes=['a', 'a']),
                      dict(nodes=[[]]), dict(nodes=['missing']), dict(name=''), dict(name='a'*81),
                      dict(color='url(https://example.org)'), dict(scope='bad')):
            bad.append(dict(groups=[dict(group, **field)]))
        for field in (dict(id='g1'), dict(color=[]), dict(x=True), dict(y=100001), dict(x=float('inf')),
                      dict(text='A\u202eB'), dict(text='\udfff'), dict(text='x'*2001),
                      dict(text='api_key = abcdef123456789'), dict(action='read')):
            bad.append(dict(notes=[dict(note, **field)]))
        for i, patch_ in enumerate(bad):
            with self.subTest(case=i):
                changed = dict(graph, **patch_)
                self.assertRaises(ValueError, self.save, changed)
                payload = dict(format='orchard-mesa', version=3, name='Exemplo', graph=changed)
                self.assertRaises(ValueError, self.call, 'Import', text=json.dumps(payload))
        self.assertFalse(self.items())

    def test_scheduled_review_rejection_is_not_a_technical_failure(self):
        item = self.schedule(self.save())
        for _ in range(2):
            self.due(item)
            store.tick(self.app, lambda pid, graph, done: done('', 'Falha'))
        self.assertEqual(self.items()[0]['failures'], 2)
        for _ in range(4):
            self.due(item)
            store.tick(self.app, lambda pid, graph, done: done('PARTIAL', 'REVIEW_INPUT', rejected=True))
            stored, = self.items()
            self.assertEqual((stored['minutes'], stored['failures'], stored['lastStatus']), (60, 0, 'rejected'))
            self.assertNotIn('REVIEW_INPUT', stored['last'])
            self.assertNotIn('PARTIAL', stored['last'])
        statuses = [row[0] for row in self.app.db.execute('SELECT status FROM orchard_circuit_history ORDER BY id')]
        self.assertEqual(statuses, ['error'] * 2 + ['rejected'] * 4)
        with patch.object(orchard_language, '_language', 'en'):
            self.assertEqual(self.items()[0]['last'], 'The supervisor rejected the input.')
        events = [tuple(row) for row in self.app.db.execute('SELECT * FROM orchard_events')]
        self.assertNotIn('REVIEW_INPUT', str(events))
        for _ in range(10):
            self.due(item)
            store.tick(self.app, lambda pid, graph, done: done('', '', stopped=True))
        self.assertEqual(self.items()[0]['lastStatus'], 'rejected')
        self.assertEqual(self.app.db.execute('SELECT count(*) FROM orchard_circuit_history').fetchone()[0], 10)
        self.due(item)
        store.tick(self.app, lambda pid, graph, done: done('', 'Falha'))
        self.assertEqual(self.items()[0]['failures'], 1)

    def test_portable_copy_does_not_inherit_schedule_access_or_results(self):
        source = self.schedule(self.save(example('file', path='Entrada/Um.txt')))
        data = self.call('Export', name=source['name'], graph=source['graph'],
                         **ref(source), last='confidencial', minutes=60)
        obj = json.loads(data['text'])
        self.assertEqual(obj, dict(format='orchard-mesa', version=1, name='Relatório', graph=source['graph']))
        self.assertNotIn(str(self.root), data['text'])
        draft = self.call('Import', pid='outro', text='\ufeff' + data['text'])
        self.assertEqual(draft, dict(name='Relatório', graph=source['graph']))
        self.assertEqual(self.items('outro'), [])
        self.assertEqual(self.items(), [source])
        copy = self.call('Save', pid='outro', **draft)['item']
        self.assertNotEqual(copy['id'], source['id'])
        self.assertEqual((copy['minutes'], copy['last'], copy['due']), (0, '', 0))
        with self.assertRaises(ValueError):
            self.call('Review', pid='outro', **draft)
        self.assertIn('token', self.call('Review', **draft))

    def test_portable_json_rejects_malformed_or_unsafe_files(self):
        obj = dict(format='orchard-mesa', version=1, name='Relatório', graph=example())
        invalid = [None, '[', '{' + '"version":1,' + json.dumps(obj)[1:],
                   ' ' * store.MAX_JSON + '{}', '[' * 1200 + ']' * 1200]
        for update in (dict(version=True), dict(version=2), dict(format='n8n'),
                       dict(scope={}), dict(minutes=60), dict(name='\udfff'),
                       dict(graph=example('file', path='../segredo.txt')),
                       dict(graph=example('site', url='http://localhost/')),
                       dict(graph=example('shell', command='abc')),
                       dict(graph=dict(nodes=[dict(id='q', type='text', x=float('nan'))], edges=[]))):
            invalid.append(json.dumps(dict(obj, **update)))
        for i, text in enumerate(invalid):
            with self.subTest(case=i), self.assertRaises(ValueError):
                self.call('Import', text=text)
        self.assertEqual(self.items(), [])

    def test_isolation_and_revisions(self):
        saved = self.save()
        self.assertNotEqual(saved['id'], 'rpc')
        self.assertEqual(self.items(), [saved])
        self.assertEqual(self.items('outro'), [])
        self.assertRaises(ValueError, self.call, 'Delete', 'outro', **ref(saved))
        self.assertRaises(ValueError, self.save, pid='outro', **ref(saved))
        self.assertRaises(ValueError, self.call, 'Schedule', 'outro', minutes=60, **ref(saved))
        updated = self.save(example(text='Alterei'), **ref(saved))
        self.assertNotEqual(updated['revision'], saved['revision'])
        self.assertRaises(ValueError, self.save, **ref(saved))
        self.assertRaises(ValueError, self.call, 'Delete', **ref(saved))
        self.assertEqual(self.items(), [updated])
        self.save(pid='outro')
        with self.app.db as db:
            db.execute("DELETE FROM projects WHERE id='outro'")
            self.assertEqual(db.execute('SELECT count(*) FROM orchard_circuits').fetchone()[0], 1)
        self.call('Delete', **ref(updated))
        self.assertFalse(self.items())

    def test_draft_persists_but_cannot_run_or_schedule(self):
        draft = dict(nodes=[dict(id='a', type='site')], edges=[])
        saved = self.save(draft)
        self.assertEqual(self.items()[0]['graph']['nodes'][0]['type'], 'site')
        self.assertRaises(ValueError, self.call, 'Schedule', **ref(saved), minutes=60)
        self.assertRaises(ValueError, self.call, 'Review', graph=draft)
        self.assertRaises(ValueError, self.save, example('terminal', cmd='ls'))
        self.assertRaises(ValueError, self.call, 'Schedule', **ref(saved), minutes=True)
        self.assertRaises(ValueError, self.call, 'Schedule', **ref(saved), minutes=5)

    def test_manual_scopes_and_approval_per_request(self):
        site = example('site', url='https://example.org/hoje')
        request = dict(pid='personal', graph=site)
        self.assertRaises(ValueError, store.approve, self.app, request)
        preview = self.call('Review', **request)
        self.assertIn('https://example.org/hoje', preview['detail'])
        self.assertIn('IP', preview['detail'])
        other = dict(request, graph=example('site', url='https://example.org/ontem'))
        self.assertRaises(ValueError, store.approve, self.app, dict(other, token=preview['token']))
        self.assertRaises(ValueError, store.approve, self.app, dict(request, token=preview['token']))
        preview = self.call('Review', **request)
        self.assertRaises(ValueError, store.approve, self.app, dict(request, token=preview['token'], pid='outro'))
        preview = self.call('Review', **request)
        with patch.object(store.time, 'monotonic', return_value=10**14):
            self.assertRaises(ValueError, store.approve, self.app, dict(request, token=preview['token']))
        preview = self.call('Review', **request)
        approved = dict(request, token=preview['token'])
        self.assertEqual(store.approve(self.app, approved)['nodes'][0]['type'], 'site')
        self.assertRaises(ValueError, store.approve, self.app, approved)
        self.assertEqual(self.call('Review', graph=example()), {})
        self.assertRaises(ValueError, self.call, 'Review', graph=example('site', url='http://localhost/'))

    def test_partial_run_excludes_unrelated_access(self):
        graph = example()
        graph['nodes'].append(dict(id='s', type='site', config=dict(url='https://example.org/')))
        self.assertEqual(self.call('Review', graph=graph, target='b'), {})
        approved = store.approve(self.app, dict(pid='personal', graph=graph, target='b'))
        self.assertEqual([n['id'] for n in approved['nodes']], ['a', 'b'])
        preview = self.call('Review', graph=graph, target='s')
        self.assertIn('https://example.org/', preview['detail'])
        self.assertRaises(ValueError, store.approve, self.app, dict(pid='personal', graph=graph, target='b',
                                                                  token=preview['token']))

    def test_file_capability_and_replaced_parent(self):
        request = dict(pid='personal', graph=example('file', path='Entrada/Um.txt'))
        with patch.object(files, '_file', side_effect=AssertionError):
            preview = self.call('Review', **request)
            self.assertIn(str(self.doc), preview['detail'])
            store.approve(self.app, dict(request, token=preview['token']))
        scope = self.app.mesa_access
        self.assertEqual(store.read_file(scope, 'Entrada/Um.txt'), 'Olá, Mesa!')
        self.assertRaises(ValueError, store.read_file, scope, 'Entrada/Dois.txt')
        self.assertRaises(ValueError, self.call, 'Review', graph=example('file', path='../Um.txt'))
        preview = self.call('Review', **request)
        self.folder.rename(self.root / 'Anterior')
        self.folder.mkdir()
        self.doc.write_text('Outra pasta', encoding='utf-8')
        self.assertRaises(ValueError, store.read_file, scope, 'Entrada/Um.txt')
        self.assertRaises(ValueError, store.approve, self.app, dict(request, token=preview['token']))

    def test_schedule_token_and_pause(self):
        item = self.save(example('site', url='https://example.org/'))
        opts = ref(item)
        preview = self.call('Schedule', minutes=60, **opts)
        self.assertIn('https://example.org/', preview['detail'])
        self.assertIn('hora a hora', preview['detail'])
        self.assertEqual(self.items()[0]['minutes'], 0)
        self.assertRaises(ValueError, self.call, 'Schedule', **opts, minutes=360, token=preview['token'])
        self.assertRaises(ValueError, self.call, 'Schedule', **opts, minutes=60, token=preview['token'])
        preview = self.call('Schedule', minutes=60, **opts)
        store.suspend(self.app)
        self.assertRaises(ValueError, self.call, 'Schedule', **opts, minutes=60, token=preview['token'])
        with patch.object(store, '_now', return_value=100):
            item = self.schedule(item, 1440)
            self.assertEqual(item['due'], 86400100)
            self.assertEqual(self.save(item['graph'], **ref(item)), item)
            start = Mock()
            store.tick(self.app, start)
            start.assert_not_called()
        paused = self.call('Schedule', minutes=0, **ref(item))['item']
        self.assertEqual((paused['minutes'], paused['due']), (0, 0))

    def test_background_overlap_and_single_completion(self):
        item = self.schedule(self.save())
        self.due(item)
        start = Mock()
        self.app.window_visible = False
        store.tick(self.app, start)
        start.assert_not_called()
        self.app.prefs['routineBackground'] = True
        with patch.object(store, '_now', return_value=1000000000):
            store.tick(self.app, start)
            store.tick(self.app, start)
            start.assert_called_once()
            pid, graph, done = start.call_args.args
            self.assertEqual((pid, graph), ('personal', item['graph']))
            done('Terminou', '')
            done('Atrasado', '')
            store.tick(self.app, start)
            start.assert_called_once()
        self.app.window_visible = True
        result = self.items()[0]
        self.assertEqual(result['last'], 'Terminou')
        self.assertEqual(result['lastAt'], 1000000000)
        self.assertEqual(result['due'], 1003600000)

    def test_late_result_after_revocation(self):
        for op in ('edit', 'pause', 'delete', 'suspend', 'project'):
            with self.subTest(op=op):
                item = self.schedule(self.save())
                self.due(item)
                start = Mock()
                store.tick(self.app, start)
                done = start.call_args.args[2]
                if op == 'edit':
                    self.assertFalse(self.save(example(text='Mudou'), **ref(item))['minutes'])
                elif op == 'pause':
                    self.call('Schedule', minutes=0, **ref(item))
                elif op == 'delete':
                    self.call('Delete', **ref(item))
                elif op == 'suspend':
                    store.suspend(self.app)
                elif op == 'project':
                    with self.app.db:
                        store.project_changed(self.app, 'personal')
                    self.assertFalse(self.items()[0]['minutes'])
                done('Não deve aparecer', '')
                self.assertFalse(any(row['last'] for row in self.items()))

    def test_schedule_revoked_on_replaced_folder(self):
        item = self.schedule(self.save(example('file', path='Entrada/Um.txt')))
        self.due(item)
        self.folder.rename(self.root / 'Anterior')
        self.folder.mkdir()
        start = Mock()
        store.tick(self.app, start)
        start.assert_not_called()
        self.assertFalse(self.items()[0]['minutes'])
        self.assertEqual(service.emit.call_args.kwargs['state'], 'scheduled')

    def test_running_result_discarded_on_replaced_folder(self):
        item = self.schedule(self.save(example('file', path='Entrada/Um.txt')))
        self.due(item)
        start = Mock()
        store.tick(self.app, start)
        self.folder.rename(self.root / 'Anterior')
        self.folder.mkdir()
        start.call_args.args[2]('Ignorar esta saída', '')
        stored = self.items()[0]
        self.assertNotIn('Ignorar', stored['last'])
        self.assertEqual(stored['minutes'], 0)

    def test_schedule_refuses_a_different_site(self):
        item = self.schedule(self.save(example('site', url='https://example.org/hoje')))
        self.due(item)
        with self.app.db as db:
            db.execute("UPDATE orchard_circuits SET spec=replace(spec, '/hoje', '/ontem')")
        start = Mock()
        store.tick(self.app, start)
        start.assert_not_called()
        self.assertEqual(self.items()[0]['minutes'], 0)

    def test_failures_pause_and_success_resets(self):
        item = self.schedule(self.save())
        for error, failures in [('Falha', 1), ('', 0), ('Falha', 1), ('Falha', 2)]:
            self.due(item)
            store.tick(self.app, lambda pid, graph, done: done('Tudo certo', error))
            self.assertEqual(self.items()[0]['failures'], failures)
        self.due(item)
        store.tick(self.app, Mock(side_effect=ValueError('Indisponível')))
        self.assertEqual(self.items()[0]['minutes'], 0)
        self.assertEqual(self.items()[0]['failures'], 3)
        self.assertIn('três falhas', self.items()[0]['last'])

    def test_shared_approval_examples_can_be_previewed_offline(self):
        for language, expected in (('.en', 'FRIDAY DELIVERY'), ('', 'ENTREGA NA SEXTA-FEIRA')):
            path = Path(__file__).resolve().parents[1] / 'docs' / 'examples' / ('approval' + language + '.json')
            draft = self.call('Import', text=path.read_text(encoding='utf-8'))
            self.assertEqual(self.call('Simulate', graph=draft['graph'])['text'], expected)
            self.assertEqual(json.loads(self.call('Export', **draft)['text'])['version'], 2)
        self.assertFalse(self.items())

    def test_versions_are_project_scoped_designs_and_open_as_drafts(self):
        first = self.save()
        self.assertEqual(self.save(**ref(first)), first)
        self.assertEqual(self.call('Versions', **ref(first))['items'], [])
        now = self.schedule(self.save(example(text='Agora'), **ref(first)))
        entries = self.call('Versions', **ref(now))['items']
        self.assertEqual(len(entries), 1)
        self.assertEqual(set(entries[0]), {'id', 'created', 'name'})
        key = entries[0]['id']
        for who, obj in [('outro', now), ('personal', first), ('personal', self.save())]:
            self.assertRaises(ValueError, self.call, 'RestoreDraft', who, design=key, **ref(obj))
        draft = self.call('RestoreDraft', design=key, **ref(now))
        self.assertEqual(draft, dict(graph=first['graph'], name=first['name']))
        self.assertIn(now, self.items())
        saved = self.call('Save', **ref(now), **draft)['item']
        self.assertEqual(saved['id'], now['id'])
        self.assertEqual((saved['minutes'], saved['last']), (0, ''))
        latest = self.call('Versions', **ref(saved))['items'][0]
        self.assertEqual(self.call('RestoreDraft', design=latest['id'], **ref(saved))['graph'], now['graph'])

    def test_clear_versions_needs_confirmation_and_keeps_current_schedule(self):
        first = self.save()
        current = self.schedule(self.save(example(text='Live'), **ref(first)))
        self.assertRaises(ValueError, self.call, 'ClearVersions', **ref(current))
        self.assertRaises(ValueError, self.call, 'ClearVersions', confirmed=True, **ref(first))
        self.assertTrue(self.call('Versions', **ref(current))['items'])
        self.call('ClearVersions', confirmed=True, **ref(current))
        self.assertEqual(self.call('Versions', **ref(current))['items'], [])
        self.assertEqual(self.items(), [current])

    def test_versions_are_bounded_and_removed_with_circuit(self):
        current = self.save()
        for i in range(16):
            current = self.save(example(text=str(i)), **ref(current))
        entries = self.call('Versions', **ref(current))['items']
        self.assertEqual(len(entries), 12)
        for pos, expected in [(0, '14'), (-1, '3')]:
            draft = self.call('RestoreDraft', design=entries[pos]['id'], **ref(current))
            self.assertEqual(draft['graph']['nodes'][0]['config']['text'], expected)
        self.call('Delete', **ref(current))
        self.assertEqual(self.app.db.execute('SELECT COUNT(*) FROM orchard_circuit_versions').fetchone()[0], 0)

    def test_template_preserves_only_design_and_is_independent(self):
        source = self.schedule(self.save())
        self.call('MakeTemplate', name=source['name'], graph=source['graph'], minutes=60, token='ignored', scope='ignored')
        row, = self.call('Templates')['items']
        self.assertEqual(set(row), {'id', 'created', 'name'})
        key = row['id']
        self.call('Delete', **ref(source))
        self.assertEqual(self.call('Templates', 'outro')['items'], [])
        for op in ('Template', 'DeleteTemplate'):
            self.assertRaises(ValueError, self.call, op, 'outro', design=key)
        draft = self.call('Template', design=key)
        self.assertEqual(draft, dict(name=source['name'], graph=source['graph']))
        self.assertFalse(self.items())
        self.assertFalse(self.call('Save', **draft)['item']['minutes'])
        self.call('DeleteTemplate', design=key)
        self.assertRaises(ValueError, self.call, 'Template', design=key)
        self.assertRaises(ValueError, self.call, 'MakeTemplate', name='Missing', graph=dict(nodes=[], edges=[]))
        self.assertRaises(ValueError, self.call, 'MakeTemplate', name='Bad path', graph=example('file', path='../bad'))

    def test_portable_library_validates_old_designs_and_has_no_permissions(self):
        initial = self.save()
        self.call('MakeTemplate', name=initial['name'], graph=initial['graph'])
        self.schedule(self.save(example(text='Dois'), **ref(initial)))
        db = self.app.db
        data, _ = continuity._portable(db.serialize(), self.app)
        with closing(sqlite3.connect(':memory:')) as restored:
            restored.deserialize(data)
            self.assertIsNone(restored.execute('PRAGMA foreign_key_check').fetchone())
            for table in ('orchard_mesa_templates', 'orchard_circuit_versions'):
                spec, = restored.execute('SELECT spec FROM ' + table).fetchone()
                self.assertEqual(store._decode(spec), initial['graph'])
            self.assertEqual(restored.execute('SELECT minutes,scope FROM orchard_circuits').fetchone(), (0, ''))
        with db:
            db.execute("UPDATE orchard_circuit_versions SET spec='{}'")
        self.assertRaises(ValueError, continuity._portable, db.serialize(), self.app)

    def test_portable_validation_old_database_and_reset(self):
        item = self.schedule(self.save())
        self.due(item)
        store.tick(self.app, lambda pid, graph, done: done('Resultado', ''))
        db = self.app.db
        data, _ = continuity._portable(db.serialize(), self.app)
        with closing(sqlite3.connect(':memory:')) as restored:
            restored.deserialize(data)
            row = restored.execute('SELECT minutes,due,scope,last,revision FROM orchard_circuits').fetchone()
            self.assertEqual(row[:4], (0, 0, '', ''))
            self.assertNotEqual(row[4], item['revision'])
        with db:
            db.execute('UPDATE orchard_circuits SET spec=?', (json.dumps(dict(version=2, graph=example())),))
        self.assertRaises(ValueError, continuity._portable, db.serialize(), self.app)
        with db:
            db.execute('DROP TABLE orchard_circuits')
        data, _ = continuity._portable(db.serialize(), self.app)
        with closing(sqlite3.connect(':memory:')) as restored:
            restored.deserialize(data)
            self.assertEqual(restored.execute('SELECT count(*) FROM orchard_circuits').fetchone()[0], 0)
            self.assertEqual(restored.execute('SELECT count(*) FROM projects').fetchone()[0], 2)

    @unittest.skipUnless(vault.available(), 'A proteção requer libsodium')
    def test_encrypted_restore_requires_new_schedule_and_folder(self):
        password = 'Exemplo local de Mesa 2026'
        item = self.schedule(self.save(example('file', path='Entrada/Um.txt')))
        backup = continuity.action(self.app, dict(action='continuityBackup', confirmed=True, password=password))
        self.call('Delete', **ref(item))
        preview = continuity.action(self.app, dict(action='continuityPreview', confirmed=True, password=password,
                                                   name=backup['name']))
        continuity.action(self.app, dict(action='continuityRestore', confirmed=True, password=password,
                                         token=preview['token']))
        self.assertIsNone(self.app.db)
        self.app._open(password)
        restored, = self.items()
        self.assertEqual(restored['graph'], item['graph'])
        self.assertEqual(restored['minutes'], 0)
        self.assertNotEqual(restored['revision'], item['revision'])
        self.assertRaises(ValueError, self.call, 'Review', graph=restored['graph'])
        self.assertRaises(ValueError, self.call, 'Schedule', minutes=60, **ref(restored))

    @unittest.skipUnless(vault.available(), 'A proteção requer libsodium')
    def test_vault_closes_pending_review_and_reopens(self):
        password = 'Exemplo local de Mesa 2026'
        self.app.db = vault.enable(self.app.db, self.app.base, password)
        item = self.save(example(text='Dado sintético a proteger'))
        request = dict(pid='personal', graph=example('site', url='https://example.org/'))
        preview = self.call('Review', **request)
        self.app.action(dict(action='vaultLock'))
        self.assertIsNone(self.app.db)
        self.assertRaises(ValueError, self.app.action, dict(action='mesaList', pid='personal'))
        self.assertNotIn('Dado sintético a proteger'.encode(), (self.app.base / 'Orchard.sqlite').read_bytes())
        self.app._open(password)
        self.assertEqual(self.items(), [item])
        self.assertRaises(ValueError, store.approve, self.app, dict(request, token=preview['token']))


    def test_project_records_staged_until_commit_and_separate_namespaces(self):
        def memory(op):
            return dict(type='memory', config=dict(op=op, key='a'))

        def db(op):
            return dict(type='database', config=dict(op=op, table='T', key='a'))

        state = mesa_state.State(self.app, 'personal')
        self.assertEqual(state.apply(memory('recall'), 'default'), 'default')
        self.assertEqual(state.apply(memory('remember'), 'a1'), 'a1')
        self.assertEqual(state.apply(memory('exchange'), 'a2'), 'a1')
        self.assertEqual(state.apply(memory('recall'), ''), 'a2')
        state.apply(db('put'), 'b1')
        self.assertEqual(state.apply(db('get'), ''), 'b1')
        self.assertEqual(json.loads(state.apply(db('list'), '')), ['a'])
        self.assertEqual(state.apply(db('delete'), 'pass'), 'pass')
        self.assertRaises(ValueError, state.apply, db('get'), '')
        self.assertEqual(state.apply(db('list'), ''), '[]')
        state.apply(db('put'), 'registo privado')
        self.assertEqual(self.call('DataList')['items'], [])
        with self.app.db:
            state.commit()
        self.assertFalse(state.dirty)
        before = self.app.db.total_changes
        state.commit()
        self.assertEqual(self.app.db.total_changes, before)
        inventory = self.call('DataList')
        self.assertEqual(inventory['count'], 2)
        self.assertNotIn('registo privado', repr(inventory))
        self.assertNotIn('a2', repr(inventory))
        self.assertEqual(self.call('DataList', kind='database', table='T', key='a')['value'], 'registo privado')
        self.assertEqual(self.call('DataList', kind='memory', table='', key='a')['value'], 'a2')
        self.assertEqual(self.call('DataList', pid='outro')['items'], [])
        self.assertRaises(ValueError, self.call, 'DataList', pid='outro', kind='memory', key='a')
        state = mesa_state.State(self.app, 'outro')
        state.apply(memory('remember'), 'other')
        with self.app.db:
            state.commit()
            self.app.db.execute("DELETE FROM projects WHERE id='outro'")
        self.assertEqual(self.app.db.execute('SELECT count(*) FROM orchard_mesa_data').fetchone()[0], 2)

    def test_previous_comparison_scoped_and_literal_has_no_effect(self):
        state = mesa_state.State(self.app, 'personal')
        literal = dict(type='compare',config=dict(op='literal',value='a'))
        self.assertIn('Sem alterações', state.apply(literal,'a'))
        self.assertFalse(state.dirty)
        previous = dict(type='compare',config=dict(op='previous',key='price'))
        self.assertIn('Primeiro',state.apply(previous,'10 €'))
        with self.app.db:
            state.commit()
        state = mesa_state.State(self.app,'personal')
        self.assertIn('Sem alterações', state.apply(previous,'10 €'))
        changed = state.apply(previous,'13 €')
        self.assertIn('10 €',changed)
        self.assertIn('13 €',changed)
        # Discard this run. The next one must still compare against the original.
        later = mesa_state.State(self.app,'personal')
        self.assertIn('Sem alterações', later.apply(previous,'10 €'))
        self.assertIn('Primeiro',mesa_state.State(self.app,'outro').apply(previous,'10 €'))
        self.assertIn('Primeiro',mesa_state.State.simulated().apply(previous,'10 €'))

    def test_record_quotas_overwrites_and_stale_commit(self):
        def entry(key):
            return dict(type='memory', config=dict(op='remember',key=key))

        a = mesa_state.State(self.app,'personal')
        b = mesa_state.State(self.app,'personal')
        with patch.object(mesa_state,'MAX_ENTRIES',2), patch.object(mesa_state,'MAX_BYTES',5):
            a.apply(entry('x'),'á')
            a.apply(entry('y'),'€')
            self.assertRaises(ValueError, a.apply,entry('z'),'')
            self.assertRaises(ValueError, a.apply,entry('x'),'áá')
            a.apply(entry('x'),'AB')
            b.apply(entry('x'),'B')
            with self.app.db:
                a.commit()
            self.assertRaises(ValueError, b.commit)
        self.assertEqual(self.call('DataList',kind='memory',key='x')['value'],'AB')
        self.assertEqual(self.call('DataList')['count'],2)
        self.assertEqual(sum(r['size'] for r in self.call('DataList')['items']),5)

    def test_data_clear_bound_to_project_selection_revisions_and_single_use(self):
        def put(key):
            state = mesa_state.State(self.app, 'personal')
            state.apply(dict(type='memory', config=dict(op='remember', key=key)), 'private')
            with self.app.db:
                state.commit()

        put('one')
        key = dict(kind='memory',key='one')
        review = self.call('DataClear',**key)
        self.assertNotIn('private',review['detail'])
        self.assertRaises(ValueError,self.call,'DataClear',token=review['token'])
        self.assertRaises(ValueError,self.call,'DataClear',token=review['token'],**key)
        review = self.call('DataClear')
        self.assertRaises(ValueError,self.call,'DataClear',pid='outro',token=review['token'])
        review = self.call('DataClear')
        put('one')
        self.assertRaises(ValueError,self.call,'DataClear',token=review['token'])
        review = self.call('DataClear')
        put('two')
        self.assertRaises(ValueError,self.call,'DataClear',token=review['token'])
        self.assertEqual(self.call('DataList')['count'],2)
        review = self.call('DataClear',**key)
        self.assertEqual(self.call('DataClear',token=review['token'],**key)['deleted'],1)
        self.assertEqual(self.call('DataList')['items'][0]['key'],'two')
        self.assertRaises(ValueError,self.call,'DataClear',token=review['token'],**key)
        with patch.object(self.app,'mesa_job',object(),create=True):
            self.assertRaises(ValueError,self.call,'DataClear')
        review = self.call('DataClear')
        self.assertEqual(self.call('DataClear',token=review['token'])['deleted'],1)
        self.assertEqual(self.call('DataList')['items'],[])

    def test_private_blocks_require_specific_permission_even_in_subcircuits(self):
        child = flow(('memory',dict(op='exchange',key='memo')),
                     ('database',dict(op='delete',table='Orders',key='late')),
                     ('compare',dict(op='previous',key='price')),
                     ('library',dict(limit='2')),
                     ('notify',dict(title='Aviso')),('document',dict(name='Relatório',format='xlsx')),
                     ('wait',dict(mode='alert',seconds='30')))
        graph = flow(('subcircuit', dict(name='Consulta',design=json.dumps(child))))
        preview = self.call('Review', graph=graph)
        for word in ('Consulta','memo','Orders','late','price','biblioteca','Aviso','XLSX','Relatório','30 s'):
            self.assertIn(word,preview['detail'])
        request = dict(pid='personal',graph=graph)
        self.assertRaises(ValueError, store.approve, self.app, request)
        preview = self.call('Review', graph=graph)
        changed = deepcopy(graph)
        changed['nodes'][1]['config']['design'] = json.dumps(child).replace('late','pending')
        self.assertRaises(ValueError, store.approve, self.app, dict(request, graph=changed, token=preview['token']))
        preview = self.call('Review', graph=graph)
        approved = store.approve(self.app,dict(request,token=preview['token']))
        self.assertEqual([n['type'] for n in approved['nodes']],['text','subcircuit','output'])
        self.assertEqual(len(self.app.mesa_access['private']), 7)
        # A partial run never authorizes or exposes the other branch.
        self.assertEqual(self.call('Review',graph=graph,target='x'), {})
        self.assertEqual(self.call('Review',graph=flow(('compare',dict(op='literal',value='A')))), {})
        saved = self.save(graph)
        schedule = self.call('Schedule',**ref(saved),minutes=60)
        self.assertIn('Orders', schedule['detail'])
        self.assertIn('biblioteca', schedule['detail'])
        self.assertEqual(self.call('DataList')['count'],0)
        self.assertEqual(self.call('Check',graph=graph,automatic=True)['issues'], [])

    def test_nested_manual_wait_or_missing_source_has_parent_issue(self):
        child = flow(('wait',dict(mode='event',event='go')))
        graph = flow(('subcircuit', dict(name='Sinal',design=json.dumps(child))))
        self.assertEqual(self.call('Check',graph=graph)['issues'], [])
        issues = self.call('Check',graph=graph,automatic=True)['issues']
        self.assertEqual([item['node'] for item in issues],['step0'])
        saved = self.save(graph)
        self.assertRaises(ValueError,self.call,'Schedule',**ref(saved),minutes=60)
        child['nodes'].extend([dict(id='extra',type='image',config=dict(path='missing.jpg')),
                               dict(id='out2',type='output')])
        child['edges'].append({'from':'extra','to':'out2','port':'out'})
        graph['nodes'][1]['config']['design'] = json.dumps(child)
        issues = self.call('Check',graph=graph)['issues']
        self.assertEqual([item['node'] for item in issues],['step0'])
        self.assertRaises(ValueError,self.call,'Review',graph=graph)

    def test_image_read_restricted_to_confirmed_visible_file_and_type(self):
        path = 'Entrada/imagem.PNG'
        image = self.folder/'imagem.PNG'
        data = b'\x89PNG\r\n\x1a\nheader-only'
        image.write_bytes(data)
        graph = example('image',path=path)
        with patch.object(store.files,'_file',side_effect=AssertionError):
            preview = self.call('Review',graph=graph)
            self.assertIn(str(image),preview['detail'])
            store.approve(self.app,dict(pid='personal',graph=graph,token=preview['token']))
        scope = self.app.mesa_access
        self.assertEqual(store.read_image(scope,path),data)
        self.assertRaises(ValueError, store.read_file,scope,path)
        self.assertRaises(ValueError, store.read_image,scope,'Entrada/other.PNG')
        image.write_bytes(b'Not an image')
        self.assertRaises(ValueError,store.read_image,scope,path)
        with image.open('wb') as f:
            f.truncate(store.MAX_IMAGE+1)
        self.assertRaises(ValueError,self.call,'Review',graph=graph)
        image.unlink()
        image.symlink_to(self.doc)
        self.assertRaises(ValueError,self.call,'Review',graph=graph)
        self.assertRaises(ValueError,self.call,'Review',graph=example('image',path='../out.png'))
        self.assertRaises(ValueError,self.call,'Review',graph=example('image',path='Entrada/Um.txt'))
        image.unlink()
        image.write_bytes(data)
        self.folder.rename(self.root/'old')
        self.folder.mkdir()
        (self.folder/'imagem.PNG').write_bytes(data)
        self.assertRaises(ValueError,store.read_image,scope,path)

    def test_portable_v4_design_and_backups_exclude_state(self):
        child = flow(('memory',dict(key='p')))
        graph = flow(('subcircuit',dict(name='Ler',design=json.dumps(child))))
        saved = self.schedule(self.save(graph))
        state = mesa_state.State(self.app,'personal')
        state.apply(dict(type='memory',config=dict(op='remember',key='p')),'confidential marker')
        with self.app.db:
            state.commit()
        exported = self.call('Export',name=saved['name'],graph=saved['graph'])['text']
        self.assertEqual(json.loads(exported)['version'],4)
        self.assertNotIn('confidential marker',exported)
        self.assertNotIn('scope',exported)
        self.assertNotIn('minutes',exported)
        restored = self.call('Import',pid='outro',text=exported)
        self.assertEqual(restored['graph'],saved['graph'])
        self.assertEqual(self.call('DataList',pid='outro')['count'],0)
        for version in (1,2,3):
            self.assertRaises(ValueError,self.call,'Import',text=json.dumps(dict(json.loads(exported),version=version)))
        malicious = dict(child, minutes=60)
        graph['nodes'][1]['config']['design'] = json.dumps(malicious)
        self.assertRaises(ValueError,self.call,'Export',name='Bad',graph=graph)
        data, _ = continuity._portable(self.app.db.serialize(),self.app)
        with closing(sqlite3.connect(':memory:')) as reloaded:
            reloaded.deserialize(data)
            self.assertEqual(reloaded.execute('SELECT count(*) FROM orchard_mesa_data').fetchone()[0],0)
            self.assertEqual(reloaded.execute('SELECT minutes FROM orchard_circuits').fetchone()[0],0)

    def test_staged_writes_commit_only_at_success_with_active_grant(self):
        graph = flow(('memory',dict(key='p')))
        item = self.schedule(self.save(graph))
        for mode in ('error','stop','reject','revoke','ok'):
            self.due(item)
            state = mesa_state.State(self.app,'personal')
            state.apply(dict(type='memory', config=dict(op='remember', key='p')), mode)
            def start(pid, design, done):
                if mode == 'revoke':
                    store.pause_all(self.app)
                saved = done('output','failure' if mode=='error' else '',
                             stopped=mode=='stop',rejected=mode=='reject',commit=state.commit)
                self.assertEqual(bool(saved), mode=='ok')
                self.assertIsNone(done('duplicate','',commit=state.commit))
            store.tick(self.app,start)
            self.assertEqual(self.call('DataList')['count'], int(mode=='ok'))
            if mode == 'revoke':
                item = self.schedule(self.items()[0])
        self.assertEqual(self.call('DataList',kind='memory',key='p')['value'],'ok')

    def test_delivery_failure_rolls_back_scheduled_memory_and_success_history(self):
        item = self.schedule(self.save(flow(('memory', dict(key='pending')))))
        self.due(item)
        pending = []
        store.tick(self.app, lambda pid, design, done: pending.append(done))
        state = mesa_state.State(self.app, 'personal')
        state.apply(dict(type='memory', config=dict(op='remember', key='pending')), 'uncommitted')

        def fail_delivery():
            state.commit()
            raise ValueError('delivery failed')

        with self.assertRaisesRegex(ValueError, 'delivery failed'):
            pending[0]('uncommitted', '', commit=fail_delivery)
        self.assertIsNone(self.app.mesa_running)
        self.assertEqual(self.call('DataList')['count'], 0)
        self.assertEqual(self.app.db.execute('SELECT count(*) FROM orchard_circuit_history').fetchone()[0], 0)
        self.assertEqual(self.items()[0]['last'], '')

    def test_refresh_of_changed_database_grant_blocks_scheduled_delete(self):
        graph = flow(('database', dict(op='delete', table='Order', key='one')))
        item = self.schedule(self.save(graph))
        self.due(item)
        with self.app.db:
            # Even a corrupted schedule with a retained revision must not reuse a different grant.
            changed = deepcopy(item['graph'])
            changed['nodes'][1]['config']['key'] = 'two'
            self.app.db.execute('UPDATE orchard_circuits SET spec=? WHERE id=?',
                                (store._encode(changed), item['id']))
        start = Mock()
        store.tick(self.app, start)
        start.assert_not_called()
        self.assertEqual(self.items()[0]['minutes'], 0)

    def test_v4_report_rules_do_not_require_a_compare_block(self):
        for op in ('changed', 'unchanged', 'first'):
            with self.subTest(op=op):
                graph = flow(('condition', dict(op=op)))
                graph['edges'][-1]['port'] = 'yes'
                exported = self.call('Export', name='Rule', graph=graph)['text']
                obj = json.loads(exported)
                self.assertEqual(obj['version'], 4)
                self.assertEqual(self.call('Import', text=exported)['graph'], obj['graph'])
                self.assertRaises(ValueError, self.call, 'Import', text=json.dumps(dict(obj, version=3)))
        # The unrelated first-line text transformation remains compatible with version 1.
        old = self.call('Export', name='Line', graph=flow(('fn', dict(op='first'))))['text']
        self.assertEqual(json.loads(old)['version'], 1)

    def test_v4_can_carry_each_new_kind_without_project_data(self):
        for kind in store.mesa_data.FIELDS:
            with self.subTest(kind=kind):
                graph = dict(nodes=[dict(id='n', type=kind)], edges=[])
                exported = self.call('Export', name='Draft', graph=graph)['text']
                self.assertEqual(json.loads(exported)['version'], 4)
                self.assertEqual(self.call('Import', text=exported)['graph']['nodes'][0]['type'], kind)

    @unittest.skipUnless(vault.available(),'A proteção requer libsodium')
    def test_memory_vault_lock_and_persist(self):
        password = 'Teste local da Mesa 2027'
        self.app.db = vault.enable(self.app.db,self.app.base,password)
        state = mesa_state.State(self.app,'personal')
        state.apply(dict(type='memory',config=dict(op='remember',key='note')),'private state marker')
        with self.app.db:
            state.commit()
        self.app.action(dict(action='vaultLock'))
        self.assertIsNone(self.app.db)
        self.assertNotIn(b'private state marker',(self.app.base/'Orchard.sqlite').read_bytes())
        self.app._open(password)
        self.assertEqual(self.call('DataList',kind='memory',key='note')['value'],'private state marker')


if __name__ == '__main__':
    unittest.main()
