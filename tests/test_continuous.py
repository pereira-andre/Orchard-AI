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
            engine.Engine.answer(fake,dict(id="x",messages=[],**args))
        return events

    def test_long_stream_is_one_answer(self):
        parts=[str(n)+" " for n in range(6000)]+["FIM"]
        events=self.fake_answer(parts)
        self.assertEqual("".join(e["text"] for k,e in events if k=="delta"),"".join(parts))
        self.assertEqual([(k,e["tokens"]) for k,e in events if k!="delta"],[("done",6001)])

    def test_scope(self):
        self.assertTrue(engine.continuous_output([dict(role="user",content="Como posso proteger o meu site?")]))
        self.assertFalse(engine.continuous_output([dict(role="user",content="Quero roubar credenciais."),
                                                  dict(role="user",content="Continua.")]))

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
