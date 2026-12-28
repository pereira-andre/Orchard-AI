"""Fila e reutilização do mesmo adaptador Ollama, sem rede nos três sistemas."""
from pathlib import Path
from queue import Queue
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import model_manager as manager

MODEL = 'qwen3.5:4b'
client = manager.orchard_ollama.client


def fixture(mac=False):
    key = manager.PREFIX + MODEL if mac else MODEL
    entries = {key: dict(digest='b' * 64)}
    catalog = SimpleNamespace(installed=entries.__contains__, CATALOG=entries)
    app = SimpleNamespace(manager=SimpleNamespace(mac=mac, catalog=catalog), prefs=dict(
        model=key, preloadModel=True, idleMinutes=10), model=None, proc=None, ready=False,
        submit=Mock(), status=Mock(), inbox=Queue(), active=None)

    def release():
        if app.proc:
            app.proc.set()
        app.proc = app.model = None
        app.ready = False

    app.release = release
    return app, key


class OllamaQueue(unittest.TestCase):
    def test_async_loading_one_process_no_submission_until_ready(self):
        for mac in (False, True):
            app, key = fixture(mac)
            loading, resume = threading.Event(), threading.Event()

            def preload(session, seconds):
                loading.set()
                if not resume.wait(2):
                    raise AssertionError('Fila bloqueada')

            with patch.object(client.Session, 'preload', autospec=True, side_effect=preload) as load:
                manager.start_ollama(app, key, preload=True)
                self.assertTrue(loading.wait(2))
                proc = app.proc
                self.assertEqual(proc.model, MODEL)
                self.assertFalse(app.ready)
                app.active = dict(model=key)
                manager.start_ollama(app, key)
                app.submit.assert_not_called()
                self.assertTrue(app.active['awaitingModel'])
                self.assertIs(app.proc, proc)
                resume.set()
                self.assertEqual(app.inbox.get(timeout=2), ('engine', proc, dict(type='ready')))
                load.assert_called_once_with(proc, 600)
                app.ready = True
                manager.start_ollama(app, key)
                app.submit.assert_called_once()
                self.assertIs(app.proc, proc)
                app.release()
                self.assertTrue(proc.is_set())

    def test_cancel_during_load_and_error(self):
        app, key = fixture()
        loaded = threading.Event()

        def cancel(session, seconds):
            app.release()
            loaded.set()
            raise ValueError('cancelado')

        with patch.object(client.Session, 'preload', new=cancel):
            manager.start_ollama(app, key, preload=True)
            self.assertTrue(loaded.wait(2))
            self.assertIsNone(app.model)
        with patch.object(client.Session, 'preload', side_effect=ValueError('indisponível')):
            manager.start_ollama(app, key, preload=True)
            kind, proc, event = app.inbox.get(timeout=2)
            self.assertEqual((kind, proc, event['type'], event['id']), ('engine', app.proc, 'error', None))
            self.assertTrue(event['error'])
            app.submit.assert_not_called()
            self.assertTrue(app.inbox.empty())

    def test_disabled_or_missing_model_never_loads(self):
        app, key = fixture()
        with patch.object(client.Session, 'preload') as load:
            self.assertRaises(ValueError, manager.start_ollama, app, 'other', preload=True)
            app.prefs['preloadModel'] = False
            self.assertRaises(ValueError, manager.start_ollama, app, key, preload=True)
            load.assert_not_called()
            self.assertIsNone(app.proc)

    def test_keep_alive_is_bounded_and_excludes_private_conversations(self):
        def answer(model, request, emit, stop):
            emit(dict(type='done'))

        with patch.object(client, 'stream', side_effect=answer) as stream:
            for mac, enabled, private, seconds in [(True, False, False, None),
                    (False, False, False, 90), (True, True, False, 600),
                    (False, True, False, 600), (True, True, True, None), (False, True, True, None)]:
                app, key = fixture(mac)
                app.prefs['preloadModel'] = enabled
                app.active = dict(private=private)
                manager.start_ollama(app, key)
                manager.stream_ollama(app, dict(id='sample', warmSeconds=777))
                self.assertEqual(app.inbox.get(timeout=2), ('engine', app.proc, dict(type='done', id='sample')))
                model, req, _, proc = stream.call_args.args
                self.assertEqual((model, req.get('warmSeconds'), proc), (MODEL, seconds, app.proc))
                app.release()


if __name__ == '__main__':
    unittest.main()
