"""Circuitos deterministas da Mesa. Sem modelos, ficheiros ou rede."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import mesa_engine as mesa


def node(ident, kind, **config):
    return dict(id=ident, type=kind, name=ident, config=config, x=2, y=4)


def link(start, end, port='out'):
    return {'from':start, 'to':end, 'port':port}


def chain(*nodes):
    return dict(nodes=list(nodes), edges=[link(a['id'], b['id']) for a, b in zip(nodes, nodes[1:])])


def run(graph, answers=None, target=''):
    events = {}
    seq = mesa.steps(graph, target)
    reply = None
    while True:
        try:
            event = seq.send(reply)
        except StopIteration:
            return events
        ident = event['node']['id']
        events[ident] = event
        reply = None if 'result' in event or event['skipped'] else answers[ident]


class Circuits(unittest.TestCase):
    def setUp(self):
        self.text = node('a', 'text', text='  Pirâmide GRANDE ')
        self.output = node('b', 'output')
        self.agent = node('c', 'agent', role='Resumir')
        self.graph = chain(self.text, self.agent, self.output)

    def test_defaults_and_isolation(self):
        graph = chain(dict(id='t', type='text'), dict(id='f', type='fn'), self.output)
        draft = mesa.validate(graph)
        self.assertEqual(draft['nodes'][1]['config'], {'op':'trim'})
        self.assertEqual(draft['nodes'][0]['config'], {'text':''})
        self.assertNotIn('config', graph['nodes'][0])
        with self.assertRaisesRegex(ValueError, 'Texto'):
            mesa.validate(graph, strict=True)
        self.assertEqual(mesa.validate(chain()), chain())
        self.assertRaises(ValueError, mesa.validate, chain(), True)
        original = deepcopy(self.graph)
        valid = mesa.validate(self.graph, strict=True)
        self.assertEqual(valid['nodes'][1]['config']['model'], '')
        valid['edges'][0]['to'] = 'z'
        self.assertEqual(self.graph, original)

    def test_invalid_shapes_and_sizes(self):
        for graph in [None, [], {}, dict(nodes=[], edges=[], version=8), dict(nodes=[], edges=None),
                      dict(nodes=[self.output]*33, edges=[]), dict(nodes=[], edges=[{}]*65),
                      chain(dict(self.text, config=[])), chain(dict(self.text, config={'text':'x'*12001})),
                      chain(dict(self.text, config={'text':'\ud800'})), chain(dict(self.text, y=float('nan'))),
                      chain(dict(self.text, x=True)), chain(dict(self.text, x=100001)),
                      chain(dict(self.text, name='linha\nquebrada')), chain(dict(self.text, id=[])),
                      chain(dict(self.text, id='__proto__')), chain(dict(self.text, type='terminal')),
                      chain(node('x', 'agent', role='x', command='pwd')),
                      chain(node('x', 'fn', op='other')), chain(self.output, self.output)]:
            with self.subTest(graph=str(graph)[:50]):
                self.assertRaises(ValueError, mesa.validate, graph)

    def test_edges(self):
        for edge in [None, {}, link('b','c'), link('c','a'), link('a','c'), link('c','b','yes'),
                     link('a','b'), link('a','missing'), link('c','c'), link('a','b',[]) ]:
            with self.subTest(edge=edge):
                graph = deepcopy(self.graph)
                graph['edges'].append(edge)
                self.assertRaises(ValueError, mesa.validate, graph)
        cycle = chain(node('a','merge'), node('b','fn'), node('c','fn'))
        cycle['edges'].append(link('c', 'a'))
        with self.assertRaisesRegex(ValueError, 'ciclo'):
            mesa.validate(cycle)

    def test_incomplete(self):
        for graph in [chain(self.agent, self.output), chain(self.text, self.agent),
                      chain(self.text, node('m','merge'), self.output), chain(self.text, node('m','agent'), self.output),
                      chain(node('s','site'), self.output), chain(node('s','file'), self.output),
                      chain(self.text, node('m','code'), self.output)]:
            self.assertTrue(mesa.validate(graph))
            self.assertRaises(ValueError, mesa.validate, graph, True)
        self.graph['nodes'].append(node('a2','text', text='Exemplo'))
        with self.assertRaisesRegex(ValueError, 'a2'):
            mesa.validate(self.graph, strict=True)
        self.assertRaises(ValueError, mesa.validate, self.graph, True, 'z')

    def test_target_isolates_ancestors(self):
        self.graph['nodes'] += [node('s','site', url='http://localhost'), node('t','output')]
        self.graph['edges'].append(link('s','t'))
        self.assertRaises(ValueError, mesa.validate, self.graph, True)
        selected = mesa.validate(self.graph, True, 'c')
        self.assertEqual([n['id'] for n in selected['nodes']], ['a','c'])
        self.assertEqual(selected['edges'], [link('a','c')])
        self.assertEqual(list(run(self.graph, target='a')), ['a'])

    @patch('socket.getaddrinfo', side_effect=AssertionError('DNS'))
    def test_external_data_only_when_sent(self, _resolve):
        inputs = [node('f','file', path='./projeto/nota.txt'), node('s','site', url='https://example.org'),
                  node('p','project')]
        graph = dict(nodes=[self.output, self.agent, node('m','merge')] + inputs,
                     edges=[link('m','c'),link('c','b'),link('p','m'),link('s','m'),link('f','m')])
        events = run(graph, {'p':'Projeto','f':'Nota','s':'Página','c':'Resposta local'})
        self.assertEqual(events['c']['input'], 'Projeto\n\nPágina\n\nNota')
        self.assertEqual(events['b']['result'], 'Resposta local')
        self.assertEqual(events['f']['node']['config']['path'], 'projeto/nota.txt')
        self.assertEqual(events['s']['node']['config']['url'], 'https://example.org/')
        for ident in ('p','f','s','c'):
            self.assertNotIn('result', events[ident])
        for url in ('http://example.org', 'https://127.0.0.1', 'https://a.com/?api_key=123'):
            self.assertRaises(ValueError, mesa.validate, chain(node('s','site',url=url), self.output), True)
        for path in ('../x', '/nota.txt', '.env', 'senhas.txt'):
            self.assertRaises(ValueError, mesa.validate, chain(node('f','file',path=path), self.output), True)

    def test_condition_and_skipped_path(self):
        test = node('t','condition',contains='pirÂmIdE')
        graph = dict(nodes=[self.output,self.agent,self.text,test,node('f','fn',op='upper'),node('m','merge')],
                     edges=[link('a','t'),link('t','c','no'),link('t','f','yes'),
                            link('f','m'),link('c','m'),link('m','b')])
        events = run(graph)
        self.assertTrue(events['c']['skipped'])
        self.assertEqual(events['b']['result'], '  PIRÂMIDE GRANDE ')
        test['config']['contains'] = 'outro'
        events = run(graph, {'c':''})
        self.assertTrue(events['f']['skipped'])
        self.assertFalse(events['m']['skipped'])
        self.assertEqual(events['b']['result'], '')
        branch = chain(self.text, test, self.agent, self.output)
        branch['edges'][1]['port'] = 'yes'
        self.assertTrue(run(branch)['b']['skipped'])

    def routed(self, source, term, **options):
        test = node('test', 'condition', contains=term, **options)
        graph = chain(node('a', 'text', text=source), test)
        graph['nodes'] += [node('yes','output'), node('no','output')]
        graph['edges'] += [link('test', port, port) for port in ('yes','no')]
        events = run(graph)
        selected = 'yes' if events['no']['skipped'] else 'no'
        self.assertNotEqual(events['yes']['skipped'], events['no']['skipped'])
        self.assertEqual(events[selected]['result'], source)
        self.assertEqual(mesa.simulate(graph)['text'], source)
        return selected == 'yes'

    def test_literal_conditions_and_legacy_normalization(self):
        for options in ({}, {'op':'contains'}):
            self.assertTrue(self.routed('Não é urgente', 'Urgente', **options))
            self.assertTrue(self.routed('Urgently', 'URGENT', **options))
            test = node('t','condition',contains='  valor  ', **options)
            self.assertEqual(mesa.validate(chain(test))['nodes'][0]['config'], {'contains':'  valor  '})
        self.assertFalse(self.routed('Porto', 'porto ', op='contains'))
        self.assertFalse(self.routed('Porto', 'ORT', op='not_contains'))
        self.assertTrue(self.routed('Porto', '[.*]', op='not_contains'))
        self.assertTrue(self.routed('  Ação  ', ' AÇÃO', op='equals'))
        self.assertFalse(self.routed('Ação local', 'ação', op='equals'))
        for op in ('', 'other', 'trim', None, ['equals']):
            with self.subTest(op=op), self.assertRaises(ValueError):
                mesa.validate(chain(node('t','condition',contains='x',op=op)))

    def test_affirmed_condition_ignores_direct_negation_not_an_entire_line(self):
        for term, rejected, accepted in (
            ('urgente', ('Não é URGENTE.', 'na\u0303o e\u0301\xa0urgente', 'não-urgente',
                         'nao é nada urgente', 'urgentes', 'nunca foi urgente',
                         'Não me parece urgente.', 'Já não nos parece ser urgente.'),
             ('É urgente!', 'Não é urgente. Já este é urgente.', 'Não pode esperar, é urgente.')),
            ('urgent', ('NOT urgent', 'isn’t urgent', "wasn't very urgent", 'non-urgent', 'not at all urgent', 'urgently',
                        "This doesn't seem urgent.", 'No longer urgent.'),
             ('Urgent!', 'Not urgent, but an urgent reply is welcome.', 'No worries. Urgent.')),
            ('a+b', ('axb', 'not a+b'), ('A+B',)),
            ('very urgent', ('not very urgent',), ('Very urgent!',))):
            for source in rejected + accepted:
                with self.subTest(source=source):
                    self.assertEqual(self.routed(source, term, op='affirmed'), source in accepted)

    def test_number_conditions_are_decimal_and_reject_non_numbers(self):
        for source, value, expected in (
            ('+12,50', '12.5', ('gte','lte')), ('  -2.0 ', '-1,9', ('lt','lte')),
            ('9007199254740993', '9007199254740992', ('gt','gte'))):
            for op in ('gt','gte','lt','lte'):
                with self.subTest(op=op,source=source):
                    self.assertEqual(self.routed(source, value, op=op), op in expected)
        for invalid in ('12 €','1e9','NaN','inf','0.2,3','3\n4','1'*251):
            with self.subTest(invalid=invalid):
                with self.assertRaises(mesa.StepError) as err:
                    self.routed(invalid,'1',op='gt')
                self.assertEqual(err.exception.node_id, 'test')
                with self.assertRaises(ValueError):
                    self.routed('1',invalid,op='lt')

    def test_format_recovery_requires_an_unambiguous_value(self):
        source = 'Nome: Rita. A Ana envia o orçamento.'
        agent = node('a','agent',role='Reply only with the name.')
        for reply in ('Nome: Rita.', 'The name is Rita.', 'Rita is the owner.', '```text\nRita\n```',
                      '```json\n{"name":"Rita"}\n```', '["Rita"]'):
            with self.subTest(reply=reply), self.assertRaises(mesa.ReplyFormatError) as err:
                mesa.check_agent(agent, source, reply)
            self.assertEqual(err.exception.expected, 'Rita')
        for reply in ('Júlia', 'The name is Júlia.', '{"name":"Rita","name":"Ana"}', '["Ana","Rita"]'):
            with self.subTest(reply=reply), self.assertRaises(mesa.StepError) as err:
                mesa.check_agent(agent, source, reply)
            self.assertNotIsInstance(err.exception, mesa.ReplyFormatError)
        agent['config']['role'] = 'Extrai apenas a data. Responde só em JSON.'
        with self.assertRaises(mesa.StepError) as err:
            mesa.check_agent(agent, 'Data: 2026-03-26', '{"data":"2026-03-27"}')
        self.assertNotIsInstance(err.exception, mesa.ReplyFormatError)

    def test_json_checks_require_a_json_only_output_role(self):
        for role in ('Return JSON only.', 'Reply with only valid JSON.', 'Responde apenas com JSON válido.'):
            agent = node('a','agent',role=role)
            with self.assertRaises(mesa.ReplyFormatError):
                mesa.check_agent(agent, 'entrada', 'answer')
            self.assertEqual(mesa.check_agent(agent, 'entrada', '{"x":1}')[0], '{"x":1}')
        agent = node('a','agent',role='Summarize only JSON fields in plain language.')
        self.assertEqual(mesa.check_agent(agent, '{}', 'No fields.'), ('No fields.',''))

    def test_functions(self):
        self.text['config']['text'] = 'Beta\nAlfa dois\nBeta\n'
        for op, expected in {
            'first':'Beta', 'lines':'3', 'count':'4', 'sort':'Alfa dois\nBeta\nBeta',
            'trim':'Beta\nAlfa dois\nBeta', 'unique':'Beta\nAlfa dois',
            'lower':'beta\nalfa dois\nbeta\n', 'upper':'BETA\nALFA DOIS\nBETA\n',
        }.items():
            graph = chain(self.text, node('op','fn',op=op), self.output)
            self.assertEqual(run(graph)['b']['result'], expected)

    def test_small_expressions(self):
        def apply(expr):
            return run(chain(self.text, node('op','code',expr=expr), self.output))['b']['result']
        self.assertEqual(apply("text.strip().replace('GRANDE','pequena').lower()"), 'pirâmide pequena')
        self.assertEqual(apply('text.strip().replace(" ", "\\n")'), 'Pirâmide\nGRANDE')
        for expr in ["text.__class__", "text.encode()", "text.strip(text)", "text.lower(repeat=1)",
                     "open('test.txt')", "text.replace('x',str(text))", "text.replace(*['a','b'])",
                     "text.replace('a','b',1)", "text.strip() + text", "text * 10", "x", "text.",
                     "text"+".upper()"*13, "text.replace('','x')"+".replace('','abc')"*11]:
            with self.subTest(expr=expr):
                self.assertRaises(ValueError, apply, expr)

    def test_size_limits(self):
        for answer in ('x'*(mesa.MAX_VALUE+1), None, ['x']):
            self.assertRaises(ValueError, run, self.graph, {'c':answer})
        join = dict(nodes=[node('a','project'),node('b','project'),node('m','merge'),node('r','output')],
                    edges=[link('a','m'),link('b','m'),link('m','r')])
        with self.assertRaises(mesa.StepError) as err:
            run(join, {'a':'a'*24000, 'b':'b'*24000})
        self.assertEqual(err.exception.node_id, 'm')

    def test_plan_privacy_and_layout(self):
        self.agent.update(name='Nome especial', config={'role':'Instruções privadas','model':'especial:4b'})
        prompt = mesa.plan_prompt('Resume isto', self.graph)
        for secret in ('Nome especial','Instruções privadas','especial:4b','Pirâmide'):
            self.assertNotIn(secret, prompt)
        self.assertIn('Resume isto', prompt)
        self.assertRaises(ValueError, mesa.plan_prompt, '', self.graph)
        for raw in [json.dumps(dict(name='Local', graph=self.graph)), json.dumps(dict(self.graph, name='Local'))]:
            proposal = mesa.parse_plan('```json\n'+raw+'\n```')
            self.assertEqual(proposal['name'], 'Local')
            nodes = proposal['graph']['nodes']
            self.assertEqual(nodes[1]['config']['model'], '')
            self.assertLess(nodes[0]['x'], nodes[1]['x'])
            self.assertLess(nodes[1]['x'], nodes[2]['x'])

    def test_local_plan_empty_project_example_is_inert(self):
        text = node('input', 'text', text='peras', project={})
        graph = chain(text, self.output)
        result = mesa.parse_plan(json.dumps(graph))
        self.assertEqual(result['graph']['nodes'][0]['config'], {'text':'peras'})
        self.assertRaises(ValueError, mesa.validate, graph)
        text['config']['project'] = {'path':'notas.txt'}
        self.assertRaises(ValueError, mesa.parse_plan, json.dumps(graph))

    def test_plan_untrusted(self):
        for text in ['{}', 'null', 'Texto', '[]', 'a'*64001, json.dumps(dict(self.graph, schedule='daily')),
                     json.dumps(chain(self.agent,self.output)), json.dumps(chain(self.text,node('x','terminal'),self.output)),
                     json.dumps(chain(self.text,node('x','code',expr="open('x')"),self.output))]:
            self.assertRaises(ValueError, mesa.parse_plan, text)
