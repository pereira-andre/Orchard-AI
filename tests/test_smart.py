"""Contratos da equipa local e das conversas com base e motor de ensaio."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

import service
import smart


class Conversations(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        catalog=SimpleNamespace(CATALOG={'tiny':dict(size=2**20,digest='abc')},
                                installed=lambda key:key=='tiny',available=lambda:['tiny'])
        self.enterContext(patch.object(service,'catalog',catalog))
        self.emit=self.enterContext(patch.object(service,'emit'))
        self.app=service.Orchard(self.home)
        self.addCleanup(self.close)
        self.pid='personal'

    def close(self):
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def call(self,op,**kw):
        with self.app.db:
            return self.app.action(dict(action=op,**kw))

    def submit(self,text,cid=None,**kw):
        return self.call('send',pid=self.pid,cid=cid,model='tiny',text=text,**kw)['cid']

    def test_isolated_team_and_handoffs(self):
        self.app.request_engine=Mock()
        cid=self.submit('Escreve uma soma em Python.',team='code')
        self.assertEqual(self.app.inbox.get_nowait(),('load',cid,'tiny'))
        self.app.submit()
        sent=[]
        for i,role in enumerate(('Investigação','Programação','Revisão','Validação')):
            current=self.app.request_engine.call_args.args[0]
            sent.append(current['id'])
            self.assertFalse(current['agent'] or current['programmer'])
            self.assertIn(role,current['messages'][0]['content'])
            self.assertIn('soma',current['messages'][-1]['content'])
            if i:
                self.assertIn('Entrega'+str(i-1),current['messages'][-1]['content'])
                self.app.engine(None,dict(type='done',id=sent[-2]))
                self.assertEqual(self.app.active['rid'],sent[-1])
            self.app.engine(None,dict(type='delta',text='Entrega'+str(i),id=sent[-1]))
            self.app.engine(None,dict(type='done',id=sent[-1]))
        self.assertEqual(len(set(sent)),4)
        self.assertIsNone(self.app.active)
        rows=self.app.turns(cid)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[1]['text'],'Entrega3')
        self.assertEqual(len(rows[1]['meta']['reports']),3)
        self.assertEqual([x.kwargs['text'] for x in self.emit.call_args_list if x.kwargs.get('event')=='delta'],
                         ['Entrega3'])

    def test_team_cancel_and_no_direct_execution(self):
        cid=self.submit('/terminal pwd',team='analysis')
        self.assertIsNone(self.app.active['direct'])
        self.assertRaises(ValueError,self.app.tool,dict(name='list_files',arguments={}))
        self.app.active['text']='Rascunho incompleto'
        self.call('stop',cid=cid)
        result=self.app.turns(cid)[-1]
        self.assertTrue(result['meta']['stopped'])
        self.assertEqual(result['text'],'')
        for change in (dict(agent=True),dict(programmer=True),dict(entry='web_search')):
            with self.assertRaises(ValueError):
                self.submit('Não combinar',team='analysis',**change)

    def test_temporary_has_no_storage(self):
        self.call('prefs',prefs={'instructions':'Segredo de teste'})
        self.call('saveMemory',pid=self.pid,text='Memória fictícia')
        initial=self.app.db.total_changes
        cid=self.call('smartPrivate',text='Uma pergunta',model='tiny',history=['Antes','Resposta'])['cid']
        self.assertTrue(cid.startswith('volatile-'))
        self.assertTrue(self.app.active['private'])
        self.assertFalse(self.app.active['agent'] or self.app.active['direct'])
        self.assertNotIn('Segredo de teste',repr(self.app.active['messages']))
        self.assertNotIn('Memória fictícia',repr(self.app.active['messages']))
        self.app.finish('Resposta privada')
        self.assertEqual(self.app.db.total_changes,initial)
        self.assertFalse(self.call('init')['chats'])
        self.assertFalse(self.call('search',query='privada'))
        self.assertRaises(ValueError,self.call,'smartPrivate',model='tiny',text='Pergunta',history=['Excesso'])

    def test_remote_no_tools_notes_or_library(self):
        self.call('prefs',prefs=dict(instructions='Preferência privada'))
        self.call('saveMemory',pid=self.pid,text='Memória de outro canal')
        self.app.db.execute("UPDATE projects SET notes='Instruções pessoais' WHERE id='personal'")
        with patch.object(service.bookshelf,'retrieve',side_effect=AssertionError), \
             patch.object(service.media_local,'for_turn',side_effect=AssertionError), \
             patch.object(service.ops,'explicit',side_effect=AssertionError):
            self.submit('/web Mar',_remote=True)
        for word in ('Preferência privada','Memória de outro canal','Instruções pessoais'):
            self.assertNotIn(word,repr(self.app.active['messages']))
        self.assertFalse(self.app.active['direct'] or self.app.active['root'])
        self.assertTrue(self.app.active['remote'])
        self.app.stop()
        for change in (dict(agent=True),dict(retry=True),dict(team='code'),dict(book='d'),dict(entry='run_command')):
            self.assertRaises(ValueError,self.submit,'Teste',_remote=True,**change)

    def test_context_retains_decisions_and_skips_operations(self):
        history=[dict(role='user',text='Decidimos usar azul.',meta={}),
                 dict(role='assistant',text='O objetivo é publicar na sexta.',meta={}),
                 dict(role='user',text='Decidi não repetir comandos.',meta={'entry':'run_command'})]
        history.extend(dict(role='assistant',text='outro',meta={}) for _ in range(22))
        summary=smart.outline(history,'Quais as decisões?')
        self.assertIn('azul',summary)
        self.assertIn('sexta',summary)
        self.assertNotIn('comandos',summary)
        self.assertFalse(smart.outline(history[:20],'teste'))
        cid=self.submit(history[0]['text'])
        self.app.finish('Muito bem')
        for _ in range(11):
            self.submit('Seguinte',cid)
            self.app.finish('Certo')
        self.submit('Quais as decisões?',cid)
        self.assertIn('azul',self.app.active['messages'][-1]['content'])
        self.assertNotIn('azul',self.app.active['messages'][0]['content'])
        self.assertIn('Contexto longo',self.app.active['notes'][0])

    def test_prompts_suggestions_and_scope(self):
        pid=self.pid
        cid=self.submit('Prefiro português europeu. O meu telefone é privado.')
        self.app.finish('Uso o computador de outra pessoa.')
        self.call('smartSavePrompt',pid=pid,title='Resumo',body='Resume o seguinte')
        data=self.call('smartList',pid=pid,cid=cid)
        self.assertEqual(data['suggestions'],['Prefiro português europeu.'])
        self.assertEqual(self.call('memories',pid=pid),[])
        self.call('saveMemory',pid=pid,text=data['suggestions'][0])
        self.assertFalse(self.call('smartList',pid=pid,cid=cid)['suggestions'])
        key=data['prompts'][0]['id']
        other=self.call('project',name='Outra pasta',folder='',notes='')['prefs']['project']
        self.assertRaises(ValueError,self.call,'smartRemovePrompt',pid=other,promptId=key)
        self.assertFalse(self.call('smartList',pid=other)['prompts'])
        self.call('smartSavePrompt',pid=pid,promptId=key,title='Resumo',body='Mais curto')
        self.assertEqual(self.call('smartList',pid=pid)['prompts'][0]['body'],'Mais curto')
        self.call('smartRemovePrompt',pid=pid,promptId=key)
        self.assertFalse(self.call('smartList',pid=pid)['prompts'])

    def test_branches_preserve_original_and_exclude_grants(self):
        cid=self.submit('Primeira pergunta')
        self.app.finish('Primeira resposta',terminal={'command':'xyz'})
        self.submit('Vou editar',cid)
        self.app.finish('Segunda resposta')
        rows=self.app.turns(cid)
        self.assertTrue(self.call('smartStar',pid=self.pid,cid=cid,mid=rows[1]['id']))
        self.assertTrue(self.app.turns(cid)[1]['meta']['starred'])
        self.assertRaises(ValueError,self.call,'smartBranch',pid=self.pid,cid=cid,mid=rows[1]['id'],edit=True)
        branch=self.call('smartBranch',pid=self.pid,cid=cid,mid=rows[1]['id'])
        copy=self.app.turns(branch['cid'])
        self.assertEqual(len(copy),2)
        self.assertNotEqual(copy[1]['id'],rows[1]['id'])
        self.assertNotIn('terminal',copy[1]['meta'])
        self.assertNotIn('starred',copy[1]['meta'])
        edit=self.call('smartBranch',pid=self.pid,cid=cid,mid=rows[2]['id'],edit=True)
        self.assertEqual(edit['text'],'Vou editar')
        self.assertEqual(len(self.app.turns(edit['cid'])),2)
        self.assertEqual(len(self.app.turns(cid)),4)
        self.call('delete',cid=cid)
        self.assertFalse(self.call('smartList',pid=self.pid)['stars'])

    def test_commands_in_either_language_are_never_saved_as_drafts(self):
        self.call('prefs',prefs={'saveDrafts':True})
        for command in "web pesquisar search terminal cmd lixo pasta mover copiar trash folder move copy test build testar compilar".split():
            with self.subTest(command=command):
                result=self.call('smartSaveSession',pid=self.pid,body='  /'+command.upper()+' sample')
                self.assertFalse(result['saved'])
                self.assertFalse(self.call('smartResume')['drafts'])

    def test_draft_requires_opt_in_and_disappears_after_send(self):
        form=dict(pid=self.pid,body='Texto pendente',position=14)
        self.assertRaises(ValueError,self.call,'smartSaveSession',**form)
        self.call('prefs',prefs={'saveDrafts':True})
        self.call('smartSaveSession',**form)
        self.close()
        self.app=service.Orchard(self.home)
        session=self.call('smartResume')
        self.assertEqual(session['session']['position'],14)
        self.assertEqual(session['drafts'][0]['body'],form['body'])
        cid=self.submit(form['body'])
        self.assertFalse(self.call('smartResume')['drafts'])
        self.app.finish('Feito')
        self.call('smartSaveSession',cid=cid,**form)
        self.assertFalse(self.call('smartSaveSession',pid=self.pid,cid=cid,body='password='+'ensaio123456')['saved'])
        self.assertFalse(self.call('smartResume')['drafts'])
        self.call('smartSaveSession',cid=cid,**form)
        self.call('smartForget')
        self.assertFalse(self.app.prefs['saveDrafts'])
        self.assertFalse(self.app.db.execute('SELECT * FROM smart_drafts').fetchall())

    @unittest.skipUnless(service.vault.available(),'Sem suporte para o cofre local')
    def test_unlock_necessary_to_restore(self):
        key='Senha longa de ensaio'
        with patch.object(self.app,'snapshot',return_value={}):
            self.app.action(dict(action='vaultEnable',confirmed=True,newPassword=key))
            self.call('prefs',prefs={'saveDrafts':True})
            self.call('smartSaveSession',pid=self.pid,body='Dados de ensaio')
            self.app.action(dict(action='vaultLock'))
            self.assertRaises(ValueError,self.app.action,dict(action='smartResume'))
            self.assertNotIn(b'Dados de ensaio',(self.home/'Orchard.sqlite').read_bytes())
            self.app.action(dict(action='vaultUnlock',password=key))
            self.assertEqual(self.call('smartResume')['drafts'][0]['body'],'Dados de ensaio')
