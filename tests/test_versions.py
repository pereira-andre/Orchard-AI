"""Troca de duas apps mínimas assinadas em pastas temporárias, sem tocar na instalação."""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import versions as v


class Versions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = self.home = Path(temp.name).resolve()
        target = self.target = home / "Applications/Orchard AI.app"
        self.base = home / "Library/Application Support/Orchard AI"
        self.base.mkdir(parents=True)
        self.app = home / "build/Orchard AI.app"
        self.make_app(target, "1.3")
        self.make_app(self.app, "1.4")
        local = patch.multiple(v, TARGET=target, BASE=self.base, RUNNING=v._identity(target))
        local.start()
        self.addCleanup(local.stop)
        self.old = v.digest(target)
        self.new = v.digest(self.app)

    def make_app(self, app, version):
        for name in sorted(v.DIRS):
            (app / name).mkdir(parents=True, exist_ok=True)
        exe = app / v.EXECUTABLE
        shutil.copyfile("/usr/bin/true", exe)
        exe.chmod(0o700)
        info = dict(CFBundleIdentifier=v.BUNDLE, CFBundleExecutable="OrchardAI",
                    CFBundlePackageType="APPL", CFBundleVersion="1", CFBundleShortVersionString=version)
        (app / v.INFO).write_bytes(plistlib.dumps(info))
        for name in ["ui/index.html", "ui/app.js", "service.py", "engine.py", "versions.py"]:
            (app / "Contents/Resources" / name).write_text("# ensaio " + version)
        self.sign(app)

    @staticmethod
    def sign(app):
        subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", "--timestamp=none", app],
                       capture_output=True, check=True)

    def install(self):
        v.install(self.app, self.new, self.base, watch=False)
        self.assertEqual(self.new, v.digest(self.target))
        self.assertIn("1.3", v.previous(self.base))
        return v._record(self.base)[0]

    def test_startup_with_history_open(self):
        # Exercita o mesmo arranque que a app instalada, num processo com timeout.
        # Um bloqueio de diretório partilhado com a sessão do cofre pararia o init.
        folder = self.install()
        script = """
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import service, versions, vault
root = versions.BASE = Path(sys.argv[2])
versions.TARGET = Path(sys.argv[3])
versions.RUNNING = versions._identity(versions.TARGET)
app = service.Orchard(root)
try:
    state = app.action(dict(action='init',newWindow=True))
    assert state['previousApp'].startswith('Orchard AI 1.3')
    assert app.action(dict(action='healthy'))
    try:
        vault.connect(root)
    except ValueError:
        pass
    else:
        raise AssertionError('Foi possível adquirir o bloqueio do histórico duas vezes.')
finally:
    app.scheduler.close()
    app.db.close()
"""
        subprocess.run([sys.executable,'-I','-B','-c',script,str(Path(v.__file__).parent),
                        str(self.base),str(self.target)],timeout=12,check=True)
        self.assertFalse((folder/'confirmada').exists(), 'Só a aplicação real pode confirmar a instalação.')

    def test_validate_bundle(self):
        v.validate(self.app)
        (self.app / "Contents/Resources/ui/app.js").write_text("Nova")
        with self.assertRaisesRegex(ValueError, "assinatura"):
            v.validate(self.app)
        info = self.app / v.INFO
        data = plistlib.loads(info.read_bytes())
        data["CFBundleIdentifier"] = "local.teste"
        info.write_bytes(plistlib.dumps(data))
        self.sign(self.app)
        with self.assertRaises(ValueError):
            v.validate(self.app)

    def test_reject_links_files_and_permissions(self):
        folder = self.app / "Contents/Resources"
        extra = folder / "extra.py"
        for create in (lambda: extra.symlink_to(folder / "service.py"),
                       lambda: os.link(folder / "service.py", extra),
                       lambda: extra.touch(mode=0o700)):
            create()
            with self.assertRaises(ValueError):
                v.digest(self.app)
            extra.unlink()
        (folder / "helper.dylib").touch()
        with self.assertRaises(ValueError):
            v.validate(self.app)

    def test_stale_review_and_wrong_target(self):
        with self.assertRaises(ValueError):
            v.install(self.app, self.new, self.home)
        with patch.object(v, "RUNNING", None), self.assertRaises(ValueError):
            v.install(self.app, self.new, self.base)
        (self.app / "Contents/Resources/engine.py").write_text("# nova alteração")
        self.sign(self.app)
        with self.assertRaisesRegex(ValueError, "mudou"):
            v.install(self.app, self.new, self.base)
        self.assertEqual(self.old, v.digest(self.target))
        self.assertFalse(v.previous(self.base))

    def test_restore_with_confirmation(self):
        self.install()
        command = self.base / "Repor Orchard.command"
        for answer, expected in (("não", self.new), ("REPOR", self.old)):
            p = subprocess.run([command], input=answer + "\n", text=True, capture_output=True,
                               env=dict(os.environ, HOME=str(self.home)))
            self.assertEqual(0, p.returncode, p.stdout + p.stderr)
            self.assertEqual(expected, v.digest(self.target))
        self.assertFalse(v.previous(self.base))
        with self.assertRaises(ValueError):
            v.restore(self.base)

    def test_damaged_backup(self):
        folder = self.install()
        (folder / v.OLD / "Contents/Resources/ui/app.js").write_text("Mudou")
        with self.assertRaises(ValueError):
            v.restore(self.base)
        self.assertEqual(self.new, v.digest(self.target))

    def test_automatic_revert_after_failure(self):
        with patch.object(v, "_launch", side_effect=OSError("supervisor indisponível")):
            with self.assertRaisesRegex(OSError, "supervisor"):
                v.install(self.app, self.new, self.base)
        self.assertEqual(self.old, v.digest(self.target))
        self.assertFalse(v.previous(self.base))

    def test_deadline_and_old_process(self):
        folder = self.install()
        v.healthy(self.base)
        self.assertFalse((folder / "confirmada").exists())
        with self.assertRaisesRegex(ValueError, "última"):
            v.install(self.app, self.new, self.base)
        with patch.object(v, "TIMEOUT", 0), patch.object(v.os, "kill", side_effect=[None, ProcessLookupError()]), \
                patch.object(v, "time", wraps=v.time) as clock, patch.object(clock, "sleep") as pause:
            v._watch(self.base, folder.name, 32)
            pause.assert_called_once_with(2)
        self.assertEqual(self.old, v.digest(self.target))

    def test_launch_confirmed(self):
        folder = self.install()

        def mock_path(pid, buf, size):
            buf.value = os.fsencode(self.target / v.EXECUTABLE)

        with patch.object(v, "RUNNING", folder.name), patch.object(v.ctypes, "CDLL") as lib:
            lib.return_value.proc_pidpath.side_effect = mock_path
            v.healthy(self.base)
            self.assertFalse((folder / "confirmada").exists())
            with patch.object(v.os, "getppid", return_value=os.getppid() + 1):
                v.healthy(self.base)
            self.assertTrue((folder / "confirmada").exists())
        v._watch(self.base, folder.name, 1)
        self.assertEqual(self.new, v.digest(self.target))
        v.restore(self.base)
        self.assertEqual(self.old, v.digest(self.target))
