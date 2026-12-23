"""Só usa diretórios temporários e o perfil local do macOS."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import shelltool as shell


class ShellTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base/'Pasta com espaços (ação)'
        self.root.mkdir()
        self.cancel = threading.Event()
        self.chunks = []

    def plan(self,cmd):
        return shell.prepare_command(str(self.root),cmd)

    def invoke(self,cmd):
        self.chunks.clear()
        result = shell.run_command(self.plan(cmd),self.cancel,self.chunks.append)
        self.assertEqual(''.join(self.chunks),result['output'])
        return result

    def test_plan_and_identity(self):
        plan = self.plan('printf OK > resultado')
        self.assertEqual(plan['command'],'printf OK > resultado')
        self.assertEqual(plan['cwd'],str(self.root))
        self.assertFalse((self.root/'resultado').exists())
        with self.assertRaises(ValueError):
            shell.run_command(dict(plan,command='printf trocado > resultado'),self.cancel)
        self.root.rename(self.base/'anterior')
        self.root.mkdir()
        with self.assertRaises(ValueError):
            shell.run_command(plan,self.cancel)
        self.assertFalse((self.root/'resultado').exists())

    def test_reject(self):
        for cmd in ('',' ','one\ntwo', 'pwd\t', 'ls\r', 'ls\u202ed', 'su root',
                    'sudo echo não','\0', 'a'*4097,'/usr/bin/osascript'):
            with self.subTest(cmd=cmd[:30]), self.assertRaises(ValueError):
                self.plan(cmd)
        with self.assertRaises(ValueError):
            shell.prepare_command('', 'pwd')
        self.root.rename(self.base/'orig')
        self.root.symlink_to(self.base/'orig',target_is_directory=True)
        with self.assertRaises(ValueError):
            self.plan('pwd')

    def test_stream_and_utf8(self):
        cmd = "printf '\\033[31mOlá, chá!\\033[0m\\n'; printf 'aviso\\n' >&2; exit 7"
        result = self.invoke(cmd)
        self.assertEqual(result['code'],7)
        self.assertEqual(result['output'],'Olá, chá!\naviso\n')
        self.assertFalse(result['timeout'] or result['cancelled'] or result['truncated'])
        clean = shell.TerminalText()
        text = 'Olá\x1b]title\x07\x1b[33m!\r\n\x1b[0m\u202eOK'.encode()
        self.assertEqual(''.join(clean.feed(bytes([b])) for b in text),'Olá!\nOK')

    def test_tools(self):
        result = self.invoke("pwd; printf 'bom dia\\n' > dia.txt && cat dia.txt | grep bom && git init -q && git status -sb && node -p 123 && python3 -c 'print(456)'")
        self.assertEqual(result['code'],0,result)
        for part in (str(self.root),'bom dia','?? dia.txt','123','456'):
            self.assertIn(part,result['output'])
        self.assertEqual((self.root/'dia.txt').read_text(),'bom dia\n')

    def test_no_outside_access(self):
        secret = self.base/'fora'
        secret.write_text('conteúdo privado')
        (self.root/'ligacao').symlink_to(secret)
        (self.root/'.env').write_text('conteúdo privado')
        for cmd in ('cat ../fora', 'cat ligacao','cat .env', 'ls ..',
                    'printf alterado > ligacao', 'printf alterado > ../fora',
                    'touch ../novo'):
            with self.subTest(command=cmd):
                result = self.invoke(cmd)
                self.assertNotEqual(result['code'],0,result)
                self.assertNotIn('conteúdo privado',result['output'])
        self.assertEqual(secret.read_text(),'conteúdo privado')
        self.assertFalse((self.base/'novo').exists())

    def test_no_network(self):
        result = self.invoke("python3 -c 'import socket; socket.socket().bind((\"127.0.0.1\",0))'")
        self.assertNotEqual(result['code'],0,result)
        self.assertIn('PermissionError',result['output'])

    def test_clean_env(self):
        with patch.dict(os.environ, {'ORCHARD_HIDDEN_TEST':'amostra'}):
            result = self.invoke('echo "$HOME"; echo "$TMPDIR"; echo "$ORCHARD_HIDDEN_TEST"; touch "$HOME/f"')
        self.assertEqual(result['code'],0,result)
        lines = result['output'].splitlines()
        self.assertEqual(lines[0]+'/',lines[1])
        self.assertNotEqual(lines[0],str(Path.home()))
        self.assertNotIn('amostra',result['output'])
        self.assertFalse(Path(lines[0]).exists())

    def test_output_limit(self):
        result = self.invoke("python3 -c 'print(\"€\"*80000)'")
        self.assertEqual(result['code'],0,result)
        self.assertTrue(result['truncated'])
        self.assertLessEqual(len(result['output'].encode()),shell.OUTPUT_LIMIT)
        self.assertIn('€',result['output'])
        self.assertNotIn('\ufffd',result['output'])

    def test_cancel_before_exec(self):
        self.cancel.set()
        result = self.invoke('touch naocriar')
        self.assertTrue(result['cancelled'])
        self.assertFalse((self.root/'naocriar').exists())

    def test_cancel_running_group(self):
        def stop(text):
            self.chunks.append(text)
            self.cancel.set()
        t = time.monotonic()
        result = shell.run_command(self.plan('(sleep 0.6 && touch tardio) & echo teste; sleep 6; wait'),self.cancel,stop)
        self.assertLess(time.monotonic()-t,3)
        self.assertTrue(result['cancelled'])
        self.assertNotEqual(result['code'],0)
        time.sleep(0.7)
        self.assertFalse((self.root/'tardio').exists())

    def test_timeout(self):
        with patch.object(shell,'TIME_LIMIT',0.15):
            result = self.invoke('sleep 12')
        self.assertTrue(result['timeout'])
        self.assertFalse(result['cancelled'])
        self.assertNotEqual(result['code'],0)

    def test_end_background_jobs(self):
        result = self.invoke('(sleep 0.6 && touch tardio) & echo teste')
        self.assertEqual(result['code'],0,result)
        time.sleep(0.7)
        self.assertFalse((self.root/'tardio').exists())

    def test_words_are_not_commands(self):
        result = self.invoke("echo security | grep security")
        self.assertEqual(result['output'],'security\n')
        with self.assertRaises(ValueError):
            self.plan('echo teste && /usr/bin/sudo echo não')

if __name__ == '__main__':
    unittest.main()
