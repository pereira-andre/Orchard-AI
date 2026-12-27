"""HTTPS real, certificado efémero e perfis sintéticos, só em 127.0.0.1.

O cliente corre numa tarefa separada. A fila do serviço e o SQLite continuam
a ser tratados pela thread que criou o perfil. Nunca se inicia um modelo real.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPSConnection
import json
from pathlib import Path
import queue
import ssl
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import orchard_remote as remote
import service


IP = '127.0.0.1'


class Phone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        cls.tls = remote.tls(base, 'local', IP, base)
        cls.client = ssl.create_default_context(cafile=str(base/'cert.pem'))

    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.pool = self.enterContext(ThreadPoolExecutor(max_workers=1))
        self.enterContext(patch.object(service,'emit'))
        self.enterContext(patch.object(service,'catalog',SimpleNamespace(
            CATALOG={'4':dict(size=4000,digest='teste')},available=lambda:['4'],installed=lambda model:model=='4')))
        self.app = service.Orchard(folder)
        self.addCleanup(self.close)
        self.enterContext(patch.object(self.app,'start_model',side_effect=AssertionError))
        self.enterContext(patch.object(self.app,'request_engine'))
        self.app.db.execute("INSERT INTO projects VALUES('other','Outro projeto','','Notas privadas')")
        self.app.db.execute("UPDATE projects SET notes='Dado privado do projeto' WHERE id='personal'")
        self.app.preferences(instructions='Dado privado do perfil')
        self.app.db.commit()
        self.token = None

    def close(self):
        self.app.suspend_extensions()
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def start(self,*caps):
        self.link = self.app.phone = remote.Link(self.app,'personal',frozenset(caps))
        self.link.start(*self.tls,port=0)
        host,self.port = self.link.server.server_address
        self.assertEqual(host,IP)
        self.origin = 'https://'+self.link.authority
        self.assertEqual(self.app.action(dict(action='remoteStatus'))['address'],self.origin)
        self.token = None

    def http(self,data,options):
        client = HTTPSConnection(IP,self.port,timeout=10,context=self.client)
        try:
            client.connect()
            self.assertEqual(hashlib.sha256(client.sock.getpeercert(binary_form=True)).hexdigest().upper(),
                             self.link.fingerprint)
            headers = {'Origin':self.origin,'Content-Type':'application/json'}
            if self.token:
                headers['Authorization']='Bearer '+self.token
            headers.update(options)
            client.request('GET' if isinstance(data,str) else 'POST',
                           data if isinstance(data,str) else '/api',
                           None if isinstance(data,str) else json.dumps(data),headers)
            res=client.getresponse()
            self.assertEqual(res.getheader('Cache-Control'),'no-store')
            self.assertEqual(res.getheader('X-Frame-Options'),'DENY')
            body=res.read()
            return res.status,body if isinstance(data,str) else json.loads(body)
        finally:
            client.close()

    def request(self,data,expected=200,before=None,**headers):
        result=self.pool.submit(self.http,data,headers)
        until=time.monotonic()+12
        while not result.done() or not self.app.inbox.empty():
            self.assertLess(time.monotonic(),until)
            try:
                op,*args=self.app.inbox.get(timeout=.01)
            except queue.Empty:
                continue
            if op=='remote':
                if before:
                    before()
                remote.handle(self.app,*args)
            elif op=='load':
                self.assertTrue(self.app.active['remote'])
                self.app.submit()
            else:
                self.fail('Pedido inesperado na fila de ensaio')
        status,body=result.result()
        self.assertEqual(status,expected)
        return body

    def pair(self):
        code=self.link.code
        self.token=self.request(dict(op='pair',code=code))['session']
        self.assertTrue(self.token)
        self.assertEqual(self.link.code,'')
        self.assertTrue(self.link.authorized('Bearer '+self.token))
        return code

    def test_https_origin_pairing_and_expiry(self):
        self.start('chat')
        for path in ('/','/phone.js','/phone.css'):
            self.assertTrue(self.request(path))
        self.request('/index.html',404)
        self.request(dict(op='status'),403)
        pair=dict(op='pair',code=self.link.code)
        self.request(pair,403,Origin='https://autre.invalid')
        self.request(pair,403,Host='example.invalid')
        self.request(pair,403,**{'Content-Type':'text/plain'})
        self.assertEqual(self.link.tries,0)
        code=self.pair()
        self.request(dict(op='pair',code=code),403)
        self.request(dict(op='status'),403,Origin='null')
        self.request(dict(op='status'),403,Authorization='Bearer inválido')
        self.assertEqual(self.request(dict(op='status'))['turns'],[])
        self.link.deadline=time.monotonic()-1
        self.request(dict(op='status'),403)
        self.assertFalse(self.app.action(dict(action='remoteStatus'))['running'])
        self.assertIsNone(self.link.server)
        self.assertIsNone(self.link.key)

    def test_quota_counts_once_and_preserves_session(self):
        self.start('chat')
        self.pair()
        self.assertEqual(len(self.link.rate),0)
        self.link.rate.extend([time.monotonic()] * 49)
        self.assertEqual(self.request(dict(op='status'))['turns'],[])
        self.request(dict(op='chat',text='Não processar'),429)
        self.assertIsNone(self.app.active)
        self.assertTrue(self.link.authorized('Bearer '+self.token))
        self.link.rate[0]-=11
        self.assertEqual(self.request(dict(op='status'))['turns'],[])

    def test_deleting_remote_chat_and_model_error(self):
        self.start('chat')
        self.pair()
        self.request(dict(op='chat',text='Bom dia'))
        cid=self.link.cid
        self.app.finish(error='Erro com dados privados')
        reply=self.request(dict(op='status'))['turns'][-1]
        self.assertIn('Verifica o modelo',reply['text'])
        self.assertNotIn('privados',str(reply))
        self.app.action(dict(action='delete',cid=cid))
        self.assertIsNone(self.link.cid)
        self.assertEqual(self.request(dict(op='status'))['turns'],[])
        self.assertTrue(self.request(dict(op='chat',text='Novo pedido'))['ok'])
        self.assertNotEqual(self.link.cid,cid)
        self.app.finish(text='Nova resposta')
        self.assertEqual(len(self.request(dict(op='status'))['turns']),2)

    def test_failed_pairing_deactivates_session(self):
        self.start('chat')
        saved=self.link.code
        for _ in range(5):
            self.request(dict(op='pair',code=''),403)
        self.request(dict(op='pair',code=saved),403)
        self.assertTrue(self.link.expired())
        self.assertIsNone(self.link.key)

    def test_documents_and_tasks_remain_scoped(self):
        def book(pid,name,text):
            return service.bookshelf.add(self.app.db,pid,name,[dict(page=0,text=text,ocr=False)])['id']
        a=book('personal','A.txt','Primeiro documento')
        b=book('personal','B.txt','Documento desativado')
        c=book('other','C.txt','Documento de outro projeto')
        self.app.db.execute('UPDATE shelf_books SET enabled=0 WHERE id=?',(b,))
        for pid in ('personal','other'):
            task=dict(pid=pid,name=pid,note=pid,kind='reminder',schedule='interval',minutes=45)
            token=self.app.action(dict(action='routinePreview',id='1',item=task))['token']
            self.app.action(dict(action='routineApprove',id='2',token=token))
        self.app.db.commit()
        ids=dict(self.app.db.execute('SELECT pid,rid FROM routines'))
        self.start('books','agents')
        self.pair()
        info=self.request(dict(op='status'))
        self.assertEqual([x['id'] for x in info['books']],[a])
        self.assertEqual([x['rid'] for x in info['agents']],[ids['personal']])
        self.assertNotIn('turns',info)
        self.assertEqual(self.request(dict(op='document',id=a,part=0))['text'],'Primeiro documento')
        for other in (b,c):
            self.assertIn('error',self.request(dict(op='document',id=other,part=0)))
        self.assertIn('error',self.request(dict(op='chat',text='Olá')))
        self.assertIn('error',self.request(dict(op='pause',rid=ids['other'])))
        self.assertTrue(self.request(dict(op='pause',rid=ids['personal']))['ok'])
        self.assertEqual(dict(self.app.db.execute('SELECT pid,enabled FROM routines')),{'personal':0,'other':1})

    def test_model_only_sees_remote_conversation(self):
        self.start('chat')
        self.pair()
        self.app.db.execute("INSERT INTO chats VALUES('existing','personal','Conversa local',1)")
        self.app.db.execute("""INSERT INTO turns VALUES('other','existing','user','Dado privado local','{}')""")
        self.app.db.commit()
        with patch.object(service.ops,'explicit',side_effect=AssertionError), \
             patch.object(service.library_local,'memory_context',side_effect=AssertionError), \
             patch.object(service.bookshelf,'retrieve',side_effect=AssertionError):
            self.assertTrue(self.request(dict(op='chat',text='Como se diz bom dia?',agent=True,entry='web'))['ok'])
        self.app.request_engine.assert_called_once()
        data=self.app.request_engine.call_args.args[0]
        self.assertFalse(any(data[k] for k in ('web','agent','programmer','pictures')))
        self.assertNotIn('Dado privado',str(data))
        self.assertFalse(self.app.active['root'])
        self.assertNotEqual(self.link.cid,'existing')
        self.app.finish(text='Bom dia.')
        info=self.request(dict(op='status'))
        self.assertEqual([r['text'] for r in info['turns']],['Como se diz bom dia?','Bom dia.'])
        self.assertNotIn('books',info)
        self.assertNotIn('agents',info)
        with self.assertRaises(ValueError):
            self.app.begin(dict(cid=self.link.cid,pid='personal',text='Privado',model='4'))
        self.assertIn('error',self.request(dict(op='document',id='a',part=0)))
        self.assertIn('error',self.request(dict(op='stop')))

    def test_revoke_before_dequeue(self):
        self.start('chat')
        self.pair()
        self.request(dict(op='chat',text='Não processar'),403,before=lambda:self.app.action(dict(action='remoteStop')))
        self.assertIsNone(self.app.active)
        self.assertIsNone(self.app.phone)
        self.assertIsNone(self.link.server)
        self.assertFalse(self.link.authorized('Bearer '+self.token))
        self.assertEqual(self.app.db.execute('SELECT count(*) FROM chats').fetchone()[0],0)

    def test_allowed_approvals_only(self):
        self.start('approve')
        self.pair()
        view=dict(title='Proposta de ensaio',token='local')
        proposal=dict(name='write_file',view=view)
        active=dict(pid='personal',cid='test',proposal=proposal)
        with patch.object(self.app,'decide') as decision:
            for flags in (dict(pid='other'),dict(private=True),dict(program=True),
                          dict(proposal=dict(name='run_command',view=view))):
                self.app.active={**active,**flags}
                self.assertNotIn('proposal',self.request(dict(op='status')))
                self.assertIn('error',self.request(dict(op='decide',token='local',accept=False)))
            decision.assert_not_called()
            self.app.active=active
            self.assertEqual(self.request(dict(op='status'))['proposal'],view)
            self.assertTrue(self.request(dict(op='decide',token='local',accept=False))['ok'])
            decision.assert_called_once_with(dict(token='local',accept=False))
            self.app.active=None

    @unittest.skipUnless(service.vault.available(),'Sem cofre nesta instalação')
    def test_lock_revokes_connection(self):
        self.app.action(dict(action='vaultEnable',confirmed=True,newPassword='Teste efémero de ligação'))
        self.start('chat')
        self.pair()
        self.assertTrue(self.app.action(dict(action='vaultLock'))['vault']['locked'])
        self.assertIsNone(self.app.phone)
        self.assertIsNone(self.app.db)
        self.assertIsNone(self.link.server)
        self.assertFalse(self.link.authorized('Bearer '+self.token))
        with self.assertRaises(ValueError):
            self.app.action(dict(action='remoteStart',pid='personal',confirmed=True,mode='local',address=IP,caps=['chat']))
