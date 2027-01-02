"""Cross-project pause and manual run timing. Only private fixtures and simulated time."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import mesa_run
import mesa_store
import orchard_flows
import service


class AutomationFixture:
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


class GlobalPause(AutomationFixture, unittest.TestCase):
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


class ControlCenter(AutomationFixture, unittest.TestCase):
    def item(self, kind):
        return next(r for r in self.call('routineControl')['rows'] if r['kind'] == kind)

    def ref(self, kind):
        row = self.item(kind)
        return {key:row[key] for key in ('pid','key','version')}

    def review(self, kind, intent):
        ref = self.ref(kind)
        grant = self.call('routineControlReview', **ref, intent=intent)
        return dict(**ref, token=grant['token'])

    def test_local_resources_and_sanitized_task_list(self):
        import control_center
        self.routine(note='PRIVATE_NOTE')
        self.rule()
        self.circuit()
        with patch.object(control_center.model_choice, '_ram', return_value=(8<<30, 2<<30)), \
                patch.object(service.catalog, 'available', side_effect=AssertionError), \
                patch.object(self.app, 'start_model', side_effect=AssertionError):
            data = self.call('routineControl', view='resources')
        self.assertEqual({i['kind'] for i in data['rows']}, {'routine','flow','circuit'})
        self.assertEqual((data['resources']['ramMiB'],data['resources']['availableMiB']),(8192,2048))
        for key in ('PRIVATE_NOTE', 'rootChain', 'prompt', 'chains', 'scope', 'graph'):
            self.assertNotIn(key, str(data))
        with patch.object(control_center.model_choice, '_ram', side_effect=OSError), \
                patch.object(control_center.shutil, 'disk_usage', side_effect=OSError):
            data = self.call('routineControl', view='resources')
        self.assertIsNone(data['resources']['ramMiB'])
        self.assertIsNone(data['resources']['freeMiB'])
        self.fetch.assert_not_called()

    def test_grants_bound_to_action_version_project_and_window(self):
        self.routine()
        self.s.tick()
        ref = self.ref('routine')
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **ref)
        grant = self.review('routine', 'run')
        with self.assertRaises(ValueError):
            self.call('routineControlResume', **grant)
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **grant)
        grant = self.review('routine', 'run')
        self.call('routineWindow', visible=False)
        with self.assertRaises(ValueError):
            self.call('routineControl')
        self.call('routineWindow', visible=True)
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **grant)
        grant = self.review('routine', 'run')
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **{**grant, 'pid':'separate'})
        self.call('routineControlPause', **ref)
        record = self.call('routineControlRead', **self.ref('routine'))
        self.assertFalse(record['item']['enabled'])
        self.assertTrue(record['access'])
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **grant)
        grant = self.review('routine', 'resume')
        self.call('routineControlResume', **grant)
        grant = self.review('routine', 'run')
        self.t += 120_000
        self.call('routineControlRun', **grant)
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **grant)
        record = self.call('routineControlRead', **self.ref('routine'))
        self.assertEqual(len(record['history']),2)
        self.assertEqual(record['item']['due'],self.t+3_480_000)

    def test_completion_cannot_override_cancel_or_cancel_the_next_run(self):
        self.s.fetch = lambda *_:'Discarded result'
        self.routine(kind='site', url='https://example.test')
        self.s.tick()
        ref = self.ref('routine')
        self.assertTrue(self.item('routine')['running'])
        self.call('routineControlCancel', **ref)
        self.s.complete(*self.app.inbox.get(timeout=5)[1:])
        self.assertTrue(self.item('routine')['enabled'])
        self.assertFalse(self.item('routine')['running'])
        record = self.call('routineControlRead', **self.ref('routine'))
        self.assertEqual([r['status'] for r in record['history']], ['stopped'])
        self.t += 3_600_000
        self.s.tick()
        with self.assertRaises(ValueError):
            self.call('routineControlCancel', **ref)
        self.s.complete(*self.app.inbox.get(timeout=5)[1:])
        self.assertEqual(self.item('routine')['due'],self.t+3_600_000)

    def test_rules_recheck_scope_and_task_permissions(self):
        self.rule()
        self.call('routineControlPause', **self.ref('flow'))
        info = self.call('routineControlRead', **self.ref('flow'))
        self.assertIn('MD', info['access'])
        self.assertIn('documents', info['access'])
        grant = self.review('flow','resume')
        self.assertFalse(self.item('flow')['enabled'])
        self.call('routineControlResume', **grant)
        self.assertTrue(self.item('flow')['enabled'])
        self.call('routineControlRun', **self.review('flow', 'run'))
        self.assertTrue(self.item('flow')['running'])
        self.call('routineControlCancel', **self.ref('flow'))
        with patch.object(orchard_flows,'_output',side_effect=AssertionError):
            orchard_flows.completed(self.app,*self.app.inbox.get(timeout=5)[1:])
        self.assertTrue(self.item('flow')['enabled'])
        self.assertFalse(self.item('flow')['running'])
        self.call('routineControlPause', **self.ref('flow'))
        grant = self.review('flow','resume')
        self.db.execute("UPDATE projects SET folder='' WHERE id='separate'")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.call('routineControlResume', **grant)
        self.assertFalse(self.item('flow')['enabled'])
        history = self.call('routineControl', view='activity', pid='separate')['events']
        self.assertTrue(history)
        self.assertEqual({h['pid'] for h in history}, {'separate'})

    def test_canvas_cancel_retains_schedule_and_only_latest_output(self):
        circuit = self.circuit()
        for i in range(12):
            self.t += 3_600_000
            with patch.object(mesa_store, '_now', return_value=self.t), \
                    patch.object(mesa_run.time, 'monotonic', return_value=self.t/1000):
                mesa_run.tick(self.app, service.catalog)
            job = self.app.mesa_job
            if i == 0:
                self.call('routineControlCancel', **self.ref('circuit'))
                self.assertTrue(job.cancelled.is_set())
                self.assertEqual(self.item('circuit')['revision'],circuit['revision'])
                self.assertTrue(self.item('circuit')['enabled'])
                self.assertFalse(self.item('circuit')['failed'])
            else:
                job.output.append('sensitive item '+str(i))
                job.end(error='simulated error' if i == 11 else '')
        ref = self.ref('circuit')
        record = self.call('routineControlRead', **ref)
        self.assertTrue(record['item']['failed'])
        self.assertEqual(len(record['history']),10)
        self.assertIn('simulated error',record['history'][0]['message'])
        self.assertNotIn('sensitive item',str(record))
        with self.assertRaises(ValueError):
            self.call('routineControlReview', **ref, intent='run')
        self.call('routineControlPause', **ref)
        self.assertFalse(self.item('circuit')['enabled'])
        with self.assertRaises(ValueError):
            self.call('routineControlPause', **ref)
        with self.db:
            self.db.execute('DELETE FROM orchard_circuits')
        self.assertEqual(self.db.execute('SELECT count(*) FROM orchard_circuit_history').fetchone()[0],0)

    def test_agent_cancel_sanitizes_chat_and_cannot_target_later_agent(self):
        self.app.active = dict(agent=True,cid='chat',pid='personal',text='PRIVATE_INPUT')
        ref = self.ref('agent')
        self.assertNotIn('PRIVATE_INPUT', str(self.call('routineControl')))
        self.app.active = dict(agent=True,cid='chat',pid='personal',text='NEW_INPUT')
        with patch.object(self.app, 'stop') as stop:
            with self.assertRaises(ValueError):
                self.call('routineControlCancel', **ref)
            stop.assert_not_called()
            self.call('routineControlCancel', **self.ref('agent'))
            stop.assert_called_once_with()
        self.app.active = None

    def test_expired_discarded_or_modified_grants_never_run(self):
        self.routine()
        self.s.tick()
        self.s.monotonic = lambda: self.t / 1000
        grant = self.review('routine', 'run')
        self.t += 181_000
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **grant)
        grant = self.review('routine', 'run')
        self.call('routineControlReview', intent='discard', token=grant['token'])
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **grant)
        grant = self.review('routine', 'run')
        with self.assertRaises(ValueError):
            self.call('routineControlRun', **grant, url='https://example.test')
        self.assertEqual(self.db.execute('SELECT count(*) FROM routine_history').fetchone()[0],1)

    def test_manual_flow_cancel_is_scoped_to_one_worker(self):
        self.rule()
        orchard_flows.tick(self.app)
        ref = self.ref('flow')
        self.call('routineControlCancel', **ref)
        orchard_flows.completed(self.app,*self.app.inbox.get(timeout=5)[1:])
        self.call('routineControlRun', **self.review('flow', 'run'))
        with self.assertRaises(ValueError):
            self.call('routineControlCancel', **ref)
        self.assertFalse(self.app.flow_job[1].is_set())
        self.call('routineControlCancel', **self.ref('flow'))
        orchard_flows.completed(self.app,*self.app.inbox.get(timeout=5)[1:])

    def test_circuit_rename_keeps_active_run_schedule_and_history(self):
        circuit = self.circuit()
        with self.db:
            self.db.execute('UPDATE orchard_circuits SET due=1')
        mesa_run.tick(self.app, service.catalog)
        job = self.app.mesa_job
        before = self.ref('circuit')
        current = self.call('mesaSave', pid='personal', circuit=circuit['id'], revision=circuit['revision'],
                            name='Renamed', graph=circuit['graph'])['item']
        self.assertIs(job, self.app.mesa_job)
        self.assertNotEqual(circuit['revision'], current['revision'])
        self.assertRaises(ValueError, self.call, 'routineControlPause', **before)
        self.assertRaises(ValueError, self.call, 'mesaSave', pid='personal', circuit=current['id'],
                          revision=current['revision'], name='Different', graph=dict(nodes=[], edges=[]))
        job.output.append('Finished')
        job.end()
        record = self.call('routineControlRead', **self.ref('circuit'))
        self.assertTrue(record['item']['enabled'])
        self.assertEqual(record['item']['name'], 'Renamed')
        self.assertEqual(record['item']['due'], current['due'])
        self.assertEqual(record['history'][0]['message'], 'Finished')

    def test_circuit_rejection_is_a_private_review_outcome(self):
        self.circuit()
        with self.db:
            self.db.execute('UPDATE orchard_circuits SET due=1')
        mesa_run.tick(self.app, service.catalog)
        self.app.mesa_job.end('PRIVATE_FEEDBACK', rejected=True)
        record = self.call('routineControlRead', **self.ref('circuit'))
        self.assertTrue(record['item']['enabled'])
        self.assertTrue(record['item']['rejected'])
        self.assertFalse(record['item']['failed'])
        self.assertEqual(record['history'][0]['status'], 'rejected')
        self.assertNotIn('PRIVATE_FEEDBACK', repr(record))
        self.assertNotIn('PRIVATE_FEEDBACK', repr(self.call('routineControl', view='activity')))

    def test_circuit_edit_discards_previous_failure_and_history(self):
        circuit = self.circuit()
        with self.db:
            self.db.execute('UPDATE orchard_circuits SET due=1')
        mesa_run.tick(self.app, service.catalog)
        self.app.mesa_job.end(error='Previous graph')
        self.assertTrue(self.item('circuit')['failed'])
        circuit['graph']['nodes'][0]['config']['text'] = 'Two'
        self.call('mesaSave', pid='personal', circuit=circuit['id'], revision=circuit['revision'],
                  name='Edited', graph=circuit['graph'])
        record = self.call('routineControlRead', **self.ref('circuit'))
        self.assertFalse(record['item']['enabled'])
        self.assertFalse(record['item']['failed'])
        self.assertEqual(record['history'], [])
