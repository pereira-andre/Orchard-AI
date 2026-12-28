"""Contrato entre a janela e a fila do serviço, sem arrancar um motor real."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

import performance
import service


class ModelService(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = base
        self.catalog = SimpleNamespace(
            CATALOG={k:dict(size=n*2**20, digest=k) for k,n in [('qwen3.5:2b',2000),('qwen3.5:9b',6300)]},
            capabilities=Mock(return_value={'completion','vision','tools','thinking'}),direct_offline=True)
        self.catalog.available = lambda:list(self.catalog.CATALOG)
        self.catalog.installed = lambda m:m in self.catalog.CATALOG
        self.enterContext(patch.object(service,'catalog',self.catalog))
        self.emit = self.enterContext(patch.object(service,'emit'))
        self.app = service.Orchard(base)
        self.addCleanup(self.close)
        self.small, self.large = self.catalog.available()
        self.app.snapshot()
        self.data = dict(tps=21.4, firstMs=300, durationMs=2400, memoryMiB=2456,
                         memoryKind='ollama', tokens=48)

    def close(self):
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def action(self, op, **args):
        with self.app.db:
            return self.app.action(dict(action=op, **args))

    def test_choice_per_request_and_manual_override(self):
        self.assertIs(self.app.prefs['autoModel'], False)
        self.action('prefs', prefs=dict(autoModel=True, idleMinutes=10))
        with patch.object(service.model_choice,'resources',
                          return_value=dict(ramMiB=16384, availableMiB=12000)):
            one = self.action('send',pid='personal',text='Analisa em detalhe',model=self.small)
            self.assertEqual(one['model'], self.large)
            self.assertEqual(one['state']['prefs']['model'], self.small)
            self.app.finish(text='OK')
            two = self.action('send',cid=one['cid'],pid='personal',text='Bom dia!',model=self.small)
            self.assertEqual(two['model'],self.small)
            self.app.finish(text='Olá')
            turns = self.app.turns(one['cid'])
            self.assertEqual(turns[1]['meta']['model'],self.large)
            self.assertEqual(turns[1]['meta']['selection'],one['selection'])
            self.assertTrue(turns[3]['meta']['selection'])
        self.close()
        self.app = service.Orchard(self.base)
        self.assertIs(self.app.prefs['autoModel'],True)
        self.assertEqual(self.app.prefs['idleMinutes'],10)
        self.action('prefs', prefs=dict(model=self.large))
        self.assertIs(self.app.prefs['autoModel'],False)
        with patch.object(service.model_choice,'choose',side_effect=AssertionError):
            three = self.action('send',pid='personal',text='Bom dia!',model=self.large)
            self.assertEqual(three['model'],self.large)
            self.assertFalse(three['selection'])
            self.app.finish(text='Bom dia!')

    def test_validation_and_no_history_on_failure(self):
        for prefs in (dict(autoModel=1),dict(idleMinutes=True),dict(idleMinutes=0),dict(idleMinutes='5')):
            self.assertRaises(ValueError,self.action,'prefs',prefs=prefs)
        self.action('prefs',prefs=dict(autoModel=True))
        self.catalog.capabilities.side_effect = ValueError('Indisponível')
        self.assertRaises(ValueError,self.action,'send',pid='personal',text='Olá',model=self.small)
        self.assertFalse(self.app.snapshot()['chats'])
        self.assertIsNone(self.app.active)
        self.assertFalse(self.app.pending)

    def test_validation_before_unload(self):
        with patch.object(self.app,'release') as unload:
            for names in [[],None,[{}],[self.small]*2,['remoto:cloud'],list(range(9))]:
                self.app.handle(dict(id=1,action='benchmark',models=names))
                self.assertIn('error',self.emit.call_args.kwargs)
            unload.assert_not_called()
        self.assertIsNone(self.app.comparison)

    def test_sequential_cancel_preserves_completed_results(self):
        def measure(name,stop,*,desktop):
            self.assertTrue(desktop)
            if name==self.large:
                self.app.inbox.put(('request',dict(id=2,action='cancelBenchmark')))
                self.assertTrue(stop.wait(4))
                raise ValueError('Cancelado')
            return self.data
        self.app.handle(dict(id=0,action='prefs',prefs={'model':self.large}))
        rows=[]
        def receive(**event):
            rows.append(event)
            if event.get('id')==1:
                self.app.inbox.put(('quit',))
        self.emit.side_effect=receive
        with patch.object(performance.benchmark_local,'measure',side_effect=measure) as test:
            self.app.handle(dict(id=1,action='benchmark',models=[self.small,self.large]))
            self.app.handle(dict(id=3,action='benchmark',models=[self.small]))
            self.app.handle(dict(id=4,action='send',pid='personal',text='Olá',model=self.large))
            self.app.handle(dict(id=5,action='clearBenchmarks'))
            self.app.handle(dict(id=6,action='vaultEnable',confirmed=True,newPassword='Temporária 123!'))
            self.app.handle(dict(id=7,action='createImage'))
            self.assertTrue(all('error' in row for row in rows))
            self.assertEqual([r['id'] for r in rows],[3,4,5,6,7])
            self.app.process_inbox()
            self.assertEqual(test.call_count,2)
        self.assertEqual([r['index'] for r in rows if r.get('event')=='benchmarkProgress'],[1,2])
        result=rows[-1]['result']
        self.assertTrue(result['cancelled'])
        self.assertFalse(result['errors'])
        self.app=service.Orchard(self.base)
        state=self.app.snapshot()
        self.assertEqual(state['performance'],result['performance'])
        self.assertEqual(list(state['performance']),[self.small])
        self.assertEqual(state['prefs']['model'],self.large)
        self.assertFalse(state['chats'])
        self.catalog.CATALOG[self.small]['digest']='outro'
        self.assertFalse(self.app.snapshot()['performance'])
        self.action('clearBenchmarks')
        self.assertFalse(self.app.rows('SELECT * FROM model_tests'))

    def test_failures_are_independent(self):
        job=performance.Comparison('job',[self.small,self.large],self.catalog,self.app.inbox)
        with patch.object(performance.benchmark_local,'measure',side_effect=[ValueError('Indisponível'),self.data]):
            job.thread.start()
            job.thread.join(3)
        self.assertFalse(job.thread.is_alive())
        task=self.app.inbox.get_nowait()
        while task[0]=='testProgress':
            task=self.app.inbox.get_nowait()
        result=job.save(self.app.db,self.catalog,*task[2:])
        self.assertEqual(list(result['performance']),[self.large])
        self.assertEqual(result['errors'],{self.small:'Indisponível'})
        self.assertFalse(result['cancelled'])

    def test_idle_while_events_queued(self):
        self.action('prefs',prefs={'idleMinutes':10})
        self.app.proc=object()
        self.app.last=service.time.monotonic()-601
        self.app.inbox.put(('quit',))
        with patch.object(self.app,'release'):
            self.app.process_inbox()
        self.emit.assert_called_once_with(event='idle')

    def test_replaced_weights_during_comparison(self):
        self.catalog.inventory=lambda:{self.small:dict(digest='novo')}
        job=performance.Comparison('job',[self.small],self.catalog,self.app.inbox)
        with patch.object(performance.benchmark_local,'measure',return_value=self.data):
            job.thread.start()
            job.thread.join(3)
        self.assertFalse(job.thread.is_alive())
        self.assertEqual(self.app.inbox.get_nowait()[0],'testProgress')
        task=self.app.inbox.get_nowait()
        result=job.save(self.app.db,self.catalog,*task[2:])
        self.assertFalse(result['performance'])
        self.assertIn(self.small,result['errors'])

    def test_incremental_history_and_retry_mode(self):
        self.app.db.execute("UPDATE projects SET folder=? WHERE id='personal'",(str(self.base),))
        req=dict(pid='personal',model=self.small,agent=True,text='Consulta o projeto')
        with patch.object(self.app,'turns',wraps=self.app.turns) as read:
            first=self.action('send',knownCount=0,**req)
            self.assertEqual(read.call_count,1)
        cid=first['cid']
        self.assertNotIn('turns',first)
        self.app.finish('Texto original')
        original=self.app.turns(cid)
        self.assertEqual(original[0],first['appendTurn'])
        retry=dict(req,cid=cid,retry=True,knownCount=0,retryId=original[-1]['id'])
        for bad in [dict(agent=False),dict(programmer=True),dict(retryId='obsoleto')]:
            self.assertRaises(ValueError,self.action,'send',**(retry|bad))
            self.assertEqual(self.app.turns(cid),original)
        with patch.object(self.app,'turns',wraps=self.app.turns) as read:
            again=self.action('send',**retry)
            self.assertEqual(read.call_count,1)
        self.assertEqual(again['appendTurn'],original[0])
        self.assertTrue(self.app.active['agent'])
        self.app.finish('Resposta revista')
        full=self.action('send',**req,cid=cid,knownCount=2,knownLast='desatualizado')
        self.assertEqual(len(full['turns']),3)
        self.assertEqual(full['turns'][1]['text'],'Resposta revista')
        self.app.finish('OK')

    def test_preload_consent_resources_and_cancellation(self):
        self.assertIs(self.app.prefs['preloadModel'],False)
        self.assertRaises(ValueError,self.action,'prefs',prefs=dict(preloadModel=1))
        with patch.object(self.app,'start_model') as start:
            self.assertIs(self.action('preload'),False)
            self.action('prefs',prefs=dict(preloadModel=True))
            self.app.window_visible=False
            self.assertIs(self.action('preload'),False)
            self.app.window_visible=True
            self.app.setup_job=object()
            self.assertIs(self.action('preload'),False)
            self.app.setup_job=None
            with patch.object(service.model_choice,'resources',return_value=dict(
                    sizes={self.small:2000},ramMiB=8192,availableMiB=800)):
                self.assertIs(self.action('preload'),False)
            start.assert_not_called()
        self.assertEqual(self.app.snapshot()['chats'],[])

    def simulate_preload(self):
        self.action('prefs',prefs=dict(preloadModel=True,model=self.small))
        proc=Mock()
        proc.poll.return_value=None
        self.catalog.CATALOG[self.small]['label']='Modelo de teste'
        with patch.object(service.model_choice,'resources',return_value=dict(
                sizes={self.small:2000},ramMiB=8192,availableMiB=6144)), \
                patch.object(service.subprocess,'Popen',return_value=proc) as start, \
                patch.object(service.threading,'Thread'):
            self.assertTrue(self.action('preload'))
            self.assertTrue(self.action('preload'))
            start.assert_called_once()
        self.assertIs(proc,self.app.proc)
        self.assertEqual(self.app.snapshot()['preparation'],dict(state='loading',model=self.small))
        self.assertFalse(self.app.ready)
        return proc

    def test_preload_release_ignores_late_ready(self):
        proc=self.simulate_preload()
        self.action('unload')
        proc.terminate.assert_called_once()
        self.app.engine(proc,dict(type='ready'))
        self.assertIsNone(self.app.proc)
        self.assertIsNone(self.app.snapshot()['loaded'])
        self.assertIsNone(self.app.active)

    def test_preload_without_conversation_and_switch(self):
        proc=self.simulate_preload()
        with patch.object(self.app,'submit') as submit:
            self.app.engine(proc,dict(type='ready'))
            self.assertEqual(self.app.snapshot()['loaded'],self.small)
            self.assertEqual(self.app.snapshot()['chats'],[])
            submit.assert_not_called()
            self.action('prefs',prefs=dict(model=self.large))
            self.assertIsNone(self.app.proc)
            proc.terminate.assert_called_once()

    def test_preload_ready_during_permission_never_submits(self):
        proc=self.simulate_preload()
        self.app.active={'cid':'test','proposal':{'kind':'program_start'}}
        with patch.object(self.app,'submit') as submit:
            self.app.engine(proc,dict(type='ready'))
            submit.assert_not_called()
        self.app.active=None
        self.action('unload')

    def test_preload_single_submission_and_recovery(self):
        proc=self.simulate_preload()
        self.action('send',pid='personal',text='Olá',model=self.small)
        with patch.object(self.app,'submit') as submit:
            self.app.start_model(self.small)
            submit.assert_not_called()
            self.app.engine(proc,dict(type='ready'))
            self.app.engine(proc,dict(type='ready'))
            submit.assert_called_once()
        self.app.finish('Olá')
        self.action('unload')
        proc=self.simulate_preload()
        self.app.engine(proc,dict(type='error',error='Sem memória'))
        self.assertIsNone(self.app.proc)
        self.assertFalse(self.app.ready)
        self.assertEqual(len(self.app.snapshot()['chats']),1)
