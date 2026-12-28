"""Simulador descartável do protocolo binário do LocalMaxxer, sem pesos nem rede."""
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import lmx_client as client


LFM = 'lfm2.5-8b-a1b'
QWEN = 'qwen4-35b-a3b'
ROWS = [dict(role='system', content='Responde em português.'),
        dict(role='user', content='Chá ou café? 🍵')]

SIMULATOR = r"""
import json, os, struct, sys, time
from pathlib import Path

mode = Path('scenario').read_text()
assert sys.argv[1:] == ['serve', '--parent-pid', str(os.getppid())]
assert os.environ['LMX_MODELS'] == str(Path.cwd() / 'pesos locais')
assert 'ORCHARD_PRIVATE_TEST' not in os.environ
assert 'LMX_CPU' not in os.environ
assert os.environ['LMX_NOTURBO']=='1'

def outgoing(**msg):
    data = json.dumps(msg, ensure_ascii=False).encode()
    frame = struct.pack('<I', len(data)) + data
    for i in range(0, len(frame), 3):
        sys.stdout.buffer.write(frame[i:i+3])
        sys.stdout.buffer.flush()

def receive():
    size = int.from_bytes(sys.stdin.buffer.read(4), 'little')
    if not size:
        sys.exit(0)
    msg = json.loads(sys.stdin.buffer.read(size))
    with open('frames.jsonl','a') as log:
        print(json.dumps(msg), file=log)
    if msg['type'] == 'shutdown':
        sys.exit(0)
    return msg

if mode == 'broken':
    os.write(1, b'\x08\x00\x00\x00abc')
    sys.exit(0)
if mode == 'oversized':
    os.write(1, struct.pack('<I',16777217))
    sys.exit(0)
if mode == 'bad-json':
    os.write(1, b'\x01\x00\x00\x00{')
    sys.exit(0)
if mode == 'stuck':
    os.write(1, b'\x01')
    time.sleep(20)
outgoing(type='hello',engine='lmx-engine',version='0.3.0',protocol=2 if mode=='bad-version' else 1,inference=True)
load = receive()
assert load['type']=='load'
if mode=='warm':
    outgoing(type='warm_progress',done=0,total=768,finished=False)
if mode=='warm-wrong-id':
    outgoing(type='warm_progress',id='anterior',done=0,total=768,finished=False)
if mode=='warm-malformed':
    outgoing(type='warm_progress',done=0,total=768)
if mode=='warm-stalled':
    for _ in range(40):
        outgoing(type='warm_progress',done=0,total=768,finished=False)
        time.sleep(.025)
variant = load['variant'] if load['model'].startswith('qwen') else None
outgoing(type='model_state', id=load['id'], loaded=True, model=load['model'],context=load['context'],
         variant='another' if mode=='wrong-variant' else variant)
if mode=='warm':
    outgoing(type='warm_progress',done=128,total=768,finished=False)
if mode=='blocked-write':
    time.sleep(20)
while True:
    req = receive()
    assert req['type']=='generate'
    rid = req['id']
    if mode=='blocked-read':
        Path('reading').touch()
        while True:
            receive()
    if mode=='error':
        outgoing(type='error', id=rid, message='SEGREDO DO UTILIZADOR')
        continue
    if mode=='tool':
        outgoing(type='tool_call', id=rid, name='shell', args={})
        continue
    if mode=='other':
        outgoing(type='tokens', id='anterior', text='OCULTO', think=False)
        continue
    outgoing(type='gen_start', id=rid, prompt_tokens=13, prefilled_tokens=0)
    outgoing(type='gen_progress', id=rid, read=8, total=13)
    if mode=='warm':
        outgoing(type='warm_progress',done=768,total=768,finished=True)
    outgoing(type='tokens', id=rid, text='ignorar', think=True, think_done=True)
    if mode!='empty':
        outgoing(type='tokens', id=rid, text='Café', think=False, count=2)
        outgoing(type='tokens', id=rid, text='Chá', think=False, count=0, redo=True)
        outgoing(type='tokens', id=rid, text=' 🍵!', think=False, count=3)
    outgoing(type='done', id=rid, cancelled=mode=='cancelled',
             stats=dict(tokens=5, tok_s=19.5 if mode!='nonfinite' else float('nan')))
"""


