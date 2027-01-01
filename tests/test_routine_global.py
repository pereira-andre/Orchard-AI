"""Cross-project pause and manual run timing. Only private fixtures and simulated time."""
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import mesa_run
import mesa_store
import orchard_flows
import service


class GlobalPause(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(service, 'emit'))
        self.enterContext(patch.object(service.model_manager.Manager, 'startup'))
        self.fetch = self.enterContext(patch.object(orchard_flows.monitor, 'fetch', side_effect=AssertionError))
        self.app = service.Orchard(base / 'profile')
        self.addCleanup(self.close)
        self.db = self.app.db
        folder = base / 'documents'
        folder.mkdir()
        (folder / 'sample.txt').write_text('Read only on approval')
        with self.db:
            self.db.execute("INSERT INTO projects VALUES('separate','Separate',?,'')", (str(folder),))
        self.s = self.app.scheduler
        self.t = 1_800_000_000_000
        self.s.clock = lambda: self.t / 1000
        self.enterContext(patch.object(orchard_flows, 'now', side_effect=lambda:self.t))

    def close(self):
        self.app.suspend_extensions()
        self.app.scheduler.close()
        self.app.db.close()

    def call(self, operation, **fields):
        with self.db:
            return self.app.action(dict(action=operation, **fields))

    def routine(self, **fields):
        item = dict(kind='reminder', pid='personal', name='Session', schedule='interval', minutes=60)
        review = self.call('routinePreview', item={**item, **fields})
        return self.call('routineApprove', token=review['token'])['items'][0]

    def rule_review(self):
        return self.call('flowReview', pid='separate', kind='folder', path='.', format='md',
                         schedule='interval', minutes=60)['token']

    def rule(self):
        return self.call('hubApply', pid='separate', token=self.rule_review(), confirmed=True)['rid']

    def circuit(self):
        graph = dict(nodes=[dict(id='x', type='text', config=dict(text='One')),
                            dict(id='y', type='output')], edges=[{'from':'x', 'to':'y', 'port':'out'}])
        c = self.call('mesaSave', pid='personal', graph=graph, name='A circuit')['item']
        request = dict(pid='personal', circuit=c['id'], revision=c['revision'], minutes=60)
        review = self.call('mesaSchedule', **request)
        return self.call('mesaSchedule', **request, token=review['token'])['item']

    def test_only_circuit_is_visible_and_authorization_revoked(self):
        circuit = self.circuit()
        self.assertEqual(self.call('routineList')['summary']['active'], 1)
        request = dict(pid='personal', circuit=circuit['id'], revision=circuit['revision'], minutes=360)
        review = self.call('mesaSchedule', **request)
        self.assertEqual(self.call('routinePauseAll')['summary']['active'], 0)
        row = self.db.execute('SELECT minutes,due,scope,revision FROM orchard_circuits').fetchone()
        self.assertEqual(tuple(row)[:3], (0,0,''))
        self.assertNotEqual(row['revision'], circuit['revision'])
        with self.assertRaises(ValueError):
            self.call('mesaSchedule', **request, token=review['token'])

    def test_all_projects_no_queued_reads_or_reactivation(self):
        self.routine()
        self.rule()
        self.circuit()
        token = self.rule_review()
        self.assertEqual(self.call('routineList')['summary']['active'], 3)
        self.app.window_visible = False
        self.app.prefs['routineBackground'] = True
        stopped = self.call('routinePauseAll')['summary']
        self.assertEqual((stopped['active'], stopped['running']), (0,0))
        self.app.window_visible = True
        with self.assertRaises(ValueError):
            self.call('hubApply', pid='separate', token=token, confirmed=True)
        self.t += 7 * 86400000
        self.s.tick()
        orchard_flows.tick(self.app)
        with patch.object(mesa_store, '_now', return_value=self.t):
            mesa_store.tick(self.app, lambda *_:self.fail('Unexpected scheduled run'))
        self.assertFalse(self.db.execute('SELECT * FROM routine_history').fetchall())
        self.assertFalse(getattr(self.app, 'flow_job', None))
        self.fetch.assert_not_called()

    def test_cancelled_workers_drop_late_reads(self):
        rid = self.rule()
        orchard_flows.tick(self.app)
        op, _, cancel, data, error = self.app.inbox.get(timeout=5)
        self.assertEqual(op,'flow')
        self.assertFalse(error)
        self.circuit()
        self.db.execute("UPDATE orchard_circuits SET due=1")
        self.db.commit()
        mesa_run.tick(self.app, service.catalog)
        task = self.app.mesa_job
        self.assertTrue(task.automatic)
        self.assertEqual(self.call('routinePauseAll')['summary']['running'],0)
        self.assertTrue(task.cancelled.is_set())
        self.assertTrue(cancel.is_set())
        with patch.object(orchard_flows, '_output', side_effect=AssertionError):
            orchard_flows.completed(self.app, rid, cancel, data, error)
        task.advance(None, '')
        self.assertFalse(self.db.execute('SELECT * FROM orchard_jobs').fetchall())
        self.assertEqual(tuple(self.db.execute('SELECT failures,last FROM orchard_circuits').fetchone()),(0,''))

    def test_active_agent_is_stopped_and_chat_is_preserved(self):
        for key in ('agent','team','program'):
            self.app.active = {key:True}
            with patch.object(self.app,'stop') as stop:
                self.assertEqual(self.call('routineList')['summary']['running'],1)
                self.call('routinePauseAll')
                stop.assert_called_once_with()
        self.app.active = {'agent':False}
        with patch.object(self.app,'stop') as stop:
            self.call('routinePauseAll')
            stop.assert_not_called()
        self.app.active = None

    def test_manual_run_preserves_future_slot_even_after_a_failed_read(self):
        reminder = self.routine()
        self.s.tick()
        site = self.routine(kind='site', url='https://example.test')
        self.s.fetch = lambda *_:'Test'
        self.s.tick()
        self.s.complete(*self.app.inbox.get(timeout=5)[1:])
        expected = self.t + 3600000
        self.t += 1800000
        self.call('routineRun',rid=reminder['rid'])
        self.s.fetch = lambda *_:None
        self.call('routineRun',rid=site['rid'])
        self.s.complete(*self.app.inbox.get(timeout=5)[1:])
        for item in self.call('routineList')['items']:
            self.assertEqual(item['next'],expected)
            self.assertEqual(item['last'],self.t)
        self.assertEqual(self.s._get(site['rid'])['failures'],1)

    def test_manual_rule_run_preserves_slot_without_creating_a_second_job(self):
        rid = self.rule()
        orchard_flows.tick(self.app)
        orchard_flows.completed(self.app,*self.app.inbox.get(timeout=5)[1:])
        expected = self.t + 3600000
        self.t += 1800000
        self.call('flowRun',pid='separate',rid=rid,confirmed=True)
        with self.assertRaises(ValueError):
            self.call('flowRun',pid='separate',rid=rid,confirmed=True)
        orchard_flows.completed(self.app,*self.app.inbox.get(timeout=5)[1:])
        item = self.call('flowList',pid='separate')[0]
        self.assertEqual(item['due'],expected)
        self.assertEqual(len(item['history']),2)
