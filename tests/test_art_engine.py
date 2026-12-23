"""Contrato do motor opcional com dados simulados. Não carrega modelos de imagem."""
import base64
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import art_engine as art


def blank(width, height):
    """PNG mínimo em tons de cinzento para validar a miniatura nativa."""
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes((width + 1) * height))) + chunk(b"IEND", b""))


class ArtEngine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Motor local"
        self.engine = art.Generator(self.root)
        self.cancel = threading.Event()

    def fixture(self):
        self.engine.models.mkdir(parents=True)
        for name in art.WEIGHTS:
            (self.engine.models / name).write_bytes(b"fixture")
        self.engine.cli.write_bytes(b"fixture")
        self.engine.cli.chmod(0o700)

    def test_support(self):
        self.assertFalse(self.engine.support()["available"])
        self.assertRaises(ValueError, self.engine.create, "Jardim", "Natural", "square", self.cancel)
        self.fixture()
        state = self.engine.support()
        self.assertTrue(state["available"])
        self.assertIn("Aguarela", state["styles"])
        model = self.engine.models / art.WEIGHTS[1]
        model.unlink()
        self.assertFalse(self.engine.support()["available"])
        model.symlink_to(self.engine.cli)
        self.assertFalse(self.engine.support()["available"])

    def test_options_and_limits(self):
        self.fixture()
        with patch.object(art, "_run") as run:
            for args in [("", "Natural", "square"), ("x" * 1201, "Natural", "square"),
                         ("a\x00", "Natural", "square"), ("Árvores", "--remote", "square"),
                         ("Cena", "Natural", "../imagem"), ("A", [], "square")]:
                self.assertRaises(ValueError, self.engine.create, *args, self.cancel)
            self.cancel.set()
            self.assertRaises(InterruptedError, self.engine.create, "Porto", "Natural", "square", self.cancel)
            run.assert_not_called()

    def test_local_generation_and_thumbnail(self):
        self.fixture()
        prompt = "Árvore ao pôr do sol\n--remote"
        directories = []
        run = art._run

        def simulate(args, work, cancel, timeout):
            if args[0] == "/usr/bin/sips":
                return run(args, work, cancel, timeout)
            directories.append(work)
            self.assertEqual(work.stat().st_mode & 0o077, 0)
            self.assertEqual(args[:2], [self.engine.cli, "generate"])
            for flag in ("--offline", "--local", "--no-download-missing"):
                self.assertIn(flag, args)
            self.assertNotIn("--remote", args)
            self.assertNotIn("--prompt", args)
            self.assertFalse(any(prompt in str(a) for a in args))
            path = args[args.index("--prompt-file") + 1]
            self.assertEqual(path.parent, work)
            self.assertIn(prompt, path.read_text())
            w, h = (int(args[args.index(f) + 1]) for f in ("--width", "--height"))
            args[args.index("--output") + 1].write_bytes(blank(w, h))

        with patch.object(art, "_run", side_effect=simulate):
            for shape, (width, height) in art.SHAPES.items():
                res = self.engine.create(prompt, "Aguarela", shape, self.cancel)
                self.assertEqual((res["width"], res["height"]), (width, height))
                self.assertEqual(base64.b64decode(res["image"]), blank(width, height))
                data = base64.b64decode(res["thumb"])
                self.assertTrue(data.startswith(b"\xff\xd8"))
                offset = min(i for i in (data.find(b"\xff\xc0"), data.find(b"\xff\xc2")) if i >= 0)
                self.assertEqual(max(struct.unpack_from(">HH", data, offset + 5)), 180)
                self.assertFalse(directories[-1].exists())

    def test_malformed_result(self):
        self.fixture()
        def bad(args, work, cancel, timeout):
            (work / "imagem.png").write_bytes(blank(8, 8))
        with patch.object(art, "_run", side_effect=bad):
            self.assertRaises(ValueError, self.engine.create, "Pomar", "Natural", "square", self.cancel)

    def test_cancelled_job_ends_process_group(self):
        with patch.object(art.subprocess, "Popen") as start, patch.object(art.os, "killpg") as kill:
            proc = start.return_value.__enter__.return_value
            proc.poll.return_value = None
            self.assertRaisesRegex(ValueError, "limite", art._run, ["fixture"], self.root.parent, self.cancel, 0)
            self.assertTrue(start.call_args.kwargs["start_new_session"])
            self.assertNotIn("DRAWTHINGS_API_KEY", start.call_args.kwargs["env"])
            kill.assert_called_once_with(proc.pid, signal.SIGKILL)
            proc.wait.assert_called_once()

    def test_cancellation_and_timeout(self):
        # A sandbox de compilação proíbe sinais a outros processos, incluindo filhos.
        with subprocess.Popen(["/bin/sleep", "0.2"], start_new_session=True) as probe:
            try:
                os.killpg(probe.pid, 0)
            except PermissionError:
                self.skipTest("O sistema bloqueou o envio de sinais a um processo de teste.")
        commands = ["/bin/sleep", "8"]
        start = time.monotonic()
        timer = threading.Timer(0.2, self.cancel.set)
        timer.start()
        self.addCleanup(timer.cancel)
        self.assertRaises(InterruptedError, art._run, commands, self.root.parent, self.cancel, 30)
        self.assertRaisesRegex(ValueError, "limite", art._run, commands, self.root.parent, threading.Event(), 0.1)
        self.assertLess(time.monotonic() - start, 6)


if __name__ == "__main__":
    unittest.main()
