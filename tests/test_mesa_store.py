"""Mesa no perfil descartável. Sem rede, modelos ou pastas do utilizador."""
from contextlib import closing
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
import service
import vault


def example(kind='text', **config):
    return dict(nodes=[dict(id='a', type=kind, config=config or {'text': 'Olá'}),
                       dict(id='b', type='output')],
                edges=[{'from': 'a', 'to': 'b', 'port': 'out'}])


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


if __name__ == '__main__':
    unittest.main()
