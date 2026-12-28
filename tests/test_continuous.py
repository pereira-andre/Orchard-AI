"""Exercitar geração contínua, ciclos e ações sem tocar no histórico do Mac."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import engine


class Continuous(unittest.TestCase):
    def fake_answer(self, parts, **args):
        events=[]
        def stream(*pos, **kw):
            self.assertEqual(kw["max_tokens"],-1)
            for n,part in enumerate(parts,1):
                yield SimpleNamespace(text=part,token=n,generation_tokens=n,generation_tps=12.0)
        fake=SimpleNamespace(model=None,tokenizer=None,prefill=lambda *_: ([],[]))
        with patch.dict(sys.modules,{"mlx_lm":SimpleNamespace(stream_generate=stream),
                   "mlx_lm.sample_utils":SimpleNamespace(make_sampler=lambda **kw: None)}), \
                patch.object(engine,"prompt_for",return_value=([1,2],False)), \
                patch.object(engine,"send",side_effect=lambda kind,**data: events.append((kind,data))):
            engine.Engine.answer(fake,dict(id="x",messages=args.pop("messages", []),**args))
        return events

    def test_long_stream_is_one_answer(self):
        parts=[str(n)+" " for n in range(6000)]+["FIM"]
        events=self.fake_answer(parts)
        self.assertEqual("".join(e["text"] for k,e in events if k=="delta"),"".join(parts))
        self.assertEqual([(k,e["tokens"]) for k,e in events if k!="delta"],[("done",6001)])

    def test_same_budget_for_a_document_and_a_followup(self):
        for topic in ('história da imprensa', 'prevenção do furto de dados',
                      'como impedir alguém de roubar credenciais'):
            rows=[dict(role='user',content='Resume o artigo sobre '+topic),
                  dict(role='assistant',content='Resumo.'),dict(role='user',content='Continua.')]
            parts=[str(n)+" " for n in range(2600)]+["FIM"]
            events=self.fake_answer(parts,messages=rows)
            self.assertEqual(events[-1][1]['tokens'],2601)
            self.assertEqual(events[-2][1]['text'],'FIM')

    def test_mlx_time_limit_preserves_one_answer(self):
        events=[]
        mx=SimpleNamespace(array=lambda x,dtype:x,uint32=int)
        fake=SimpleNamespace(model=None,tokenizer=SimpleNamespace(encode=lambda *a,**kw:[42]))
        def stream(*args,**kw):
            self.assertEqual(kw['sampler'](None),[42])
            self.assertEqual(kw['sampler'](None),[7])
            for n,part in enumerate(('</think>','Resposta'),1):
                yield SimpleNamespace(text=part,token=n,generation_tokens=n,generation_tps=5)
        with patch.dict(sys.modules,{'mlx':SimpleNamespace(core=mx),'mlx.core':mx,
                         'mlx_lm':SimpleNamespace(stream_generate=stream),
                         'mlx_lm.sample_utils':SimpleNamespace(make_sampler=lambda **kw:lambda x:[7])}), \
                patch.object(engine.time,'monotonic',side_effect=[0,41,41]):
            request=dict(messages=[],thinking=True,agent=True,programmer=True)
            engine._stream_answer(fake,request,lambda k,**kw:events.append((k,kw)),[],[])
        self.assertEqual([k for k,_ in events],['thinking','thought','directRetry','delta','done'])
        self.assertEqual(events[-2][1]['text'],'Resposta')

    def test_one_tool_only_when_complete(self):
        parts=["<tool_call><function=write_file><parameter=path>teste.txt</parameter><parameter=content>"]
        parts.extend(str(n)+"," for n in range(5000))
        with self.assertRaises(engine.RequestError):
            self.fake_answer(parts,agent=True)
        parts+=["</parameter></function></tool_", "call>"]
        events=self.fake_answer(parts,agent=True)
        self.assertEqual([k for k,e in events],["tool"])
        self.assertTrue(events[0][1]["arguments"]["content"].endswith("4999,"))

    def test_repetition_guard(self):
        guard=engine.RepetitionGuard()
        self.assertFalse(any(guard.add(n) for n in range(20000)))
        self.assertTrue(any(guard.add(n%37) for n in range(1200)))
