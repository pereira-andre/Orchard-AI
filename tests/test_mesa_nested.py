"""Real service event loop and temporary database, with controlled model and file replies."""
import json
import unittest

import test_mesa_run as harness
from test_mesa_run import TEXT, OUT, FILE, node, edge, chain


def embed(graph, ident='box'):
    return node(ident, 'subcircuit', name='Inner design', design=json.dumps(graph))


def nested(*nodes):
    child = chain(node('initial','text',text='unused'), *nodes, OUT)
    return chain(TEXT, embed(chain(node('start','text'), embed(child), OUT)), OUT)


class NestedRuns(unittest.TestCase):
    def setUp(self):
        # Reuse the service fixture without rerunning its existing test suite.
        self.runner = harness.MesaRun()
        self.addCleanup(self.runner.doCleanups)
        self.runner.setUp()
        self.app = self.runner.app
        self.call = self.runner.call

    def until_waiting(self):
        for _ in range(20):
            self.runner.step()
            if self.app.mesa_job and self.app.mesa_job.waiting:
                return self.runner.events()[-1]
        self.fail('Missing inner approval gate')

    def test_nested_human_approval_binds_token_and_uses_correct_input(self):
        graph=nested(node('confirm','approval',question='Aceitas?'),node('format','fn',op='upper'))
        job=self.call('mesaRun',graph=graph)['job']
        request=self.until_waiting()
        self.assertEqual((request['state'],request['job'],request['node']),('waiting',job,'box'))
        self.assertEqual((request['stepType'],request['question']),('approval','Aceitas?'))
        self.assertEqual(request['input'],TEXT['config']['text'])
        self.assertFalse(any(ev.get('node')=='out' for ev in self.runner.events()))
        with self.assertRaises(ValueError):
            self.call('mesaAdvance',job=job,token='wrong')
        self.call('mesaAdvance',job=job,token=request['token'])
        with self.assertRaises(ValueError):
            self.call('mesaAdvance',job=job,token=request['token'])
        end=self.runner.complete()
        self.assertEqual((end['state'],end['text']),('done',TEXT['config']['text'].upper()))
        self.assertTrue(all(ev.get('node','') in ('input','box','out','') for ev in self.runner.events()))

    def test_nested_signal_needs_action_and_resumes_without_a_second_timer(self):
        graph=nested(node('signal','wait',mode='event',event='Pronto',seconds='300'))
        job=self.call('mesaRun',graph=graph)['job']
        event=self.until_waiting()
        self.assertEqual((event['node'],event['signal'],event['seconds']),('box','Pronto',300))
        self.call('mesaAdvance',job=job,token=event['token'])
        done=self.runner.complete()
        self.assertEqual((done['state'],done['text']),('done',TEXT['config']['text']))

    def test_nested_human_gate_and_named_signal_cannot_be_scheduled(self):
        for gate in (node('g','approval',question='OK?'), node('g','wait',mode='event',event='OK')):
            graph=nested(gate)
            result=self.call('mesaCheck',graph=graph,automatic=True)
            self.assertEqual([i['node'] for i in result['issues']],['box'])
            saved=self.call('mesaSave',graph=graph,name='Controle')['item']
            with self.assertRaises(ValueError):
                self.call('mesaSchedule',circuit=saved['id'],revision=saved['revision'],minutes=60)

    def test_inner_results_join_once_for_normal_partial_and_stepwise_runs(self):
        child=dict(nodes=[node('t','text'),node('f','fn',op='trim'),node('first','output'),OUT],
                   edges=[edge('t','f'),edge('t','first'),edge('f','out')])
        graph=chain(TEXT,embed(child),node('lower','fn',op='lower'),OUT)
        expected=TEXT['config']['text']+'\n\n'+TEXT['config']['text'].strip()
        for target, stepwise in (('box',False),('',False),('',True)):
            job=self.call('mesaRun',graph=graph,target=target,stepwise=stepwise)['job']
            for _ in range(80):
                self.runner.step()
                if not self.app.mesa_job:
                    break
                if self.app.mesa_job.waiting and self.app.mesa_job.waiting[0] is not None:
                    self.assertTrue(stepwise)
                    event=self.runner.events()[-1]
                    self.call('mesaAdvance',job=job,token=event['token'])
            end=self.runner.events()[-1]
            self.assertEqual((end['state'],end['text']),('done',expected if target else expected.lower()))

    def test_nested_sources_require_independent_review_and_no_retry_on_read_error(self):
        child=dict(nodes=[node('t','text'),FILE,node('combine','merge'),OUT],
                   edges=[edge('t','combine'),edge('file','combine'),edge('combine','out')])
        graph=chain(TEXT,embed(child),OUT)
        self.assertFalse(self.call('mesaReview',graph=graph,target='input'))
        self.call('mesaRun',graph=graph,target='input')
        self.assertEqual(self.runner.complete()['text'],TEXT['config']['text'])
        self.runner.read.assert_not_called()
        with self.assertRaises(ValueError):
            self.call('mesaRun',graph=graph)
        preview=self.call('mesaReview',graph=graph)
        self.assertIn('notas.txt',preview['detail'])
        self.runner.read.side_effect=ValueError('Failed read')
        self.call('mesaRun',graph=graph,token=preview['token'])
        response=self.runner.complete()
        self.assertEqual((response['state'],response['node'],response['retry']),('error','box',False))
        self.assertIn('Failed read',response['error'])
        self.assertFalse(getattr(self.app,'mesa_retry',None))
        self.runner.read.side_effect=None
        self.runner.read.return_value='local file'
        preview=self.call('mesaReview',graph=graph)
        self.call('mesaRun',graph=graph,token=preview['token'])
        done=self.runner.complete()
        self.assertEqual((done['state'],done['text']),('done',TEXT['config']['text']+'\n\nlocal file'))

    def test_nested_failure_blocks_outer_output_and_discards_staged_memory(self):
        graph=nested(dict(id='m',type='memory',config=dict(op='remember',key='test')),node('bad','extract',path='x'))
        preview=self.call('mesaReview',graph=graph)
        self.assertIn('test',preview['detail'])
        self.call('mesaRun',graph=graph,token=preview['token'])
        done=self.runner.complete()
        self.assertEqual((done['state'],done['node'],done['text'],done['retry']),('error','box','',False))
        self.assertFalse(any(ev.get('node')=='out' for ev in self.runner.events()))
        self.assertFalse(self.app.db.execute('SELECT 1 FROM orchard_mesa_data').fetchone())

    def test_supervisor_rejection_maps_to_its_container_and_stops_before_outer_result(self):
        graph=nested(node('judge','supervisor',role='Validar'))
        self.call('mesaRun',graph=graph)
        for _ in range(12):
            self.runner.step()
            if self.app.active:
                break
        self.runner.reply(self.runner.model()['id'],'Rever o formato')
        end=self.runner.complete()
        self.assertEqual((end['state'],end['node'],end['text'],end['rejected']),('error','box','',True))
        self.assertFalse(any(ev.get('node')=='out' for ev in self.runner.events()))
