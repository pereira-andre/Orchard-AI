"""Verificar o teste do LocalMaxxer sem motores instalados nem dados do utilizador."""
from contextlib import closing
from pathlib import Path
import queue
import sqlite3
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import benchmark_local as bench
import performance


class LocalMaxxerTest(unittest.TestCase):
    def setUp(self):
        self.model = 'lmx:qwen4:compact'
        self.fingerprint = 'a' * 64
        self.stop = threading.Event()
        self.session = Mock()
        self.client = self.session.return_value
        self.enterContext(patch.dict(sys.modules, {'lmx_runtime': SimpleNamespace(session=self.session)}))
        self.mlx = self.enterContext(patch.object(bench, '_mlx', side_effect=AssertionError))
        self.catalog = SimpleNamespace(PATHS={}, lmx_enabled=self.fingerprint, CATALOG={
            self.model: dict(engine='LocalMaxxer', digest='modelo-a', size=1000),
        })
        self.catalog.available = lambda: list(self.catalog.CATALOG)
        self.catalog.installed = lambda name: name in self.catalog.CATALOG
        self.db = self.enterContext(closing(sqlite3.connect(':memory:')))
        self.db.executescript(performance.SCHEMA)
        self.events = [dict(type='delta', text='  '), dict(type='replace', text='1'),
                       dict(type='delta', text=', 2'), dict(type='done', tokens=48, tps=21.74)]

        def stream(messages, emit, **kwargs):
            for event in self.events:
                emit(event)

        self.client.stream.side_effect = stream

    def measure(self):
        return bench.measure(self.model, self.stop, lmx_fingerprint=self.fingerprint)

    def comparison(self):
        inbox = queue.Queue()
        job = performance.Comparison('test', [self.model], self.catalog, inbox)
        job.thread.start()
        job.thread.join(3)
        self.assertFalse(job.thread.is_alive())
        self.assertEqual(inbox.get_nowait()[0], 'testProgress')
        kind, owner, done, errors = inbox.get_nowait()
        self.assertEqual(kind, 'testComplete')
        self.assertIs(owner, job)
        return job, done, errors

    def test_same_prompt_and_first_visible_text_with_replacement(self):
        clock = SimpleNamespace(monotonic=lambda: clock.now, now=5.0)

        def load():
            clock.now += .5

        def stream(messages, emit, **options):
            for event in self.events:
                clock.now += .25
                emit(event)

        self.client.load.side_effect = load
        self.client.stream.side_effect = stream
        with patch.object(bench, 'time', clock):
            row = self.measure()
        self.session.assert_called_once_with(self.fingerprint, self.model)
        self.client.load.assert_called_once()
        self.client.close.assert_called_once()
        self.assertEqual(self.client.stream.call_args.args[0], [dict(role='user', content=bench._PROMPT)])
        self.assertEqual(self.client.stream.call_args.kwargs, dict(max_tokens=48, thinking=False))
        self.assertEqual(row, dict(firstMs=1000, durationMs=1500, tokens=48, tps=21.7,
                                   memoryMiB=None, memoryKind=None))
        self.mlx.assert_not_called()

    def test_missing_authorization_and_pre_cancel_never_start(self):
        self.catalog.lmx_enabled = ''
        self.assertRaises(ValueError, self.comparison)
        self.assertRaises(ValueError, bench.measure, self.model, self.stop)
        self.stop.set()
        self.assertRaisesRegex(ValueError, 'interrompido', self.measure)
        self.session.assert_not_called()
        self.mlx.assert_not_called()

    def test_cancel_during_blocking_load(self):
        closed = threading.Event()
        interrupted = []

        def blocked():
            self.stop.set()
            interrupted.append(closed.wait(2))

        self.client.load.side_effect = blocked
        self.client.close.side_effect = closed.set
        self.assertRaisesRegex(ValueError, 'interrompido', self.measure)
        self.assertEqual(interrupted, [True])
        self.client.close.assert_called_once()
        self.client.stream.assert_not_called()

    def test_timeout_during_stream_does_not_cancel_next_comparison(self):
        closed = threading.Event()
        interrupted = []
        clock = SimpleNamespace(monotonic=lambda: clock.now, now=0)

        def blocked(*args, **kwargs):
            clock.now = bench._TIMEOUT + 1
            interrupted.append(closed.wait(2))

        self.client.stream.side_effect = blocked
        self.client.close.side_effect = closed.set
        with patch.object(bench, 'time', clock):
            self.assertRaisesRegex(ValueError, 'demasiado', self.measure)
        self.assertEqual(interrupted, [True])
        self.client.close.assert_called_once()
        self.assertFalse(self.stop.is_set())

    def test_invalid_events_and_metrics(self):
        token = dict(type='delta', text='texto de ensaio')
        end = dict(type='done', tokens=48, tps=20)
        for events in [[], [token], [end], [token, end, end], [dict(type='tool'), end],
                       [token, dict(end, tokens=49)], [token, dict(end, tokens=True)],
                       [token, dict(end, tps=float('nan'))], [token, dict(end, tps=0)]]:
            with self.subTest(events=events):
                self.events = events
                self.client.close.reset_mock()
                self.assertRaises(ValueError, self.measure)
                self.client.close.assert_called_once()

    def test_engine_version_and_model_digest_invalidate_old_results(self):
        self.events[1]['text'] = 'conteúdo privado'
        job, done, errors = self.comparison()
        saved = job.save(self.db, self.catalog, done, errors)
        self.assertEqual(saved['errors'], {})
        self.assertEqual(saved['performance'][self.model]['tokens'], 48)
        self.assertNotIn('conteúdo privado', repr(self.db.execute('SELECT * FROM model_tests').fetchall()))
        self.catalog.lmx_enabled = 'b' * 64
        self.assertFalse(performance.results(self.db, self.catalog, [self.model]))
        self.catalog.lmx_enabled = self.fingerprint
        self.catalog.CATALOG[self.model]['digest'] = 'modelo-b'
        self.assertFalse(performance.results(self.db, self.catalog, [self.model]))
        self.assertIn(self.model, job.save(self.db, self.catalog, done, {})['errors'])

    def test_load_error_isolated_and_session_closed(self):
        self.client.load.side_effect = ValueError('Modelo ausente')
        _, done, errors = self.comparison()
        self.assertFalse(done)
        self.assertEqual(errors, {self.model:'Modelo ausente'})
        self.client.close.assert_called_once()
        self.client.stream.assert_not_called()

    def test_same_prefix_on_pc_remains_an_ollama_tag(self):
        del self.catalog.PATHS
        self.catalog.direct_offline = True
        self.catalog.CATALOG[self.model]['engine'] = 'Ollama'
        from orchard_ollama import client
        with patch.object(client, 'benchmark', side_effect=lambda *a: dict(first=bench.time.monotonic(),
                           tokens=48, tps=10)) as ollama:
            _, done, errors = self.comparison()
        self.assertEqual(errors, {})
        self.assertIn(self.model, done)
        self.assertEqual(ollama.call_args.args[0], self.model)
        self.session.assert_not_called()

if __name__ == '__main__':
    unittest.main()
