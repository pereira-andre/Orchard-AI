"""Integration with an isolated Orchard service. No live model or network."""
import json
import unittest
from unittest.mock import patch

import mesa_history
import mesa_run
import service
import vault
import test_mesa_run as harness
from test_mesa_run import TEXT, OUT, node, edge, chain
from test_mesa_nested import nested


def decision(value):
    return dict(nodes=[dict(node('privateID','text',text=value), name='Private label'),
                       node('branch','condition',op='contains',contains='Sensitive'),OUT,node('other','output')],
                edges=[edge('privateID','branch'),edge('branch','out','yes'),edge('branch','other','no')])


class History(unittest.TestCase):
    def setUp(self):
        self.runner = harness.MesaRun()
        self.addCleanup(self.runner.doCleanups)
        self.runner.setUp()
        self.app, self.call = self.runner.app, self.runner.call

    def execute(self, graph, **data):
        args=dict(graph=graph,**data)
        review=self.call('mesaReview',**args)
        self.call('mesaRun',token=review.get('token'),recordHistory=True,**args)
        return self.runner.complete()

    def recent(self):
        return self.call('mesaHistoryList')['items']

    def read(self):
        return self.call('mesaHistoryRead',run=self.recent()[0]['id'])

    def test_direct_calls_do_not_record_without_explicit_selection(self):
        for opts in ({}, {'recordHistory':False}):
            self.call('mesaRun',graph=chain(TEXT,OUT),**opts)
            self.assertEqual(self.runner.complete()['state'],'done')
        self.assertEqual(self.recent(),[])

    def test_partial_run_and_error_location_inside_embedded_circuit(self):
        self.execute(chain(TEXT,node('fn','fn',op='trim'),OUT),target='fn')
        self.assertIs(self.read()['partial'],True)
        done=self.execute(nested(node('bad','extract',path='x')))
        self.assertEqual(done['state'],'error')
        trace=self.read()
        failed=[trace['nodes'][e['node']]['kind'] for e in trace['events'] if e['status']=='error']
        self.assertEqual(failed,['extract'])
        self.assertIs(trace['partial'],False)

    def test_decisions_without_user_content_or_identifiers(self):
        for value,port in [('Sensitive material','yes'),('Confidential','no')]:
            self.assertEqual(self.execute(decision(value))['state'],'done')
            public=self.recent()[0]
            self.assertEqual((public['status'],public['steps']),('done',4))
            trace=self.read()
            self.assertEqual(trace['nodes'][1]['kind'],'condition')
            self.assertEqual(trace['events'][1]['port'],port)
            self.assertEqual(sum(e['status']=='skipped' for e in trace['events']),1)
            self.assertTrue(all(0<=e['duration']<=e['at']<=public['elapsed'] for e in trace['events']))
            raw=repr([tuple(r) for r in self.app.db.execute('SELECT * FROM orchard_mesa_runs')])
            for marker in ('Sensitive','Confidential','Private label','privateID','input','config','member'):
                self.assertNotIn(marker,raw)
        self.assertEqual(len(self.recent()),2)
        self.assertFalse(self.call('mesaHistoryList',pid='personal')['items'])
        with self.assertRaises(ValueError):
            self.call('mesaHistoryRead',pid='personal',run=self.recent()[0]['id'])
        self.app.request_engine.assert_not_called()
        self.runner.fetch.assert_not_called()

    def test_nested_diagram_is_self_contained_and_read_only(self):
        graph=nested(node('work','fn',op='upper'))
        self.assertEqual(self.execute(graph)['state'],'done')
        record=self.read()
        self.assertTrue(any(n['nested'] for n in record['nodes']))
        self.assertEqual(len(record['nodes']),len(record['events']))
        self.assertEqual(len(record['edges']),len(record['nodes'])-1)
        with patch.object(mesa_run,'Run',side_effect=AssertionError):
            self.assertEqual(self.read(),record)
        self.assertFalse(self.call('mesaInboxList')['items'])

    def test_stopped_error_and_rejection_are_recorded_without_the_reason(self):
        graph=chain(TEXT,OUT)
        job=self.call('mesaRun',graph=graph,stepwise=True,recordHistory=True)['job']
        self.runner.step()
        self.call('mesaStop',job=job)
        self.assertEqual(self.recent()[0]['status'],'stopped')
        self.assertTrue(self.read()['events'][0]['waited'])
        for rejected in (False,True):
            self.call('mesaRun',graph=graph,recordHistory=True)
            self.runner.step()
            self.app.mesa_job.end('PRIVATE_ERROR',rejected=rejected)
            self.assertEqual(self.recent()[0]['status'],'rejected' if rejected else 'error')
            self.assertNotIn('PRIVATE_ERROR',repr(self.read()))
            self.runner.step()  # Discard late completion of a cancelled step.
        self.assertEqual(len(self.recent()),3)

    def test_automatic_history_and_circuit_deletion(self):
        row=self.call('mesaSave',graph=chain(TEXT,OUT),name='Morning review')['item']
        data=dict(circuit=row['id'],revision=row['revision'],minutes=60)
        token=self.call('mesaSchedule',**data)['token']
        current=self.call('mesaSchedule',**data,token=token)['item']
        with self.app.db:
            self.app.db.execute('UPDATE orchard_circuits SET due=0')
        mesa_run.tick(self.app,service.catalog)
        self.runner.complete()
        self.assertTrue(self.recent()[0]['automatic'])
        self.assertEqual(self.recent()[0]['name'],'Morning review')
        self.assertNotIn('Morning review',json.dumps(self.read()))
        self.assertEqual(self.read()['events'][-1]['status'],'done')
        data=dict(circuit=row['id'],revision=current['revision'])
        self.call('mesaDelete',**data)
        self.assertEqual(self.recent(),[])

    def test_bounded_history_and_clear_requires_review_of_same_rows(self):
        graph=chain(TEXT,OUT)
        self.execute(graph,pid='personal')
        self.execute(graph)
        token=self.call('mesaHistoryClear')['token']
        self.execute(graph)
        with self.assertRaises(ValueError):
            self.call('mesaHistoryClear',token=token)
        for _ in range(mesa_history.LIMIT):
            self.execute(graph)
        self.assertEqual(len(self.recent()),mesa_history.LIMIT)
        self.assertEqual(self.app.db.execute('SELECT COUNT(*) FROM orchard_mesa_runs').fetchone()[0],
                         mesa_history.LIMIT+1)
        token=self.call('mesaHistoryClear')['token']
        with self.assertRaises(ValueError):
            self.call('mesaHistoryClear',pid='personal',token=token)
        token=self.call('mesaHistoryClear')['token']
        self.call('mesaHistoryClear',token=token)
        self.assertFalse(self.recent())
        self.assertEqual(len(self.call('mesaHistoryList',pid='personal')['items']),1)
        with self.assertRaises(ValueError):
            self.call('mesaHistoryClear',token=token)

    def test_history_storage_error_does_not_change_success_or_store_partial_data(self):
        with self.app.db:
            self.app.db.execute("""CREATE TRIGGER reject_history BEFORE INSERT ON orchard_mesa_runs
                                  BEGIN SELECT RAISE(ABORT,'History write failed'); END""")
        self.assertEqual(self.execute(chain(TEXT,OUT))['state'],'done')
        self.assertEqual(self.recent(),[])

    @unittest.skipUnless(vault.available(), 'Vault requires libsodium')
    def test_encrypted_history_survives_immediate_lock_and_clear(self):
        key='Temporary history vault test'
        self.app.db=vault.enable(self.app.db,self.app.base,key)
        self.assertEqual(self.execute(decision('Sensitive sample'))['state'],'done')
        # No subsequent service request may be needed to publish a run.
        self.app.action(dict(action='vaultLock'))
        self.app._open(key)
        trace=self.read()
        self.assertEqual(trace['events'][1]['port'],'yes')
        self.assertNotIn('Sensitive',repr(trace))
        token=self.call('mesaHistoryClear')['token']
        self.call('mesaHistoryClear',token=token)
        self.app.action(dict(action='vaultLock'))
        self.app._open(key)
        self.assertFalse(self.recent())

    @unittest.skipUnless(vault.available(), 'Vault requires libsodium')
    def test_failed_vault_write_preserves_run_and_previous_history(self):
        key='Temporary history vault test'
        self.app.db=vault.enable(self.app.db,self.app.base,key)
        self.assertEqual(self.execute(chain(TEXT,OUT))['state'],'done')
        before=self.recent()
        self.assertEqual(len(before),1)
        with patch.object(vault,'_publish',side_effect=OSError('Disk full')) as publish:
            self.assertEqual(self.execute(decision('Sensitive sample'))['state'],'done')
            publish.assert_called_once()
        self.assertEqual(self.recent(),before)
        self.app.action(dict(action='vaultLock'))
        self.app._open(key)
        self.assertEqual(self.recent(),before)

    def test_history_does_not_commit_an_existing_transaction(self):
        db=self.app.db
        run=mesa_run.Run(self.app,self.runner.pid,service.catalog,graph=chain(TEXT,OUT))
        db.execute('BEGIN')
        run.trace.finish(run,'done')
        self.assertTrue(db.in_transaction)
        self.assertEqual(db.execute('SELECT COUNT(*) FROM orchard_mesa_runs').fetchone()[0],1)
        db.rollback()
        self.assertFalse(self.recent())

    def test_parallel_nodes_keep_independent_durations_and_no_conversation_data(self):
        graph=chain(TEXT,OUT)
        run=mesa_run.Run(self.app,self.runner.pid,service.catalog,graph=graph)
        trace=mesa_history.Trace(run)
        with patch.object(trace,'elapsed',side_effect=[2,10,14,24,30]):
            for ident in ('input','out'):
                trace.event('node',node=ident,status='running',input='unseen')
            for ident in ('out','input'):
                trace.event('node',node=ident,status='done',text='unseen')
            trace.finish(run,'done')
        events=self.read()['events']
        self.assertEqual([(e['node'],e['duration']) for e in events],[(1,4),(0,22)])
        self.assertNotIn('unseen',repr(events))

    def test_out_of_order_read_completions_appear_once_and_never_repeat_io(self):
        import threading
        first = threading.Event()
        self.addCleanup(first.set)
        def fake(url,cancel):
            if url.endswith('0'):
                self.assertTrue(first.wait(8))
            return 'SECRET_' + url[-1]
        self.runner.fetch.side_effect = fake
        graph = dict(nodes=[node('a','site',url='https://example.org/0'),
                            node('b','site',url='https://example.org/1'),node('combine','merge'),OUT],
                     edges=[edge('a','combine'),edge('b','combine'),edge('combine','out')])
        review=self.call('mesaReview',graph=graph,parallel=True)
        self.call('mesaRun',graph=graph,parallel=True,token=review['token'],recordHistory=True)
        self.runner.step()  # Start both reads.
        self.runner.step()  # The second source has already returned.
        first.set()
        self.assertEqual(self.runner.complete()['state'],'done')
        record=self.read()
        self.assertEqual([e['node'] for e in record['events']],[1,0,2,3])
        self.assertNotIn('SECRET',repr(record))
        self.assertNotIn('example.org',repr(record))
        self.assertEqual(self.runner.fetch.call_count,2)
