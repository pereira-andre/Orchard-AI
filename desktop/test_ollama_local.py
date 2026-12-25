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


MODEL = 'qwen3.5:4b'
META = dict(capabilities=['completion', 'thinking'], model_info={'qwen35.context_length': 65536})
DONE = dict(done=True, done_reason='stop', eval_count=16, eval_duration=2_000_000_000)
SOURCE = dict(name='Contrato.pdf', page=2, part=2, ocr=False, text='Garantia até 2030. [D7]')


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

    def test_inventory(self):
        installed = dict(name=MODEL, size=2350000000)
        self.replies.append(response(dict(models=[installed, None, dict(name='ausente'),
            dict(installed, name='remoto:cloud'), dict(installed, name='remoto:9b-cloud'),
            dict(installed, name='alias', remote_model='remoto'), dict(installed, name='texto', size=0),
            dict(installed, name='embedding', capabilities=['embedding']),
            dict(installed, name='outra', remote_host='https://example.org'),
            dict(installed, name='<script>'), dict(installed, name='qwen3:4b:local')])))
        self.assertEqual(local.discover(), {MODEL: {'label': MODEL, 'detail': 'Ollama local · 2,35 GB'}})
        self.assertEqual(self.requests, [('GET','/api/tags',{})])
        self.connect.side_effect = OSError()
        self.assertEqual(local.discover(), {})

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


if __name__ == '__main__':
    unittest.main()
