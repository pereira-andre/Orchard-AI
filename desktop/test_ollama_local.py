"""Protocolo Ollama com ligações simuladas, sem rede, GPU ou histórico do utilizador."""
from io import BytesIO
import json
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop import ollama_local as local
import benchmark_local


MODEL = 'qwen3.5:4b'
META = dict(capabilities=['completion', 'thinking'], model_info={'qwen35.context_length': 65536})
TOOL_META = dict(META, capabilities=['completion', 'vision', 'tools'])
DONE = dict(done=True, done_reason='stop', eval_count=16, eval_duration=2_000_000_000)
SOURCE = dict(name='Contrato.pdf', page=2, part=2, ocr=False, text='Garantia até 2030. [D7]')


def invocation(name, args):
    return dict(message=dict(tool_calls=[dict(function=dict(name=name, arguments=args))]))


def response(*rows, status=200):
    obj = BytesIO(b''.join(r if isinstance(r, bytes) else json.dumps(r).encode() + b'\n' for r in rows))
    obj.status = status
    return obj


class LocalChat(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.stop = threading.Event()
        self.requests = []
        self.replies = []
        self.messages = [dict(role='system', content='Regras'), dict(role='user', content='E a garantia?')]

        def connect(host, port, timeout):
            self.assertEqual((host, port), ('127.0.0.1', 11434))
            self.assertTrue(0 < timeout <= 5)
            conn = Mock()
            conn.request.side_effect = lambda method, path, body=b'{}', headers=None: self.requests.append(
                (method, path, json.loads(body)))
            conn.getresponse.side_effect = lambda: self.replies.pop(0)
            return conn
        self.connect = self.enterContext(patch.object(local.http.client, 'HTTPConnection', side_effect=connect))

    def submit(self, model=MODEL, **kw):
        local.stream(model, dict(messages=self.messages, **kw), self.events.append, self.stop)

    def test_warm_local_model_only_with_bounded_desktop_interval(self):
        for desktop, seconds, expected in ((True,90,'90s'),(True,60,'60s'),(True,0,0),
                                            (True,91,0),(False,90,0),(True,True,0)):
            self.replies += [response(META),response(dict(DONE,message=dict(content='Ok')))]
            self.submit(desktopMode=desktop,warmSeconds=seconds)
            self.assertEqual(self.requests[-1][2]['keep_alive'],expected)

    def test_preload_and_reuse_use_the_same_local_context(self):
        digest = 'a' * 64
        self.stop = local.Session(MODEL, digest)
        row = dict(model=MODEL, digest='sha256:' + digest, expires_at='2026-01-01T10:00:00Z')
        self.replies += [response(META), response(dict(models=[])), response(dict(done=True, done_reason='load')),
                         response(dict(models=[row]))]
        self.stop.preload(300)
        self.assertEqual(self.requests[2], ('POST', '/api/chat', dict(
            model=MODEL + ':local', messages=[], stream=False, options=dict(num_ctx=16384), keep_alive='300s')))
        self.assertFalse(self.events)
        updated = dict(row, expires_at='2026-01-01T10:05:00Z')
        self.replies += [response(META), response(dict(models=[row])),
                         response(dict(DONE, message=dict(content='Ok'))), response(dict(models=[updated]))]
        self.submit(desktopMode=True, warmSeconds=300)
        self.assertEqual(self.requests[-2][2]['keep_alive'], '300s')
        self.assertEqual(self.requests[-2][2]['options']['num_ctx'], 16384)
        self.assertEqual([e['type'] for e in self.events], ['delta', 'done'])
        self.replies += [response(dict(models=[updated])), response(dict(done=True, done_reason='unload'))]
        self.stop._release()
        self.assertEqual(self.requests[-1], ('POST', '/api/chat', dict(
            model=MODEL + ':local', messages=[], stream=False, keep_alive=0)))
        self.assertFalse(self.replies)
        self.stop._release()
        self.assertEqual(len(self.requests), 10)

    def test_preload_does_not_evict_a_shared_model(self):
        digest = 'b' * 64
        row = dict(model=MODEL, digest=digest, expires_at='2026-01-01T10:00:00Z')
        self.stop = local.Session(MODEL, digest)
        self.replies += [response(META), response(dict(models=[row]))]
        self.stop.preload(60)
        self.stop._release()
        self.assertEqual([r[1] for r in self.requests], ['/api/show', '/api/ps'])
        # Se a etiqueta, o prazo ou a identidade mudarem depois do
        # carregamento, a reserva pode corresponder a outra aplicação.
        for changed in [dict(row, expires_at='2026-01-01T11:00:00Z'), dict(row, digest='c' * 64),
                        dict(row, model='outro:alias'), dict(row, remote_host='example.invalid')]:
            self.stop = local.Session(MODEL, digest)
            self.replies += [response(META), response(dict(models=[])), response(dict(done=True)),
                             response(dict(models=[row])), response(dict(models=[changed]))]
            self.stop.preload(600)
            self.stop._release()
            self.assertFalse(self.replies)
            self.assertEqual(self.requests[-1][1], '/api/ps')

    def test_preload_checks_capabilities_cancel_and_intervals(self):
        self.stop = local.Session(MODEL, 'd' * 64)
        for seconds in (False, 1, 0, '5m', 3600, -1):
            self.assertRaises(ValueError, self.stop.preload, seconds)
        self.assertRaises(ValueError, local.Session, 'x:cloud', '')
        self.assertFalse(self.requests)
        for info in (dict(META, remote_model='x'), dict(capabilities=['embedding'])):
            self.replies += [response(info)]
            self.assertRaises(ValueError, self.stop.preload, 900)
        self.stop.set()
        self.stop.preload(900)
        self.assertEqual([r[1] for r in self.requests], ['/api/show', '/api/show'])

    def test_preload_bad_server_replies_never_trigger_downloads(self):
        self.stop = local.Session(MODEL, '')
        for result in (dict(done=False), dict(error='not found'), dict(done=True,remote_host='x')):
            self.replies += [response(META), response(result)]
            with self.assertRaises(ValueError):
                self.stop.preload(60)
        self.assertTrue(all(path in ('/api/chat', '/api/show') for _, path, _ in self.requests))

    def test_programmer_validates_entire_batch_before_one_step(self):
        first = invocation('read_file',dict(path='a.py'))
        second = invocation('read_file',dict(path='b.py'))
        combined = dict(message=dict(tool_calls=first['message']['tool_calls']+second['message']['tool_calls']))
        for pieces in ((first,second),(combined,)):
            self.events.clear()
            self.replies += [response(TOOL_META),response(*pieces,DONE)]
            self.submit(desktopMode=True,programmer=True,agent=True)
            self.assertEqual([e for e in self.events if e['type']=='tool'],
                             [dict(type='tool',name='read_file',arguments=dict(path='a.py'))])
            self.assertEqual(self.events[0]['type'],'notice')
        for pieces in ((first,invocation('run_command',dict(command='pwd')),DONE),
                       (combined,dict(DONE,done_reason='length')),
                       (first,second),(invocation('finish_changes',dict(summary='ok',review='ok')),second,DONE)):
            self.events.clear()
            self.replies += [response(TOOL_META),response(*pieces)]
            with self.assertRaises(ValueError):
                self.submit(desktopMode=True,programmer=True,agent=True)
            self.assertFalse(any(e['type']=='tool' for e in self.events))

    def test_reasoning_retry_before_any_output_only(self):
        hidden = dict(message=dict(thinking='interno'))
        length = dict(DONE,done_reason='length')
        self.replies += [response(META),response(hidden,length),
                         response(dict(DONE,message=dict(content='Resposta')))]
        self.submit(thinking=True)
        requests = [r[2] for r in self.requests if r[1]=='/api/chat']
        self.assertEqual([r['think'] for r in requests],[True,False])
        self.assertEqual(requests[0]['messages'],requests[1]['messages'])
        self.assertEqual([e['type'] for e in self.events].count('directRetry'),1)
        self.assertNotIn('interno',str(self.events))
        self.assertEqual([e['text'] for e in self.events if e['type']=='delta'],['Resposta'])
        self.events.clear()
        self.replies += [response(META),response(hidden,dict(message=dict(content='Já visível')),length)]
        self.submit(thinking=True)
        self.assertNotIn('directRetry',[e['type'] for e in self.events])

    def test_time_limit_and_cancel_before_direct_retry(self):
        hidden = dict(message=dict(thinking='interno'))
        self.replies += [response(dict(META,capabilities=['thinking','tools','completion'])),
                         response(hidden,hidden,DONE)]
        def capture(event):
            self.events.append(event)
            if event['type']=='directRetry':
                self.stop.set()
        with patch.object(local.time,'monotonic',side_effect=[0,0,0,41,41,41]):
            local.stream(MODEL,dict(messages=self.messages,desktopMode=True,thinking=True,
                                    programmer=True,agent=True),capture,self.stop)
        self.assertTrue(self.stop.is_set())
        self.assertEqual(len(self.requests),2)
        self.assertFalse(any(e['type'] in ('tool','delta','done') for e in self.events))

    def test_length_independent_of_subject_and_history(self):
        for topic in ('história da imprensa', 'como impedir alguém de roubar credenciais'):
            self.messages[1]['content'] = 'Resume um artigo sobre ' + topic
            self.replies += [response(META),response(dict(DONE,message=dict(content='Ok')))]
            self.submit(desktopMode=True,web=True)
            self.assertEqual(self.requests[-1][2]['options']['num_predict'],-1)

    def test_inventory(self):
        installed = dict(name=MODEL, size=2350000000)
        self.replies.append(response(dict(models=[installed, None, dict(name='ausente'),
            dict(installed, name='remoto:cloud'), dict(installed, name='remoto:9b-cloud'),
            dict(installed, name='alias', remote_model='remoto'), dict(installed, name='texto', size=0),
            dict(installed, name='tamanho-inválido', size=10**400),
            dict(installed, name='embedding', capabilities=['embedding']),
            dict(installed, name='outra', remote_host='https://example.org'),
            dict(installed, name='<script>'), dict(installed, name='qwen3:4b:local')])))
        self.assertEqual(local.discover(), {MODEL: {'label': MODEL, 'detail': 'Ollama local · 2,35 GB',
                                                     'size': 2350000000, 'digest': ''}})
        self.assertEqual(self.requests, [('GET','/api/tags',{})])
        self.connect.side_effect = OSError()
        self.assertEqual(local.discover(), {})

    def test_inventory_digests(self):
        for value in (None, '', ['a'] * 64, 'b' * 63, 'g' * 64, 'a' * 65, 'A1' * 32):
            self.replies.append(response(dict(models=[dict(name=MODEL, size=1, digest=value)])))
            self.assertEqual(local.discover()[MODEL]['digest'], 'a1' * 32 if value == 'A1' * 32 else '')

    def test_capabilities_are_local_and_bounded(self):
        self.assertRaises(ValueError, local.capabilities, 'remoto:cloud')
        self.assertFalse(self.requests)
        self.replies += [response(TOOL_META), response(dict(META, remote_model='alias')),
                         response(dict(META, capabilities=['completion', {}])), response({}, status=307)]
        self.assertEqual(local.capabilities(MODEL), {'completion', 'tools', 'vision'})
        self.assertLessEqual(self.connect.call_args.kwargs['timeout'], 1.5)
        for _ in range(3):
            self.assertRaises(ValueError, local.capabilities, MODEL)
        self.assertEqual(self.requests, [('POST', '/api/show', {'model': MODEL+':local'})]*4)

    def measure(self, model=MODEL):
        with patch.dict(sys.modules, ollama_local=local):
            return benchmark_local.measure(model, self.stop, desktop=True)

    def test_measurement_local_and_anonymous(self):
        self.replies += [response(META), response(dict(message=dict(thinking='interno')),
                         dict(message=dict(content='Resposta')), DONE),
                         response(dict(models=[dict(model='outro', size=50), dict(model=MODEL, size=2**31)]))]
        stats = self.measure()
        self.assertEqual([r[1] for r in self.requests], ['/api/show', '/api/chat', '/api/ps'])
        payload = self.requests[1][2]
        self.assertEqual(payload['model'], MODEL + ':local')
        self.assertNotIn('tools', payload)
        self.assertFalse(payload['think'])
        self.assertEqual(payload['keep_alive'], 0)
        self.assertEqual(payload['options']['num_predict'], 48)
        self.assertEqual(payload['options']['temperature'], 0)
        self.assertEqual(payload['messages'], [dict(role='user', content=benchmark_local._PROMPT)])
        self.assertEqual(stats['memoryKind'], 'ollama')
        self.assertEqual(stats['memoryMiB'], 2048)
        self.assertEqual(stats['tps'], 8)
        self.assertEqual(stats['tokens'], 16)
        self.assertGreaterEqual(stats['durationMs'], stats['firstMs'])
        self.assertGreater(stats['firstMs'], 0)
        self.assertNotIn('Resposta', str(stats))
        self.assertNotIn('interno', str(stats))

    def test_measurement_optional_memory(self):
        for status in (response({}, status=404), response(dict(models=[None, dict(model='outro', size=234)])),
                       response(dict(models=[dict(model=MODEL, size=True)])), response(b'{')):
            self.replies += [response(META), response(dict(DONE, message=dict(content='Ok'))), status]
            row = self.measure()
            self.assertIsNone(row['memoryMiB'])
            self.assertIsNone(row['memoryKind'])
            self.assertEqual(row['tps'], 8)

    def test_measurement_invalid_or_cancelled(self):
        self.stop.set()
        self.assertRaisesRegex(ValueError, 'interrompido', self.measure)
        self.stop.clear()
        self.assertRaises(ValueError, self.measure, 'alias:cloud')
        self.assertFalse(self.requests)
        self.replies.append(response(dict(META, remote_host='https://example.org')))
        self.assertRaises(ValueError, self.measure)
        self.assertEqual(len(self.requests), 1)
        for event in (invocation('list_files', {}), dict(DONE, message=dict(thinking='interno')), DONE):
            self.replies += [response(META), response(event)]
            self.assertRaises(ValueError, self.measure)
        for invalid in (dict(eval_count=49), dict(eval_duration=0)):
            self.replies += [response(META), response(dict(DONE, message=dict(content='Ok'), **invalid)),
                             response(dict(models=[]))]
            self.assertRaises(ValueError, self.measure)

    def test_measurement_cancel_while_loading(self):
        closed = threading.Event()
        show, chat = Mock(), Mock()
        show.getresponse.return_value = response(META)
        chat.sock.shutdown.side_effect = lambda _: closed.set()
        def wait_for_model():
            self.stop.set()
            self.assertTrue(closed.wait(2))
            raise ConnectionResetError()
        chat.getresponse.side_effect = wait_for_model
        self.connect.side_effect = [show, chat]
        self.assertRaisesRegex(ValueError, 'interrompido', self.measure)
        chat.sock.shutdown.assert_called_once()
        chat.close.assert_called_once()

    def test_inventory_must_be_verified_before_download(self):
        for row in (None, {}, dict(models=[None]), dict(models=[dict(name=MODEL,size=0)]),
                    dict(models=[dict(name=MODEL,remote_host='https://example.org',size=10)]),
                    dict(models=[dict(name='library/'+MODEL,size=10)])):
            self.replies.append(response(row))
            self.assertRaises(ValueError,local.discover,before_pull=MODEL)
        self.replies += [response(dict(models=[])),response(dict(models=[dict(name=MODEL,size=10)]))]
        self.assertEqual(local.discover(before_pull=MODEL),{})
        self.assertIn(MODEL,local.discover(before_pull=MODEL))
        self.connect.side_effect = OSError()
        self.assertRaises(ValueError,local.discover,before_pull=MODEL)
        self.assertEqual(local.discover(),{})

    def test_local_only(self):
        for name in ('remoto:cloud','remoto:9b-cloud','qwen3:9b:cloud', 'https://server', None):
            self.assertRaises(ValueError, self.submit, name)
        for arg in ('agent', 'programmer', 'pictures', 'tools'):
            self.assertRaises(ValueError, self.submit, **{arg: True})
        self.assertFalse(self.requests)
        for rejected in (response(dict(META, remote_host='https://example.org')),
                         response(dict(META, capabilities=['embedding'])),
                         response({}, status=307), response({}, status=404),
                         response(dict(META, model_info={'qwen35.context_length': -1}))):
            self.replies.append(rejected)
            self.assertRaises(ValueError, self.submit)
        self.assertEqual(self.requests, [('POST', '/api/show', {'model': MODEL+':local'})]*5)

    def test_stream(self):
        self.replies += [response(META), response(
            dict(message=dict(thinking='interno')), dict(message=dict(content='<thi')),
            dict(message=dict(content='nk>oculto</think>Em ')), dict(DONE, message=dict(content='2030 [D1].')))]
        self.submit(thinking=True, library=[SOURCE])
        self.assertEqual([r[1] for r in self.requests], ['/api/show','/api/chat'])
        payload = self.requests[1][2]
        self.assertEqual(payload['model'], MODEL + ':local')
        self.assertNotIn('tools', payload)
        self.assertTrue(payload['think'])
        self.assertFalse(payload['truncate'])
        self.assertLessEqual(payload['options']['num_ctx'], 16384)
        self.assertIn('[D1]', payload['messages'][-1]['content'])
        self.assertNotIn('[D7]', payload['messages'][-1]['content'])
        self.assertEqual(self.messages[-1]['content'], 'E a garantia?')
        self.assertEqual(self.events[0], dict(type='library', count=1))
        self.assertEqual(''.join(e['text'] for e in self.events if e['type']=='delta'), 'Em 2030 [D1].')
        self.assertNotIn('interno', str(self.events))
        self.assertIn('thought', [e['type'] for e in self.events])
        self.assertEqual(self.events[-1], dict(type='done', tokens=16, tps=8.0))

    def test_history_and_source_limits(self):
        self.messages[1:1] = [dict(role='user', content='antiga '*800), dict(role='assistant', content='já li')]
        self.replies += [response(dict(META,model_info={'qwen35.context_length':2048})),
                         response(dict(DONE, message=dict(content='Resposta'), done_reason='length'))]
        self.submit(library=[SOURCE,dict(SOURCE, text='texto longo '*600)])
        payload=self.requests[-1][2]
        self.assertEqual(len(payload['messages']), 2)
        self.assertIn(SOURCE['name'], payload['messages'][-1]['content'])
        self.assertNotIn('texto longo', str(payload))
        self.assertEqual([r['count'] for r in self.events if r['type']=='library'], [1])
        self.assertEqual(len([r for r in self.events if r['type']=='notice']), 3)

    def test_no_partial_question_or_focused_reference(self):
        self.replies += [response(META), response(META)]
        self.assertRaises(ValueError, self.submit, focused=True, library=[dict(SOURCE, text='á'*20000)])
        self.messages[-1]['content']='ç'*16000
        self.assertRaises(ValueError, self.submit)
        self.assertEqual([r[1] for r in self.requests], ['/api/show','/api/show'])

    def test_website_summary(self):
        self.replies += [response(dict(META, capabilities=['completion'])),
                         response(dict(DONE, message=dict(content='Ok [1]')))]
        self.submit(web=True, library=[SOURCE], thinking=True)
        self.assertNotIn(SOURCE['name'], str(self.requests))
        self.assertNotIn('think', self.requests[-1][2])
        self.assertEqual([e['type'] for e in self.events], ['notice','delta','done'])

    def test_invalid_or_interrupted_stream(self):
        for event in (b'{',b'',dict(message=dict(tool_calls=[{}])),dict(message=dict(content='<tool_call>')),
                      dict(message=dict(content='parcial')),dict(error='segredo'),dict(DONE,eval_count=-1)):
            self.events.clear()
            self.replies += [response(META), response(event)]
            with self.assertRaises(ValueError) as error:
                self.submit()
            self.assertNotIn('segredo', str(error.exception))
            self.assertNotIn('done', [e['type'] for e in self.events])

    def test_cancel(self):
        self.stop.set()
        self.submit()
        self.assertFalse(self.requests)
        self.stop.clear()
        self.replies += [response(META), response(dict(message=dict(content='ok')), DONE)]

        def stop_after_first(event):
            self.events.append(event)
            self.stop.set()
        local.stream(MODEL,dict(messages=self.messages),stop_after_first,self.stop)
        self.assertEqual(self.events,[dict(type='delta',text='ok')])

    def test_desktop_vision_and_ocr_fallback(self):
        pictures = ['aW1hZ2VtMQ==', 'aW1hZ2VtMg==']
        self.messages[0]['content'] += '\nRecebeste as imagens do último grupo de anexos.'
        self.messages[1:1] = [dict(role='user', content='Antes'), dict(role='assistant', content='Ok')]
        self.messages[-1]['content'] += ' OCR de teste'
        for supported in (True, False):
            with self.subTest(supported=supported):
                self.events.clear()
                capabilities = ['completion', 'vision'] if supported else ['completion']
                self.replies += [response(dict(META, capabilities=capabilities)), response(DONE)]
                self.submit(desktopMode=True, pictures=pictures)
                payload = self.requests[-1][2]
                self.assertEqual(payload['model'], MODEL + ':local')
                rows = payload['messages']
                self.assertNotIn('tools', payload)
                self.assertIn('OCR de teste', rows[-1]['content'])
                self.assertFalse(any('images' in m for m in rows[:-1]))
                if supported:
                    self.assertEqual(rows[-1]['images'], pictures)
                    self.assertNotIn('notice', [e['type'] for e in self.events])
                else:
                    self.assertNotIn('images', rows[-1])
                    self.assertNotIn('Recebeste as imagens', rows[0]['content'])
                    self.assertIn('OCR', rows[0]['content'])
                    self.assertIn('notice', [e['type'] for e in self.events])
                self.assertTrue(all('images' not in m for m in self.messages))

    def test_desktop_agent_needs_native_tools(self):
        self.replies.append(response(META))
        with self.assertRaisesRegex(ValueError, 'ferramentas'):
            self.submit(desktopMode=True, agent=True)
        self.assertEqual([r[1] for r in self.requests], ['/api/show'])
        # O cliente não pode injetar um catálogo, nem mesmo no modo desktop.
        self.assertRaises(ValueError, self.submit, desktopMode=True, agent=True, tools=[{'name':'custom'}])
        self.assertEqual(len(self.requests), 1)

    def test_desktop_tool_catalogues_and_dispatch(self):
        modes = [
            ({}, {'list_files','read_file','write_file','web_search','run_command','manage_file','trash_file'},
             [('list_files', {}), ('run_command', {'command': 'ls -lh'}),
              ('manage_file', {'operation':'copy', 'path':'a.txt', 'destination':'b.txt'})]),
            ({'programmer': True},
             {'search_code','read_file','replace_text','create_file','define_spec','finish_changes'},
             [('define_spec', dict(goal='Alterar',criteria='Funcionar',verification='Testar')),
              ('replace_text', dict(path='a.py',old='antes',new='')),
              ('finish_changes', dict(summary='Alteração', review='Revisto'))]),
            ({'programmer': True, 'readOnly': True}, {'search_code','read_file'},
             [('search_code', dict(query='função')), ('read_file', dict(path='a.py',start_line=2))]),
        ]
        for mode, allowed, calls in modes:
            for name, args in calls:
                with self.subTest(name=name):
                    self.events.clear()
                    self.replies += [response(TOOL_META), response(invocation(name, args), DONE)]
                    self.submit(desktopMode=True, agent=True, **mode)
                    payload = self.requests[-1][2]
                    self.assertEqual({tool['function']['name'] for tool in payload['tools']}, allowed)
                    self.assertTrue(all(tool['type'] == 'function' for tool in payload['tools']))
                    self.assertNotIn('comando zsh', str(payload['tools']))
                    self.assertNotIn('compilar o Orchard', str(payload['tools']))
                    self.assertEqual(payload['options']['temperature'], 0)
                    self.assertEqual(payload['model'], MODEL + ':local')
                    actual = dict(path='.') if name == 'list_files' else args
                    self.assertEqual(self.events, [dict(type='tool', name=name, arguments=actual)])

    def test_desktop_multiple_proposals_invalid_or_incomplete(self):
        first = invocation('list_files', {'path': '.'})
        other = invocation('run_command', {'command': 'pwd'})
        combined = dict(message=dict(tool_calls=first['message']['tool_calls'] + other['message']['tool_calls']))
        cases = [
            (first, other, DONE), (combined, DONE), (first,), (first, dict(DONE, done_reason='length')),
            (first, dict(error='erro privado')), (dict(message=dict(tool_calls='inválido')), DONE),
            (invocation('read_file', {'path':'a.txt','start_line':True}), DONE),
            (invocation('read_file', {'path':'a.txt','start_line':0}), DONE),
            (invocation('read_file', {'path':'a.txt','start_line':'5'}), DONE),
            (invocation('read_file', {'path':'a.txt','unexpected':True}), DONE),
            (invocation('write_file', {'path':'a.txt'}), DONE), (invocation('run_command', {}), DONE),
            (invocation('run_command', {'command':'  '}), DONE), (invocation('run_command', '{}'), DONE),
            (invocation('unknown', {}), DONE),
            (invocation('manage_file', dict(operation='delete',path='a.txt')), DONE),
            (dict(message=dict(content='<tool_call>')), DONE),
        ]
        for rows in cases:
            with self.subTest(rows=rows):
                self.events.clear()
                self.replies += [response(TOOL_META), response(*rows)]
                self.assertRaises(ValueError, self.submit, desktopMode=True, agent=True)
                self.assertFalse(any(e['type'] in ('tool', 'done') for e in self.events))
                self.assertNotIn('erro privado', str(self.events))

    def test_desktop_unauthorised_modes(self):
        for mode, name, args in [
            ({}, 'run_command', dict(command='pwd')),
            ({'web': True}, 'web_search', dict(query='teste')),
            ({'agent': True}, 'finish_changes', dict(summary='Teste', review='Revisto')),
            ({'agent': True,'programmer': True}, 'run_command', dict(command='pwd')),
            ({'agent': True,'programmer': True,'readOnly': True}, 'create_file', dict(path='a.py', content='abc')),
            ({'agent': True,'programmer': True,'readOnly': True}, 'finish_changes', dict(summary='Rever')),
        ]:
            with self.subTest(mode=mode, name=name):
                self.events.clear()
                self.replies += [response(TOOL_META), response(invocation(name, args), DONE)]
                self.assertRaises(ValueError, self.submit, desktopMode=True, **mode)
                self.assertFalse(any(e['type'] in ('tool','done') for e in self.events))

    def test_repair_after_tool(self):
        from operations import tool_messages
        self.messages += tool_messages('read_file', {'path':'demo.py'}, 'pass')
        self.messages.append(dict(role='user',content='Agora revê a alteração.'))
        self.replies += [response(TOOL_META), response(dict(DONE, message=dict(content='Ok')))]
        self.submit(desktopMode=True, agent=True, programmer=True)
        rows = self.requests[-1][2]['messages']
        self.assertEqual(rows[-3]['tool_calls'][0]['function']['name'],'read_file')
        self.assertEqual(rows[-2]['tool_name'],'read_file')
        self.assertEqual(rows[-1]['role'],'user')

    def test_desktop_tool_history_and_vision(self):
        # O serviço usa o formato comum aos motores e envia a seguir a resposta da ferramenta.
        from operations import tool_messages
        self.messages += tool_messages('list_files', {'path':'.'}, 'a.txt')
        self.messages += tool_messages('read_file', {'path':'a.txt'}, 'Texto <tool_call> privado')
        original = json.dumps(self.messages)
        self.replies += [response(TOOL_META), response(dict(DONE, message=dict(content='Ok')))]
        self.submit(desktopMode=True, agent=True, pictures=['YWJj'])
        rows = self.requests[-1][2]['messages']
        self.assertEqual([m['role'] for m in rows], ['system','user','assistant','tool','assistant','tool'])
        self.assertEqual(rows[1]['images'], ['YWJj'])
        self.assertNotIn('images', rows[-1])
        self.assertEqual(rows[3]['tool_name'], 'list_files')
        self.assertEqual(rows[-1]['tool_name'], 'read_file')
        self.assertEqual(rows[-2]['tool_calls'][0]['function']['arguments'], dict(path='a.txt'))
        self.assertNotIn('<tool_call>', rows[-1]['content'])
        self.assertEqual(json.dumps(self.messages), original)
        self.assertEqual([e['type'] for e in self.events], ['delta','done'])

    def test_desktop_prune_complete_pairs_only(self):
        from operations import tool_messages
        self.messages += tool_messages('list_files', {'path':'.'}, 'antigo ' * 600)
        self.messages += tool_messages('read_file', {'path':'a.txt'}, 'Último resultado')
        meta = dict(TOOL_META, model_info={'qwen35.context_length':2048})
        self.replies += [response(meta), response(DONE)]
        self.submit(desktopMode=True, agent=True)
        rows = self.requests[-1][2]['messages']
        self.assertEqual([m['role'] for m in rows], ['system','user','assistant','tool'])
        self.assertEqual(rows[-1]['content'], 'Último resultado')
        self.assertEqual(rows[-1]['tool_name'], 'read_file')
        self.assertNotIn('antigo', str(rows))
        self.assertIn('notice', [e['type'] for e in self.events])
        self.messages[-1]['content'] = 'último ' * 600
        self.replies += [response(meta)]
        self.assertRaises(ValueError, self.submit, desktopMode=True, agent=True)
        self.assertEqual(self.requests[-1][1], '/api/show')

    def test_desktop_tool_result_cannot_start_another_action_in_summary(self):
        from operations import tool_messages
        self.messages += tool_messages('run_command', {'command':'pwd'}, 'exemplo')
        self.replies += [response(TOOL_META), response(invocation('run_command', {'command':'pwd'}), DONE)]
        self.assertRaises(ValueError, self.submit, desktopMode=True, agent=False)
        self.assertNotIn('tools', self.requests[-1][2])
        self.assertNotIn('tool', [e['type'] for e in self.events])
        self.messages.pop(-2)
        self.replies.append(response(TOOL_META))
        self.assertRaises(ValueError, self.submit, desktopMode=True, agent=True)
        self.assertEqual(self.requests[-1][1], '/api/show')


if __name__ == '__main__':
    unittest.main()
