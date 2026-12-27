"""Regras avançadas, autorizações e persistência com relógio e origens controlados."""
from datetime import datetime
import json
from pathlib import Path
import queue
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import routine_details as d
import routines as r


class Details(unittest.TestCase):
    def test_explicit_euro_prices_and_anchors(self):
        for text, expected in [('Texto 299',None),('299,00 USD',None),('€ 10',1000),('299,99€',29999),
                               ('EUR 7.50',750),('0 €',0),('1.249,99 EUR',124999),('1 499 €',149900),
                               ('25€ ou 13 €',None),('120,1234€',None),('25 € e 25 EUR',2500),
                               ('-99€',None),('15,99.99€',None),('9000000000 €',None)]:
            with self.subTest(text=text):
                self.assertEqual(d.price(text,''),expected)
        self.assertEqual(d.price('Antes 299 € Agora 219,90 €','agora'),21990)
        self.assertEqual(d.price('PS5 599€','PS5'),59900)
        self.assertIsNone(d.price('Preço 390 €','outra coisa'))
        self.assertIsNone(d.price('Preço '+('a'*80)+' 150 €','preço'))
        self.assertIsNone(d.price('Preço 350 € Preço 250 €','preço'))
        self.assertEqual(d.euros(1199),'11,99 €')

    def test_normalization_and_suppression_before_cutting(self):
        self.assertEqual(d.observe('ok','ac\u0327a\u0303o').sample,'ação')
        for suspect in ['palavra-passe', 'api_key = "segredo"', 'senha: teste', 'user@example.invalid',
                        'a\u202eb','01/02 · NIF 999999999','privado','x'*90,'token abc']:
            with self.subTest(suspect=suspect):
                text='dia '*2000+suspect+' lua'*2000
                self.assertIsNone(d.observe('ok',text).sample)
        sample=d.observe('ok','início '+'palavra '*2000+'FIM')
        self.assertTrue(sample.truncated)
        self.assertTrue(sample.sample.endswith('FIM'))
        self.assertEqual(len(sample.sample),d.SAMPLE)


