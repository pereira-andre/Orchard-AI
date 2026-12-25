"""Só usa pastas temporárias. O envio para o Lixo é sempre simulado."""
import codecs
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

import code_history
import files
import operations
import pc_files
import recycle
import routines
import worktree


class ProjectFiles(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temp = Path(temporary.name).resolve()
        self.project = self.temp / 'Árvore de testes'
        self.project.mkdir()
        self.base = self.temp / 'Dados'
        self.base.mkdir()
        self.sub = self.project / 'pasta'
        self.sub.mkdir()
        self.file = self.sub / 'lista.txt'
        self.file.write_bytes(b'primeira\nsegunda\n')
        # O mesmo processo executa também testes das restantes edições.
        for module, attrs in (
                (files, 'os BACKUPS _permitted _parts _hidden _directory _pdf _rtf _open_dir _file _create _backup extract'),
                (recycle, 'os _root apply_trash _exclusive_move _exclusive_copy'),
                (worktree, 'os is_orchard orchard_source'), (code_history, 'os'), (routines, 'os')):
            for name in attrs.split():
                self.addCleanup(setattr, module, name, getattr(module, name))
        pc_files.install(self.base)
        self.root = pc_files.project_root(self.project)

    def test_program_subdirectory(self):
        import programmer
        from types import SimpleNamespace
        host = SimpleNamespace(active=dict(records=dict(spec=dict(criteria='Texto novo'))))
        task = programmer.Program(host, self.root, 'Edita o ficheiro')
        self.addCleanup(task.work.close)
        task.work.load(threading.Event())
        path = os.path.join('pasta','lista.txt')
        task.work.tool('read_file',dict(path=path))
        diff = task.change('replace_text',dict(path=path, old='segunda', new='terceira'))
        self.assertIn('terceira',diff)
        diff = task.change('create_file',dict(path=os.path.join('pasta','novo.py'),content='print(1)'))
        self.assertIn('print(1)',diff)
        self.assertFalse((self.sub/'novo.py').exists())

    def test_listing_read_and_scope(self):
        for hidden in ['.oculto.txt', 'credentials.json', 'senhas.txt', 'ignorar.exe']:
            (self.project / hidden).write_bytes(b'privado')
        (self.project / 'zip.zip').write_bytes(b'zip')
        self.assertEqual(files.run_tool(self.root, 'list_files', {}), 'pasta/\nzip.zip')
        self.assertEqual(files.run_tool(self.root, 'list_files', dict(path='pasta')), 'lista.txt')
        self.assertEqual(files.run_tool(self.root, 'read_file', dict(path='pasta/lista.txt')), 'primeira\nsegunda\n')
        if os.name == 'nt':
            self.assertIn('segunda', files.run_tool(self.root, 'read_file', dict(path=r'pasta\lista.txt')))
        for bad in ('..', '../fora', self.root, '.env', 'api_key.txt', 'senha/../../x',
                    'X:arquivo.txt', 'a:fluxo.txt', 'nome. ', '.git/config', 'NUL\0.txt'):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                files.run_tool(self.root, 'read_file', dict(path=bad))
        for bad in (self.base, self.base / 'Backups', Path.home(), self.project.anchor,
                    self.sub / '..', self.project / 'inexistente'):
            with self.subTest(root=bad), self.assertRaises(ValueError):
                pc_files.project_root(bad)

    def test_write_approval_backup_and_format(self):
        prev = codecs.BOM_UTF8 + b'antes\r\n'
        self.file.write_bytes(prev)
        old_mode = stat.S_IMODE(self.file.stat().st_mode)
        proposal = operations.proposal(self.root, 'write_file', dict(path='pasta/lista.txt', content='depois\n'))
        self.assertIn('+depois', proposal['view']['diff'])
        self.assertEqual(self.file.read_bytes(), prev)
        self.assertFalse(files.BACKUPS.exists())
        operations.apply_local(self.root, proposal)
        self.assertEqual(self.file.read_bytes(), codecs.BOM_UTF8 + b'depois\r\n')
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), old_mode)
        backup, = (self.base / 'Backups').iterdir()
        self.assertEqual(backup.read_bytes(), prev)
        with self.assertRaises(ValueError):
            operations.apply_local(self.root, proposal)
        self.assertFalse(list(self.sub.glob('.orchard-*')))

    def test_no_overwrite_on_race_or_backup_failure(self):
        proposal = files.prepare_write(self.root, dict(path='pasta/lista.txt', content='depois'))
        data = self.file.read_bytes()
        with patch.object(files, '_backup', side_effect=OSError()), self.assertRaises(ValueError):
            files.apply_write(self.root, proposal)
        self.assertEqual(self.file.read_bytes(), data)
        self.assertFalse(list(self.sub.glob('.orchard-*')))
        self.file.write_bytes(b'outra versao')
        with self.assertRaises(ValueError):
            files.apply_write(self.root, proposal)
        self.assertEqual(self.file.read_bytes(), b'outra versao')
        new = files.prepare_write(self.root, dict(path='pasta/novo.txt', content='novo'))
        self.sub.rename(self.project / 'anterior')
        self.sub.mkdir()
        with self.assertRaises(ValueError):
            files.apply_write(self.root, new)
        self.assertFalse((self.sub / 'novo.txt').exists())

    def test_mkdir_copy_move_exclusive_and_changed(self):
        mkdir = operations.proposal(self.root, 'manage_file', dict(operation='mkdir', path='outra'))
        self.assertFalse((self.project / 'outra').exists())
        operations.apply_local(self.root, mkdir)
        copy = recycle.prepare_manage(self.root, 'copy', 'pasta/lista.txt', 'outra/copia.txt')
        self.assertEqual(copy['size'], self.file.stat().st_size)
        self.assertEqual(copy['absolute'], str(self.file))
        target = self.project / 'outra/copia.txt'
        self.assertFalse(target.exists())
        recycle.apply_manage(copy)
        self.assertEqual(target.read_bytes(), self.file.read_bytes())
        self.assertFalse(target.samefile(self.file))
        with self.assertRaises(ValueError):
            recycle.apply_manage(copy)
        move = recycle.prepare_manage(self.root, 'move', 'outra/copia.txt', 'renomeado.txt')
        target.write_bytes(b'alterado externamente')
        with self.assertRaises(ValueError):
            recycle.apply_manage(move)
        self.assertEqual(target.read_bytes(), b'alterado externamente')
        move = recycle.prepare_manage(self.root, 'move', 'outra/copia.txt', 'renomeado.txt')
        new = self.project / 'renomeado.txt'
        new.write_bytes(b'nao substituir')
        with self.assertRaises(ValueError):
            recycle.apply_manage(move)
        self.assertEqual(new.read_bytes(), b'nao substituir')
        move = recycle.prepare_manage(self.root, 'move', 'outra/copia.txt', 'final.txt')
        recycle.apply_manage(move)
        self.assertFalse(target.exists())
        self.assertEqual((self.project / 'final.txt').read_bytes(), b'alterado externamente')

    def test_trash_moves_only_after_confirmation(self):
        src = 'pasta/lista.txt'
        dest = self.temp / 'Lixo'
        with patch.object(pc_files, '_trash', side_effect=lambda path: Path(path).rename(dest)) as trash:
            proposal = operations.proposal(self.root, 'trash_file', dict(path=src))
            trash.assert_not_called()
            self.file.write_bytes(b'pedido desatualizado')
            with self.assertRaises(ValueError):
                operations.apply_local(self.root, proposal)
            trash.assert_not_called()
            proposal = operations.proposal(self.root, 'trash_file', dict(path=src))
            operations.apply_local(self.root, proposal)
            trash.assert_called_once_with(str(self.file))
            self.assertEqual(dest.read_bytes(), b'pedido desatualizado')
            self.assertFalse(self.file.exists())

    def test_trash_unavailable_keeps_original(self):
        proposal = recycle.prepare_trash(self.root, 'pasta/lista.txt')
        with patch.object(pc_files, '_trash', side_effect=OSError()), self.assertRaises(ValueError):
            recycle.apply_trash(proposal)
        self.assertTrue(self.file.exists())

    def test_hardlinks_excluded(self):
        os.link(self.file, self.temp / 'exterior.txt')
        self.assertNotIn('lista.txt', files.run_tool(self.root, 'list_files', dict(path='pasta')))
        with self.assertRaises(ValueError):
            files.prepare_write(self.root, dict(path='pasta/lista.txt', content='teste'))
        with self.assertRaises(ValueError):
            recycle.prepare_trash(self.root, 'pasta/lista.txt')
        with self.assertRaises(ValueError):
            routines._file_scope(self.root, 'pasta/lista.txt')

    def test_symlink_or_junction_excluded(self):
        outside = self.temp / 'exterior'
        outside.mkdir()
        (outside / 'sub').mkdir()
        (outside / 'b.txt').write_bytes(b'nao abrir')
        shortcut = self.project / 'ligacao'
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(shortcut), str(outside)],
                           stdout=subprocess.DEVNULL, check=True)
        else:
            shortcut.symlink_to(outside, target_is_directory=True)
        self.assertNotIn('ligacao', files.run_tool(self.root, 'list_files', {}))
        self.assertNotIn('ligacao/b.txt', worktree._scan(self.root)[0])
        with self.assertRaises(ValueError):
            files.run_tool(self.root, 'read_file', dict(path='ligacao/b.txt'))
        with self.assertRaises(ValueError):
            files.prepare_write(self.root, dict(path='ligacao/novo.txt', content='teste'))
        with self.assertRaises(ValueError):
            recycle.prepare_manage(self.root, 'copy', 'pasta/lista.txt', 'ligacao/novo.txt')
        with self.assertRaises(ValueError):
            pc_files.project_root(shortcut / 'sub')
        self.assertFalse((outside / 'novo.txt').exists())

    def test_monitor_uses_approved_directory_and_redacts_content(self):
        path = 'pasta/lista.txt'
        config = dict(kind='file', path=path, _scope=routines._file_scope(self.root, path))
        def marker():
            return routines._marker(config, threading.Event(), None)
        first = marker()
        self.assertNotIn('primeira', first)
        self.file.write_bytes(b'alterado')
        self.assertNotEqual(first, marker())
        self.sub.rename(self.project / 'anterior')
        self.sub.mkdir()
        self.file.write_bytes(b'alterado')
        with self.assertRaises(ValueError):
            marker()

    def test_programmer_isolation_review_apply_and_restore(self):
        job = worktree.Worktree(self.root)
        self.addCleanup(job.close)
        self.assertFalse(job.orchard)
        self.assertEqual(job.load(threading.Event()), 1)
        path = 'pasta/lista.txt'
        args = dict(path=path, old='segunda', new='terceira')
        with self.assertRaises(ValueError):
            job.tool('replace_text', args)
        self.assertIn('segunda', job.tool('read_file', dict(path=path)))
        job.tool('replace_text', args)
        job.tool('create_file', dict(path='novo.py', content='print(1)'))
        with self.assertRaises(ValueError):
            job.review()
        stage = job.materialize()
        self.assertNotEqual(stage, self.project)
        self.assertIn('terceira', (stage / path).read_text())
        self.assertIn('segunda', self.file.read_text())
        job.validated = job.edits.copy()
        review = job.review()
        self.assertEqual(len(review), 2)
        self.assertFalse((self.project / 'novo.py').exists())
        job.apply(self.base)
        self.assertIn('terceira', self.file.read_text())
        self.assertTrue((self.project / 'novo.py').exists())
        self.assertIn(path, code_history.previous(self.base))
        code_history.restore(self.base)
        self.assertIn('segunda', self.file.read_text())
        self.assertFalse((self.project / 'novo.py').exists())
        self.assertFalse(code_history.previous(self.base))

    def test_programmer_conflict_and_rollback(self):
        job = worktree.Worktree(self.root)
        self.addCleanup(job.close)
        job.load(threading.Event())
        job.tool('create_file', dict(path='a.py', content='print(1)'))
        job.tool('create_file', dict(path='b.py', content='print(2)'))
        job.validated = job.edits.copy()
        job.review()
        apply = files.apply_write
        def fail_second(root, proposal):
            if proposal['path'] == 'b.py':
                raise ValueError('falha simulada')
            return apply(root, proposal)
        with patch.object(files, 'apply_write', fail_second), self.assertRaisesRegex(ValueError, 'simulada'):
            job.apply(self.base)
        self.assertFalse((self.project / 'a.py').exists())
        self.assertFalse((self.project / 'b.py').exists())
        self.file.write_bytes(b'conflito')
        with self.assertRaises(ValueError):
            job.apply(self.base)

    @unittest.skipUnless(os.name == 'nt', 'apenas Windows')
    def test_windows_reserved_names_and_alternate_streams(self):
        for bad in ['COM1.txt', 'PRN.txt', 'NUL', 'conin$.txt', 'lPt².cfg', 'PRIVATE~1.txt',
                    'lista.txt:dados', 'file?.txt', 'a*.txt', 'PRN .txt']:
            with self.subTest(name=bad), self.assertRaises(ValueError):
                files._parts(bad)
        for root in [r'\\localhost\c$\outra', r'\\?\C:\outra', r'\\.\C:\outra']:
            with self.subTest(root=root), self.assertRaises(ValueError):
                pc_files.project_root(root)

    @unittest.skipUnless(os.name == 'nt', 'apenas Windows')
    def test_windows_recovery_when_recycle_bin_disabled(self):
        import pc_windows
        data = self.file.read_bytes()
        proposal = recycle.prepare_trash(self.root, 'pasta/lista.txt')
        with patch.object(pc_windows, '_recycle', side_effect=lambda path: Path(path).unlink()), self.assertRaises(ValueError):
            recycle.apply_trash(proposal)
        self.assertEqual(self.file.read_bytes(), data)
        self.assertEqual(self.file.stat().st_nlink, 1)
        self.assertFalse(list(self.sub.glob('.orchard-*')))
        proposal = recycle.prepare_trash(self.root, 'pasta/lista.txt')
        destination = self.temp / 'Reciclagem'
        with patch.object(pc_windows, '_recycle', side_effect=lambda path: Path(path).rename(destination)):
            recycle.apply_trash(proposal)
        self.assertFalse(self.file.exists())
        self.assertEqual(destination.read_bytes(), data)
        self.assertEqual(destination.stat().st_nlink, 1)

    def test_existing_destination_at_publication_is_preserved(self):
        target = self.project / 'destino.txt'
        move = recycle._exclusive_move

        def concurrent(*args):
            target.write_bytes(b'conservar')
            return move(*args)

        with patch.object(recycle, '_exclusive_move', concurrent):
            for operation in ['move', 'copy']:
                proposal = recycle.prepare_manage(self.root, operation, 'pasta/lista.txt', target.name)
                with self.assertRaises(ValueError):
                    recycle.apply_manage(proposal)
                self.assertEqual(target.read_bytes(), b'conservar')
                self.assertTrue(self.file.exists())
                self.assertFalse(list(self.project.glob('.orchard-*')))
                target.unlink()

    def test_project_documents_use_pc_reader(self):
        path = self.project / 'texto.rtf'
        path.write_bytes(br'{\rtf1\ansi Ol\'e1\par {\b Lisboa!}}')
        with patch.object(files, '_convert', side_effect=AssertionError):
            text = files.run_tool(self.root, 'read_file', dict(path=path.name))
            self.assertEqual(text, 'Olá\nLisboa!')
