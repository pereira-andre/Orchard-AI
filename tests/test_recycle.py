"""Só usa caminhos temporários. O utilitário do Lixo é sempre simulado."""
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recycle as r


class Manage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        self.project = home / "Projeto"
        self.root = str(self.project)
        self.sub = self.project / "Uma pasta"
        self.sub.mkdir(parents=True)
        self.document = self.sub / "-ensaio 'ç'.zip"
        with ZipFile(self.document, "w") as archive:
            archive.writestr("ensaio.txt", "Olá")
        self.path = str(self.document.relative_to(self.project))
        self.other = home / "fora.txt"
        self.other.write_text("exterior")
        self.invoke = self.enterContext(patch.object(r.subprocess, "run"))

    def test_trash(self):
        proposal = r.prepare_trash(self.root, self.path)
        self.assertEqual(self.document.stat().st_size, proposal["size"])
        self.assertEqual(str(self.document), proposal["absolute"])
        self.assertEqual(self.path, proposal["path"])
        self.invoke.assert_not_called()
        dummy = self.project.parent / "simulado"
        def simulate(args, **kw):
            self.assertEqual(args, ["/usr/bin/trash", "-s", str(self.document)])
            self.assertNotIn("shell", kw)
            self.document.rename(dummy)
            return subprocess.CompletedProcess(args,0)
        self.invoke.side_effect = simulate
        self.assertIn("Lixo", r.apply_trash(proposal))
        self.assertTrue(dummy.is_file())
        self.assertFalse(self.document.exists())
        self.assertRaises(ValueError, r.apply_trash, proposal)
        self.invoke.assert_called_once()

    def test_failures(self):
        proposal = r.prepare_trash(self.root, self.path)
        self.invoke.return_value = subprocess.CompletedProcess([],1)
        self.assertRaises(ValueError, r.apply_trash, proposal)
        self.invoke.return_value = subprocess.CompletedProcess([],0)
        self.assertRaises(ValueError, r.apply_trash, proposal)
        self.invoke.side_effect = subprocess.TimeoutExpired("trash", 20)
        self.assertRaises(ValueError, r.apply_trash, proposal)
        self.assertTrue(self.document.is_file())

    def test_private_or_outside(self):
        for name in (".env", "segredo.txt", "id_rsa", "x.p12", "um\u202e.txt", " .texto"):
            (self.project / name).write_text("exemplo")
            self.assertRaises(ValueError, r.prepare_trash, self.root, name)
            self.assertRaises(ValueError, r.prepare_manage, self.root, "move", self.path, name)
        for name in ("", ".", "Uma pasta", "../fora.txt", str(self.other), "nada", "a//b"):
            self.assertRaises(ValueError, r.prepare_trash, self.root, name)
        (self.project/"atalho").symlink_to(self.other.parent)
        (self.project/"fora.txt").symlink_to(self.other)
        for name in ("atalho/fora.txt", "fora.txt"):
            self.assertRaises(ValueError, r.prepare_trash, self.root, name)
            self.assertRaises(ValueError, r.prepare_manage, self.root, "copy", self.path, name)
        self.assertRaises(ValueError, r.prepare_manage, self.root, "mkdir", "atalho/pasta")
        self.assertRaises(ValueError, r.prepare_manage, self.root, "move", self.path, "../t.zip")
        self.assertRaises(ValueError, r.prepare_manage, self.root, "move", self.path, "inexistente/t.zip")
        self.assertEqual(self.other.read_text(), "exterior")
        self.invoke.assert_not_called()

    def test_hidden_and_hard_link(self):
        os.chflags(self.document, stat.UF_HIDDEN)
        self.assertRaises(ValueError, r.prepare_trash, self.root, self.path)
        os.chflags(self.document, 0)
        os.link(self.document, self.project / "teste.zip")
        self.assertRaises(ValueError, r.prepare_trash, self.root, self.path)
        self.assertRaises(ValueError, r.prepare_manage, self.root, "move", "teste.zip", "a.zip")
        self.invoke.assert_not_called()

    def test_tampering(self):
        p = r.prepare_trash(self.root, self.path)
        self.assertRaises(ValueError, r.apply_trash, dict(p,absolute=str(self.other)))
        self.assertRaises(ValueError, r.apply_trash, dict(p,operation="copy"))
        self.assertRaises(ValueError, r.apply_manage, p)
        self.document.write_bytes(b"outra")
        self.assertRaises(ValueError, r.apply_trash, p)
        p = r.prepare_trash(self.root, self.path)
        self.document.rename(self.project / "arquivo.zip")
        self.document.symlink_to(self.other)
        self.assertRaises(ValueError, r.apply_trash, p)
        self.invoke.assert_not_called()

    def test_mkdir_copy_and_move(self):
        self.document.chmod(0o640)
        mkdir = r.prepare_manage(self.root, "mkdir", "Nova")
        folder = self.project / "Nova"
        self.assertEqual(mkdir["target"], str(folder))
        self.assertFalse(folder.exists())
        self.assertIn("Criei", r.apply_manage(mkdir))
        self.assertRaises(ValueError, r.apply_manage, mkdir)
        copy = r.prepare_manage(self.root, "copy", self.path, "Nova/cópia.zip")
        target = folder / "cópia.zip"
        self.assertNotIn(target, list(folder.iterdir()))
        self.assertIn("Copiei", r.apply_manage(copy))
        self.assertEqual(target.read_bytes(), self.document.read_bytes())
        self.assertEqual(target.stat().st_mode & 0o777, 0o640)
        self.assertNotEqual(target.stat().st_ino, self.document.stat().st_ino)
        self.assertRaises(ValueError, r.apply_manage, copy)
        move = r.prepare_manage(self.root, "move", self.path, "Nova/teste.zip")
        self.assertIn("Movi", r.apply_manage(move))
        self.assertFalse(self.document.exists())
        self.assertEqual((folder/"teste.zip").read_bytes(), target.read_bytes())
        self.assertEqual(len(list(folder.iterdir())), 2)
        self.assertRaises(ValueError, r.apply_manage, move)
        self.invoke.assert_not_called()

    def test_conflict(self):
        for kind in ("copy", "move"):
            p = r.prepare_manage(self.root, kind, self.path, "outro.zip")
            target = self.project / "outro.zip"
            target.write_bytes(b"segundo")
            self.assertRaises(ValueError, r.apply_manage, p)
            self.assertEqual(target.read_bytes(), b"segundo")
            target.unlink()
            self.document.write_bytes(os.urandom(22))
            self.assertRaises(ValueError, r.apply_manage, p)
            self.assertFalse(target.exists())

    def test_exclusive_race(self):
        move = r._exclusive_move
        target = self.project / "outro.zip"
        def race(*args):
            target.write_bytes(b"preservar")
            return move(*args)
        with patch.object(r, "_exclusive_move", race):
            for op in ("copy", "move"):
                p = r.prepare_manage(self.root, op, self.path, "outro.zip")
                self.assertRaises(ValueError, r.apply_manage, p)
                self.assertEqual(target.read_bytes(), b"preservar")
                target.unlink()
                self.assertTrue(self.document.exists())
                self.assertEqual(list(self.project.glob(".orchard-*")), [])

    def test_target_replaced(self):
        target = self.project / "Nova"
        target.mkdir()
        p = r.prepare_manage(self.root, "copy", self.path, "Nova/movido.zip")
        target.rename(self.project / "Antiga")
        target.mkdir()
        self.assertRaises(ValueError, r.apply_manage, p)
        self.assertFalse((target / "movido.zip").exists())
        self.invoke.assert_not_called()


if __name__ == "__main__":
    unittest.main()
