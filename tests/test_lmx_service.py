"""A interface nunca escolhe um executável ou uma pasta de pesos."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import lmx_catalog
import lmx_runtime
import model_manager
import service

MODEL = 'lmx:lfm2.5-8b-a1b'


def inventory(fingerprint='A'):
    item = dict(label='LFM local', size=5155564768, model='lfm2.5-8b-a1b', variant='',
                digest='v1', detail='LocalMaxxer')
    return dict(exe='/Aplicações/motor', root='/pesos', fingerprint=fingerprint,
                version='0.3.0', notice='', items={MODEL:item}, options=[])


class LocalMaxxerService(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        mac = SimpleNamespace(PATHS={'4':folder}, EXTRA=folder/'models', refresh_mlx=lambda: None,
                              CATALOG={'4':dict(label='Qwen 4B',detail='MLX')}, installed=lambda m:m=='4')
        self.catalog = model_manager.MacCatalog(mac)
        self.enterContext(patch.object(service, 'catalog', self.catalog))
        self.emit = self.enterContext(patch.object(service, 'emit'))
        self.scan = self.enterContext(patch.object(lmx_catalog, 'scan', return_value=inventory()))
        self.client = self.enterContext(patch.object(lmx_runtime.lmx_client, 'Session'))
        self.enterContext(patch.object(model_manager.orchard_ollama, 'inventory', side_effect=ValueError()))
        self.app = service.Orchard(folder)
        self.addCleanup(self.close)

    def close(self):
        self.app.release()
        self.app.suspend_extensions()
        self.app.scheduler.close()
        self.app.db.close()

    def call(self, operation, *, error=False, **data):
        self.app.handle(dict(action=operation, id='r', **data))
        if self.app.manager.job:
            name, *args = self.app.inbox.get(timeout=3)
            self.assertEqual(name,'managerComplete')
            self.app.manager.complete(*args,self.emit)
        reply = self.emit.call_args.kwargs
        self.assertIn('error' if error else 'result', reply)
        return reply.get('result')

    def enable(self):
        self.call('managerList')
        token = self.call('managerLmxReview')['token']
        self.call('managerApply', token=token, confirmed=True)
        return token

    def test_explicit_and_revocable_even_without_ollama(self):
        self.scan.assert_not_called()
        view = self.call('managerList')
        self.assertTrue(view['lmx']['ready'])
        self.assertFalse(view['lmx']['enabled'])
        self.assertNotIn(MODEL,view['state']['models'])
        self.call('prefs', prefs={'localMaxxerApproval':'A'},error=True)
        self.call('prefs', prefs={'model':MODEL},error=True)
        token = self.enable()
        self.call('managerApply',token=token,confirmed=True,error=True)
        self.assertEqual(self.catalog.available(),['4', MODEL])
        self.assertEqual(self.app.snapshot()['autoCandidates'], ['4'])
        self.assertEqual(self.call('modelResources')['sizes'][MODEL],4917)
        self.call('prefs', prefs={'model':MODEL})
        self.app.manager.startup()
        self.assertTrue(self.catalog.installed(MODEL))
        self.assertEqual(self.call('managerLmxDisable')['state']['prefs']['model'],'4')
        self.assertFalse(self.catalog.installed(MODEL))
        self.client.assert_not_called()

    def test_declined_hidden_stale_approvals(self):
        self.call('managerList')
        token = self.call('managerLmxReview')['token']
        self.call('managerCancel')
        self.call('managerApply',token=token,confirmed=True,error=True)
        token = self.call('managerLmxReview')['token']
        self.scan.return_value=inventory('B')
        self.call('managerApply',token=token,confirmed=True,error=True)
        self.assertFalse(self.catalog.installed(MODEL))
        self.app.window_visible=False
        self.call('managerLmxReview',error=True)
        self.client.assert_not_called()

    def test_engine_rechecked_at_launch(self):
        self.enable()
        self.scan.return_value=inventory('changed')
        with self.assertRaises(ValueError):
            lmx_runtime.session('A',MODEL)
        self.client.assert_not_called()
        self.assertFalse(self.call('managerList')['lmx']['enabled'])
        self.assertNotIn(MODEL,self.catalog.available())

    def test_programmer_terminal_and_direct_search_never_start(self):
        self.enable()
        self.call('prefs',prefs={'model':MODEL})
        for more in [dict(programmer=True,agent=True), dict(agent=True), dict(text='/terminal pwd'),
                     dict(text='/web página pública')]:
            data=dict(pid='personal',model=MODEL,text='ver pasta',agent=False)
            data.update(more)
            self.call('send',error=True,**data)
        self.assertFalse(self.app.snapshot()['chats'])
        self.client.assert_not_called()

    def test_local_text_event_replacement_and_release(self):
        self.enable()
        self.call('prefs',prefs={'model':MODEL})
        client=self.client.return_value
        def generate(messages, emit, **kwargs):
            self.assertEqual(messages[-1]['content'], 'Teste simples'+lmx_runtime.LANGUAGE_HINT)
            emit(dict(type='delta',text='início'))
            emit(dict(type='replace',text='correto'))
            emit(dict(type='done',tokens=2,tps=12))
        client.stream.side_effect=generate
        self.call('send',pid='personal',model=MODEL,text='Teste simples',agent=False)
        op, _, model = self.app.inbox.get(timeout=2)
        self.assertEqual(op, 'load')
        self.app.start_model(model)
        while self.app.active:
            op, proc, value = self.app.inbox.get(timeout=2)
            self.assertEqual(op,'engine')
            self.app.engine(proc,value)
        turns=self.app.turns(self.app.snapshot()['chats'][0]['id'])
        self.assertEqual(turns[-2]['text'],'Teste simples')
        self.assertEqual(turns[-1]['text'],'correto')
        self.call('managerLmxDisable')
        client.close.assert_called_once()
        self.assertIsNone(self.app.proc)

    def test_cancel_stale_event(self):
        self.enable()
        self.call('prefs',prefs={'model':MODEL,'preloadModel':True})
        self.app.start_model(MODEL,preload=True)
        _, proc, ready = self.app.inbox.get(timeout=2)
        self.app.release()
        self.app.engine(proc,ready)
        self.assertFalse(self.app.ready)
        self.client.return_value.close.assert_called_once()

    def test_write_failure_does_not_authorize_or_change_inventory(self):
        self.call('managerList')
        token = self.call('managerLmxReview')['token']
        write = self.app.preferences
        def fail(**values):
            write(**values)
            raise OSError('sem espaço')
        with patch.object(self.app, 'preferences', side_effect=fail):
            self.call('managerApply',token=token,confirmed=True,error=True)
        self.assertNotIn(MODEL,self.app.snapshot()['models'])
        self.assertFalse(self.app.prefs.get('localMaxxerApproval'))
        self.assertFalse(self.catalog.lmx_enabled)
        self.assertIsNone(self.app.db.execute("SELECT value FROM prefs WHERE key='localMaxxerApproval'").fetchone())

    def test_custom_model_volume(self):
        from model_choice import resources
        with patch('model_choice.resources', wraps=resources) as stats:
            self.call('managerList')
        self.assertEqual(stats.call_args.args[1], '/pesos')

    def test_mesa_separates_task_input_and_plain_text(self):
        req = dict(messages=[dict(role='system', content='Regras'),dict(role='user',content='Texto')])
        active = dict(mesa=True,mesaRole='Extrai a data')
        msg = lmx_runtime._adapt(active,{},req)['messages'][-1]
        self.assertEqual(msg['content'],'Tarefa: Extrai a data\nUsa apenas o texto seguinte. Se faltar algum dado, indica que não consta.\n\nTexto de entrada:\nTexto')
        self.assertEqual(req['messages'][-1]['content'],'Texto')
        self.assertEqual(lmx_runtime._adapt({'mesa':True},{},req),req)
        self.assertEqual(lmx_runtime._adapt({},{'instructions':'Responder em francês'},req),req)
        self.assertEqual(lmx_runtime.mesa_text('```text\nRita\n```'),'Rita')
        for s in ['Olá','```json\n{}\n```','```text\nUm\n```\n```text\nDois\n```']:
            self.assertEqual(lmx_runtime.mesa_text(s),s)
