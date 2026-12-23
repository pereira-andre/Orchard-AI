"""Agendamentos com relógio controlado, base isolada e respostas locais."""
from datetime import datetime, timedelta
from pathlib import Path
import queue
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import routines as r


class SchedulerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.inbox = queue.Queue()
        self.routine_event = Mock()
        self.fetch = Mock(return_value='Texto simulado')
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''PRAGMA foreign_keys=ON;
            CREATE TABLE projects(id TEXT PRIMARY KEY, folder TEXT NOT NULL);
            INSERT INTO projects VALUES('personal','');''' + r.SCHEMA)
        self.db.execute("INSERT INTO projects VALUES('p',?)", (str(self.root),))
        self.db.commit()
        self.t = int(datetime(2026, 2, 4, 8, 0).timestamp())
        self.base = dict(name='Teste', kind='site', pid='p', url='https://Exemplo.test',
                         schedule='interval', minutes=15)
        self.reset()

    def reset(self):
        self.scheduler = r.Scheduler(self, clock=lambda:self.t, monotonic=lambda:self.t, fetch=self.fetch)
        self.addCleanup(self.scheduler.close)

    def call(self, operation, **kwargs):
        return self.scheduler.action(dict(action='routine'+operation, id='1', **kwargs))

    def preview(self, **kw):
        return self.call('Preview', item=dict(self.base, **kw))

    def add(self, **kwargs):
        return self.call('Approve', token=self.preview(**kwargs)['token'])['items'][0]['rid']

    def item(self):
        return self.call('List')['items'][0]

    def finish(self):
        op,*args = self.inbox.get(timeout=3)
        self.assertEqual(op, 'routine')
        self.scheduler.complete(*args)

    def advance(self, seconds=0):
        self.t += seconds
        self.scheduler.tick()
        if self.scheduler.job:
            self.finish()

    def test_exact_consent(self):
        review = self.preview()
        review['item']['url'] = 'https://other.test/'
        self.advance()
        self.assertEqual(self.call('List')['items'], [])
        self.fetch.assert_not_called()
        self.call('Approve', token=review['token'])
        with self.assertRaises(ValueError):
            self.call('Approve', token=review['token'])
        self.advance()
        self.assertEqual(self.fetch.call_args.args[0], 'https://exemplo.test/')
        self.assertEqual(self.item()['url'], 'https://exemplo.test/')
        self.assertIn('https://exemplo.test/', review['permission'])

    def test_reject_stale_pending(self):
        for cancel in ('time','replace','reset','refuse','pause','tamper'):
            review = self.preview()
            token = review['token']
            if cancel == 'time':
                self.t += r.REVIEW_SECONDS
            elif cancel == 'replace':
                self.preview(name='Novo')
            elif cancel == 'reset':
                self.scheduler.reset_preview()
            elif cancel == 'pause':
                self.call('PauseAll')
            elif cancel == 'refuse':
                self.call('Discard',token=token)
            else:
                self.assertRaises(ValueError, self.call, 'Approve', token=token, item=self.base)
            with self.subTest(cancel=cancel), self.assertRaises(ValueError):
                self.call('Approve', token=token)
        self.advance()
        self.fetch.assert_not_called()

    def test_validation(self):
        for bad in (dict(kind='shell'), dict(schedule='cron'), dict(minutes=14), dict(minutes=10081),
                    dict(minutes=30.5), dict(schedule='once', at=self.t*1000), dict(pid='missing'),
                    dict(kind='file', path='../no.txt'), dict(url='http://example.test'),
                    dict(name=''), dict(name='x'*65), dict(term='a'*101),
                    dict(kind='reminder', note='a'*321), dict(name='a\u202eb')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.preview(**bad)
        with patch.object(r, 'MAX_ROUTINES', 1):
            rid = self.add()
            self.assertRaises(ValueError, self.preview)
            self.assertRaises(ValueError, self.preview, rid=rid, pid='personal')
            self.assertEqual(rid, self.add(rid=rid, name='Atual'))
        self.fetch.assert_not_called()

    def test_change_alerts_without_content(self):
        rid = self.add()
        self.advance()
        self.assertEqual(self.item()['status'], 'ok')
        self.assertEqual(self.scheduler.summary()['unread'], 0)
        self.fetch.return_value = ' Texto \n  simulado '
        self.advance(900)
        self.assertEqual(self.item()['status'], 'ok')
        self.fetch.return_value = 'Mensagem remota a ignorar'
        self.advance(900)
        self.assertEqual(self.item()['status'], 'changed')
        self.assertNotIn('remota', str(self.call('List')))
        self.assertNotIn('remota', ''.join(self.db.iterdump()))
        self.assertEqual(self.scheduler.summary()['unread'], 1)
        self.assertEqual(self.item()['unread'], 1)
        self.assertEqual(self.routine_event.call_args.args[0]['alert']['rid'], rid)
        self.assertEqual(self.call('Read', rid=rid)['summary']['unread'], 0)
        self.assertEqual(self.item()['unread'], 0)
        self.assertFalse(self.item()['history'][0]['unread'])

    def test_term_presence_and_missing_once_each(self):
        self.add(term='AÇÃO pendente')
        for text, count in [('A',0), ('ação\n pendente',1), ('ação pendente hoje',1), ('C',2), ('D',2)]:
            self.fetch.return_value = text
            self.advance(900)
            self.assertEqual(self.scheduler.summary()['unread'], count)
        self.call('ReadAll')
        self.assertEqual(self.scheduler.summary()['unread'], 0)

    def test_catch_up_persist_and_no_duplicate(self):
        self.add()
        self.advance(7200)
        self.scheduler.close()
        self.reset()
        self.advance(899)
        self.fetch.assert_called_once()
        self.advance(1)
        self.assertEqual(self.fetch.call_count, 2)
        self.assertEqual(self.item()['next'], (self.t+900)*1000)

    def test_reminder_once_history(self):
        rid = self.add(kind='reminder', note='Não esquecer!', at=(self.t+30)*1000, schedule='once')
        self.advance(29)
        self.assertEqual(self.item()['last'], 0)
        self.advance(1)
        self.advance(7200)
        item = self.item()
        self.assertFalse(item['enabled'])
        self.assertEqual(item['next'], 0)
        self.assertEqual(item['status'], 'done')
        self.assertEqual(item['unread'], 1)
        self.assertEqual(item['message'], 'Não esquecer!')
        for i in range(22):
            self.call('Run', rid=rid)
        self.assertEqual(len(self.item()['history']), 20)
        self.assertEqual(self.scheduler.summary()['unread'], 20)
        self.call('Delete',rid=rid)
        self.assertEqual(self.scheduler.summary(),dict(total=0,active=0,running=0,unread=0))
        self.fetch.assert_not_called()

    def test_calendar(self):
        for schedule, days in [('daily',1), ('weekly',7)]:
            first = datetime.fromtimestamp(self.t)+timedelta(hours=1)
            rid = self.add(kind='reminder', schedule=schedule, at=int(first.timestamp()*1000))
            self.advance(3600+2*days*86400+60)
            self.assertEqual(self.item()['unread'], 1)
            self.assertEqual(datetime.fromtimestamp(self.item()['next']/1000), first+timedelta(days=days*3))
            self.call('Delete',rid=rid)
        self.fetch.assert_not_called()

    def test_backoff_pause_resume(self):
        self.fetch.side_effect = ValueError('Informação interna.')
        rid = self.add()
        self.advance()
        self.assertEqual(self.item()['next'], (self.t+1800)*1000)
        self.advance(1800)
        self.assertEqual(self.item()['next'], (self.t+3600)*1000)
        self.advance(3600)
        self.assertEqual(self.item()['status'], 'paused')
        self.assertFalse(self.item()['enabled'])
        self.assertNotIn('interna', str(self.item()))
        self.advance(7200)
        self.assertEqual(self.fetch.call_count,3)
        self.assertRaises(ValueError, self.call,'Run',rid=rid)
        self.call('Resume',rid=rid)
        self.fetch.side_effect = None
        self.advance()
        self.assertTrue(self.item()['enabled'])
        self.assertEqual(self.item()['status'], 'ok')

    def test_cancel_changed_or_deleted_tasks(self):
        for change in ('Pause','PauseAll','Delete','Edit','Project','Lock'):
            with self.subTest(op=change):
                rid = self.add()
                self.scheduler.tick()
                self.assertTrue(self.item()['running'])
                cancel = self.scheduler.job['cancel']
                if change == 'Edit':
                    self.add(rid=rid, kind='reminder')
                elif change == 'Project':
                    self.db.execute("DELETE FROM projects WHERE id='p'")
                    self.scheduler.project_changed('p')
                    self.db.execute("INSERT INTO projects VALUES('p',?)",(str(self.root),))
                    self.db.commit()
                elif change == 'Lock':
                    self.scheduler.close()
                    self.reset()
                else:
                    self.call(change, rid=rid)
                self.assertTrue(cancel.is_set())
                self.finish()
                if self.call('List')['items']:
                    self.assertFalse(self.item()['history'])
                    self.call('Delete', rid=rid)
                self.assertFalse(self.scheduler.summary()['unread'])

    def test_does_not_block_chat_or_run_two_workers(self):
        started = threading.Event()
        stopped = threading.Event()
        def slow(url, cancel):
            started.set()
            cancel.wait(3)
            stopped.set()
            return 'ignorar'
        self.fetch.side_effect = slow
        rid = self.add()
        another = self.add()
        self.scheduler.tick()
        self.assertTrue(started.wait(3))
        self.scheduler.tick()
        self.assertRaises(ValueError, self.call,'Run',rid=another)
        self.assertEqual(self.call('List')['summary']['running'], 1)
        self.call('PauseAll')
        self.assertTrue(stopped.wait(3))
        self.finish()
        self.advance(900)
        self.fetch.assert_called_once()
        self.assertEqual(self.call('List')['summary']['active'], 0)

    def test_reminders_during_checks_and_close(self):
        started = threading.Event()
        stopped = threading.Event()
        def slow(url, cancel):
            started.set()
            cancel.wait(3)
            stopped.set()
            return 'ignorar'
        self.fetch.side_effect = slow
        self.add()
        self.scheduler.tick()
        self.assertTrue(started.wait(3))
        self.add(kind='reminder', note='Neste instante')
        self.scheduler.tick()
        self.assertEqual(self.item()['message'], 'Neste instante')
        self.assertEqual(self.scheduler.summary()['running'], 1)
        self.scheduler.close()
        self.assertTrue(stopped.is_set())
        self.reset()
        self.finish()
        self.assertEqual(self.call('List')['items'][1]['history'], [])

    def test_once_paused_in_flight_and_new_revision(self):
        rid = self.add(schedule='once', at=(self.t+300)*1000)
        self.call('Run', rid=rid)
        self.assertEqual(self.scheduler.summary()['active'], 1)
        self.call('PauseAll')
        self.finish()
        self.assertEqual(self.item()['status'], 'paused')
        self.assertEqual(self.item()['history'], [])
        review = self.preview(rid=rid, name='Novo nome')
        self.call('Resume',rid=rid)
        self.assertRaises(ValueError,self.call,'Approve',token=review['token'])
        self.advance(300)
        self.assertEqual(self.item()['status'],'done')
        self.assertEqual(len(self.item()['history']),1)
        self.advance(300)
        self.assertEqual(self.fetch.call_count,2)

    def test_scheduled_timeout(self):
        self.add()
        self.scheduler.tick()
        self.t += r.TIMEOUT
        self.scheduler.tick()
        self.finish()
        self.assertEqual(self.item()['status'], 'error')

    def test_local_file_and_changed_directory(self):
        directory = self.root/'Notas'
        directory.mkdir()
        path = directory/'a.txt'
        path.write_text('conteúdo privado')
        with patch.object(r.files, '_file', side_effect=AssertionError):
            rid = self.add(kind='file',path='Notas/a.txt')
        self.advance()
        self.assertEqual(self.item()['status'], 'ok')
        path.write_text('conteúdo privado alterado')
        self.advance(900)
        self.assertEqual(self.item()['status'], 'changed')
        self.assertNotIn('privado',''.join(self.db.iterdump()))
        directory.rename(self.root/'Antiga')
        directory.mkdir()
        with patch.object(r.files, '_file', side_effect=AssertionError) as read:
            self.advance(900)
            read.assert_not_called()
        self.assertEqual(self.item()['status'], 'error')
        self.db.execute("UPDATE projects SET folder='' WHERE id='p'")
        self.scheduler.project_changed('p')
        self.assertEqual(self.item()['status'], 'paused')
        self.assertRaises(ValueError, self.call,'Resume',rid=rid)
        self.fetch.assert_not_called()

    def test_scope_and_symlink(self):
        original = self.root/'a.txt'
        original.write_text('a')
        (self.root/'link.txt').symlink_to(original)
        (self.root/'a.pdf').write_text('b')
        for path in ('../a.txt', str(original), 'a.pdf','link.txt','falta.txt','password.txt'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.preview(kind='file', path=path)
        review = self.preview(kind='file', path='a.txt')
        original.rename(self.root/'b.txt')
        original.symlink_to('b.txt')
        self.assertRaises(ValueError, self.call,'Approve',token=review['token'])


if __name__ == '__main__':
    unittest.main()