@unittest.skipUnless(os.name=='posix', 'Motor local para Mac.')
class LocalMaxxer(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.exe = self.base/'motor local'
        self.root = self.base/'pesos locais'
        self.root.mkdir()
        (self.base/'engine.py').write_text(SIMULATOR)
        self.exe.write_text('#!/bin/sh\nexec '+shlex.quote(sys.executable)+' -I -B engine.py "$@"\n')
        self.exe.chmod(0o700)
        self.enterContext(patch.dict(os.environ, {'ORCHARD_PRIVATE_TEST':'Privado', 'LMX_CPU':'1'}))

    def session(self, mode='chat', model=LFM, variant=''):
        (self.base/'scenario').write_text(mode)
        s = client.Session(str(self.exe), str(self.root), model, variant)
        self.addCleanup(s.close)
        return s

    def frames(self):
        return [json.loads(x) for x in (self.base/'frames.jsonl').read_text().splitlines()]

    def test_fragmented_frames_thinking_redo_and_reuse(self):
        s = self.session()
        self.assertFalse((self.base/'frames.jsonl').exists())
        s.load()
        s.load()
        for thinking in [True, False]:
            events=[]
            s.stream(ROWS, events.append, max_tokens=1024, thinking=thinking)
            self.assertEqual(events,[dict(type='delta',text='Café'),dict(type='replace',text='Chá'),
                                     dict(type='delta',text=' 🍵!'),dict(type='done',tokens=5,tps=19.5)])
        s.close()
        s.close()
        load, first, second, end = self.frames()
        self.assertEqual(load['context'], 8192)
        self.assertEqual(load['variant'], 'LiquidAI-Q4_K_M')
        self.assertEqual(first['messages'], ROWS)
        self.assertEqual(first['max_tokens'],1024)
        self.assertEqual(first['effort'],'low')
        self.assertEqual(second['effort'],'off')
        self.assertNotEqual(first['id'],second['id'])
        self.assertNotIn('agent',first)
        self.assertNotIn('tools',first)
        self.assertEqual(end, {'type':'shutdown'})
        self.assertRaises(ValueError, s.load)

    def test_session_can_be_reused_immediately_at_done(self):
        session = self.session()
        session.load()
        events = []
        def next_agent(event):
            if event['type']=='done':
                session.stream(ROWS,events.append)
        session.stream(ROWS,next_agent)
        self.assertEqual(events[-1],dict(type='done',tokens=5,tps=19.5))

    def test_qwen_explicit_variant_and_failed_selection(self):
        s = self.session(model=QWEN,variant='ud_iq2_xxs')
        s.load()
        s.close()
        self.assertEqual(self.frames()[0]['variant'],'ud_iq2_xxs')
        self.assertRaises(ValueError, self.session('wrong-variant',QWEN,'q8_0').load)
        self.assertRaises(ValueError, self.session, 'chat', QWEN, '../outro')
        self.assertRaises(ValueError, self.session, 'chat', 'deepseek-v4.1-flash', 'ud_iq1_s')

    def test_mac_warm_progress_can_cross_load_and_stream(self):
        session = self.session('warm')
        session.load()
        events = []
        session.stream(ROWS,events.append)
        self.assertEqual([e['type'] for e in events], ['delta','replace','delta','done'])
        for mode in ('warm-wrong-id', 'warm-malformed'):
            self.assertRaises(ValueError,self.session(mode).load)
        with patch.object(client,'_LOAD_TIMEOUT',.15):
            self.assertRaisesRegex(ValueError,'demasiado',self.session('warm-stalled').load)

    def test_handshake_protocol_and_broken_frames(self):
        for mode in ('bad-version','broken','oversized','bad-json'):
            with self.subTest(mode=mode):
                self.assertRaises(ValueError,self.session(mode).load)

    def test_no_forwarding_of_tools_or_nontext(self):
        s = self.session()
        s.load()
        for invalid in [[],[dict(role='tool',content='texto')],
                         [dict(role='user',content='texto',agent={})],
                         [dict(role='assistant',content='texto',tool_calls=[])],
                         [dict(role='user',content=['imagem'])]]:
            self.assertRaises(ValueError,s.stream,invalid,self.fail)
        self.assertRaises(ValueError,s.stream,ROWS,self.fail,max_tokens=-1)
        self.assertRaises(ValueError,s.stream,ROWS,self.fail,max_tokens=9000)
        s.close()
        self.assertEqual([msg['type'] for msg in self.frames()], ['load','shutdown'])

    def test_engine_errors_cancelled_and_unexpected_frames(self):
        for mode in ('other','tool','empty','cancelled','error','nonfinite'):
            with self.subTest(mode=mode):
                s = self.session(mode)
                s.load()
                events=[]
                with self.assertRaises(ValueError) as err:
                    s.stream(ROWS,events.append)
                self.assertNotIn('SEGREDO',str(err.exception))
                self.assertNotIn('OCULTO',repr(events))
                self.assertFalse(any(m['type']=='done' for m in events))

    def test_limits_and_timeout(self):
        with patch.object(client,'_HELLO_TIMEOUT',.15):
            self.assertRaisesRegex(ValueError,'demasiado',self.session('stuck').load)
        s=self.session()
        s.load()
        with patch.object(client,'_MAX_FRAME',128):
            self.assertRaisesRegex(ValueError,'limites',s.stream,ROWS,self.fail)
        s=self.session()
        s.load()
        with patch.object(client,'_MAX_ANSWER',2):
            self.assertRaisesRegex(ValueError,'tamanho',s.stream,ROWS,self.fail)

    def test_interrupt_blocked_read_and_write(self):
        for mode in ('blocked-read','blocked-write'):
            with self.subTest(mode=mode):
                s=self.session(mode)
                s.load()
                child=s._child
                errors=[]
                def run():
                    try:
                        s.stream([dict(role='user',content='x'*300000)],self.fail)
                    except ValueError as exc:
                        errors.append(str(exc))
                t=threading.Thread(target=run)
                t.start()
                deadline = time.monotonic()+2
                while mode=='blocked-read' and not (self.base/'reading').exists() and time.monotonic()<deadline:
                    time.sleep(.01)
                if mode=='blocked-write':
                    time.sleep(.1)
                s.close()
                t.join(timeout=3)
                self.assertFalse(t.is_alive())
                self.assertIsNotNone(child.poll())
                self.assertTrue(errors and 'interrompido' in errors[0])
                if mode=='blocked-read':
                    _,req,cancel,end=self.frames()
                    self.assertEqual(cancel,{'type':'cancel','id':req['id']})
                    self.assertEqual(end,{'type':'shutdown'})
