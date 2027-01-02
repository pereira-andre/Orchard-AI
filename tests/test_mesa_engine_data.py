"""New canvas values and subcircuits. Runs entirely in memory."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import mesa_engine as mesa
from test_mesa_engine import chain, link, node, run


SOURCE = node('input', 'text', text='  Orchard  ')
OUT = node('out', 'output')


def block(*children, ident='sub'):
    graph = chain(node('in', 'text', text='sample'), *children, node('result','output'))
    return node(ident, 'subcircuit', name='Inner', design=json.dumps(graph))


def trace(*children):
    return mesa.simulate(chain(*children, OUT))['trace']


class Data(unittest.TestCase):
    def test_domain_choices_and_draft_settings(self):
        for kind, field in (('memory','op'),('database','op'),('compare','op'),('variable','op'),
                            ('repeat','op'),('decision','value'),('document','format'),('wait','mode')):
            for value in (None, '', 'sql', 3, ['x']):
                with self.subTest(kind=kind, value=value), self.assertRaises(ValueError):
                    mesa.validate(chain(node('n', kind, **{field:value})))
        for kind, field in (('database','table'), ('database','key'), ('memory','key'),
                            ('compare','key'), ('notify','title'), ('wait','event')):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                mesa.validate(chain(node('n', kind, **{field:'safe\nhidden'})))
        for kind in ('memory','database','notify','document','subcircuit','extract','variable'):
            incomplete = chain(SOURCE,node('n',kind),OUT)
            self.assertTrue(mesa.validate(incomplete))
            with self.subTest(kind=kind), self.assertRaises(mesa.StepError):
                mesa.validate(incomplete, strict=True)
        for settings in (dict(table='table', key=' '), dict(table=' ', key='key'), dict(op='list',table=' ')):
            with self.assertRaises(mesa.StepError):
                mesa.validate(chain(SOURCE,node('db','database',**settings),OUT), strict=True)
        for kind, prop in [('notify','title'),('memory','key'),('compare','key')]:
            draft = chain(SOURCE,node('n',kind,**{prop:'  hello  '}),OUT)
            self.assertEqual(mesa.validate(draft, strict=True)['nodes'][1]['config'][prop], 'hello')
            self.assertEqual(draft['nodes'][1]['config'][prop], '  hello  ')

    def test_number_decision_and_typed_passthrough(self):
        for value, expected in [('12,50','12.50'), ('+0004','4'),('0.00000001','0.00000001')]:
            events = trace(node('v','number',value=value),node('g','approval',question='OK?'))
            self.assertEqual(events[-1]['text'],expected)
            self.assertEqual([s['dataType'] for s in events], ['number']*3)
        for value in ('true','false'):
            events = trace(node('v','decision',value=value))
            self.assertEqual(events[0]['dataType'],'decision')
            self.assertEqual(events[-1]['text'],value)
        for invalid in ('','NaN','1.2.3','1e9','1 €'):
            with self.subTest(invalid=invalid), self.assertRaises(mesa.StepError):
                trace(node('v','number',value=invalid))
        events = trace(SOURCE,node('v','fn',op='count'),node('w','wait',seconds='1'))
        self.assertEqual(events[-1]['dataType'],'number')
        self.assertEqual(events[-1]['text'],'1')

    def test_json_projection_preserves_type_and_precision(self):
        source = node('j','json',value='{"values":[{"price":123456789012345678.123456789,"ok":true,"μ":"A"}]}')
        for path, expected, kind in [('values.0.price','123456789012345678.123456789','number'),
                                     ('values[0].ok','true','decision'), ('values.0.μ','A','text'),
                                     ('values','[{"price":123456789012345678.123456789,"ok":true,"μ":"A"}]','json')]:
            events = trace(source,node('e','extract',path=path))
            self.assertEqual(events[0]['dataType'],'json')
            self.assertEqual((events[-1]['text'],events[-1]['dataType']),(expected,kind))
        for path in ('values.2','values.-1','values..price','values[0].bad','constructor',''):
            with self.subTest(path=path), self.assertRaises(mesa.StepError):
                trace(source,node('e','extract',path=path))
        self.assertEqual(trace(node('j','json',value='["one"]'),node('e','extract',path='[0]'))[-1]['text'],'one')

    def test_json_decimal_notation_is_safe_for_numeric_conditions(self):
        for value, expected in (('1.234e3','1234'),('5e-8','0.00000005')):
            source=node('j','json',value='{"a":'+value+'}')
            result=trace(source,node('e','extract',path='a'))[-1]
            self.assertEqual((result['dataType'],result['text']),('number',expected))
        for value in ('1e1000000000','1e-999999999999999999999'):
            with self.assertRaises(mesa.StepError):
                trace(node('j','json',value='{"a":'+value+'}'),node('e','extract',path='a'))

    def test_json_rejects_malformed_unsafe_duplicate_and_deep_data(self):
        for value in ('{"x":1,"x":2}', 'NaN', 'Infinity', '-Infinity', '{}[]','"\\ud800"', '"\\u0001"',
                      '"\\u202e"', '['*35+'0'+']'*35, '9'*251):
            with self.subTest(value=value), self.assertRaises(mesa.StepError):
                trace(node('j','json',value=value))

    def test_repeat_maps_lines_and_arrays_and_respects_limits(self):
        repeat = node('r','repeat',op='template',template='{{index}} - {{item}}',limit='3')
        lines = node('s','text',text='x\n{{index}}\nAÇÃO')
        self.assertEqual(trace(lines, repeat)[-1]['text'],'1 - x\n2 - {{index}}\n3 - AÇÃO')
        values = node('j','json',value='["orange",42,true]')
        result = trace(values,repeat)[-1]
        self.assertEqual(result['dataType'],'json')
        self.assertEqual(json.loads(result['text']),['1 - orange','2 - 42','3 - true'])
        self.assertEqual(trace(values,node('r','repeat',op='upper'))[-1]['text'],'["ORANGE","42","TRUE"]')
        for cfg in (dict(limit='0'),dict(limit='101'),dict(limit='2'),dict(op='template',template='{{secret}}')):
            with self.subTest(cfg=cfg), self.assertRaises(mesa.StepError):
                trace(values,node('r','repeat',**cfg))
        for invalid in ('[{}]','[["bad"]]','[invalid]'):
            with self.subTest(invalid=invalid), self.assertRaises(mesa.StepError):
                trace(node('a','text',text=invalid), repeat)
        with self.assertRaises(mesa.StepError):
            trace(node('a','text',text='a'*12000),node('r','repeat',op='template',template='{{item}}'*5))

    def test_variables_are_scoped_and_substitute_once(self):
        store = node('v','variable',key='first')
        fetch = node('get','variable',op='get',key='first')
        fmt = node('fmt','variable',op='template',template='{{first}} / {{input}}')
        text = node('s','text',text='{{input}}')
        self.assertEqual(trace(text,store,node('f','fn',op='upper'),fmt)[-1]['text'],'{{input}} / {{INPUT}}')
        self.assertEqual(trace(SOURCE,store,node('f','fn',op='trim'),fetch)[-1]['text'],SOURCE['config']['text'])
        for bad in (fetch,fmt,node('v','variable',key='input'),node('v','variable',key='{{x}}'),
                    node('v','variable',op='template',template='{{incomplete}')):
            with self.subTest(bad=bad), self.assertRaises(mesa.StepError):
                trace(SOURCE,bad)
        with self.assertRaises(mesa.StepError):
            trace(node('s','text',text='x'*12000),node('v','variable',op='template',template='{{input}}'*5))

    def test_comparison_distinguishes_first_and_empty_and_bounds_long_changes(self):
        with patch('orchard_language._language','en'):
            self.assertEqual(mesa.compare(None,''),'First value')
            self.assertEqual(mesa.compare('',''),'Unchanged')
            self.assertIn('Changed',mesa.compare('','0'))
            change=mesa.compare('same\nold','same\nnew')
            self.assertIn('Line 2, column 1',change)
            self.assertIn('old',change)
            self.assertIn('new',change)
            self.assertLess(len(mesa.compare('x'*48000,'x'*25000+'y'*23000)),2000)

    def test_report_conditions_match_only_first_line_across_language_changes(self):
        graph=chain(SOURCE,node('test','condition',op='changed'))
        graph['nodes'] += [node('yes','output'),node('no','output')]
        graph['edges'] += [link('test',p,p) for p in ('yes','no')]
        for lang in ('pt','en'):
            with patch('orchard_language._language',lang):
                reports={'first':mesa.compare(None,'now'),'changed':mesa.compare('earlier','now'),
                         'unchanged':mesa.compare('now','now')}
            reports['other']='Other text\nChanged\nAlterado'
            for op in ('first','changed','unchanged'):
                graph['nodes'][1]=node('test','condition',op=op)
                for key,report in reports.items():
                    with self.subTest(lang=lang,op=op,key=key):
                        events=mesa.simulate(graph,{'input':report})['trace']
                        self.assertEqual(events[2]['status']=='done',op==key)
                        self.assertEqual(events[3]['status']=='done',op!=key)

    def test_state_simulation_is_isolated_and_side_effect_free(self):
        key='test'
        memory=node('m','memory',key=key)
        database=node('d','database',table='Fruit',key='pear')
        preview=chain(SOURCE,memory,node('trim','fn',op='trim'),node('m2','memory',key=key,op='recall'),
                      database,node('list','database',op='list',table='Fruit'),OUT)
        with patch('mesa_state.State._index',side_effect=AssertionError), \
             patch('mesa_state.State.commit',side_effect=AssertionError), \
             patch('time.sleep',side_effect=AssertionError):
            results=mesa.simulate(preview)
            self.assertEqual(results['trace'][3]['text'],SOURCE['config']['text'])
            self.assertEqual(json.loads(results['text']),['pear'])
            with self.assertRaises(mesa.StepError):
                trace(SOURCE,node('get','database',op='get',table='Fruit',key='pear'))
            guide=chain(node('pic','image',path='photo.jpg'),node('search','library'),
                        node('doc','document',format='xlsx',name='Table'),node('alert','notify',title='Done'),
                        node('pause','wait',mode='alert',seconds='300'),OUT)
            self.assertEqual(mesa.simulate(guide,{'search':'fake book'})['text'],'fake book')
        with patch('orchard_language._language','en'):
            self.assertEqual(trace(SOURCE,node('c','compare'))[-1]['text'],'First value')
            self.assertEqual(trace(SOURCE,node('c','compare',op='literal',value='other'))[-1]['text'].splitlines()[0],'Changed')

    def test_wait_and_search_bounds(self):
        for kind, cfg in (('wait',{'mode':'event'}),('wait',{'seconds':'0'}),('wait',{'seconds':'301'}),
                          ('library',{'limit':'11'}),('library',{'limit':'0'}),('document',{'name':'../data'}),
                          ('document',{'name':'CON'}),('document',{'name':'a?b'})):
            with self.subTest(kind=kind,cfg=cfg), self.assertRaises(mesa.StepError):
                trace(SOURCE,node('x',kind,**cfg))
        event = node('w','wait',mode='event',event='continue',seconds='300')
        self.assertEqual(trace(SOURCE,event)[-1]['text'],SOURCE['config']['text'])
        with self.assertRaises(mesa.StepError):
            mesa.unattended(event)
        mesa.unattended(node('w','wait',mode='alert'))

    def test_agent_planning_uses_data_specs_without_snapshot_or_selection(self):
        inner = block(node('a','agent',role='secret-role',model='private:9b'))
        graph = chain(SOURCE,inner,OUT)
        prompt = mesa.plan_prompt('count',graph)
        self.assertNotIn('secret-role',prompt)
        self.assertNotIn('private:9b',prompt)
        for key in ('number','extract','variable','document','library','compare'):
            self.assertIn(key,prompt)
        with self.assertRaises(ValueError):
            mesa.parse_plan(json.dumps(graph))
        proposal = mesa.parse_plan(json.dumps(chain(node('s','json',value='[1,2]'),node('r','repeat'),OUT)))
        self.assertEqual(json.loads(mesa.simulate(proposal['graph'])['text']),['1','2'])


class Subcircuits(unittest.TestCase):
    def test_embed_maps_inputs_outputs_and_private_variable_scope(self):
        b=block(node('f','fn',op='trim'),node('v','variable',key='first'),node('u','fn',op='upper'))
        graph=chain(SOURCE,node('before','variable',key='first'),b,node('after','variable',key='first',op='get'),OUT)
        copy=deepcopy(graph)
        preview=mesa.simulate(graph)
        self.assertEqual(preview['text'],SOURCE['config']['text'])
        self.assertEqual([s['node'] for s in preview['trace']],['input','before','sub','after','out'])
        self.assertEqual(preview['trace'][2]['text'],'ORCHARD')
        self.assertEqual(mesa.simulate(graph,target='sub')['text'],'ORCHARD')
        self.assertEqual(graph,copy)
        bad=block(node('v','variable',op='get',key='first'))
        with self.assertRaises(mesa.StepError) as err:
            trace(SOURCE,node('before','variable',key='first'),bad)
        self.assertEqual(err.exception.node_id,'sub')

    def test_expand_binds_every_source_and_uses_matching_unique_identifiers(self):
        child=dict(nodes=[node('in','text'),node('f','file',path='./file.txt'),node('m','merge'),OUT],
                   edges=[link('f','m'),link('in','m'),link('m','out')])
        embedded=node('unit','subcircuit',design=json.dumps(child))
        nested=block(embedded,ident='_inner1')
        graph=chain(SOURCE,nested,node('b','subcircuit',design=json.dumps(child)),OUT)
        flat=mesa.expand(graph)
        self.assertEqual(flat,mesa.expand(graph))
        ids=[n['id'] for n in flat['nodes']]
        self.assertEqual(len(ids),len(set(ids)))
        files=[n for n in flat['nodes'] if n['type']=='file']
        self.assertEqual([n['config']['path'] for n in files],['file.txt','file.txt'])
        self.assertEqual([flat['parents'][n['id']] for n in files],['_inner1','b'])
        answers={n['id']:('first' if i==0 else 'second') for i,n in enumerate(files)}
        events=run(graph,answers)
        self.assertEqual(set(events),set(ids))
        self.assertEqual(events['out']['result'],'second\n\nfirst\n\n  Orchard  ')
        for key, parent in flat['parents'].items():
            self.assertEqual(events[key]['parent'],parent)
        self.assertEqual(mesa.expand(graph,target='input')['nodes'],[SOURCE])

    def test_skipped_subcircuit_does_not_read_its_other_sources(self):
        inner=dict(nodes=[node('t','text'),node('f','file',path='file.txt'),node('one','output'),OUT],
                   edges=[link('t','one'),link('f','out')])
        graph=chain(SOURCE,node('c','condition',contains='missing'),node('b','subcircuit',design=json.dumps(inner)),OUT)
        graph['edges'][1]['port']='yes'
        events=run(graph)
        self.assertTrue(events['b']['skipped'])
        self.assertTrue(events['out']['skipped'])
        self.assertEqual(len(events),4)
        graph['edges'][1]['port']='no'
        key=next(n['id'] for n in mesa.expand(graph)['nodes'] if n['type']=='file')
        self.assertEqual(run(graph,{key:'file data'})['out']['result'],'  Orchard  \n\nfile data')

    def test_subcircuit_without_active_result_preserves_the_skip(self):
        inner=chain(node('s','text'),node('c','condition',contains='missing'),OUT)
        inner['edges'][-1]['port']='yes'
        graph=chain(SOURCE,node('b','subcircuit',design=json.dumps(inner)),OUT)
        self.assertTrue(run(graph)['out']['skipped'])
        self.assertEqual(mesa.simulate(graph)['text'],'')

    def test_subcircuit_preserves_gate_and_stepwise_pairs(self):
        for gate in (node('g','approval',question='Allow?'),node('g','wait',mode='event',event='Signal')):
            graph=chain(SOURCE,block(block(gate,ident='level')),OUT)
            with self.assertRaises(mesa.StepError) as error:
                mesa.unattended(mesa.validate(graph,True)['nodes'][1])
            self.assertEqual(error.exception.node_id,'sub')
            process=mesa.steps(graph,pause_before=True)
            steps=[]
            value=None
            while True:
                try:
                    step=process.send(value)
                except StopIteration:
                    break
                if step.get('ready'):
                    ready=step
                    step=process.send(None)
                    self.assertEqual(ready['node'],step['node'])
                steps.append(step)
                value=None if 'result' in step else '  Orchard  '
            self.assertEqual([e['parent'] for e in steps if e['node']['type']==gate['type']],['sub'])
            self.assertEqual(steps[-1]['result'],SOURCE['config']['text'])

    def test_propagate_real_image_reference_only_while_unmodified(self):
        pic=node('pic','image',path='img.JPG')
        agent=node('a','agent',role='describe')
        for path in ('../bad.png','bad.svg','/bad.jpeg','hidden.txt'):
            with self.assertRaises(mesa.StepError):
                trace(node('s','image',path=path))
        for mid, expected in [(node('x','approval',question='?'),'pic'),
                              (node('x','fn',op='trim'),'')]:
            graph=chain(pic,block(mid),agent,OUT)
            expanded=mesa.expand(graph)
            answers={'pic':'image text','a':'done'}
            answers.update({n['id']:'image text' for n in expanded['nodes'] if n['type']=='approval'})
            events=run(graph,answers)
            self.assertEqual(events['a']['imageSource'],expected)
        gate=block(node('a','agent',role='describe'))
        graph=chain(pic,gate,OUT)
        inner=next(n['id'] for n in mesa.expand(graph)['nodes'] if n['type']=='agent')
        self.assertEqual(run(graph,{'pic':'data',inner:'done'})[inner]['imageSource'],'pic')

    def test_snapshot_normalizes_loose_fields_and_omits_unused_text(self):
        child=dict(nodes=[dict(id='input',type='text',config={'text':'not part of public design'}),
                          dict(id='f',type='fn'),dict(id='o',type='output')],
                   edges=[link('input','f'),link('f','o')])
        graph=chain(SOURCE,node('sub','subcircuit',design=json.dumps(child)),OUT)
        valid=mesa.validate(graph)
        self.assertIn('not part of public design',str(graph))
        self.assertNotIn('not part of public design',str(valid))
        self.assertEqual(mesa.validate(valid),valid)
        inner=json.loads(valid['nodes'][1]['config']['design'])
        self.assertEqual(inner['nodes'][0]['config']['text'],'')
        self.assertEqual(inner['nodes'][1]['config']['op'],'trim')
        self.assertTrue(inner['nodes'][1]['name'])
        self.assertEqual(mesa.simulate(valid)['text'],'Orchard')

    def test_embedded_design_size_is_checked_before_and_after_normalization(self):
        nodes=[dict(id='in',type='text')]+[
            dict(id=str(i),type='compare',config={'op':'literal','value':'x'*12000})
            for i in range(21)]
        nodes.extend([dict(id='pad',type='compare',config={'op':'literal','value':''}),
                      dict(id='out',type='output')])
        child=chain(*nodes)
        def design():
            return json.dumps(child,separators=(',',':'))
        nodes[-2]['config']['value']='x'*(mesa.data.MAX_DESIGN-len(design()))
        self.assertEqual(len(design()),mesa.data.MAX_DESIGN)
        for text in (design(),design()+' '):
            with self.assertRaises(ValueError):
                mesa.validate(chain(SOURCE,node('box','subcircuit',design=text),OUT))

    def test_only_design_snapshots_bounded_depth_count_and_arity(self):
        for child in (dict(chain(SOURCE,OUT),minutes=60),dict(chain(SOURCE,OUT),scope='any'),
                     chain(node('n','number',value='1'),OUT),chain(SOURCE,node('t','text',text='aaa'),OUT),
                     chain(SOURCE,node('f','file',path='../file.txt'),OUT),chain(SOURCE),
                     chain(SOURCE,node('x','shell'),OUT)):
            with self.subTest(child=child), self.assertRaises(mesa.StepError):
                mesa.validate(chain(SOURCE,node('b','subcircuit',design=json.dumps(child)),OUT))
        with self.assertRaises(mesa.StepError):
            mesa.validate(chain(SOURCE,node('b','subcircuit',design='{"nodes":[],"nodes":[],"edges":[]}'),OUT))
        node1=block()
        for _ in range(2):
            node1=block(node1)
        self.assertTrue(mesa.validate(chain(SOURCE,node1,OUT),True))
        self.assertRaises(mesa.StepError,mesa.validate,chain(SOURCE,block(node1),OUT),True)
        many=[block(*[node(str(i),'fn') for i in range(30)],ident='b'+str(n)) for n in range(4)]
        self.assertRaises(mesa.StepError,mesa.validate,chain(SOURCE,*many,OUT),True)
