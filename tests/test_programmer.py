"""Modo Programador com projetos, histórico e instalações descartáveis."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import code_history
import engine
import files
import programmer
import service
import versions
import worktree
from test_service import Client


class Project(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.root=base/'Pomar'
        self.root.mkdir()
        self.data=base/'Dados'
        self.data.mkdir()
        self.enterContext(patch.object(files,'BACKUPS',self.data/'Backups'))
        self.code=self.root/'soma.py'
        self.old='def soma(a,b):\n    return a - b\n'
        self.code.write_text(self.old)
        self.test=self.root/'test_soma.py'
        self.test.write_text('from soma import soma\nimport unittest\nclass Teste(unittest.TestCase):\n    def test_soma(self):\n        self.assertEqual(soma(3,2),5)\n')
        self.original=self.test.read_bytes()

    def work(self):
        w=worktree.Worktree(self.root)
        self.addCleanup(w.close)
        w.load(threading.Event())
        return w

    def change(self,w):
        w.tool('read_file',dict(path='soma.py'))
        w.tool('replace_text',dict(path='soma.py',old='a - b',new='a + b'))
        w.tool('create_file',dict(path='notas.md',content='Notas do projeto'))
        w.validated=w.edits.copy()
        return w.review()

    def test_private_and_tools(self):
        (self.root/'.env').write_text('privado')
        (self.root/'login.txt').write_text('password='+'x'*24)
        (self.root/'oculto').symlink_to(self.data)
        (self.root/'atalho.py').symlink_to(self.code)
        (self.root/'build').mkdir()
        (self.root/'build/velho.py').write_text('antigo')
        w=self.work()
        self.assertEqual(set(w.source),{'soma.py','test_soma.py'})
        self.assertIn('soma.py:2',w.search('a - b'))
        for path in ('../fora.py','.env','/etc/passwd','build/x.py','oculto/novo.py','login.txt','atalho.py'):
            self.assertRaises(ValueError,w.tool,'create_file',dict(path=path,content='Olá.'))
        self.assertRaises(ValueError,w.tool,'run_command',dict(path='soma.py'))
        self.assertRaises(ValueError,w.tool,'replace_text',dict(path='soma.py',old='a - b',new='a + b'))
        w.tool('read_file',dict(path='soma.py'))
        self.assertRaises(ValueError,w.tool,'replace_text',dict(path='soma.py',old='a',new='X'))
        self.assertRaises(ValueError,w.tool,'replace_text',dict(path='soma.py',old='z',new='X'))
        stage=w.materialize()
        self.assertEqual(set(p.name for p in stage.iterdir()),set(w.source))

    def test_two_files_and_recovery(self):
        w=self.work()
        self.assertEqual([x['created'] for x in self.change(w)],[False,True])
        self.assertEqual(self.code.read_text(),self.old)
        w.apply(self.data)
        self.assertIn('a + b',self.code.read_text())
        self.assertIn('soma.py',code_history.previous(self.data))
        self.assertTrue((self.root/'notas.md').is_file())
        self.assertRaises(ValueError,w.apply,self.data)
        code_history.restore(self.data)
        self.assertFalse((self.root/'notas.md').exists())
        self.assertEqual(self.code.read_text(),self.old)
        self.assertFalse(code_history.previous(self.data))

    def test_rollback_failed_write(self):
        w=self.work()
        self.change(w)
        real=files.apply_write
        def fail(root,item):
            if item['path']=='notas.md':
                raise OSError('falha simulada')
            return real(root,item)
        with patch.object(files,'apply_write',side_effect=fail):
            self.assertRaises(OSError,w.apply,self.data)
        self.assertEqual(self.code.read_text(),self.old)
        self.assertFalse(code_history.previous(self.data))

    def test_stale_review_and_conflict_on_restore(self):
        w=self.work()
        self.change(w)
        self.test.write_text('edição de fora')
        self.assertRaises(ValueError,w.apply,self.data)
        self.assertEqual(self.code.read_text(),self.old)
        self.test.write_bytes(self.original)
        w.apply(self.data)
        self.code.write_text('alteração posterior')
        self.assertRaises(ValueError,code_history.restore,self.data)
        self.assertTrue((self.root/'notas.md').exists())
        self.assertEqual(self.code.read_text(),'alteração posterior')

    def test_reject_stale_token_and_external_tools(self):
        c=Client(self.data,test_inventory=True)
        self.addCleanup(c.close)
        pid=c.call('project',name='Ensaio',folder=str(self.root),notes='')['prefs']['project']
        req=dict(model='4',pid=pid,agent=True,programmer=True,text='/web exemplo')
        c.call('send',error=True,entry='run_command',**req)
        cid=c.call('send',**req)['cid']
        p=c.event('proposal')['proposal']
        self.assertEqual(p['kind'],'program_start')
        c.call('decide',cid=cid,token='errado',accept=True,error=True)
        c.call('decide',cid=cid,token=p['token'],accept=False)
        self.assertFalse(c.event('end')['turn']['meta'].get('written'))
        c.call('decide',cid=cid,token=p['token'],accept=True,error=True)
        self.assertIsNone(c.call('init')['loaded'])

    def test_run_existing_tests_no_ai_or_writes(self):
        c=Client(self.data,test_inventory=True)
        self.addCleanup(c.close)
        pid=c.call('project',name='Ensaio',folder=str(self.root),notes='')['prefs']['project']
        cid=c.call('send',pid=pid,model='4',programmer=True,text='/testar')['cid']
        p=c.event('proposal')['proposal']
        self.assertEqual(p['kind'],'program_start')
        c.call('decide',cid=cid,token=p['token'],accept=True)
        end=c.event('end')['turn']
        self.assertFalse(end['meta']['checks'][-1]['ok'])
        self.assertIn('AssertionError',end['meta']['checks'][-1]['output'])
        self.assertEqual(self.code.read_text(),self.old)
        self.assertIsNone(c.call('init')['loaded'])

    def test_schema_isolation(self):
        code='<function=replace_text><parameter=path>soma.py</parameter><parameter=old>abc</parameter><parameter=new></parameter></function>'
        self.assertRaises(engine.RequestError,engine.parse_call,code)
        self.assertEqual(engine.parse_call(code,True)['arguments']['new'],'')
        self.assertRaises(engine.RequestError,engine.parse_call,'<function=run_command><parameter=command>pwd</parameter></function>',True)

    def simulate(self):
        app=service.Orchard(self.data)
        self.addCleanup(app.db.close)
        self.addCleanup(app.release)
        self.enterContext(patch.object(app,'start_model'))
        self.enterContext(patch.object(app,'submit'))
        self.enterContext(patch.object(service,'emit'))
        self.enterContext(patch.object(service.catalog,'installed',return_value=True))
        pid=app.action(dict(action='project',name='Ensaio',folder=str(self.root),notes=''))['prefs']['project']
        app.begin(dict(pid=pid,model='9',text='Corrige soma.py',programmer=True))
        program=app.active['program']
        self.addCleanup(program.work.close)
        program.start()
        self.accept(program)
        self.flush(program)
        return program

    def accept(self,program,accept=True):
        p=program.active['proposal']['view']
        program.host.decide(dict(token=p['token'],accept=accept))
        return p['token']

    def flush(self,program):
        program.active['job']['thread'].join(15)
        self.assertFalse(program.active['job']['thread'].is_alive())
        while not program.host.inbox.empty():
            kind,*fields=program.host.inbox.get()
            if kind=='dev':
                program.completed(*fields)

    def test_real_test_failure_and_model_retry(self):
        prog=self.simulate()
        def tool(name,**args):
            prog.tool(dict(name=name,arguments=args))
        tool('define_spec',goal='Corrigir a soma',criteria='soma(3,2) devolve 5',verification='Executar test_soma.py')
        tool('read_file',path='soma.py')
        tool('replace_text',path='soma.py',old='a - b',new='a * b')
        tool('finish_changes',summary='Primeira tentativa',review='Revi a expressão. Falta validar o exemplo.')
        self.flush(prog)
        self.assertIn('AssertionError',prog.active['messages'][-1]['content'])
        self.assertNotIn('proposal',prog.active)
        self.assertEqual(prog.work.repairs,1)
        tool('finish_changes',summary='Repetição',review='Sem correção.')
        self.assertNotIn('job',prog.active)
        self.assertNotIn('proposal',prog.active)
        tool('replace_text',path='soma.py',old='a * b',new='a + b')
        tool('finish_changes',summary='Correção',review='A soma usa +, com os testes originais intactos.')
        self.flush(prog)
        self.assertEqual(prog.active['proposal']['name'],'program_changes')
        self.assertEqual(prog.active['proposal']['view']['spec']['criteria'],'soma(3,2) devolve 5')
        self.assertEqual(prog.active['records']['overview'],'Correção')
        self.assertIn('testes originais',prog.active['records']['review'])
        self.assertTrue(all(c['ok'] for c in prog.active['records']['checks']))
        self.assertEqual(self.code.read_text(),self.old)
        self.accept(prog,False)
        self.assertEqual(self.code.read_text(),self.old)
        self.assertIsNone(prog.active)

    def test_repair_limit(self):
        prog=self.simulate()
        self.change(prog.work)
        with patch.object(programmer,'_validate',return_value=[dict(name='Teste',ok=False,output='falha')]):
            for i in range(3):
                self.assertIsNotNone(prog.active)
                prog.validate()
                self.flush(prog)
        self.assertIsNone(prog.active)
        self.assertEqual(prog.work.repairs,2)
        self.assertEqual(self.code.read_text(),self.old)

    def test_install_has_own_permission(self):
        prog=self.simulate()
        self.change(prog.work)
        prog.work.orchard=True
        prog.work.app_digest='ensaio'
        prog.propose('program_changes')
        with patch.object(versions,'install') as install:
            first=self.accept(prog)
            self.assertEqual(prog.active['proposal']['name'],'program_install')
            self.assertRaises(ValueError,prog.host.decide,dict(accept=True,token=first))
            self.accept(prog,False)
            install.assert_not_called()
        self.assertIn('a + b',self.code.read_text())
        self.assertTrue(code_history.previous(self.data))

    @unittest.skipUnless(os.getenv('ORCHARD_PROGRAMMER_MODEL'),'Ensaio local com o modelo')
    def test_local_model(self):
        c=Client(self.data)
        self.addCleanup(c.close)
        pid=c.call('project',name='Pomar',folder=str(self.root),notes='')['prefs']['project']
        cid=c.call('send',model=os.getenv('ORCHARD_PROGRAMMER_MODEL'),pid=pid,programmer=True,
                   text='Corrige a soma em soma.py e cria notas.md com o texto «Somar». Mantém os testes inalterados.')['cid']
        for name in ('program_start','program_changes'):
            event=c.receive('event',('proposal','end'),480)
            self.assertEqual(event.get('proposal',{}).get('kind'),name,event)
            p=event['proposal']
            if name=='program_changes':
                self.assertEqual(set(x['path'] for x in p['files']),{'soma.py','notas.md'})
                self.assertTrue(all(x['ok'] for x in p['checks']))
                self.assertTrue(p['spec']['criteria'] and p['spec']['verification'] and p['review'])
            c.call('decide',cid=cid,token=p['token'],accept=True)
        self.assertTrue(c.event('end')['turn']['meta']['written'])
        c.call('restoreCode')
        self.assertEqual(self.code.read_text(),self.old)
        self.assertFalse((self.root/'notas.md').exists())
