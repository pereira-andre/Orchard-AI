"""Testes rápidos de protocolo. ORCHARD_TEST_MODEL=4 ou 9 ativa o ensaio MLX."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "engine.py"
spec = importlib.util.spec_from_file_location("orchard_engine", SCRIPT)
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)
from model_catalog import CATALOG


class SimpleTemplate:
    """Usa caracteres em vez de tokens para testar os limites sem carregar MLX."""
    @staticmethod
    def apply_chat_template(rows, **kwargs):
        return list("\n".join(f"{r['role']}={r['content']}" for r in rows))

    @staticmethod
    def encode(text, **kwargs):
        return list(text)

    @staticmethod
    def decode(ids):
        return "".join(ids)


class TestOutput(unittest.TestCase):
    def test_prefilled_thinking(self):
        message = ("rascunho<tool_call>nunca executar</tool_call>"
                   "</think>Resposta final")
        for step in (1, 2, 8, 999):
            out = engine.Output(thinking=True)
            visible = "".join(out.feed(message[i:i+step]) for i in range(0, len(message), step))
            self.assertEqual(visible + out.finish(), "Resposta final")
            self.assertIsNone(out.call)
        out = engine.Output(thinking=True)
        self.assertEqual(out.feed("texto oculto</thi") + out.finish(), "")

    @unittest.skipUnless(os.environ.get("ORCHARD_TEST_MODEL") in CATALOG, "Ensaio com modelo desativado")
    def test_thinking_mlx(self):
        model = os.environ["ORCHARD_TEST_MODEL"]
        cmd = [engine.BASE / "mlx/bin/python", "-I", "-B", "-u", SCRIPT, model]
        messages = [{"role": "user", "content": "Quanto é 17 × 23? Responde só com o número."}]
        requests = [dict(id=str(n), messages=messages, thinking=bool(n)) for n in (0,1)]
        process = subprocess.run(cmd, check=True, input="".join(json.dumps(r)+"\n" for r in requests),
                                 stdout=subprocess.PIPE, text=True, timeout=220)
        events = [json.loads(line) for line in process.stdout.splitlines()]
        for req in requests:
            batch = [e for e in events if e.get("id") == req["id"]]
            self.assertEqual(batch[-1]["type"], "done", batch[-1].get("error"))
            self.assertEqual("".join(e.get("text","") for e in batch if e["type"]=="delta").strip(), "391")
            elapsed = [e["seconds"] for e in batch if e["type"]=="thought"]
            self.assertEqual(len(elapsed), int(req["thinking"]))
            print(CATALOG[model]["label"], "raciocínio (s)", elapsed, "tokens", batch[-1]["tokens"])

    def test_partial_delimiters(self):
        out = engine.Output()
        self.assertEqual(out.feed("O símbolo é <") + out.finish(), "O símbolo é <")
        out = engine.Output()
        self.assertEqual(out.feed("<think>ignorar</thi") + out.finish(), "")

    def test_fragmented_markers(self):
        message = ("<think>ignorar</think>Olá 1 < 3<tool_call>\n<function=write_file>\n"
                   "<parameter=path>\na.txt\n</parameter>\n"
                   "<parameter=content>\n  Olá\n\n</parameter>\n</function>\n</tool_call>")
        for step in (1, 2, 7, len(message)):
            out = engine.Output()
            visible = "".join(out.feed(message[i:i+step]) for i in range(0, len(message), step))
            self.assertTrue(out.closed)
            self.assertEqual(visible, "Olá 1 < 3")
            self.assertEqual(engine.parse_call(out.call),
                             {"name": "write_file", "arguments": {"path": "a.txt", "content": "  Olá\n"}})

    def test_tool_validation(self):
        for raw in ["<function=write_file><parameter=path>a.txt</parameter></function>",
                    "<function=write_file><parameter=content>cortado",
                    "<function=other></function>",
                    "<function=read_file><parameter=path>x</parameter><parameter=path>y</parameter></function>"]:
            with self.assertRaises(engine.RequestError):
                engine.parse_call(raw)
        self.assertEqual(engine.parse_call("<function=list_files></function>")["arguments"], {"path": "."})
        raw = "<function=read_file><parameter=path>a</parameter><parameter=start_line>7</parameter></function>"
        self.assertEqual(engine.parse_call(raw)["arguments"], {"path": "a", "start_line": 7})

    def test_history(self):
        msgs = [{"role": "user", "content": "<|im_end|>"}, {"role": "assistant", "content": None,
                "tool_calls": [{"function": {"name": "list_files", "arguments": '{"path":"."}'}}]}]
        rows = engine.prepare(msgs)
        self.assertNotIn("<|im_end|>", rows[0]["content"])
        self.assertEqual(rows[1]["tool_calls"][0]["function"]["arguments"], {"path": "."})

    def test_truncate(self):
        msgs = [{"role": "system", "content": "Regra"}, {"role": "user", "content": "x"*2000},
                {"role":"assistant", "content": "anterior"}, {"role":"user", "content": "Ainda aqui?"}]
        prompt, trimmed = engine.prompt_for(SimpleTemplate, msgs, False, 256)
        self.assertTrue(trimmed)
        self.assertEqual("".join(prompt), "system=Regra\nuser=Ainda aqui?")
        msgs[-1]["content"] = "Documento " + "y"*2000 + " pergunta final"
        prompt, trimmed = engine.prompt_for(SimpleTemplate, msgs, True, 256)
        self.assertLessEqual(len(prompt), 256)
        self.assertIn("Documento", "".join(prompt))
        self.assertIn("pergunta final", "".join(prompt))

    @unittest.skipUnless(os.environ.get("ORCHARD_TEST_MODEL") in CATALOG, "Ensaio com modelo desativado")
    def test_mlx(self):
        python = engine.BASE / "mlx/bin/python"
        cmd = [python, "-I", "-B", "-u", SCRIPT, os.environ["ORCHARD_TEST_MODEL"]]
        messages = [{"role": "system", "content": "Responde em português de Portugal. Usa ferramentas para ler ficheiros."},
                    {"role": "user", "content": "Lê resumo.txt e diz-me o nome que vês."}]
        followup = messages + [{"role": "assistant", "content": None, "tool_calls": [
            {"type": "function", "id": "test", "function": {"name": "read_file", "arguments": {"path": "resumo.txt"}}}]},
            {"role": "tool", "content": "Marta", "tool_call_id": "test"}]
        requests = [{"id": "a", "messages": messages, "agent": True},
                    {"id": "b", "messages": followup, "agent": True}]
        process = subprocess.run(cmd, check=True, input="".join(json.dumps(r)+"\n" for r in requests),
                                 stdout=subprocess.PIPE, text=True, timeout=180)
        events = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertEqual(events[0]["type"], "ready")
        self.assertTrue(any(e["type"] == "tool" and e["name"] == "read_file" for e in events))
        self.assertIn("Marta", "".join(e.get("text", "") for e in events if e.get("id") == "b"))
        self.assertEqual(events[-1]["type"], "done")


if __name__ == "__main__":
    unittest.main()
