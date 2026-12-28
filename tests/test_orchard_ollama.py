"""Simulação do Ollama. Nenhum modelo real é transferido, aberto ou removido."""
from io import BytesIO
import json
import threading
import unittest
from unittest.mock import Mock, patch

import orchard_ollama as manager


MODEL = 'gemma3:1b'
DIGEST = '1c' * 32
CAPS = ['completion', 'tools']


def row(name=MODEL, **changes):
    return dict(name=name, model=name, size=806_000_000, digest=DIGEST, capabilities=CAPS) | changes


def reply(*messages, status=200):
    obj = BytesIO(b''.join(m if isinstance(m, bytes) else json.dumps(m).encode()+b'\n' for m in messages))
    obj.status = status
    return obj


def tags(*models):
    return reply(dict(models=list(models)))


class Manager(unittest.TestCase):
    def setUp(self):
        self.stop = threading.Event()
        self.requests = []
        self.pending = []
        self.progress = Mock()

        def connect(host, port, timeout):
            self.assertEqual((host, port), ('127.0.0.1', 11434))
            self.assertGreater(timeout, 0)
            conn = Mock()
            conn.request.side_effect = lambda method, path, body=b'{}', headers=None: self.requests.append(
                (method, path, json.loads(body)))
            conn.getresponse.side_effect = lambda: self.pending.pop(0)
            return conn

        self.http = self.enterContext(patch.object(manager.client.http.client, 'HTTPConnection',
                                                    side_effect=connect))

    def execute(self, plan):
        return manager.execute(plan, self.stop, self.progress)

    def changes(self):
        return [r for r in self.requests if r[1] in ('/api/pull', '/api/delete')]

    def test_inventory(self):
        self.pending += [tags(row(capabilities=None, details=dict(
            family='gemma3', parameter_size='1B', quantization_level='Q4_K_M')),
            row('cloud:cloud'), row('fake:3b-cloud'), row('alias', remote_model='cloud'),
            row('alias2', remote_host='example.org'), row('embed', capabilities=['embedding']),
            row('bad', size=True), row('bad2', size=0), row('bad3', capabilities=[{}]),
            row('bad4', capabilities='completion'), None, row('dup'), row('dup:latest')),
            reply(dict(capabilities=CAPS+['vision'], model_info={'gemma3.context_length':32768}))]
        models = manager.inventory()
        self.assertEqual(list(models), [MODEL])
        self.assertEqual(models[MODEL]['family'], 'gemma3')
        self.assertEqual(models[MODEL]['parameters'], '1B')
        self.assertEqual(models[MODEL]['quantization'], 'Q4_K_M')
        self.assertEqual(models[MODEL]['capabilities'], ['completion', 'tools', 'vision'])
        self.assertEqual(models[MODEL]['digest'], DIGEST)
        self.assertEqual(self.requests, [('GET','/api/tags',{}),('POST','/api/show',{'model':MODEL+':local'})])

    def test_unknown_capabilities_and_offline(self):
        for result in (reply(dict(capabilities=['embedding'])),
                       reply(dict(capabilities=CAPS, remote_model='hidden:cloud')), reply({}, status=404)):
            self.pending += [tags(row(capabilities=None)), result]
            self.assertEqual(manager.inventory(), {})
        self.pending.append(tags())
        self.assertEqual(manager.inventory(), {})
        self.http.side_effect = ConnectionRefusedError()
        self.assertRaisesRegex(ValueError, 'Ollama', manager.inventory)
        self.assertRaises(ValueError, manager.review, 'pull', MODEL)
        self.assertFalse(self.changes())

    def test_suggestions_and_unknown_size(self):
        models = [r['name'] for r in manager.SUGGESTIONS]
        self.assertEqual(len(models), len(set(models)))
        self.assertGreater(len(models), 7)
        for option in manager.SUGGESTIONS:
            self.pending.append(tags())
            plan = manager.review('pull', option['name'])
            self.assertEqual(plan['size'], option['size'])
            self.assertIn(option['name'], plan['detail'])
        self.pending.append(tags())
        plan = manager.review('pull', 'autor/Modelo-X:Q4_K_M')
        self.assertIsNone(plan['size'])
        self.assertIn('Comunidade', plan['detail'])
        self.assertIn('desconhecido', plan['detail'])
        self.assertFalse(self.changes())

    def test_invalid_requests_do_not_touch_ollama(self):
        invalid = [None, '', ['model'], '  foo', 'foo\n', 'foo bar', 'foo-- x', 'foo@sha256:abc',
                   'foo:local', 'foo:Cloud', 'foo:3B-CLOUD', 'alias-cloud', 'foo:x:local',
                   'foo:1:cloud', 'https://other.example.net/path', 'other.example.net/foo:tag',
                   '127.0.0.1:8080/a/b', 'a/b/c', 'a/../b', 'a//b', 'a\\b', '1'*81, 'foo:'+'x'*81,
                   'a:', 'a:b/c', 'a+num', '/tmp', '-name', 'code;touch', 'name?unsafe=1']
        for target in invalid:
            for op in ('pull', 'delete'):
                self.assertRaises(ValueError, manager.review, op, target)
        self.assertRaises(ValueError, manager.review, 'bad', MODEL)
        self.assertRaises(ValueError, self.execute, {})
        self.assertFalse(self.requests)

    def test_aliases_and_unsupported_models_block_overwrite(self):
        for item in (row('name'), row('Name:LATEST'), row('library/name:latest'),
                     row('registry.ollama.ai/library/name:latest'), row('name', model='other'),
                     row('name', capabilities=['embedding']), row('name', remote_host='localhost'),
                     row('name', size=0), None, {}):
            self.pending.append(tags(item))
            self.assertRaises(ValueError, manager.review, 'pull', 'name')
        self.pending += [tags(row('x/name:latest'))]
        self.assertEqual(manager.review('pull', 'name')['name'], 'name:latest')
        self.assertFalse(self.changes())

    def test_pull_must_be_authorized_and_completed(self):
        self.pending.append(tags())
        plan = manager.review('pull', 'autor/coder')
        self.assertFalse(self.changes())
        self.assertEqual(plan['name'], 'autor/coder:latest')
        self.pending += [tags(),
                         reply(dict(status='pulling manifest'),
                               dict(status='pulling fff', digest='a', total=1000, completed=250),
                               dict(status='pulling fff', digest='a', total=1000, completed=500),
                               dict(status='verifying sha256 digest'), dict(status='success')),
                         tags(row('autor/coder'))]
        self.assertIn('instalado', self.execute(plan))
        self.assertEqual(self.changes(), [('POST','/api/pull',dict(model='autor/coder:latest',stream=True))])
        self.assertEqual([x.args[0] for x in self.progress.call_args_list], [None,25,50,None,100])

    def test_refuse_new_conflict_after_review(self):
        self.pending += [tags(), tags(row('library/'+MODEL))]
        plan = manager.review('pull', MODEL)
        self.assertRaises(ValueError, self.execute, plan)
        self.assertFalse(self.changes())

    def test_cancel_before_and_during_pull(self):
        self.pending += [tags(), tags(), reply(dict(status='pulling', digest='a', total=4, completed=3))]
        plan = manager.review('pull', MODEL)
        self.stop.set()
        self.assertRaisesRegex(ValueError, 'interrompido', self.execute, plan)
        self.assertFalse(self.changes())
        self.stop.clear()
        self.progress.side_effect = lambda n, text: self.stop.set() if n is not None else None
        self.assertRaisesRegex(ValueError, 'interrompido', self.execute, plan)
        self.assertEqual(len(self.changes()), 1)
        self.assertEqual(self.requests[-1][1], '/api/pull')

    def test_stream_and_invalid_success(self):
        self.pending.append(tags())
        plan = manager.review('pull', MODEL)
        for body in (reply({}, status=302), reply({'error':'sensitive'}), reply(b'{'), reply(),
                     reply(b' '*65537), reply(dict(status='writing manifest'))):
            self.pending += [tags(), body]
            with self.assertRaises(ValueError) as err:
                self.execute(plan)
            self.assertNotIn('sensitive', str(err.exception))
        for end in (tags(), tags(row(capabilities=['embedding'])), tags(row(remote_host='other'))):
            self.pending += [tags(), reply(dict(status='success')), end]
            self.assertRaises(ValueError, self.execute, plan)
        self.assertNotIn(100, [x.args[0] for x in self.progress.call_args_list])

    def test_delete_uses_local_digest_and_checks_removal(self):
        self.pending += [tags(row()), tags(row()), reply(), tags(row('still-here'))]
        plan = manager.review('delete', MODEL)
        self.assertEqual(plan['digest'], DIGEST)
        self.assertIn('aplicações',plan['detail'])
        self.assertFalse(self.changes())
        self.assertIn('removido', self.execute(plan))
        self.assertEqual(self.changes(), [('DELETE','/api/delete',{'model':MODEL})])

    def test_refuse_delete_if_version_unverified_or_changed(self):
        for listed in (tags(), tags(row(digest=None)), tags(row(digest='x'*64)),
                       tags(row(MODEL, model='alias')), tags(row(), row('library/'+MODEL)),
                       tags(row(capabilities=['embedding'])), tags(row(remote_host='remote'))):
            self.pending.append(listed)
            self.assertRaises(ValueError, manager.review, 'delete', MODEL)
        self.pending.append(tags(row()))
        plan = manager.review('delete', MODEL)
        for changed in (tags(), tags(row(digest='f'*64)), tags(row(size=100)), tags(row(), row()),
                        tags(row(remote_model='invalid')), tags(row('library/'+MODEL))):
            self.pending.append(changed)
            self.assertRaises(ValueError, self.execute, plan)
        self.assertFalse(self.changes())

    def test_delete_requires_confirmation_from_inventory(self):
        self.pending += [tags(row()), tags(row()), reply(), tags(row())]
        plan = manager.review('delete', MODEL)
        self.assertRaisesRegex(ValueError, 'continua', self.execute, plan)
        self.assertEqual(len(self.changes()), 1)
