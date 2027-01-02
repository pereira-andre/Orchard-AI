"""Orchard service with its real vault, grants and event queue, using controlled model answers."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import bookshelf
import mesa_engine
import mesa_run
import mesa_store
import mesa_team
import service
import test_mesa_run as harness
from test_mesa_run import TEXT, OUT, SITE, node, chain, edge
from test_mesa_nested import embed
from test_mesa_delivery import sample_png, DOC


def linked(profile, ident='agent', kind='agent', task=''):
    return node(ident,kind,role=task,member=profile['id'],model='')


class TeamRun(unittest.TestCase):
    def setUp(self):
        self.runner = harness.MesaRun()
        self.addCleanup(self.runner.doCleanups)
        self.runner.setUp()
        self.app, self.call = self.runner.app, self.runner.call
        self.db = self.app.db
        self.p = self.save(name='Marta', model='local-b', memory=True)

    def save(self, **args):
        data = dict(name='Duarte', job='Research', instructions='Make a project digest.',
                    projects=['teste'], model='', memory=False, library=False, vision=False)
        data.update(args)
        token = self.call('mesaTeamSave', profile=data)['token']
        return self.call('mesaTeamSave', profile=data, token=token)['item']

    def memory(self, profile):
        return mesa_team.recall(self.db,'teste',profile['id'])

    def start(self, graph):
        review = self.call('mesaReview', graph=graph)
        return self.call('mesaRun', graph=graph, token=review['token'])['job']

    def model(self):
        for _ in range(10):
            if self.app.active:
                return self.runner.model()
            if not self.app.mesa_job:
                self.fail(str(self.runner.events()[-1]))
            self.runner.step()
        self.fail('Model was not requested')

    def test_project_consent_and_sequential_handoffs(self):
        second = self.save(name='Duarte', instructions='Check the calculation.')
        graph = chain(TEXT, linked(self.p,task='Summarize in a sentence.'),
                      linked(second,'next'), OUT)
        review = self.call('mesaReview',graph=graph)
        self.assertIn('Marta',review['detail'])
        self.assertIn('local-b',review['detail'])
        self.assertIn('Duarte',review['detail'])
        with self.assertRaises(ValueError):
            self.call('mesaRun',graph=graph)
        self.start(graph)
        req = self.model()
        self.assertEqual(self.app.active['model'],'local-b')
        self.assertFalse(req['agent'])
        self.assertIn('Make a project digest.',str(req['messages']))
        self.assertIn('Summarize in a sentence.',str(req['messages']))
        self.assertNotIn('Check the calculation.',str(req['messages']))
        self.runner.reply(req['id'],'12 units')
        req = self.model()
        self.assertEqual(self.app.active['model'],'local-a')
        self.assertIn('Check the calculation.',str(req['messages']))
        self.assertEqual(req['messages'][-1]['content'],'12 units')
        self.assertNotIn('Make a project digest.',str(req['messages']))
        self.assertFalse(self.memory(self.p))
        self.runner.reply(req['id'],'Checked')
        self.assertEqual(self.runner.complete()['text'],'Checked')
        self.assertEqual(self.memory(self.p),'12 units')
        self.assertFalse(self.memory(second))
        self.assertFalse(self.db.execute('SELECT 1 FROM chats').fetchone())
        self.start(chain(TEXT,linked(self.p),OUT))
        req = self.model()
        self.assertIn('12 units',req['messages'][-1]['content'])
        self.assertNotIn('12 units',req['messages'][0]['content'])
        self.runner.reply(req['id'],'New')
        self.assertEqual(self.runner.complete()['state'],'done')
        self.assertEqual(self.memory(self.p),'New')

    def test_supervisor_rejection_rolls_back_every_side_effect(self):
        reviewer = self.save(name='Sofia',memory=True,instructions='Require two lines.')
        self.start(chain(TEXT,linked(self.p),DOC,linked(reviewer,'s','supervisor'),OUT))
        self.runner.reply(self.model()['id'],'One line')
        req = self.model()
        self.assertIn('Require two lines.',str(req['messages']))
        self.assertIn('PASS',str(req['messages']))
        self.runner.reply(req['id'],'Missing a line')
        end = self.runner.complete()
        self.assertTrue(end['rejected'])
        self.assertFalse(end['retry'])
        self.assertFalse(self.memory(self.p))
        self.assertFalse(self.memory(reviewer))
        self.assertFalse(self.call('mesaInboxList')['items'])

    def test_manual_approval_becomes_stale_before_any_site_read(self):
        graph = chain(SITE,linked(self.p),OUT)
        token = self.call('mesaReview',graph=graph)['token']
        self.save(**dict(self.p,library=True))
        with self.assertRaises(ValueError):
            self.call('mesaRun',graph=graph,token=token)
        with self.assertRaises(ValueError):
            self.call('mesaReview',pid='personal',graph=graph)
        self.runner.fetch.assert_not_called()
        self.assertFalse(self.app.active)

    def test_member_limits_apply_across_subcircuits_and_retries(self):
        p = self.save(name='Rita',maxCalls=1,maxInput=30,memory=True)
        child = chain(TEXT,linked(p),OUT)
        self.start(chain(TEXT,linked(p),embed(child),OUT))
        self.runner.reply(self.model()['id'],'First')
        end = self.runner.complete()
        self.assertEqual(end['state'],'error')
        self.assertFalse(end['retry'])
        self.assertFalse(self.memory(p))
        self.assertEqual(self.app.request_engine.call_count,1)
        self.start(chain(node('t','text',text='x'*31),linked(p),OUT))
        self.assertEqual(self.runner.complete()['state'],'error')
        self.assertEqual(self.app.request_engine.call_count,1)
        p = self.save(**dict(p,instructions='Return JSON only.'))
        self.start(chain(TEXT,linked(p),OUT))
        self.runner.reply(self.model()['id'],'{"a":')
        self.assertEqual(self.runner.complete()['state'],'error')
        self.assertEqual(self.app.request_engine.call_count,2)
        self.assertFalse(self.memory(p))

    def test_exact_response_mode_is_limited_to_constrained_tasks(self):
        for role, expected in [('Responde só com o nome.',True),('Return JSON only.',True),
                               ('Return only the day of the week.',True),('Explain the topic.',False)]:
            self.assertIs(mesa_engine.constrained_reply(role),expected)
        self.start(chain(TEXT,linked(self.p),linked(self.save(),'s','supervisor'),OUT))
        req=self.model()
        self.assertNotIn('preciseCanvas',req)
        self.runner.reply(req['id'],'Draft')
        req=self.model()
        self.assertTrue(req['preciseCanvas'])
        self.runner.reply(req['id'],'PASS')
        self.assertEqual(self.runner.complete()['text'],'Draft')

    def test_scoped_library_and_no_model_or_memory_in_simulation(self):
        with self.db:
            for pid,name in [('teste','here.txt'),('personal','there.txt')]:
                bookshelf.add(self.db,pid,name,[dict(page=0,text='As papoilas crescem no campo.',ocr=False)])
        p = self.save(**dict(self.p,library=True))
        graph = chain(node('q','text',text='papoilas'),linked(p),OUT)
        with patch.object(bookshelf,'retrieve',side_effect=AssertionError):
            self.assertEqual(self.call('mesaSimulate',graph=graph,samples={'agent':'demo'})['text'],'demo')
        self.assertFalse(self.memory(p))
        self.assertFalse(self.app.active)
        self.start(graph)
        req = self.model()
        self.assertIn('here.txt', req['messages'][-1]['content'])
        self.assertNotIn('there.txt',str(req))
        self.assertNotIn('here.txt',req['messages'][0]['content'])
        self.runner.reply(req['id'],'From the library')
        self.assertEqual(self.runner.complete()['state'],'done')
        self.assertEqual(self.memory(p),'From the library')

    def test_vision_permission_and_stopped_job(self):
        (Path(self.runner.folder)/'sample.png').write_bytes(sample_png())
        self.app.mesa_retry = None
        graph = chain(node('pic','image',path='sample.png'),linked(self.p),OUT)
        for automatic in (True,False):
            issue, = self.call('mesaCheck',graph=graph,automatic=automatic)['issues']
            self.assertEqual(issue['node'],'agent')
            self.assertIn('Marta',issue['message'])
        with self.assertRaises(ValueError):
            self.start(graph)
        self.assertFalse(self.app.active)
        self.app.request_engine.assert_not_called()
        self.save(**dict(self.p,vision=True))
        service.catalog.vision = True
        job = self.start(graph)
        req = self.model()
        self.assertTrue(req['pictures'])
        self.assertNotIn(req['pictures'][0], str(self.runner.events()))
        self.call('mesaStop',job=job)
        self.assertFalse(self.memory(self.p))

    def test_picture_checked_across_embedded_design_and_stops_before_scheduling(self):
        (Path(self.runner.folder)/'sample.png').write_bytes(sample_png())
        pic=node('pic','image',path='sample.png')
        sub=embed(chain(TEXT,linked(self.p),OUT))
        graph=chain(pic,sub,OUT)
        issue,=self.call('mesaCheck',graph=graph)['issues']
        self.assertEqual(issue['node'],sub['id'])
        with self.assertRaisesRegex(ValueError,'Marta'):
            self.schedule(graph)
        self.assertFalse(self.call('mesaList')['items'][0]['minutes'])
        self.assertFalse(self.call('mesaCheck',graph=chain(pic,node('trim','fn',op='trim'),sub,OUT))['issues'])
        self.assertFalse(self.call('mesaCheck',graph=graph,target='pic')['issues'])
        self.app.request_engine.assert_not_called()

    def schedule(self, graph):
        item = self.call('mesaSave',graph=graph,name='Test')['item']
        options = dict(circuit=item['id'],revision=item['revision'],minutes=60)
        token = self.call('mesaSchedule',**options)['token']
        self.call('mesaSchedule',token=token,**options)
        with self.db:
            self.db.execute('UPDATE orchard_circuits SET due=0')

    def test_schedule_rechecks_nested_profile_and_commits_on_success(self):
        graph = chain(TEXT,embed(chain(TEXT,linked(self.p),OUT)),OUT)
        self.schedule(graph)
        mesa_run.tick(self.app,service.catalog)
        self.runner.reply(self.model()['id'],'approved result')
        self.assertEqual(self.runner.complete()['state'],'scheduled')
        self.assertEqual(self.memory(self.p),'approved result')
        self.save(**dict(self.p,instructions='Another job'))
        self.app.mesa_next = 0  # Also advance past the scheduler polling interval.
        with self.db:
            self.db.execute('UPDATE orchard_circuits SET due=0')
        mesa_run.tick(self.app,service.catalog)
        self.assertIsNone(getattr(self.app, 'mesa_job', None))
        self.assertEqual(self.call('mesaList')['items'][0]['minutes'],0)
        self.assertEqual(self.app.request_engine.call_count,1)

    def test_effective_model_change_revokes_default_grant(self):
        self.schedule(chain(SITE,linked(self.save()),OUT))
        self.app.prefs['model'] = 'local-b'
        mesa_run.tick(self.app,service.catalog)
        self.assertIsNone(getattr(self.app, 'mesa_job', None))
        self.assertEqual(self.call('mesaList')['items'][0]['minutes'],0)
        self.runner.fetch.assert_not_called()

    def test_cross_installation_copies_are_unbound_even_if_forged(self):
        inner = chain(TEXT,linked(self.p),OUT)
        for graph in [inner,chain(TEXT,embed(inner),OUT)]:
            data = self.call('mesaExport',graph=graph,name='Export')['text']
            self.assertEqual(json.loads(data)['version'],5)
            self.assertNotIn(self.p['instructions'],data)
            self.assertNotIn(self.p['id'],data)
            self.assertIn('unbound',data)
            draft = self.call('mesaImport',text=data.replace('unbound',self.p['id']))['graph']
            self.assertNotIn(self.p['id'],str(draft))
            self.assertTrue(self.call('mesaCheck',graph=draft)['issues'])
            with self.assertRaises(ValueError):
                self.call('mesaReview',graph=draft)
            with self.assertRaises(ValueError):
                self.call('mesaImport',text=data.replace('"version": 5','"version": 4'))
            spec=mesa_store._restored_spec(mesa_store._encode(graph))
            self.assertIn('unbound',spec)
            self.assertNotIn(self.p['id'],spec)
        with self.assertRaises(ValueError):
            mesa_engine.parse_plan(json.dumps(inner))

    def test_taken_branch_port_on_simulated_and_live_events(self):
        graph=chain(TEXT,node('c','condition',contains='Bom'),OUT)
        graph['edges'][-1]=edge('c','out','yes')
        graph['nodes'].append(node('skip','output'))
        graph['edges'].append(edge('c','skip','no'))
        self.assertEqual(self.call('mesaSimulate',graph=graph,samples={})['trace'][1]['port'],'yes')
        self.call('mesaRun',graph=graph)
        self.runner.complete()
        done = next(e for e in self.runner.events() if e.get('node')=='c' and e.get('status')=='done')
        self.assertEqual(done['port'],'yes')
