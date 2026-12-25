"""Só pastas temporárias, comandos fixos e isolamento opcional explícito."""
from contextlib import ExitStack
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import code_history
import devchecks
import files
import operations
import pc_files
import pc_shell
import recycle
import routines
import shelltool
import worktree


class Terminal(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        base = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.path = base / 'projeto de teste'
        self.path.mkdir()
        self.root = str(self.path)
        self.cancel = threading.Event()
        self.status = []
        for module in (code_history, devchecks, files, operations, recycle, routines, shelltool, worktree):
            stack.enter_context(patch.dict(vars(module)))
        pc_files.install(base / 'dados')
        pc_shell.install()
        pc_shell.install()

    def prepare(self, command):
        return operations.proposal(self.root, operations.RUN, dict(command=command))

    def command(self, command, **kwargs):
        return shelltool.run_command(self.prepare(command)['private'], self.cancel, **kwargs)

    def verify(self, *changed):
        return devchecks.run(self.path, False, list(changed), self.cancel, self.status.append)

    def test_preview_approval_and_stream(self):
        with patch.object(subprocess, 'Popen', side_effect=AssertionError):
            p = self.prepare('echo "Olá Orchard"')
            self.assertEqual(p['view']['command'], 'echo "Olá Orchard"')
            self.assertEqual(p['view']['cwd'], self.root)
            self.assertEqual(p['view']['engine'], 'Comando local')
            self.assertIn('Sem rede', p['view']['warning'])
            self.assertNotIn('identity', p['view'])
            inbox = queue.Queue()
            job = operations.invoke(inbox, p)
            job['thread'].join(3)
            self.assertEqual(inbox.get_nowait(), ('output', p['view']['token'], 'Olá Orchard\n'))
            kind, token, result, exc = inbox.get_nowait()
            self.assertEqual((kind, token, exc), ('completed', p['view']['token'], None))
            self.assertEqual(result, pc_shell._result('Olá Orchard\n', 0))

    def test_command_integrity_and_cancel(self):
        for command in ('', ' ', 'a\nb', 'a\ufeffb', 'pwd\t', 'a' * 4097, 'sudo pwd', 'runas foo',
                        'echo pass' + 'word=' + 'A' * 20):
            with self.subTest(command=command):
                self.assertRaises(ValueError, self.prepare, command)
        proposal = self.prepare('mkdir pasta')['private']
        for field in ('command', 'digest', 'identity', 'warning', 'change'):
            tampered = dict(proposal, **{field: 'echo olá'})
            self.assertRaises(ValueError, shelltool.run_command, tampered, self.cancel)
        for kwargs in (dict(timeout=241), dict(timeout=0), dict(write_scope='other'), dict(write_scope='readonly')):
            self.assertRaises(ValueError, shelltool.run_command, proposal, self.cancel, **kwargs)
        self.cancel.set()
        self.assertTrue(shelltool.run_command(proposal, self.cancel)['cancelled'])
        self.assertFalse((self.path / 'pasta').exists())
        self.path.rename(self.path.parent / 'antiga')
        self.path.mkdir()
        self.cancel.clear()
        self.assertRaises(ValueError, shelltool.run_command, proposal, self.cancel)

    def test_local_aliases(self):
        path = self.path / 'olá mundo.txt'
        path.write_bytes('ABC\nabc\ndef\n'.encode())
        with patch.object(subprocess, 'Popen', side_effect=AssertionError):
            self.assertIn('Comandos', self.command('help')['output'])
            self.assertIn(self.root, self.command('Get-Location')['output'])
            self.assertIn('olá mundo.txt', self.command('Get-ChildItem')['output'])
            self.assertIn('12 B', self.command('ls -lh')['output'])
            self.assertEqual(self.command('Get-Content "olá mundo.txt"')['output'], 'ABC\nabc\ndef\n')
            self.assertEqual(self.command('head -n 1 "olá mundo.txt"')['output'], 'ABC\n')
            self.assertEqual(self.command('tail -n 1 "olá mundo.txt"')['output'], 'def\n')
            self.assertEqual(self.command('wc -l "olá mundo.txt"')['output'], '3 olá mundo.txt\n')
            self.assertEqual(self.command('grep -in abc "olá mundo.txt"')['output'], '1:ABC\n2:abc\n')
            self.assertEqual(self.command('grep xyz "olá mundo.txt"')['code'], 1)
            with patch.object(shelltool, 'OUTPUT_LIMIT', 8):
                r = self.command('cat "olá mundo.txt"')
                self.assertTrue(r['truncated'])
                self.assertEqual(r['output'], 'ABC\nabc\n')

    def test_windows_literals_and_byte_count(self):
        with patch.object(pc_shell.sys, 'platform', 'win32'):
            self.assertEqual(pc_shell._local(r'Get-Content "Pasta A\file.txt"'), ('cat', [r'Pasta A\file.txt']))
            self.assertEqual(pc_shell._local(r'Write-Output a\b'), ('echo', [r'a\b']))
        (self.path / 'nota.txt').write_bytes(b'a\r\nb\r\n')
        self.assertEqual(self.command('wc -c nota.txt')['output'], '6 nota.txt\n')

    def test_file_approval(self):
        path = self.path / 'origem.txt'
        path.write_bytes(b'Original')
        p = self.prepare('Copy-Item origem.txt copia.txt')
        self.assertFalse((self.path / 'copia.txt').exists())
        self.assertIn(str(path), p['view']['warning'])
        self.assertIn(str(self.path / 'copia.txt'), p['view']['warning'])
        path.write_bytes(b'Outro')
        self.assertRaises(ValueError, shelltool.run_command, p['private'], self.cancel)
        self.assertEqual(self.command('cp origem.txt copia.txt')['code'], 0)
        self.assertRaises(ValueError, self.prepare, 'mv origem.txt copia.txt')
        self.assertEqual(self.command('mkdir arquivo')['code'], 0)
        self.assertEqual(self.command('mv copia.txt arquivo/nota.txt')['code'], 0)
        self.assertFalse((self.path / 'copia.txt').exists())
        self.assertEqual((self.path / 'arquivo/nota.txt').read_bytes(), b'Outro')

    def test_private_paths_and_data(self):
        (self.path / 'dados.txt').write_text('pass' + 'word=' + 'A' * 12)
        for command in ('cat dados.txt', 'cat ../fora.txt', 'cp ../fora.txt dentro.txt', 'ls ..',
                        'cat .env', 'cat private.txt', 'mkdir .ssh', 'cat /etc/passwd'):
            with self.subTest(command=command):
                self.assertRaises(ValueError, self.command, command)

    def test_isolation_failure_never_falls_back_to_native_execution(self):
        with patch.object(pc_shell, '_runner', side_effect=ValueError('Sem isolamento')), \
                patch.object(subprocess, 'Popen', side_effect=AssertionError):
            for cmd in ('python3 -V', 'pwd; pwd', 'echo $(pwd)', 'cat *.txt', 'ls | head', 'echo A > A.txt'):
                self.assertRaisesRegex(ValueError, 'Sem isolamento', self.prepare, cmd)
            self.assertFalse((self.path / 'A.txt').exists())
            (self.path / 'test_example.py').write_text('raise RuntimeError("Não executar")')
            checks = self.verify()
            self.assertFalse(checks[-1]['ok'])
            self.assertIn('Sem isolamento', checks[-1]['output'])

    def test_sandbox_arguments_and_copy(self):
        (self.path / 'nota.txt').write_bytes(b'ABC')
        (self.path / '.env').write_bytes(b'X')
        (self.path / 'omitido.txt').write_text('pass' + 'word=' + 'A' * 20)
        runner = dict(engine='Bash', exe='docker', image='python:3.12-slim', endpoint='unix:///var/run/docker.sock')
        cmd = 'cat nota.txt | wc -l'
        with patch.object(pc_shell, '_runner', return_value=runner), patch.object(pc_shell, '_execute') as execute:
            p = self.prepare(cmd)
            execute.assert_not_called()
            self.assertIn('só de leitura', p['view']['warning'])

            def check_copy(detail, stage, argv, *_):
                self.assertNotEqual(stage, self.path)
                self.assertEqual([f.name for f in stage.iterdir()], ['nota.txt'])
                self.assertEqual(argv[-2:], ['-c', cmd])
                args, cleanup = pc_shell._isolation(detail, stage, 'config', argv, 90)
                self.assertIn('--pull=never', args)
                self.assertIn('--network=none', args)
                self.assertIn('--cap-drop=ALL', args)
                self.assertIn('--read-only', args)
                self.assertIn(f'type=bind,src={stage},dst=/workspace,readonly', args)
                self.assertIn(cleanup[-1], args)
                self.assertNotIn(self.root, ' '.join(args))
                self.assertEqual(args[-1], cmd)
                return pc_shell._result('Ok', 0)

            execute.side_effect = check_copy
            result = shelltool.run_command(p['private'], self.cancel)
            self.assertEqual(result['output'], 'Ok')
            self.assertFalse(execute.call_args.args[1].exists())
        args, cleanup = pc_shell._isolation(dict(exe='bwrap'), self.path, 'config', ['pwd'], 90)
        self.assertIsNone(cleanup)
        for option in ('--unshare-all', '--disable-userns', '--die-with-parent', '--clearenv', '--ro-bind'):
            self.assertIn(option, args)
        self.assertNotIn('--bind', args)
        self.assertEqual(args[-1], 'pwd')

    def test_capture_filter_limits_and_cancel(self):
        def capture(script, timeout=5):
            proc = subprocess.Popen([sys.executable, '-I', '-B', '-c', script], cwd=self.root, bufsize=0,
                                    start_new_session=os.name != 'nt', stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            return pc_shell._capture(proc, self.cancel, None, timeout)

        self.assertEqual(capture(r'print("\033[31mhello\033[0m")')['output'], 'hello\n')
        with patch.object(shelltool, 'OUTPUT_LIMIT', 120):
            result = capture('print("A"*100000)')
            self.assertTrue(result['truncated'])
            self.assertEqual(result['output'], 'A' * 120)
        with patch.object(shelltool, 'RAW_LIMIT', 40):
            result = capture('print("A"*100000)')
            self.assertTrue(result['truncated'])
            self.assertNotEqual(result['code'], 0)
        started = time.monotonic()
        self.assertTrue(capture('import time; time.sleep(20)', .1)['timeout'])
        self.cancel.set()
        self.assertTrue(capture('import time; time.sleep(20)')['cancelled'])
        self.assertLess(time.monotonic() - started, 5)

    def test_static_compilation_does_not_execute(self):
        (self.path / 'app.py').write_text('raise RuntimeError("Nunca executar")')
        (self.path / 'dados.json').write_text('{"teste": true}')
        with patch.object(subprocess, 'Popen', side_effect=AssertionError):
            self.assertTrue(self.verify('app.py', 'dados.json')[-1]['ok'])
            self.assertTrue(self.verify()[-1]['ok'])
            for name, text in [('app.py', 'if :'), ('dados.json', '[NaN]'), ('abc.jsonl', '1\na'),
                               ('abc.plist', 'invalido'), ('abc.toml', 'x = ')]:
                (self.path / name).write_text(text)
                result = self.verify(name)[-1]
                self.assertFalse(result['ok'])
                self.assertIn(name, result['name'])
            self.assertFalse(self.verify('../app.py')[-1]['ok'])
            self.cancel.set()
            self.assertIn('interrompida', self.verify('app.py')[-1]['output'])

    def test_fixed_checks_fail_closed(self):
        script = 'com espaços; eco.js'
        (self.path / script).write_bytes(b'const n = 2;')
        (self.path / 'test_a.py').write_text('raise RuntimeError()')
        with patch.object(pc_shell, '_runner', return_value={}), patch.object(pc_shell, '_execute') as execute:
            execute.side_effect = [pc_shell._result(code=0), pc_shell._result('Ran 0 tests in 0s', 0)]
            checks = self.verify(script)
            self.assertEqual([c['ok'] for c in checks], [True, False])
            self.assertEqual(execute.call_args_list[0].args[2], ['node', '--check', './' + script])
            self.assertEqual(execute.call_args_list[1].args[2],
                             ['python3', '-B', '-m', 'unittest', 'discover', '-s', '.', '-p', 'test*.py'])

    @unittest.skipUnless(os.environ.get('ORCHARD_TEST_ISOLATION') == '1', 'Requer bubblewrap ou Docker local')
    def test_real_sandbox(self):
        (self.path / 'test_safe.py').write_text(
            'from pathlib import Path\nimport os, unittest\n'
            'class Safe(unittest.TestCase):\n'
            '    def test_isolation(self):\n'
            '        self.assertEqual(os.getcwd(), "/workspace")\n'
            '        self.assertEqual(os.environ["HOME"], "/tmp")\n'
            '        self.assertFalse(Path("/var/run/docker.sock").exists())\n'
            '        with self.assertRaises(OSError): Path("item.txt").write_text("abc")\n')
        checks = self.verify()
        self.assertTrue(all(c['ok'] for c in checks), checks)
        self.assertIn('Ran 1 test', checks[-1]['output'])
        self.assertFalse((self.path / 'item.txt').exists())


if __name__ == '__main__':
    unittest.main()
