"""Confirmação por proposta e persistência de resultados no processo real."""
import os
import tempfile
import unittest
from pathlib import Path
from test_service import Client

class Actions(unittest.TestCase):
    def setUp(self):
        env=tempfile.TemporaryDirectory()
        self.addCleanup(env.cleanup)
        base=Path(env.name).resolve()
        self.root=base/'Pomar'
        self.root.mkdir()
        (self.root/'um.zip').write_text('zip de ensaio')
        self.c=Client(base/'Dados')
        self.addCleanup(self.c.close)
        self.pid=self.c.call('project',name='Pomar',notes='',folder=str(self.root))['prefs']['project']

    def propose(self,text,kind,**extra):
        r=self.c.call('send',pid=self.pid,model=os.getenv('ORCHARD_TEST_MODEL','4'),text=text,**extra)
        self.cid=r['cid']
        item=self.c.event('proposal','end')
        self.assertIn('proposal',item,item)
        self.p=item['proposal']
        self.assertEqual(self.p['kind'],kind,self.p)
        return self.p

    def decide(self,accept,**extra):
        self.c.call('decide',cid=self.cid,token=self.p['token'],accept=accept,**extra)
        return self.c.event('end')['turn']

    def test_invalid_queries_not_saved(self):
        for entry in ['web_search','run_command']:
            self.c.call('send',error=True,pid=self.pid,model='4',entry=entry,text='password='+'exemplo123456')
        self.assertFalse(self.c.call('init')['chats'])

    def test_reloaded_window(self):
        p=self.propose('/terminal echo texto > proposta.txt','run_command')
        self.c.call('init',newWindow=True)
        self.assertTrue(self.c.event('end')['turn']['meta']['stopped'])
        self.c.call('decide',error=True,cid=self.cid,accept=True,token=p['token'])
        self.assertFalse((self.root/'proposta.txt').exists())
        self.propose('/web Torre de Belém','web_search')
        self.decide(False)

    def test_denial_and_expiry(self):
        out=self.root/'marcador.txt'
        p=self.propose('echo 3 > marcador.txt','run_command',entry='run_command')
        self.assertFalse(out.exists())
        self.c.call('decide',error=True,cid=self.cid,accept=True,token='errado')
        self.c.call('decide',error=True,cid=self.cid,accept=True)
        self.assertIn('recusado',self.decide(False)['text'])
        self.c.call('decide',error=True,cid=self.cid,accept=True,token=p['token'])
        self.assertFalse(out.exists())
        self.propose('pesquisa na internet Torre de Belém','web_search')
        self.assertNotIn('sources',self.decide(False)['meta'])
        self.propose('apaga este ficheiro sff “um.zip"','trash_file',agent=True)
        self.decide(False)
        self.assertTrue((self.root/'um.zip').exists())

    def test_file_changes(self):
        for command in ['/pasta Exemplo','/copiar um.zip -> Exemplo/dois.zip','/mover Exemplo/dois.zip -> Exemplo/nome.zip']:
            self.propose(command,'manage_file')
            self.assertTrue(self.decide(True)['meta']['written'])
        self.assertEqual((self.root/'Exemplo/nome.zip').read_text(),'zip de ensaio')
        self.assertTrue((self.root/'um.zip').exists())

    def test_command(self):
        self.propose('/terminal printf "António"','run_command')
        turn=self.decide(True,command='echo Outro')
        self.assertEqual(turn['meta']['terminal']['output'],'António')
        self.assertEqual(turn['meta']['terminal']['code'],0)
        self.assertEqual(self.c.call('turns',cid=self.cid)[-1],turn)
        self.c.call('send',pid=self.pid,cid=self.cid,model='4',text='',retry=True,error=True)

    def test_stop(self):
        self.propose('/cmd echo ola && sleep 45','run_command')
        self.c.call('decide',cid=self.cid,accept=True,token=self.p['token'])
        self.c.event('output')
        self.c.call('stop',cid=self.cid)
        t=self.c.event('end')['turn']
        self.assertTrue(t['meta']['terminal']['cancelled'])
        self.assertTrue(t['meta']['stopped'])

    @unittest.skipUnless(os.getenv('ORCHARD_LIVE')=='1','Ensaio com Internet e modelo')
    def test_web(self):
        self.propose('/web Torre de Belém','web_search')
        t=self.decide(True)
        self.assertNotIn('error',t['meta'],t)
        self.assertGreater(len(t['meta']['sources']),0)
        self.assertIn('Belém',t['text'])
        print('Resposta da pesquisa',t['text'][:250])

    @unittest.skipUnless(os.getenv('ORCHARD_TEST_MODEL'),'Ensaio local com modelo')
    def test_agent(self):
        p=self.propose('Executa no terminal o comando pwd e explica o resultado.','run_command',agent=True)
        self.assertEqual(p['command'],'pwd')
        t=self.decide(True)
        self.assertEqual(t['meta']['terminal']['output'].strip(),str(self.root))
        self.assertTrue(t['text'])
        print('Resposta do Agente',t['text'][:150])

