"""Integração do gestor com a fila, preferências e motor híbrido, sem rede."""
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import model_manager
import orchard_ollama
import performance
import programmer
import service


class Models(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.key='ollama:gemma3:1b'
        self.items={'gemma3:1b':dict(label='Gemma 3',size=806000000,digest='b'*64,
                                    detail='local',capabilities=['completion'])}
        self.mlx=SimpleNamespace(PATHS={'4':self.home},EXTRA=self.home/'Models',
                                CATALOG={'4':dict(label='Qwen 4B',detail='MLX')},
                                installed=lambda m:m=='4', refresh_mlx=lambda:None)
        self.catalog=model_manager.MacCatalog(self.mlx)
        self.enterContext(patch.object(service,'catalog',self.catalog))
        self.emit=self.enterContext(patch.object(service,'emit'))
        self.tags=self.enterContext(patch.object(orchard_ollama.client,'discover',return_value=self.items))
        self.stream=self.enterContext(patch.object(orchard_ollama.client,'stream'))
        self.inv=self.enterContext(patch.object(orchard_ollama,'inventory',return_value=self.items))
        self.plan=self.enterContext(patch.object(orchard_ollama,'review',
                                    return_value=dict(op='pull',name='a:latest',detail='A')))
        self.execute=self.enterContext(patch.object(orchard_ollama,'execute',return_value='OK'))
        self.app=service.Orchard(self.home)
        self.addCleanup(self.close)

    def close(self):
        self.app.release()
        self.app.suspend_extensions()
        self.app.scheduler.close()
        self.app.db.close()

    def request(self,action,*,fail=False,**args):
        self.emit.reset_mock()
        self.app.handle(dict(action=action,id='r',**args))
        while self.app.manager.job:
            op,*rest=self.app.inbox.get(timeout=4)
            self.assertEqual(op,'managerComplete')
            self.app.manager.complete(*rest,self.emit)
        row=self.emit.call_args.kwargs
        self.assertIn('error' if fail else 'result',row)
        self.assertNotIn('r',self.app.workers)
        return row.get('result')

    def test_inventory_and_choice(self):
        self.tags.assert_not_called()
        result=self.request('managerList')
        self.assertEqual(result['state']['models'],['4',self.key])
        self.assertEqual(result['state']['autoCandidates'],['4'])
        self.assertEqual(result['state']['catalog'][self.key]['name'],'gemma3:1b')
        self.assertEqual(result['state']['catalog']['4']['engine'],'MLX')
        self.assertNotIn(self.key,self.catalog.PATHS)
        self.assertEqual(self.request('modelResources')['sizes'][self.key],769)
        self.assertTrue(result['online'])
        self.request('prefs',prefs=dict(model='gemma3:1b'),fail=True)
        self.request('prefs',prefs=dict(model=self.key))
        self.inv.side_effect=ValueError('desligado')
        result=self.request('managerList')
        self.assertFalse(result['online'])
        self.assertEqual(result['state']['models'],['4'])
        self.inv.side_effect=None
        self.assertEqual(self.request('managerList')['state']['prefs']['model'],self.key)
        self.close()
        self.app=service.Orchard(self.home)
        self.assertEqual(self.inv.call_count,4)
        self.assertEqual(self.app.snapshot()['prefs']['model'],self.key)

    def test_flags(self):
        self.request('managerList')
        f=dict(model=self.key,flag='favorite',value=True)
        self.assertEqual(self.request('managerFlag',**f)['favorites'],[self.key])
        self.assertEqual(self.request('managerFlag',**f)['favorites'],[self.key])
        self.request('managerFlag',model='4',flag='hidden',value=True,fail=True)
        self.request('managerFlag',model='unlisted',flag='favorite',value=True,fail=True)
        self.request('managerFlag',model=self.key,flag='favorite',value=1,fail=True)
        hidden=self.request('managerFlag',model=self.key,flag='hidden',value=True)
        self.assertEqual(hidden['hidden'],[self.key])
        self.assertFalse(hidden['favorites'])
        self.assertIn(self.key,hidden['state']['models'])
        self.request('prefs',prefs=dict(model=self.key))
        self.assertFalse(self.app.snapshot()['modelManager']['hidden'])
        self.close()
        self.app=service.Orchard(self.home)
        self.assertFalse(self.app.snapshot()['modelManager']['hidden'])

    def test_consent(self):
        def review():
            return self.request('managerReview',op='pull',name='a')['token']
        for field in [None,False,1,'true']:
            self.request('managerApply',token=review(),confirmed=field,fail=True)
        self.request('managerApply',token='inventado',confirmed=True,fail=True)
        token=review()
        self.request('managerCancel')
        self.request('managerApply',token=token,confirmed=True,fail=True)
        token=review()
        with patch.object(model_manager.time,'monotonic',return_value=10**14):
            self.request('managerApply',token=token,confirmed=True,fail=True)
        token=review()
        self.request('init',newWindow=True)
        self.request('managerApply',token=token,confirmed=True,fail=True)
        self.execute.assert_not_called()
        token=review()
        self.request('managerApply',token=token,confirmed=True,name='outro',op='delete')
        self.assertEqual(self.execute.call_args.args[0],self.plan.return_value)
        self.request('managerApply',token=token,confirmed=True,fail=True)
        self.execute.assert_called_once()

    def test_busy_and_hidden(self):
        self.app.window_visible=False
        self.request('managerReview',op='delete',name='a',fail=True)
        self.app.window_visible=True
        self.app.active={'model':'4'}
        self.request('managerReview',op='delete',name='a',fail=True)
        self.app.active=None
        self.plan.assert_not_called()
        self.execute.assert_not_called()

    def test_cancel_and_stale_results(self):
        self.app.handle(dict(id='r',action='managerList'))
        job=self.app.manager.job
        self.assertIn('r',self.app.workers)
        self.app.handle(dict(id='cancel',action='managerCancel'))
        self.assertTrue(job[1].is_set())
        op,*args=self.app.inbox.get(timeout=4)
        self.assertEqual(op,'managerComplete')
        self.app.manager.complete(*args,self.emit)
        self.assertNotIn(self.key,self.catalog.available())
        self.assertNotIn('r',self.app.workers)
        self.assertIn('error',self.emit.call_args.kwargs)

    def test_mac_stream_and_benchmark(self):
        self.request('managerList')
        self.app.active={'model':self.key}
        with patch.object(self.app,'submit') as submit:
            self.app.start_model(self.key)
            submit.assert_called_once()
        self.stream.side_effect=lambda name,req,emit,stop:emit(dict(type='text',text='Olá'))
        self.app.request_engine(dict(id='test',messages=[]))
        event,proc,msg=self.app.inbox.get(timeout=4)
        self.assertEqual((event,msg['text'],msg['id']),('engine','Olá','test'))
        self.assertEqual(self.stream.call_args.args[0],'gemma3:1b')
        self.assertTrue(self.stream.call_args.args[1]['desktopMode'])
        self.assertIsInstance(proc,threading.Event)
        self.app.release()
        self.assertTrue(proc.is_set())
        job=performance.Comparison('t',['4',self.key],self.catalog,self.app.inbox)
        with patch.object(performance.benchmark_local,'measure',return_value={'tps':20}) as measure:
            job.thread.start()
            job.thread.join(4)
            self.assertFalse(job.thread.is_alive())
            self.assertEqual([(c.args[0],c.kwargs['desktop']) for c in measure.call_args_list],
                             [('4',False),('gemma3:1b',True)])
            self.app.inbox.get(timeout=3)
            self.app.inbox.get(timeout=3)
            _,_,done,errors=self.app.inbox.get(timeout=3)
            self.assertEqual(errors,{})
            self.assertEqual(set(done),{'4',self.key})

    def test_mac_ollama_uses_preview_and_releases_memory(self):
        self.request('managerList')
        db=self.app.db
        db.execute("INSERT INTO chats VALUES ('cc','personal','Conversa',10)")
        db.execute("INSERT INTO turns VALUES ('mm','cc','user','Foto','{}')")
        db.execute("INSERT INTO docs VALUES ('doc','mm','foto.jpg','OCR')")
        db.execute("INSERT INTO pictures VALUES ('doc',?,?,32,32)",(b'jpeg',b'pixels'))
        self.request('send',pid='personal',cid='cc',model=self.key,text='Que imagem é esta?')
        self.assertEqual(self.app.active['pictures'],['anBlZw=='])
        self.app.proc=threading.Event()
        self.app.model=self.key
        self.app.ready=True
        self.app.finish('Resposta')
        self.assertIsNone(self.app.snapshot()['loaded'])

    def test_exact_package_resources(self):
        source=self.home/'copiar'
        app=self.home/'app'
        items={'Info.plist':'Info.plist','service.py':'Resources/service.py',
               'desktop/ollama_local.py':'Resources/ollama_local.py',
               'LICENSE.txt':'Resources/ui/Orchard-AI-LICENSE.txt'}
        for origin,dest in items.items():
            for f in (source/origin,app/'Contents'/dest):
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_text(origin)
        programmer._verify_resources(app,source,set(items))
        for origin in ('desktop/ollama_local.py','LICENSE.txt'):
            file=app/'Contents'/items[origin]
            file.write_text('substituído')
            self.assertRaises(ValueError,programmer._verify_resources,app,source,set(items))
            file.write_text(origin)
        self.assertRaises(ValueError,programmer._verify_resources,app,source,set(items)|{'ollama_local.py'})
        (app/'Contents/Resources/extra.py').write_text('extra')
        self.assertRaises(ValueError,programmer._verify_resources,app,source,set(items))
