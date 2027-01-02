"""Integração por stdin/stdout numa base temporária. ORCHARD_TEST_MODEL=4 para MLX."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest

SOURCE = Path(__file__).resolve().parents[1]
PYTHON = Path.home() / "Library/Application Support/Orchard Works/Pilotagem/v4/mlx/bin/python"
MODEL = os.environ.get("ORCHARD_TEST_MODEL")
LAUNCH = """
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import service
os.umask(0o077)
data = Path(sys.argv[2])
service.files.BACKUPS = data / "Backups"
if sys.argv[3:4] == ['test-inventory']:
    # As verificações locais e propostas rejeitadas consultam o catálogo
    # antes da autorização. Não precisam de pesos nem podem executar o MLX.
    inventory = tuple(sys.argv[4:])
    service.catalog.installed = lambda model: model in inventory
    def unexpected_model(*args, **kwargs):
        raise AssertionError('Este ensaio não pode carregar um modelo.')
    service.Orchard.start_model = unexpected_model
service.Orchard(data).run()
"""


class Client:
    def __init__(self, base, *, test_inventory=False):
        self.p = subprocess.Popen(
            [str(PYTHON) if PYTHON.is_file() else sys.executable, "-I", "-B", "-u",
             "-c", LAUNCH, str(SOURCE), str(base), *(['test-inventory', *('49' if test_inventory == 'pair' else '4')] if test_inventory else [])],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", bufsize=1)
        self.index = 0
        self.queue = queue.Queue()
        self.pending = []
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        try:
            for line in self.p.stdout:
                self.queue.put(json.loads(line))
        finally:
            self.queue.put(None)

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
            raise
        self.reader.join(2)
        self.p.stdout.close()
        if self.p.returncode:
            raise RuntimeError(f"O serviço terminou com código {self.p.returncode}.")

    def receive(self, key, wanted, timeout):
        until = time.monotonic() + timeout
        while True:
            for i, item in enumerate(self.pending):
                if item.get(key) in wanted:
                    return self.pending.pop(i)
            try:
                item = self.queue.get(timeout=max(0, until - time.monotonic()))
            except queue.Empty:
                raise TimeoutError(f"Sem resposta para {key} {wanted}. Últimos eventos {self.pending[-3:]}")
            if item is None:
                raise RuntimeError("Serviço encerrado.")
            self.pending.append(item)

    def call(self, action, error=False, **fields):
        self.index += 1
        self.p.stdin.write(json.dumps(dict(id=self.index, action=action, **fields)) + "\n")
        self.p.stdin.flush()
        result = self.receive("id", (self.index,), 15)
        if error:
            if "error" not in result:
                raise AssertionError(f"Faltou o erro de {action}.")
            return result["error"]
        if "error" in result:
            raise AssertionError(result["error"])
        return result["result"]

    def event(self, *names):
        return self.receive("event", names, 180)


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.data = root / "Dados"
        self.work = root / "Pasta de ensaio"
        self.work.mkdir()
        self.doc = self.work / "nota.txt"
        self.doc.write_text("A palavra escolhida para a experiência é Tangerina.", encoding="utf-8")
        self.client = None
        self.addCleanup(lambda: self.client.close())
        self.restart()
        state = self.client.call("project", name="Viagem", folder=str(self.work), notes="Responde em português.")
        self.pid = state["prefs"]["project"]
        self.assertEqual(state["projects"][-1]["folder"], str(self.work))

    def restart(self):
        if self.client:
            self.client.close()
        # Metadata-only tests exercise fixed inventories on a clean machine too.
        # Live tests still exercise the actual installation and model switching.
        inventory = False
        if self._testMethodName in ('test_model_selection', 'test_project') and not os.getenv('ORCHARD_SWITCH'):
            inventory = 'pair'
        if self._testMethodName == 'test_single_model_project':
            inventory = True
        self.client = Client(self.data, test_inventory=inventory)

    @unittest.skipUnless(os.getenv("ORCHARD_LONG") == "1", "Ensaio longo com modelo")
    def test_long_answer(self):
        question = ("Escreve 160 linhas numeradas de 001 a 160, sem saltar números e sem abreviar. "
                    "Em cada linha repete a frase deste exemplo alterando apenas o número. "
                    "Exemplo: 001 - O sol brilha sobre o mar azul de Lisboa. "
                    "Na linha seguinte à 160 escreve FIM e termina.")
        c = self.client
        cid = c.call("send", pid=self.pid,model=MODEL or "4",text=question)["cid"]
        parts = []
        while True:
            event = c.event("delta","end","proposal")
            if event["event"] != "delta":
                break
            parts.append(event["text"])
            if len(parts)%500==0:
                print("Fragmentos recebidos",len(parts),flush=True)
            if len(parts)>4800:
                c.call("stop",cid=cid)
                self.fail("O modelo não terminou a enumeração de ensaio.")
        self.assertEqual(event["event"],"end")
        turn = event["turn"]
        self.assertNotIn("error",turn["meta"])
        self.assertEqual(turn["text"],"".join(parts).strip())
        print("Tokens",turn["meta"]["tokens"],"Final",turn["text"][-85:],flush=True)
        self.assertGreater(turn["meta"]["tokens"],2048)
        self.assertFalse(turn["meta"]["notes"])
        self.assertIn("FIM",turn["text"][-20:])
        self.restart()
        history = self.client.call("turns",cid=cid)
        self.assertEqual(len(history),2)
        self.assertEqual(history[-1],turn)

    def test_model_selection(self):
        state = self.client.call("init")
        self.assertIn("4", state["models"])
        self.assertIn("9", state["models"])
        self.assertEqual(len(state["catalog"]), 4)
        for model in state["models"]:
            self.client.call("prefs", prefs={"model": model})
            state = self.client.call("init")
            self.assertEqual(state["prefs"]["model"], model)
            self.assertIsNone(state["loaded"])
        self.restart()
        self.assertEqual(self.client.call("init")["prefs"]["model"], model)
        for invalid in ("../qwen4", "/tmp", "4-heretic/..", "outro"):
            self.client.call("prefs", prefs={"model": invalid}, error=True)
            self.client.call("send", pid=self.pid, model=invalid, text="Teste", error=True)
        self.assertFalse(self.client.call("init")["chats"])

    @unittest.skipUnless(os.getenv("ORCHARD_SWITCH") == "1", "Ensaio com os quatro modelos")
    def test_model_switch(self):
        c = self.client
        cid = None
        ids = ["4", "4-heretic", "9-abliterated", "9"]
        for model in ids:
            c.call("prefs", prefs={"model": model})
            if model in ("4", "9"):
                r = c.call("send", pid=self.pid, cid=cid, model=model,
                           text="Qual é a capital de Portugal? Responde só com a cidade.")
                cid = r["cid"]
                turn = c.event("end")["turn"]
                self.assertIn("lisboa", turn["text"].lower(), turn["meta"].get("error"))
            else:
                c.call("send", pid=self.pid, cid=cid, model=model, agent=True,
                       text="Executa no terminal o comando pwd e explica o resultado.")
                event = c.event("proposal","end")
                self.assertIn("proposal",event,event)
                proposal = event["proposal"]
                self.assertEqual(proposal["kind"], "run_command")
                self.assertEqual(proposal["command"], "pwd")
                c.call("decide",cid=cid,token=proposal["token"],accept=False)
                turn = c.event("end")["turn"]
                self.assertNotIn("terminal", turn["meta"])
                self.assertIn("recusado",turn["text"])
            self.assertEqual(turn["meta"]["model"],model)
            self.assertEqual(c.call("init")["loaded"],model)
            print("Modelo confirmado",model,flush=True)
        self.restart()
        turns = self.client.call("turns",cid=cid)
        self.assertEqual([t["meta"]["model"] for t in turns if t["role"]=="assistant"],ids)

    def test_single_model_project(self):
        c = self.client
        self.assertEqual(c.call('init')['models'], ['4'])
        c.call('prefs', prefs={'model':'4', 'theme':'dark'})
        c.call('prefs', prefs={'model':'9'}, error=True)
        c.call('send', pid=self.pid, model='9', text='Teste', error=True)
        attachment = c.call('attach', path=str(self.doc))
        c.call('discard', doc=attachment['id'])
        self.restart()
        state = self.client.call('init')
        self.assertEqual(state['prefs']['model'], '4')
        self.assertEqual(state['prefs']['theme'], 'dark')
        self.assertEqual(state['prefs']['project'], self.pid)
        self.assertFalse(state['chats'])
        self.assertIsNone(state['loaded'])
        self.assertEqual(self.client.call('deleteProject', pid=self.pid)['prefs']['project'], 'personal')
        self.assertTrue(self.doc.exists())

    def test_project(self):
        c = self.client
        c.call("prefs", prefs={"theme": "dark", "model": "9"})
        doc = c.call("attach", path=str(self.doc))
        self.assertEqual(doc["name"], self.doc.name)
        self.assertNotIn("content", doc)
        c.call("discard", doc=doc["id"])
        c.call("send", pid=self.pid, model="4", docs=[doc["id"]], error=True)
        c.call("send", pid="personal", model="4", text="Teste", agent=True, error=True)
        c.call("prefs", prefs={"webhook": "https://example.org"}, error=True)
        self.restart()
        state = self.client.call("init")
        self.assertEqual(state["prefs"]["project"], self.pid)
        self.assertEqual(state["prefs"]["model"], "9")
        self.assertEqual(state["prefs"]["theme"], "dark")
        self.assertEqual(self.client.call("deleteProject", pid=self.pid)["prefs"]["project"], "personal")
        self.assertTrue(self.doc.exists())

    @unittest.skipUnless(MODEL in ("4", "9"), "Modelo de integração desativado")
    def test_mlx(self):
        c = self.client
        doc = c.call("attach", path=str(self.doc))
        resp = c.call("send", pid=self.pid, model=MODEL, docs=[doc["id"]],
                      text="Qual é a palavra escolhida para a experiência? Só a palavra.")
        cid = resp["cid"]
        self.assertEqual(resp["turns"][0]["meta"]["docs"][0]["name"], self.doc.name)
        turn = c.event("end")["turn"]
        self.assertNotIn("error", turn["meta"], turn)
        self.assertIn("tangerina", turn["text"].lower())
        self.assertTrue(any(event.get("event") == "delta" for event in c.pending))
        c.call("send", pid="personal", cid=cid, text="Teste", model=MODEL, error=True)
        other = self.work / "nova-pasta"
        other.mkdir()
        c.call("project", pid=self.pid, name="Viagem", notes="", folder=str(other), error=True)
        create = c.call("send", pid=self.pid, model=MODEL, agent=True,
                        text="Cria um novo ficheiro de texto chamado fruta.txt com apenas a palavra Maçã.")
        proposal = c.event("proposal", "end")
        self.assertEqual(proposal["event"], "proposal", proposal)
        info = proposal["proposal"]
        self.assertEqual(info["path"], "fruta.txt")
        self.assertIn("Maçã", info["content"])
        target = self.work / info["path"]
        self.assertFalse(target.exists())
        c.call("decide", cid=create["cid"], token=info["token"], accept=True)
        self.assertTrue(c.event("end")["turn"]["meta"]["written"])
        self.assertEqual(target.read_text(encoding="utf-8"), info["content"])
        c.call("unload")
        self.restart()
        state = self.client.call("init")
        self.assertEqual({chat["pid"] for chat in state["chats"]}, {self.pid})
        self.assertEqual(self.client.call("turns", cid=cid)[-1], turn)
        self.assertEqual(self.client.call("search", query="Tangerina")[0]["id"], cid)
        self.assertTrue(self.client.call("turns", cid=create["cid"])[-1]["meta"]["written"])
        self.client.call("deleteProject", pid=self.pid)
        self.assertEqual(self.client.call("init")["chats"], [])
        self.assertTrue(target.exists())


if __name__ == "__main__":
    unittest.main()
