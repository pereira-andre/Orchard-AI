"""Autorização e configuração do PC com Ollama e gestores de pacotes simulados."""
from io import BytesIO
import json
from pathlib import Path
import queue
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import backend
import pc_setup as pc
import service


MODEL = 'qwen3.5:2b'
OTHER = 'modelo-local:latest'
SIZE = pc.pc_recommend.MODELS[MODEL]
OCR = dict(id='ocr', title='OCR', method='Tesseract local', installed=False, available=True)


class Configure(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.setup = pc.Setup(self.base)
        self.progress = Mock()
        self.live = ''
        self.local = {}
        self.extra = [OCR, dict(OCR,id='voice',installed=True), dict(OCR,id='art',available=False)]
        self.free = 40 * pc._GIB
        self.binary = self.base/'bin'/'ollama'
        self.process = Mock()
        self.process.poll.return_value = None

        def stub(module, key, **kw):
            return self.enterContext(patch.object(module,key,**kw))

        stub(pc.http.client,'HTTPConnection',side_effect=AssertionError('Rede inesperada'))
        stub(pc.http.client,'HTTPSConnection',side_effect=AssertionError('Rede inesperada'))
        stub(pc,'_probe',side_effect=lambda **kw:self.live)
        stub(pc.shutil,'disk_usage',side_effect=lambda _:Mock(free=self.free))
        stub(pc.pc_runtime,'package',return_value=dict(bytes=2*pc._GIB,requiredBytes=8*pc._GIB))
        self.private = stub(pc.pc_runtime,'installed',return_value=None)
        self.system = stub(pc,'_known_binary',return_value=None)
        stub(pc.pc_recommend,'hardware',side_effect=lambda _:dict(freeBytes=self.free))
        stub(pc.pc_recommend,'recommend',side_effect=lambda hw,local:[
            dict(model=MODEL,installed=MODEL in local,bytes=SIZE,fits=True),
            dict(model='qwen3.5:27b',installed=False,bytes=17*pc._GIB,fits=False)])
        stub(pc.ollama_local,'discover',side_effect=lambda **kw:dict(self.local))
        stub(pc.pc_extras,'inventory',side_effect=lambda:list(self.extra))
        self.install_extra = stub(pc.pc_extras,'install')
        self.install = stub(pc.pc_runtime,'install',return_value=self.binary)
        self.pull = stub(pc,'_pull')
        self.spawn = stub(pc,'_spawn',side_effect=self.start)
        self.addCleanup(self.setup.close)

    def start(self, exe, base, private):
        self.live = '0.40.26'
        return self.process

    def no_effects(self):
        for operation in (self.install,self.spawn,self.pull,self.install_extra):
            operation.assert_not_called()

    def plan(self, model=MODEL, extras=()):
        self.setup.inspect()
        review = self.setup.preview(model,list(extras))
        return self.setup.take(review['token'])

    def apply(self, plan):
        return self.setup.apply(plan,self.progress)

    def test_requires_fresh_review_and_single_use_token(self):
        self.assertRaises(ValueError,self.setup.preview,MODEL,[])
        for invalid in [None,False,{},'incorrecto','não autorizado']:
            self.setup.inspect()
            old = self.setup.preview(MODEL,[])['token']
            self.assertRaises(ValueError,self.setup.take,invalid)
            self.assertRaises(ValueError,self.setup.take,old)
        self.setup.inspect()
        old = self.setup.preview(MODEL,[])['token']
        self.assertNotEqual(self.setup.preview(MODEL,['ocr'])['token'],old)
        self.assertRaises(ValueError,self.setup.take,old)
        plan = self.plan()
        self.assertRaises(ValueError,self.setup.take,plan.token)
        self.no_effects()

    def test_timeouts_and_reinspection_invalidate_approval(self):
        self.setup.inspect()
        old = self.setup.preview(MODEL,[])['token']
        self.setup.inspect()
        self.assertRaises(ValueError,self.setup.take,old)
        old = self.setup.preview(MODEL,[])['token']
        with patch.object(pc.time,'monotonic',return_value=self.setup.plan.expires+1):
            self.assertRaises(ValueError,self.setup.take,old)
        with patch.object(pc.time,'monotonic',return_value=self.setup.info[2]+1):
            self.assertRaises(ValueError,self.setup.preview,MODEL,[])
        self.no_effects()

    def test_only_presented_options(self):
        self.setup.inspect()
        for model, ids in [('qwen3.5:27b',[]), ('unknown:cloud',[]), ('../bin/app',[]),
                           (MODEL,['voice']), (MODEL,['art']), (MODEL,['ocr','ocr']),
                           (MODEL,['x']), (MODEL,'ocr'), (MODEL,[{}]), (None,[]), ('-',[])]:
            with self.subTest(model=model,ids=ids):
                self.assertRaises(ValueError,self.setup.preview,model,ids)
        self.no_effects()

    def test_space_checked_before_and_after_authorization(self):
        self.free = pc._GIB
        self.assertFalse(self.setup.inspect()['options'][0]['fits'])
        self.assertRaises(ValueError,self.setup.preview,'',[])
        self.free = 40 * pc._GIB
        plan = self.plan()
        self.free = 0
        self.assertRaises(ValueError,self.apply,plan)
        self.no_effects()

    def test_new_install_progress_and_shutdown(self):
        def transfer(base, cancel, progress):
            self.assertEqual(base,self.base)
            self.assertIs(cancel,self.setup.cancel)
            progress(45,100)
            progress(100,100)
            return self.binary
        self.install.side_effect = transfer
        plan = self.plan(extras=['ocr'])
        for label in ('github.com/ollama/ollama',MODEL,OCR['method']):
            self.assertIn(label,plan.detail)
        self.no_effects()
        self.assertEqual(self.apply(plan),MODEL)
        self.install.assert_called_once()
        self.assertEqual([x.args[1:] for x in self.progress.call_args_list if len(x.args)==3],
                         [(45,100),(100,100)])
        self.spawn.assert_called_once_with(self.binary,self.base,True)
        self.pull.assert_called_once_with(MODEL,self.setup.cancel,self.progress)
        self.install_extra.assert_called_once_with(['ocr'],self.setup.cancel,self.progress)
        self.assertEqual(self.setup.managed,'private')
        self.setup.close()
        self.process.terminate.assert_called_once()
        self.process.wait.assert_called_once()

    def test_existing_service_and_models_untouched(self):
        self.live = '0.40.26'
        self.local = {MODEL:{}, OTHER:{}}
        for name in (MODEL,OTHER):
            plan = self.plan(model=name)
            self.assertFalse(plan.pull)
            self.assertEqual(self.apply(plan),name)
        self.setup.close()
        self.process.terminate.assert_not_called()
        self.no_effects()

    def test_does_not_replace_missing_or_newly_available_components(self):
        plan = self.plan()
        self.live = '0.40.26'
        self.assertRaises(ValueError,self.apply,plan)
        self.live = ''
        self.system.return_value = self.binary
        self.assertRaises(ValueError,self.apply,plan)
        self.system.return_value = None
        self.private.return_value = self.binary
        self.assertRaises(ValueError,self.apply,plan)
        self.live = '0.40.26'
        self.local = {MODEL:{}}
        plan = self.plan()
        self.local.clear()
        self.assertRaises(ValueError,self.apply,plan)
        self.no_effects()

    def test_unresponsive_start_does_not_hold_the_library(self):
        self.spawn.side_effect = None
        self.spawn.return_value = self.process
        with patch.object(pc.time,'monotonic',side_effect=[0,1,13]), patch.object(self.setup.cancel,'wait'):
            self.assertRaises(ValueError,self.setup._launch,self.binary,True)
        self.process.terminate.assert_called_once()
        self.assertIsNone(self.setup.process)

    def test_existing_program_and_undiscovered_model_are_reused(self):
        self.system.return_value = self.binary
        plan = self.plan()
        self.assertEqual(plan.source,'system')
        self.local[MODEL] = {}
        self.assertEqual(self.apply(plan),MODEL)
        self.spawn.assert_called_once_with(self.binary,self.base,False)
        self.install.assert_not_called()
        self.pull.assert_not_called()

    def test_offline_resume_only_authorized_source(self):
        self.private.return_value = self.binary
        for source in ('install','active','',None,'other'):
            self.setup.resume(source)
        self.setup.resume('system')
        self.no_effects()
        self.setup.resume('private')
        self.setup.resume('private')
        self.spawn.assert_called_once_with(self.binary,self.base,True)
        self.pull.assert_not_called()
        self.install.assert_not_called()

    def test_extras_only_and_inventory_recheck(self):
        plan = self.plan('-', ['ocr'])
        self.assertEqual(self.apply(plan),'')
        self.install_extra.assert_called_once_with(['ocr'],self.setup.cancel,self.progress)
        self.install_extra.reset_mock()
        plan = self.plan('-', ['ocr'])
        self.extra = [dict(OCR,method='Método diferente')]
        self.assertRaises(ValueError,self.apply,plan)
        self.extra = [dict(OCR,installed=True)]
        self.assertEqual(self.apply(plan),'')
        self.no_effects()

    def test_cancelled_before_or_during_install_never_starts_ollama(self):
        plan = self.plan(extras=['ocr'])
        self.setup.cancel.set()
        self.assertRaisesRegex(ValueError,'cancelada',self.apply,plan)
        self.no_effects()
        plan = self.plan(extras=['ocr'])
        self.install.side_effect = lambda base, event, progress:event.set() or self.binary
        self.assertRaisesRegex(ValueError,'cancelada',self.apply,plan)
        self.spawn.assert_not_called()
        self.pull.assert_not_called()
        self.install_extra.assert_not_called()

    def desktop(self):
        # Exercer os mesmos manipuladores e a fila do PC sem instalar os
        # adaptadores do serviço no processo de testes das outras plataformas.
        app = backend.Desktop.__new__(backend.Desktop)
        app.base = self.base
        app.db = sqlite3.connect(':memory:')
        self.addCleanup(app.db.close)
        app.db.execute('CREATE TABLE prefs(key TEXT PRIMARY KEY, value TEXT)')
        app.setup = self.setup
        app.setup_job = app.active = app.art_job = app.proc = app.preloading = app.comparison = None
        app.inbox = queue.Queue()
        app.workers,app.prefs = set(),{}
        app.snapshot = lambda:dict(prefs=app.prefs)
        self.enterContext(patch.object(service,'catalog',backend.Models()))
        app.manager = service.model_manager.Manager(app, service.catalog)
        self.emit = self.enterContext(patch.object(service,'emit'))
        return app

    def test_backend_requires_explicit_confirmation_and_invalidates_on_skip(self):
        app = self.desktop()
        self.setup.inspect()
        token = self.setup.preview(MODEL,[])['token']
        for confirmed in (False,None,1,'true'):
            app.handle(dict(id='1',action='setupApply',token=token,confirmed=confirmed))
            self.assertIn('error',self.emit.call_args.kwargs)
        app.handle(dict(id='2',action='setupSkip'))
        self.assertTrue(app.prefs['pcWelcome'])
        app.handle(dict(id='3',action='setupApply',token=token,confirmed=True))
        self.assertIn('error',self.emit.call_args.kwargs)
        app.handle(dict(id='4',action='setupAuto',enabled=True))
        self.assertIn('error',self.emit.call_args.kwargs)
        self.no_effects()

    def test_mesa_keeps_catalogue_stable_between_agents(self):
        app = self.desktop()
        self.setup.inspect()
        token = self.setup.preview(MODEL,[])['token']
        app.mesa_job = object()
        for action in ('refreshModels','setupInfo','setupPlan','setupApply'):
            app.handle(dict(id='1',action=action,token=token,confirmed=True,model=MODEL,extras=[]))
            self.assertIn('Mesa',self.emit.call_args.kwargs['error'])
        app.handle(dict(id='2',action='setupCancel'))
        self.assertTrue(self.setup.cancel.is_set())
        self.assertIsNone(app.setup_job)
        self.no_effects()

    def test_backend_cancel_and_pending_review(self):
        app = self.desktop()
        self.setup.inspect()
        app.handle(dict(id='1',action='setupPlan',model=MODEL,extras=[]))
        token = self.emit.call_args.kwargs['result']['setupReview']['token']
        app.handle(dict(id='2',action='setupCancel'))
        self.assertTrue(self.setup.cancel.is_set())
        app.handle(dict(id='3',action='setupApply',token=token,confirmed=True))
        self.assertIn('error',self.emit.call_args.kwargs)
        self.no_effects()

    def test_backend_disabling_autostart_survives_model_selection(self):
        self.live = '0.40.26'
        self.setup.managed = 'private'
        self.local = {MODEL:{}}
        app = self.desktop()
        app.prefs['pcLaunch'] = 'private'
        app.prefs['autoModel'] = True
        app.handle(dict(id='1',action='setupAuto',enabled=False))
        self.assertFalse(app.prefs['pcLaunch'])
        self.setup.inspect()
        token = self.setup.preview(MODEL,[])['token']
        app.handle(dict(id='2',action='setupApply',confirmed=True,token=token))
        app.setup_job[1].join(3)
        while not app.inbox.empty():
            _,event = app.inbox.get_nowait()
            app.handle(event)
        self.assertFalse(app.workers)
        self.assertFalse(app.prefs.get('pcLaunch'))
        self.assertEqual(app.prefs['model'],MODEL)
        self.assertIs(app.prefs['autoModel'],False)
        self.no_effects()


def response(*rows, status=200):
    obj = BytesIO(b''.join(r if isinstance(r,bytes) else json.dumps(r).encode()+b'\n' for r in rows))
    obj.status = status
    return obj


class Startup(unittest.TestCase):
    def test_local_only_without_changing_system_model_directory(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        exe = base / 'Ollama privado' / 'ollama'
        user = str(base / 'Modelos existentes')
        self.enterContext(patch.dict(pc.os.environ, OLLAMA_MODELS=user,
                                     OLLAMA_ORIGINS='*',OLLAMA_HOST='0.0.0.0:1234'))
        popen = self.enterContext(patch.object(pc.subprocess,'Popen'))
        for private in (True,False):
            pc._spawn(exe,base,private)
            args, kw = popen.call_args
            self.assertEqual(args,([str(exe),'serve'],))
            self.assertFalse(kw.get('shell'))
            self.assertEqual(kw['cwd'],exe.parent)
            env = kw['env']
            self.assertEqual(env['OLLAMA_HOST'],'127.0.0.1:11434')
            self.assertNotIn('OLLAMA_ORIGINS',env)
            self.assertEqual(env['OLLAMA_NO_CLOUD'],'1')
            self.assertEqual(env['OLLAMA_NOPRUNE'],'1')
            self.assertEqual(env['OLLAMA_MODELS'],str(base/'Models') if private else user)
            self.assertEqual(pc.os.environ['OLLAMA_MODELS'],user)


class LocalOllama(unittest.TestCase):
    def setUp(self):
        self.replies = []
        self.requests = []
        self.cancel = threading.Event()
        self.progress = Mock()

        def connect(host, port, timeout):
            self.assertEqual((host,port),('127.0.0.1',11434))
            conn = Mock()
            conn.request.side_effect = lambda method,path,body=b'{}',headers=None:self.requests.append(
                (method,path,json.loads(body)))
            conn.getresponse.side_effect = lambda:self.replies.pop(0)
            return conn
        self.connect = self.enterContext(patch.object(pc.http.client,'HTTPConnection',side_effect=connect))

    def test_probe_is_only_local_get(self):
        self.replies.append(response(dict(version='0.40.26')))
        self.assertEqual(pc._probe(),'0.40.26')
        self.assertEqual(self.requests,[('GET','/api/version',{})])
        for bad in (response({},status=307),response({},status=404),response(b'not JSON'),response({})):
            self.replies.append(bad)
            self.assertRaises(ValueError,pc._probe)
        self.connect.side_effect = None
        self.connect.return_value.connect.side_effect = ConnectionRefusedError()
        self.assertEqual(pc._probe(),'')
        self.connect.return_value.connect.side_effect = None
        self.connect.return_value.getresponse.side_effect = TimeoutError()
        self.assertRaises(ValueError,pc._probe)

    def pull(self, name=MODEL):
        pc._pull(name,self.cancel,self.progress)

    def test_pull_stream_counts_layers_once_and_requires_installed_model(self):
        self.replies += [
            response(dict(digest='layer1',completed=2),dict(digest='layer1',completed=3),
                     dict(digest='layer2',completed=7),dict(status='verifying sha256 digest'),dict(status='success')),
            response(dict(models=[dict(name=MODEL,size=SIZE)]))]
        self.pull()
        self.assertEqual(self.requests,[('POST','/api/pull',dict(model=MODEL,stream=True)),('GET','/api/tags',{})])
        self.assertEqual([x.args[1:] for x in self.progress.call_args_list if len(x.args)==3],
                         [(2,SIZE),(3,SIZE),(10,SIZE)])

    def test_pull_rejects_bad_stream_and_remote_or_missing_model(self):
        for bad in (response(b'not JSON'),response(dict(error='falha')),response({}),
                    response(status=302), response(b'x'*65537)):
            self.replies.append(bad)
            self.assertRaises(ValueError,self.pull)
        for models in ([],[dict(name=MODEL,size=SIZE,remote_model=MODEL)]):
            self.replies += [response(dict(status='success')),response(dict(models=models))]
            self.assertRaises(ValueError,self.pull)

    def test_pull_rejects_unauthorized_models_and_respects_cancellation(self):
        for name in ('custom','qwen3.5:cloud',MODEL+';command'):
            self.assertRaises(ValueError,self.pull,name)
        self.assertFalse(self.requests)
        self.cancel.set()
        self.assertRaisesRegex(ValueError,'cancelada',self.pull)
        self.assertFalse(self.requests)
        self.cancel.clear()
        self.replies.append(response(dict(digest='a',completed=1),dict(status='success')))
        self.progress.side_effect = lambda *_:self.cancel.set()
        self.assertRaisesRegex(ValueError,'cancelada',self.pull)
        self.assertEqual(len(self.requests),1)
