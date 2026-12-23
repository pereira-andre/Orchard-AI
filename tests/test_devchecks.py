"""Verificações reais em cópias descartáveis, sem rede e sem carregar modelos."""
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import devchecks as checks
import shelltool


class DevChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Cópia com espaços"
        self.root.mkdir()
        self.cancel = threading.Event()
        self.steps = []

    def put(self, name, text="x = 1\n"):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return name

    def verify(self, *changed, orchard=False):
        result = checks.run(self.root, orchard, list(changed), self.cancel, self.steps.append)
        self.assertTrue(result)
        for rec in result:
            self.assertEqual(set(rec), {"name", "ok", "output"})
            self.assertNotIn(str(self.root), rec["output"])
            self.assertLessEqual(len(rec["output"]), checks.MAX_OUTPUT)
        return result

    def test_syntax_only_and_literals(self):
        changed = [
            self.put("código $(touch intruso) ' teste.py", "raise RuntimeError('não executar')"),
            self.put("obj.json", '{"á": 3}'), self.put("check.sh", "touch intruso"),
            self.put("-nome.js", "throw Error('não executar')"),
            self.put("texto.md", "# Olá"),
        ]
        result = self.verify(*changed)
        self.assertTrue(all(r["ok"] for r in result), result)
        self.assertIn("apenas leitura", result[0]["output"])
        self.assertIn("Não foram encontrados testes", result[0]["output"])
        self.assertFalse((self.root / "intruso").exists())

    def test_invalid_syntax(self):
        for name, bad in [("soma.py", "def soma(a, b)\n    return a + b"),
                          ("ui.js", "function {"), ("valor.json", '{"x":NaN}'),
                          ("instalar.sh", "if false; then")]:
            with self.subTest(name=name):
                result = self.verify(self.put(name, bad))
                self.assertFalse(result[0]["ok"])
                self.assertIn(name, result[0]["output"])

    def test_repair(self):
        self.put("tests/test_soma.py", """import unittest
import soma
class Soma(unittest.TestCase):
    def test_valor(self):
        self.assertEqual(soma.calc(2, 3), 5)
""")
        result = self.verify(self.put("soma.py", "def calc(a,b): return a - b"))
        self.assertTrue(result[0]["ok"], result)
        self.assertFalse(result[1]["ok"])
        self.assertIn("AssertionError", result[1]["output"])
        repaired = self.verify(self.put("soma.py", "def calc(a,b): return a + b"))
        self.assertTrue(all(r["ok"] for r in repaired), repaired)
        self.assertIn("Ran 1 test", repaired[-1]["output"])

    def test_node(self):
        self.put("soma.test.js", "require('node:assert').equal(require('./soma.js')(1,2),3)")
        result = self.verify(self.put("soma.js", "module.exports=(a,b)=>a-b"))
        self.assertEqual(len(result), 2)
        self.assertFalse(result[1]["ok"], result)
        repaired = self.verify(self.put("soma.js", "module.exports=(a,b)=>a+b"))
        self.assertTrue(all(r["ok"] for r in repaired), repaired)
        self.assertIn("Node", repaired[1]["name"])

    def test_tests_readonly_and_offline(self):
        self.put("test_profile.py", """from pathlib import Path
import socket, unittest
class Profile(unittest.TestCase):
    def test_profile(self):
        with self.assertRaises(PermissionError):
            Path('forbidden').write_text('x')
        with self.assertRaises(PermissionError):
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
""")
        result = self.verify(self.put("soma.py"))
        self.assertTrue(all(r["ok"] for r in result), result)
        self.assertFalse((self.root / "forbidden").exists())

    def test_paths_and_cancel(self):
        (self.root / "atalho.py").symlink_to(self.root / self.put("ficheiro.py"))
        self.cancel.set()
        result = self.verify("ficheiro.py")
        self.assertFalse(result[0]["ok"])
        self.cancel.clear()
        with patch.object(shelltool, "run_command", side_effect=AssertionError):
            for name in ("atalho.py", "../fora.py", ".env", "inexistente"):
                self.assertFalse(self.verify(name)[0]["ok"])

    def test_validate_without_changes(self):
        self.assertFalse(self.verify()[0]["ok"])
        self.put("soma_test.py", "import unittest\nclass Caso(unittest.TestCase):\n def test_x(self): pass\n")
        result = self.verify()
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0]["ok"], result)
        self.assertIn("Ran 1 test", result[0]["output"])

    def test_orchard_commands(self):
        extra = list(checks._extra_tests(["tests/test_novo.py", "versions.py", "tests/test_service.py"]))
        self.assertEqual(extra, ["test_versions", "test_novo"])
        self.assertTrue(any("./build.sh" in s for s in checks.plan(self.root, True)))
        self.assertFalse(any("./build.sh" in s for s in checks.plan(self.root, False)))
        success = dict(code=0, output="ok", cancelled=False, timeout=False, truncated=False)
        failure = dict(success, code=1, output="falha")
        name = self.put("service.py")
        with patch.object(shelltool, "run_command", return_value=success) as cmd:
            self.assertTrue(all(r["ok"] for r in self.verify(name, orchard=True)))
            calls = cmd.call_args_list
            self.assertEqual([c.kwargs["write_scope"] for c in calls],
                             ["readonly", "readonly", "build", "readonly"])
            self.assertEqual(calls[2].args[0]["command"], "./build.sh")
            self.assertEqual(calls[2].kwargs["timeout"], 240)
        with patch.object(shelltool, "run_command", side_effect=[success, failure]) as cmd:
            self.assertFalse(self.verify(name, orchard=True)[-1]["ok"])
            self.assertEqual(cmd.call_count, 2)
        self.put("build/anterior.txt")
        self.assertFalse(self.verify(name, orchard=True)[-1]["ok"])

    def test_build_permissions(self):
        def run(cmd, **opts):
            proposal = shelltool.prepare_command(str(self.root), cmd)
            return shelltool.run_command(proposal, self.cancel, write_scope="build", **opts)
        result = run("mkdir build && echo OK > build/app && touch proibido")
        self.assertNotEqual(result["code"], 0)
        self.assertEqual((self.root / "build/app").read_text(), "OK\n")
        self.assertFalse((self.root / "proibido").exists())
        with self.assertRaises(ValueError):
            run("echo x", timeout=250)
        start = time.monotonic()
        self.assertTrue(run("sleep 10", timeout=1)["timeout"])
        self.assertLess(time.monotonic() - start, 5)

    def test_output_limits(self):
        result = dict(output="x" * 15000 + "erro", timeout=False, cancelled=False, truncated=False, code=1)
        ok, text = checks._report(result, self.root, 20)
        self.assertFalse(ok)
        self.assertLessEqual(len(text), checks.MAX_OUTPUT)
        self.assertTrue(text.endswith("erro"))
        result["output"] = "api_key=" + "a" * 50
        self.assertNotIn(result["output"], checks._report(result, self.root, 20)[1])


if __name__ == "__main__":
    unittest.main()
