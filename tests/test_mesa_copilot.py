"""Private structural review with the service and a deterministic model adapter."""
import unittest
import test_mesa_run as harness
from test_mesa_run import chain, node, OUT
import mesa_engine


class Copilot(unittest.TestCase):
    def setUp(self):
        r=self.r=harness.MesaRun()
        self.addCleanup(r.doCleanups)
        r.setUp()
        site=node('secretKey','site',url='https://example.org/private')
        site['name']='Private title'
        self.graph=chain(site,node('worker','agent',role='Private instructions'),OUT)

    def test_scoped_question_and_plain_text_reply(self):
        r=self.r
        previous=r.app.db.total_changes
        r.call('mesaCopilot',graph=self.graph,description='Suggest a review gate')
        r.step()
        req=r.model()
        data=str(req)
        for word in ('secretKey','example.org','private','Private title','Private instructions','Horta','Couve'):
            self.assertNotIn(word,data)
        for word in ('Suggest a review gate','site','agent','output','1 (out) -> 2'):
            self.assertIn(word,data)
        self.assertTrue(req['preciseCanvas'])
        r.reply(req['id'],'{"choice":1,"reason":"<Review> this result first."}')
        self.assertEqual(r.complete()['plan'],{'review':'<Review> this result first.',
            'suggestion':dict(source=2, target=3, kind='approval', port='out')})
        self.assertEqual(previous,r.app.db.total_changes)
        self.assertFalse(r.call('mesaList')['items'])
        r.fetch.assert_not_called()

    def test_stop_and_empty_input(self):
        r=self.r
        for g,q in ((dict(nodes=[],edges=[]),''),(self.graph,'a'*1001)):
            with self.assertRaises(ValueError):
                r.call('mesaCopilot',graph=g,description=q)
        job=r.call('mesaCopilot',graph=self.graph)['job']
        r.call('mesaStop',job=job)
        r.step()
        r.fetch.assert_not_called()
        self.assertEqual(r.events()[-1]['state'],'stopped')
        self.assertFalse(r.call('mesaList')['items'])

    def test_invalid_operation_cannot_reach_the_ui(self):
        r=self.r
        r.call('mesaCopilot',graph=self.graph)
        for reply in ('{"action":"apply","nodes":[]}', '{"choice":99,"reason":"Review"}'):
            r.step()
            req=r.model()
            self.assertNotIn('apply',str(req))
            r.reply(req['id'],reply)
        final=r.complete()
        self.assertEqual(final['state'],'error')
        self.assertIsNone(final.get('plan'))
        self.assertFalse(r.call('mesaList')['items'])
        r.fetch.assert_not_called()

    def test_repair_response_with_no_possible_change(self):
        r=self.r
        graph=chain(node('source','text',text='Secret input'),node('check','approval',question='OK?'),OUT)
        r.call('mesaCopilot',graph=graph)
        for reply in ('invalid','{"choice":1,"reason":"Inspect."}'):
            r.step()
            req=r.model()
            self.assertNotIn('Secret input',str(req))
            r.reply(req['id'],reply)
        self.assertEqual(r.complete()['plan']['suggestion']['kind'],'inspect')

    def test_review_cannot_supply_a_custom_edit_or_invalid_number(self):
        import json
        choices=[dict(kind='output')]
        for answer in (None, '', '{', '[]', '{"choice":1,"reason":"ok","graph":{}}',
                       json.dumps(dict(choice=1,reason=' '*3)),json.dumps(dict(choice=1,reason='a'*241)),
                       *(json.dumps(dict(choice=x,reason='A')) for x in [True,False,0,2,-1,'1',1.0])):
            self.assertIsNone(mesa_engine.review_answer(answer,choices),answer)
        self.assertEqual(mesa_engine.review_answer('```json\n{"choice":1,"reason":"OK"}\n```',choices),
                         dict(review='OK',suggestion=choices[0]))

    def test_unwired_exit_keeps_the_port_and_block(self):
        g=chain(node('s','text',text='private'),node('c','condition',op='affirmed'),OUT)
        g['edges'][-1]['port']='yes'
        _,options=mesa_engine.review_prompt('',g)
        self.assertEqual(options[0],dict(kind='output',source=2,target=0,port='no'))
        self.assertEqual(options[1],dict(kind='approval',source=2,target=3,port='yes'))
