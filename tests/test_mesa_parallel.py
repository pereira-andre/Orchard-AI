"""Concurrent authorized input branches, exercised without network traffic."""
import threading
import unittest

import mesa_run
import service
import test_mesa_run as harness
from test_mesa_run import node, edge, OUT, FILE, SITE


def sources(count=2):
    roots = [node('n'+str(i),'site',url='https://example.org/'+str(i)) for i in range(count)]
    return dict(nodes=roots+[node('m','merge'),OUT],
                edges=[edge(n['id'],'m') for n in reversed(roots)]+[edge('m','out')])


class Parallel(unittest.TestCase):
    def setUp(self):
        r = self.r = harness.MesaRun()
        self.addCleanup(r.doCleanups)
        r.setUp()
        self.call = r.call

    def start(self, graph):
        args = dict(graph=graph,parallel=True)
        review = self.call('mesaReview', **args)
        self.assertIn('parallelReads',self.call('mesaCheck', **args))
        return self.call('mesaRun',token=review['token'],**args)['job']

    def test_limit_three_and_ordered_merge(self):
        graph = sources(5)
        lock, release, full = threading.Lock(), threading.Event(), threading.Event()
        self.addCleanup(release.set)
        active, peak = set(), []
        def read(url, cancel):
            with lock:
                active.add(url)
                peak.append(len(active))
                if len(active)==3:
                    full.set()
            if not release.wait(5):
                raise ValueError('timeout')
            with lock:
                active.remove(url)
            return url.split('/')[-1]
        self.r.fetch.side_effect = read
        self.start(graph)
        self.r.step()
        self.assertTrue(full.wait(3))
        self.assertEqual(self.r.fetch.call_count,3)
        release.set()
        result = self.r.complete()
        self.assertEqual(result['state'],'done')
        self.assertEqual(result['text'], '4\n\n3\n\n2\n\n1\n\n0')
        self.assertEqual(max(peak),3)
        self.assertEqual(self.r.fetch.call_count,5)

    def test_review_binds_strategy_and_excludes_step_or_gate(self):
        graph = sources()
        expected = ['n0','n1']
        self.assertEqual(self.call('mesaCheck',graph=graph)['parallelReads'],expected)
        self.assertEqual(self.call('mesaCheck',graph=graph,parallel=False)['parallelReads'],[])
        self.assertEqual(self.call('mesaCheck',graph=graph,target='m')['parallelReads'],[])
        token = self.call('mesaReview',graph=graph,parallel=False)['token']
        with self.assertRaises(ValueError):
            self.call('mesaRun',graph=graph,parallel=True,token=token)
        args=dict(graph=graph,stepwise=True,parallel=True)
        review=self.call('mesaReview',**args)
        job=self.call('mesaRun',**args,token=review['token'])['job']
        self.r.step()
        self.assertFalse(self.r.app.mesa_job.read_ids)
        self.call('mesaStop',job=job)
        graph['nodes'].append(node('gate','approval',question='OK?'))
        graph['edges'][-1:] = [edge('m','gate'),edge('gate','out')]
        self.assertEqual(self.call('mesaCheck',graph=graph)['parallelReads'],[])
        self.r.fetch.assert_not_called()

    def test_failure_discards_other_results(self):
        def read(url,cancel):
            if url.endswith('/1'):
                raise ValueError('Controlled failure')
            cancel.wait(3)
            return 'Never deliver'
        self.r.fetch.side_effect=read
        self.start(sources())
        result=self.r.complete()
        self.assertEqual((result['state'],result['node']),('error','n1'))
        self.assertNotIn('Never deliver',str(result))
        self.assertFalse(self.call('mesaInboxList')['items'])

    def test_cancel_starts_no_further_reads(self):
        self.r.fetch.side_effect=lambda url,cancel: 'test' if cancel.wait(2) else 'timeout'
        job=self.start(sources(6))
        self.r.step()
        self.call('mesaStop',job=job)
        self.assertEqual(self.r.events()[-1]['state'],'stopped')
        self.assertLessEqual(self.r.fetch.call_count,3)

    def test_daily_mixed_sources_keep_approved_mode(self):
        graph=dict(nodes=[FILE,SITE,node('m','merge'),OUT],
                   edges=[edge('file','m'),edge('site','m'),edge('m','out')])
        item=self.call('mesaSave',graph=graph,name='Summary')['item']
        options=dict(circuit=item['id'],revision=item['revision'],minutes=1440,parallel=True)
        review=self.call('mesaSchedule',**options)
        self.call('mesaSchedule',token=review['token'],**options)
        with self.r.app.db:
            self.r.app.db.execute('UPDATE orchard_circuits SET due=0')
        self.r.read.return_value='A'
        self.r.fetch.return_value='B'
        mesa_run.tick(self.r.app,service.catalog)
        self.assertEqual(self.r.app.mesa_job.read_ids,{'file','site'})
        self.assertEqual(self.r.complete()['state'],'scheduled')
        item=self.call('mesaList')['items'][0]
        self.assertEqual(item['minutes'],1440)
        self.assertEqual(item['last'],'A\n\nB')

    def test_finished_read_visible_on_failure_but_payload_is_discarded(self):
        release=threading.Event()
        self.addCleanup(release.set)
        def read(url,cancel):
            if url.endswith('/1'):
                return 'Never deliver'
            release.wait(5)
            raise ValueError('Controlled failure')
        self.r.fetch.side_effect=read
        self.start(sources())
        self.r.step()
        self.r.step()
        self.assertIn('n1',self.r.app.mesa_job.buffer)
        release.set()
        result=self.r.complete()
        self.assertEqual(result['state'],'error')
        self.assertEqual(result['finishedReads'],['n1'])
        self.assertNotIn('Never deliver',str(self.r.events()))
        self.assertNotIn('n1',self.r.app.mesa_retry['values'])

    def test_cancel_after_buffered_reads(self):
        self.r.fetch.side_effect=lambda url,cancel: 'Discard this'
        job=self.start(sources())
        self.r.step()
        self.r.step()
        self.call('mesaStop',job=job)
        event=self.r.events()[-1]
        self.assertEqual(event['state'],'stopped')
        self.assertEqual(len(event['finishedReads']),1)
        self.assertNotIn('Discard this',str(self.r.events()))