class Advanced(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.inbox=queue.Queue()
        self.routine_event=Mock()
        self.fetch=Mock(return_value='Manhã de sábado')
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory=sqlite3.Row
        self.db.executescript('''PRAGMA foreign_keys=ON;
            CREATE TABLE projects(id TEXT PRIMARY KEY,folder TEXT NOT NULL);
            INSERT INTO projects VALUES('outro','');'''+r.SCHEMA)
        self.db.execute('INSERT INTO projects VALUES(?,?)',('p',str(self.root)))
        self.db.commit()
        self.t=int(datetime(2026,1,7,9,30).timestamp())
        self.base=dict(name='Leitura',pid='p',kind='site',url='https://loja.test',schedule='interval',minutes=15)
        self.restart()

    def restart(self):
        if hasattr(self,'scheduler'):
            self.scheduler.close()
        self.scheduler=r.Scheduler(self,clock=lambda:self.t,monotonic=lambda:self.t,fetch=self.fetch)
        self.addCleanup(self.scheduler.close)

    def call(self,op,**kwargs):
        return self.scheduler.action(dict(action='routine'+op,id='a',**kwargs))

    def preview(self,**changes):
        return self.call('Preview',item=dict(self.base,**changes))

    def add(self,**changes):
        return self.call('Approve',token=self.preview(**changes)['token'])['items'][0]['rid']

    def item(self,rid):
        return next(v for v in self.call('List')['items'] if v['rid']==rid)

    def run_now(self,rid):
        self.call('Run',rid=rid)
        if self.scheduler.job:
            self.finish()
        return self.item(rid)

    def finish(self):
        op,*args=self.inbox.get(timeout=3)
        self.assertEqual(op,'routine')
        self.scheduler.complete(*args)

    def test_no_default_lift_for_legacy_grants(self):
        rid=self.add()
        old={k:v for k,v in self.item(rid).items() if k in ('kind','name','url','term','schedule','minutes','at')}
        self.db.execute('UPDATE routines SET config=? WHERE rid=?',(json.dumps(old),rid))
        self.db.commit()
        self.restart()
        self.run_now(rid)
        self.fetch.return_value='Texto novo'
        current=self.run_now(rid)
        self.assertFalse(current['keepDiff'])
        self.assertEqual(current['status'],'changed')
        self.assertNotIn('Texto novo',''.join(self.db.iterdump()))
        self.assertNotIn('diff',current['history'][0])
        self.assertEqual(current['followAt'],0)

    def test_no_implicit_or_tampered_consent(self):
        for changes in (dict(keepDiff=1),dict(kind='reminder',keepDiff=True),dict(priceBelow=True),
                        dict(priceBelow=1.5),dict(priceBelow=-1),dict(priceBelow=d.MAX_PRICE+1),
                        dict(kind='file',priceBelow=1),dict(followMinutes=True),dict(followMinutes=14),
                        dict(followMinutes=10081),dict(kind='reminder',followMinutes=60),dict(kind='digest'),
                        dict(schedule='once',at=(self.t+60)*1000,followMinutes=60)):
            with self.subTest(changes=changes):
                self.assertRaises(ValueError,self.preview,**changes)
        review=self.preview(keepDiff=True,priceBelow=30000,term='Preço',followMinutes=25)
        for word in ('4096','300,00 €','Preço','25 minutos'):
            self.assertIn(word,review['permission'])
        self.assertRaises(ValueError,self.call,'Approve',token=review['token'],keepDiff=True)
        review=self.preview()
        review['item']['keepDiff']=True
        rid=self.call('Approve',token=review['token'])['items'][0]['rid']
        self.assertFalse(self.item(rid)['keepDiff'])
        self.fetch.assert_not_called()

    def test_bounded_history_change_and_revocation(self):
        rid=self.add(keepDiff=True)
        self.run_now(rid)
        self.restart()
        self.fetch.return_value='Manhã de domingo'
        item=self.run_now(rid)
        self.assertEqual(item['history'][0]['diff'],
                         dict(before='Manhã de sábado',after='Manhã de domingo',truncated=False))
        self.assertNotIn('domingo',str(self.routine_event.call_args))
        for i in range(24):
            self.fetch.return_value='dia '*2000+'novo fim '+str(i)
            latest=self.run_now(rid)['history'][0]
            self.assertTrue(latest['diff']['truncated'])
            self.assertLessEqual(len(latest['diff']['after']),d.EXCERPT)
        self.assertEqual(self.db.execute('SELECT count(*) FROM routine_observations').fetchone()[0],20)
        self.assertEqual(len(self.item(rid)['history']),20)
        self.fetch.return_value='Palavra-passe = confidencial'
        self.assertNotIn('diff',self.run_now(rid)['history'][0])
        self.assertNotIn('confidencial',''.join(self.db.iterdump()))
        self.assertFalse(self.db.execute('SELECT * FROM routine_samples').fetchone())
        self.call('Delete',rid=rid)
        self.assertNotIn('domingo',''.join(self.db.iterdump()))
        self.assertFalse(self.db.execute('SELECT * FROM routine_observations').fetchone())

    def test_file_no_read_before_approval_and_scope_binding(self):
        folder=self.root/'Notas'
        folder.mkdir()
        path=folder/'abril.txt'
        path.write_text('abril\n',encoding='utf-8')
        with patch.object(r.files,'_file',side_effect=AssertionError):
            rid=self.add(kind='file',path='Notas/abril.txt',keepDiff=True)
        self.run_now(rid)
        path.write_text('maio\n',encoding='utf-8')
        item=self.run_now(rid)
        self.assertEqual(item['history'][0]['diff']['after'],'maio\n')
        folder.rename(self.root/'Inicial')
        folder.mkdir()
        path.write_text('substituição')
        with patch.object(r.files,'_file') as read:
            self.assertEqual(self.run_now(rid)['status'],'error')
            read.assert_not_called()
        self.call('Delete',rid=rid)
        self.assertNotIn('maio',''.join(self.db.iterdump()))

    def test_price_transitions_and_failures(self):
        rid=self.add(priceBelow=30000,term='agora')
        for price, unread in [(30000,0),(29999,1),(25500,1),(31500,1),(29900,2),(0,2)]:
            self.fetch.return_value='Anterior 500 € · Agora '+d.euros(price)
            item=self.run_now(rid)
            self.assertEqual(item['unread'],unread)
            self.assertEqual(item['history'][0]['price'],price)
        self.assertNotIn('Anterior 500',''.join(self.db.iterdump()))
        self.fetch.return_value='Agora 49 € ou 120 €'
        for status in ('error','error','paused'):
            self.assertEqual(self.run_now(rid)['status'],status)
        self.assertNotIn('price',self.item(rid)['history'][0])
        self.call('Delete',rid=rid)
        self.fetch.return_value='299,99€'
        rid=self.add(priceBelow=30000)
        self.assertEqual(self.run_now(rid)['status'],'alert')

    def test_local_follow_up_no_recursion_and_cancellation(self):
        rid=self.add(term='sábado',followMinutes=15,minutes=60)
        first=self.run_now(rid)
        self.assertEqual(first['followAt'],(self.t+900)*1000)
        self.t+=60
        self.fetch.return_value='Domingo'
        self.assertEqual(self.run_now(rid)['followAt'],first['followAt'])
        self.restart()
        self.t+=840
        self.scheduler.tick()
        item=self.item(rid)
        self.assertEqual(item['followAt'],0)
        self.assertIn('Lembrete',item['history'][0]['message'])
        self.assertEqual(item['unread'],3)
        self.t+=900
        self.scheduler.tick()
        self.assertEqual(self.item(rid)['unread'],3)
        self.assertEqual(self.fetch.call_count,2)
        for event in ('Pause','PauseAll','Delete','Edit','AutoPause'):
            rid=self.add(rid=rid,term='Domingo',followMinutes=60,minutes=60)
            self.assertTrue(self.run_now(rid)['followAt'])
            if event=='AutoPause':
                self.fetch.side_effect=ValueError
                for _ in range(3):
                    self.run_now(rid)
                self.fetch.side_effect=None
            elif event=='Edit':
                self.add(rid=rid)
            else:
                self.call(event,rid=rid)
            self.assertFalse(self.db.execute('SELECT * FROM routine_follow').fetchone())
            if event=='Delete':
                rid=self.add()

    def test_project_digest_survives_history_rotation(self):
        for schedule in ('daily','weekly'):
            digest=self.add(kind='digest',schedule=schedule,at=(self.t+120)*1000)
            source=self.add(term='sábado')
            self.run_now(source)
            other=self.add(kind='reminder',pid='outro')
            self.run_now(other)
            reminder=self.add(kind='reminder')
            for _ in range(23):
                self.run_now(reminder)
            self.fetch.side_effect=ValueError
            self.run_now(source)
            self.fetch.side_effect=None
            self.restart()
            msg=self.run_now(digest)['message']
            self.assertEqual(msg,'2 verificações · 1 aviso · 1 falha · 23 lembretes')
            self.assertIn('Sem atividade',self.run_now(digest)['message'])
            self.run_now(reminder)
            self.call('Delete',rid=reminder)
            self.assertIn('Sem atividade',self.run_now(digest)['message'])
            for rid in (digest,source,other):
                self.call('Delete',rid=rid)
        self.assertEqual(self.fetch.call_count,4)

    def test_stale_worker_cannot_leave_details_or_reminders(self):
        rid=self.add(keepDiff=True,followMinutes=60,term='sábado')
        self.scheduler.tick()
        self.call('Pause',rid=rid)
        self.finish()
        self.assertFalse(self.item(rid)['history'])
        self.assertNotIn('Manhã',''.join(self.db.iterdump()))
        for table in ('routine_observations','routine_samples','routine_follow','routine_counts'):
            self.assertFalse(self.db.execute('SELECT * FROM '+table).fetchone())

    def test_old_client_sees_an_offline_reminder(self):
        for params in (dict(kind='digest',schedule='daily',at=(self.t+600)*1000),
                       dict(keepDiff=True),dict(priceBelow=500),dict(followMinutes=15)):
            rid=self.add(**params)
            raw=self.db.execute('SELECT config FROM routines WHERE rid=?',(rid,)).fetchone()[0]
            legacy=json.loads(raw)
            self.assertEqual(legacy['kind'],'reminder')
            self.assertFalse(legacy['url'] or legacy['term'] or legacy['path'])
            self.assertIn('2.6',legacy['note'])
            self.assertEqual(self.item(rid)['kind'],params.get('kind','site'))
        self.fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
