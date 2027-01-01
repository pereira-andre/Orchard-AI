"""One approval, one external call, two local passes at most."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch, Mock

import operations
import service


class SearchRecovery(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(TemporaryDirectory())).resolve()
        catalog=SimpleNamespace(CATALOG={'tiny':dict(size=2**20,digest='abc')},
                                installed=lambda key:key=='tiny',available=lambda:['tiny'])
        self.enterContext(patch.object(service,'catalog',catalog))
        self.emit=self.enterContext(patch.object(service,'emit'))
        self.app=service.Orchard(self.home)
        self.addCleanup(self.close)
        self.app.request_engine=Mock()
        self.app.start_model=lambda _: self.app.submit()
        self.rows=[dict(title='Lisboa',snippet='Belém fica em Lisboa.',url='https://example.org/')]
        self.invoke=self.enterContext(patch.object(operations,'invoke',
                    return_value=dict(token='web', cancel=threading.Event())))

    def close(self):
        self.app.suspend_extensions()
        self.app.scheduler.close()
        self.app.db.close()

    def begin(self,text='Belém',entry='web_search',**kwargs):
        with self.app.db:
            result=self.app.begin(dict(text=text,entry=entry,pid='personal',model='tiny',**kwargs))
        kind,cid,params=self.app.inbox.get_nowait()
        self.assertEqual(kind,'direct')
        self.app.propose(*params)
        self.app.decide(dict(token=self.app.active['proposal']['view']['token'],accept=True))
        self.app.result('completed','web',self.rows)
        return result

    def reply(self,text):
        rid=self.app.active['rid']
        self.app.engine(self.app.proc,dict(type='delta',id=rid,text=text))
        self.app.engine(self.app.proc,dict(type='done',id=rid,tokens=4))
        return rid

    def test_subject_from_literal_source_when_intro_was_rejected(self):
        self.rows.append(dict(title='Torre de Belém',snippet='Fica em Lisboa.',url='https://example.org/t'))
        result=self.begin('Torre de Belém')
        self.reply('A Torre de Belém abriu em 2027 [9]\nFica em Lisboa [2]')
        answer=self.app.turns(result['cid'])[-1]['text']
        self.assertIn('[2] · Torre de Belém',answer)
        self.assertTrue(answer.endswith('Fica em Lisboa [2]'))
        self.assertNotIn('2027',answer)
        self.app.request_engine.assert_called_once()
        self.invoke.assert_called_once()

    def test_title_is_escaped_and_unverified_query_is_not_used(self):
        summary='Em Lisboa [1]'
        rows=[dict(title='**Belém** [7]',snippet='Lisboa')]
        self.assertEqual(operations.attributed_summary(summary,rows,'Unknown topic'),summary)
        self.assertEqual(operations.attributed_summary(summary,rows,'Lisboa'),summary)
        text=operations.attributed_summary(summary,rows,'belém')
        self.assertIn(r'\*\*Belém\*\* \[7\]',text)
        self.assertTrue(text.endswith(summary))

    def test_bad_output_reuses_sources_without_external_action(self):
        result=self.begin()
        old=self.reply('Sem referência.')
        self.assertNotEqual(old,self.app.active['rid'])
        self.app.engine(self.app.proc,dict(type='delta',id=old,text='Stale [1]'))
        self.assertNotIn('Sem referência.',str(self.app.request_engine.call_args))
        self.assertIn('Belém fica em Lisboa.',str(self.app.request_engine.call_args))
        self.reply('Belém fica em Lisboa. [1]')
        self.assertFalse(self.app.active)
        self.invoke.assert_called_once()
        self.assertEqual(self.app.request_engine.call_count,2)
        turns=self.app.turns(result['cid'])
        self.assertEqual(len(turns),2)
        self.assertEqual(turns[-1]['text'],'Belém fica em Lisboa. [1]')
        self.assertEqual(turns[-1]['meta']['sources'],self.rows)

    def test_twice_invalid_only_shows_attributed_source(self):
        result=self.begin()
        self.reply('Belém em 1914 [1]')
        self.reply('inventado [5]')
        turn=self.app.turns(result['cid'])[-1]
        self.assertEqual(turn['text'],operations.source_preview(self.rows))
        self.assertNotIn('inventado',turn['text'])
        self.assertNotIn('1914',turn['text'])
        self.invoke.assert_called_once()
        self.assertEqual(self.app.request_engine.call_count,2)

    def test_supported_summary_needs_no_retry(self):
        self.begin()
        self.reply('Lisboa [1]')
        self.app.request_engine.assert_called_once()
        self.invoke.assert_called_once()

    def test_pending_and_previous_files_do_not_follow_direct_search(self):
        app=self.app
        app.pending['pending']=dict(id='pending',name='local.txt',chars=7,content='PRIVATE')
        with app.db:
            app.db.execute("INSERT INTO chats(id,pid,title,updated) VALUES('qa','personal','QA',1)")
            app.db.execute("INSERT INTO turns VALUES('old','qa','user','File','{}')")
            app.db.execute("INSERT INTO docs VALUES('doc','old','past.txt','OTHERPRIVATE')")
        result=self.begin('pesquisa na internet Belém','',cid='qa',docs=['pending'])
        self.assertTrue(result['unusedDocs'])
        self.assertIn('pending',app.pending)
        self.assertNotIn('PRIVATE',str(app.request_engine.call_args))
        self.assertNotIn('local.txt',str(app.turns(result['cid'])))
        self.assertEqual(app.db.execute('SELECT count(*) FROM docs').fetchone()[0],1)
        self.reply('Sem referências')
        self.assertNotIn('PRIVATE',str(app.request_engine.call_args))
        self.reply('Lisboa [1]')
