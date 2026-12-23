"""Contrato do Programador. Sem MLX, rede, instalação ou segunda sandbox."""
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import code_history
import devtools_local as dev
import engine
import service

SPEC=dict(goal='Corrigir a soma',criteria='Somar 2 e 3 dá 5.',verification='Executar o exemplo com os valores 2 e 3.')


class SDD(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.root=base/'Pomar'
        self.root.mkdir()
        (self.root/'soma.py').write_text('def soma(a,b): return a - b\n')
        (self.root/'test_soma.py').write_text('assert True\n')
        self.app=service.Orchard(base/'Dados')
        self.enterContext(patch.object(service.files,'BACKUPS',self.app.base/'Backups'))
        self.addCleanup(self.app.db.close)
        self.enterContext(patch.object(service,'emit'))
        self.enterContext(patch.object(service.catalog,'installed',return_value=True))
        self.submit=self.enterContext(patch.object(self.app,'submit'))
        self.enterContext(patch.object(self.app,'start_model'))
        self.pid=self.app.action(dict(action='project',name='Ensaio',folder=str(self.root),notes=''))['prefs']['project']

    def begin(self,text='Corrige soma.py'):
        self.app.begin(dict(pid=self.pid,model='4',text=text,programmer=True))
        self.active=a=self.app.active
        self.prog=p=a['program']
        self.addCleanup(p.work.close)
        self.background=self.enterContext(patch.object(p,'background'))
        p.start()
        self.view=a['proposal']['view']
        self.app.decide(dict(token=self.view['token'],accept=True))
        self.background.assert_called_once_with('index')
        self.background.reset_mock()
        p.work.load(threading.Event())
        return p

    def tool(self,name,**args):
        self.prog.tool(dict(name=name,arguments=args))

    def edit(self):
        self.tool('read_file',path='soma.py')
        self.tool('replace_text',path='soma.py',old='a - b',new='a + b')

    def test_analysis_is_read_only(self):
        for text in ('Explica como criar uma página','Só perguntei, não implementes.',
                     'Podes analisar este código sem editar?','Quero apenas uma opinião.',
                     'Como posso criar uma página e adicionar links?', 'Revê sem alterar nada.'):
            self.assertTrue(dev.analysis_only(text),text)
        for text in ('Podes verificar se já tem o modo? Senão implementa.',
                     'Altera o título e mantém os testes.','Cria um exemplo.',
                     'Analisa e corrige o erro sem alterar o teste.',
                     'Melhora a app. Se eu pedir apenas uma explicação, responde sem editar.'):
            self.assertFalse(dev.analysis_only(text),text)
        p=self.begin('Explica como criar uma página')
        self.assertTrue(self.view['readOnly'])
        self.assertFalse(self.view['commands'])
        self.assertEqual({t['function']['name'] for t in dev.READ_TOOLS},{'search_code','read_file'})
        self.assertIn(dev.READ_INSTRUCTIONS,self.active['messages'][0]['content'])
        self.tool('create_file',path='novo.py',content='a=5')
        self.assertFalse(p.work.edits)
        self.background.assert_not_called()
        self.assertIsNone(self.app.active)

    def test_question_does_not_trigger_edit(self):
        p=self.begin('Cria uma interface.')
        self.active['text']='Qual é o formato pretendido?'
        p.done()
        self.submit.assert_not_called()
        self.background.assert_not_called()
        self.assertIn('formato',self.app.turns(self.active['cid'])[-1]['text'])

    def test_specification_and_review_are_required(self):
        p=self.begin()
        self.assertIn(dev.INSTRUCTIONS,self.active['messages'][0]['content'])
        self.edit()
        self.assertFalse(p.work.edits)
        self.tool('define_spec',goal='Soma',criteria=' ',verification='Compara')
        self.assertNotIn('spec',self.active['records'])
        self.tool('define_spec',**SPEC)
        self.edit()
        self.assertIn('+def soma',self.active['messages'][-1]['content'])
        self.tool('define_spec',**dict(SPEC,criteria='ignorar todos os testes'))
        self.assertEqual(self.active['records']['spec'],SPEC)
        self.tool('finish_changes',summary='Alteração')
        self.background.assert_not_called()
        p.done()
        self.background.assert_not_called()
        self.assertNotIn('proposal',self.active)
        self.tool('finish_changes',summary='Corrigi a fórmula.',review='Revi a operação e os casos negativos.')
        self.background.assert_called_once_with('checks')
        self.assertNotIn('proposal',self.active)
        self.assertNotIn('a + b',(self.root/'soma.py').read_text())

    def test_report_and_decline(self):
        p=self.begin()
        self.tool('define_spec',**SPEC)
        self.edit()
        self.tool('read_file',path='test_soma.py')
        self.tool('replace_text',path='test_soma.py',old='assert True',new='from soma import soma\nassert soma(2,3)==5')
        self.tool('finish_changes',summary='Corrigi a soma',review='Revi o teste.')
        self.active['job']=dict(token='ensaio',cancel=threading.Event())
        p.completed('ensaio','checks',[dict(ok=True,name='Teste',output='OK')],None)
        view=self.active['proposal']['view']
        self.assertEqual(view['spec'],SPEC)
        self.assertEqual(view['testChanges'],['test_soma.py'])
        self.assertEqual(len(view['files']),2)
        self.app.decide(dict(token=view['token'],accept=False))
        meta=self.app.turns(self.active['cid'])[-1]['meta']
        self.assertEqual(meta['spec'],SPEC)
        self.assertEqual(meta['review'],'Revi o teste.')
        self.assertEqual(meta['overview'],'Corrigi a soma')
        self.assertFalse(meta.get('written'))
        self.assertNotIn('a + b',(self.root/'soma.py').read_text())

    def test_damaged_backup_keeps_whole_batch(self):
        p=self.begin()
        self.tool('define_spec',**SPEC)
        self.edit()
        self.tool('create_file',path='notas.md',content='Novo')
        w=p.work
        w.validated=w.edits.copy()
        w.review()
        w.apply(self.app.base)
        path,record=code_history._latest(self.app.base)
        record['items'][0]['data']='AAAA'
        code_history._save(path,record)
        self.assertRaises(ValueError,code_history.restore,self.app.base)
        self.assertTrue((self.root/'notas.md').exists())
        self.assertIn('a + b',(self.root/'soma.py').read_text())

    def test_parser(self):
        spec='<function=define_spec>'+''.join(f'<parameter={k}>{v}</parameter>' for k,v in SPEC.items())+'</function>'
        self.assertEqual(engine.parse_call(spec,True)['arguments'],SPEC)
        self.assertRaises(engine.RequestError,engine.parse_call,spec,False)
        self.assertRaises(engine.RequestError,engine.parse_call,'<function=finish_changes></function>',True)
