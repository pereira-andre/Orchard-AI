"""Private service, isolated database and simulated clock. No live model or network."""
import unittest
from unittest.mock import patch

import mesa_run
import mesa_store
import service
from test_routine_global import AutomationFixture


class ScheduleRecovery(AutomationFixture, unittest.TestCase):
    def item(self):
        return self.call('mesaList', pid='personal')['items'][0]

    def schedule(self, minutes, preview_only=False):
        item = self.item()
        d = dict(pid='personal', circuit=item['id'], revision=item['revision'], minutes=minutes)
        preview = self.call('mesaSchedule', **d)
        if minutes and not preview_only:
            return self.call('mesaSchedule', token=preview['token'], **d)['item']
        return preview

    def control(self):
        return self.call('routineControl')['rows'][0]

    def due(self):
        with self.db:
            self.db.execute('UPDATE orchard_circuits SET due=1')
        self.app.mesa_next=0
        mesa_run.tick(self.app, service.catalog)

    def test_persist_preferred_interval_separate_from_permissions_and_exports(self):
        self.circuit()
        self.schedule(1440)
        self.schedule(0)
        row = self.item()
        self.assertEqual((row['minutes'],row['due'],row['suggestedMinutes']), (0,0,1440))
        self.assertTrue(self.control()['paused'])
        self.assertEqual(self.db.execute('SELECT scope FROM orchard_circuits').fetchone()[0], '')
        self.assertFalse(self.call('mesaInboxList',pid='personal')['items'])
        self.schedule(360, preview_only=True)
        self.assertEqual(self.item(), row)
        self.schedule(360)
        self.call('routinePauseAll')
        self.assertEqual(self.item()['suggestedMinutes'],360)
        doc = self.call('mesaExport', pid='personal', name=row['name'], graph=row['graph'])['text']
        self.assertNotIn('suggestedMinutes', doc)
        copy = self.call('mesaImport', pid='personal', text=doc)
        new = self.call('mesaSave', pid='personal', **copy)['item']
        self.assertEqual((new['suggestedMinutes'],new['minutes']), (0,0))

    def test_existing_schedule_migration_has_no_effect_on_authorization(self):
        self.circuit()
        self.schedule(1440)
        before = self.item()
        with self.db:
            self.db.execute('DROP TABLE orchard_mesa_intervals')
            mesa_store.schema(self.db)
            mesa_store.schema(self.db)
        self.assertEqual(self.item(),before)
        self.schedule(0)
        self.assertEqual(self.item()['suggestedMinutes'],1440)
        self.assertEqual(self.call('routineList')['summary']['active'],0)

    def test_three_errors_send_one_pause_notice_and_resume_preserves_history(self):
        self.circuit()
        self.schedule(1440)
        for i in range(3):
            service.emit.reset_mock()
            self.due()
            self.app.mesa_job.end('PRIVATE_ERROR_DETAIL')
            self.assertEqual(self.s.summary()['unread'], int(i==2))
        summary = self.s.summary()
        self.assertEqual((summary['unread'],summary['active'],summary['running']), (1,0,0))
        calls = [c.kwargs for c in service.emit.call_args_list]
        notices = [e for e in calls if e['event']=='routine']
        self.assertEqual(len(notices),1)
        self.assertEqual(notices[0]['summary'],summary)
        self.assertEqual(notices[0]['alert'],dict(canvas=True,pid='personal'))
        self.assertNotIn('PRIVATE_ERROR_DETAIL',repr(calls))
        self.assertIn('error',calls[-1])
        self.assertFalse(self.call('mesaInboxList',pid='separate')['items'])
        entries = self.call('mesaInboxList',pid='personal')['items']
        self.assertEqual(len(entries),1)
        self.assertIn('A circuit', entries[0]['title'])
        notice = self.call('mesaInboxOpen',pid='personal',entry=entries[0]['id'])
        self.assertNotIn('PRIVATE_ERROR_DETAIL',repr(notice))
        self.assertIn('três',notice['message'])
        self.assertEqual(self.s.summary()['unread'],0)
        self.assertEqual(self.item()['suggestedMinutes'],1440)
        self.assertTrue(self.control()['paused'])
        self.schedule(1440,preview_only=True)
        self.assertFalse(self.control()['enabled'])
        self.schedule(1440)
        row=self.control()
        self.assertTrue(row['enabled'] and row['failed'])
        self.assertFalse(row['paused'])
        self.due()
        self.app.mesa_job.end()
        self.assertFalse(self.control()['failed'])

    def test_changed_access_pauses_before_start_and_signals_new_count(self):
        self.circuit()
        with self.db:
            self.db.execute("""UPDATE orchard_circuits SET scope='{"team":{"item":{}}}'""")
        service.emit.reset_mock()
        self.due()
        self.assertIsNone(getattr(self.app,'mesa_job',None))
        self.assertTrue(self.control()['paused'])
        signals = [e.kwargs for e in service.emit.call_args_list if e.kwargs['event']=='routine']
        self.assertEqual(signals[-1]['summary']['active'],0)
        self.assertEqual(signals[-1]['summary']['unread'],1)
        entry = self.call('mesaInboxList',pid='personal')['items'][0]
        self.assertIn('equipa',self.call('mesaInboxOpen',pid='personal',entry=entry['id'])['message'])
        self.assertIn('equipa',self.item()['last'])
        self.fetch.assert_not_called()
