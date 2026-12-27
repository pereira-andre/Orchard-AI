"""Verificar o agendamento com os adaptadores reais do PC e páginas simuladas."""
import os
import queue
import sqlite3
import unittest
from unittest.mock import Mock, patch

import routines
import test_pc_files


class DesktopAgents(unittest.TestCase):
    def setUp(self):
        # O mesmo projeto de ensaio instala e repõe o adaptador de cada sistema.
        test_pc_files.ProjectFiles.setUp(self)
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory=sqlite3.Row
        self.db.executescript('''PRAGMA foreign_keys=ON;
            CREATE TABLE projects(id TEXT PRIMARY KEY,folder TEXT NOT NULL);'''+routines.SCHEMA)
        self.db.execute('INSERT INTO projects VALUES(?,?)',('p',self.root))
        self.db.commit()
        self.routine_event=Mock()
        self.inbox=queue.Queue()
        self.fetch=Mock()
        self.time=1_780_000_000
        self.scheduler=routines.Scheduler(self,clock=lambda:self.time,fetch=self.fetch)
        self.addCleanup(self.scheduler.close)

    def call(self,op,**kwargs):
        return self.scheduler.action(dict(action='routine'+op,**kwargs))

    def add(self,**params):
        item=dict(name='Teste',pid='p',schedule='interval',minutes=30,**params)
        review=self.call('Preview',item=item)
        return self.call('Approve',token=review['token'])['items'][0]['rid']

    def run_now(self,rid):
        self.call('Run',rid=rid)
        op,*args=self.inbox.get(timeout=5)
        self.assertEqual(op,'routine')
        self.scheduler.complete(*args)
        return self.call('List')['items'][0]

    def test_native_scope_and_differences(self):
        with patch.object(routines.files,'_file',side_effect=AssertionError):
            rid=self.add(kind='file',path=os.path.join('pasta','lista.txt'),keepDiff=True,followMinutes=20)
        self.assertEqual(self.run_now(rid)['status'],'ok')
        self.file.write_bytes('terceira'.encode())
        item=self.run_now(rid)
        self.assertEqual(item['history'][0]['diff']['before'],'primeira\nsegunda\n')
        self.assertEqual(item['history'][0]['diff']['after'],'terceira')
        self.assertEqual(item['followAt'],(self.time+1200)*1000)
        self.sub.rename(self.project/'antes')
        self.sub.mkdir()
        self.file.write_bytes(b'ignorar')
        with patch.object(routines.files,'_file') as read:
            self.assertEqual(self.run_now(rid)['status'],'error')
            read.assert_not_called()
        self.call('Delete',rid=rid)
        self.assertNotIn('terceira',''.join(self.db.iterdump()))
        self.fetch.assert_not_called()

    def test_price_alert_and_local_follow_up(self):
        rid=self.add(kind='site',url='https://loja.test',term='Agora',priceBelow=20000,followMinutes=15)
        self.fetch.return_value='Produto 220 € · Agora 199,95 €'
        item=self.run_now(rid)
        self.assertEqual(item['history'][0]['price'],19995)
        self.assertEqual(item['status'],'alert')
        self.assertNotIn('Produto',''.join(self.db.iterdump()))
        self.time+=900
        self.scheduler.tick()
        self.assertEqual(self.call('List')['items'][0]['followAt'],0)
        self.assertEqual(self.fetch.call_count,1)
        self.assertEqual(self.scheduler.summary()['unread'],2)
