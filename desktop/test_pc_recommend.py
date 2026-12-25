"""Recomendações sem Ollama nem transferências de modelos."""
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pc_recommend as rec


GIB = 1024**3


def profiles(ram, *, threads=8, vram=0, free=50 * GIB, installed=()):
    hw = dict(ramBytes=ram * GIB, threads=threads, vramBytes=vram * GIB, freeBytes=free)
    return rec.recommend(hw, list(installed))


class Models(unittest.TestCase):
    def test_sizes_and_profiles(self):
        for ram, expected in ((4, ('0.8b', '0.8b', '0.8b')), (8, ('0.8b', '2b', '4b')),
                              (16, ('2b', '4b', '9b')), (32, ('4b', '9b', '27b')),
                              (64, ('4b', '9b', '27b'))):
            with self.subTest(ram=ram):
                result = profiles(ram)
                self.assertEqual([r['mode'] for r in result], ['fast', 'balanced', 'quality'])
                self.assertEqual([r['model'] for r in result], ['qwen3.5:' + size for size in expected])
                for row in result:
                    self.assertTrue(row['fits'])
                    self.assertTrue(row['reason'])
                    self.assertFalse(row['installed'])
                    self.assertEqual(row['bytes'], rec.MODELS[row['model']])
                    if ram == 4:
                        self.assertIn('RAM', row['reason'])

    def test_parallelism_and_graphics(self):
        without_gpu = profiles(32, threads=2)
        with_gpu = profiles(32, threads=2, vram=12)
        self.assertLess(without_gpu[0]['bytes'], with_gpu[0]['bytes'])
        self.assertLess(without_gpu[1]['bytes'], with_gpu[1]['bytes'])
        # A VRAM nunca é somada nem substitui automaticamente a RAM.
        self.assertEqual(profiles(8, vram=24)[2]['model'], 'qwen3.5:4b')

    def test_unknown_resources_and_low_ram(self):
        for rows in (profiles(0), profiles(2), profiles(16, free=0), rec.recommend({}, [])):
            self.assertEqual(len(rows), 3)
            self.assertFalse(any(row['fits'] for row in rows))
        self.assertFalse(any(row['fits'] for row in profiles(2, installed=['qwen3.5:0.8b'])))

    def test_existing_model_needs_no_download(self):
        tag = 'qwen3.5:4b'
        rows = profiles(16, free=0, installed=[tag, 'registo:qwen', 'qwen3.5:9b-cloud'])
        self.assertTrue(all(row['model'] == tag and row['installed'] and row['fits'] for row in rows))
        self.assertTrue(all('espaço' in row['reason'] for row in rows))
        self.assertFalse(any(row['fits'] for row in profiles(8, free=0, installed=['qwen3.5:27b'])))

    def test_disk_reserve(self):
        tag = 'qwen3.5:4b'
        limit = rec.MODELS[tag] + GIB
        self.assertEqual(profiles(16, free=limit)[2]['model'], tag)
        self.assertEqual(profiles(16, free=limit - 1)[2]['model'], 'qwen3.5:2b')
        self.assertTrue(profiles(16, free=limit - 1, installed=[tag])[2]['installed'])


class Hardware(unittest.TestCase):
    def test_local_device_and_missing_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'futura' / 'pasta'
            hw = rec.hardware(folder)
            self.assertFalse(folder.exists())
            self.assertGreater(hw['ramBytes'], 0)
            self.assertGreater(hw['freeBytes'], 0)
            self.assertGreater(hw['threads'], 0)
            self.assertGreaterEqual(hw['vramBytes'], 0)
            self.assertIsInstance(hw['gpu'], str)
            if sys.platform == 'win32':
                # O Windows dos testes pode só anunciar uma placa virtual.
                for size, name in rec._windows_gpus():
                    self.assertGreaterEqual(size, 0)
                    self.assertIsInstance(name, str)

    def test_unavailable_hardware_fails_independently(self):
        with patch.object(rec, '_ram', side_effect=ValueError), \
                patch.object(rec.shutil, 'disk_usage', side_effect=OSError), \
                patch.object(rec, '_gpu', side_effect=OSError), \
                patch.object(rec.os, 'cpu_count', return_value=None):
            hw = rec.hardware(Path.cwd())
        self.assertEqual([hw['ramBytes'], hw['vramBytes'], hw['freeBytes']], [0, 0, 0])
        self.assertGreaterEqual(hw['threads'], 1)
        self.assertFalse(any(row['fits'] for row in rec.recommend(hw, [])))

    @unittest.skipUnless(hasattr(rec.os, 'sysconf'), 'sysconf indisponível')
    def test_linux_memory_limit(self):
        for limit, expected in [('max', 32), ('0', 32), (str(8 * GIB), 8), (str(64 * GIB), 32)]:
            with patch.object(rec.sys, 'platform', 'linux'), \
                    patch.object(rec.os, 'sysconf', side_effect=[32 * GIB // 4096, 4096]), \
                    patch.object(Path, 'read_text', side_effect=[limit, FileNotFoundError]):
                self.assertEqual(rec._ram(), expected * GIB)

    def test_largest_gpu_only(self):
        with patch.object(rec.sys, 'platform', 'linux'), \
                patch.object(rec, '_linux_gpus', return_value=[
                    (4 * GIB, 'GPU 1'), (8 * GIB, ' GPU 2\n'), (2**64 - 1, 'Não disponível')]):
            self.assertEqual(rec._gpu(), (8 * GIB, 'GPU 2'))

    def test_linux_amd(self):
        with tempfile.TemporaryDirectory() as tmp:
            dev = Path(tmp)
            (dev / 'vendor').write_text('0x1002\n')
            (dev / 'mem_info_vram_total').write_text(str(6 * GIB))
            with patch.object(rec, '_nvidia', return_value=[]), \
                    patch.object(Path, 'glob', return_value=[dev, dev / 'ausente']):
                self.assertEqual(list(rec._linux_gpus()), [(6 * GIB, 'AMD Radeon')])

    def test_nvidia_fixed_path_and_timeout(self):
        tool = Path.cwd() / 'nvidia-smi'
        result = SimpleNamespace(stdout=b'NVIDIA A, 6144\nB, [N/A]\n')
        info = SimpleNamespace(st_mode=stat.S_IFREG | 0o755, st_uid=0)
        with patch.object(Path, 'resolve', return_value=tool), patch.object(Path, 'stat', return_value=info), \
                patch.object(rec.subprocess, 'run', return_value=result) as run:
            self.assertEqual(list(rec._nvidia()), [(6 * GIB, 'NVIDIA A')])
            self.assertEqual(run.call_args.args[0][0], str(tool))
            self.assertFalse(run.call_args.kwargs.get('shell'))
            self.assertLess(run.call_args.kwargs['timeout'], 3)
            run.side_effect = subprocess.TimeoutExpired('nvidia-smi', 1)
            self.assertEqual(list(rec._nvidia()), [])
            run.reset_mock()
            info.st_uid = 1000
            self.assertEqual(list(rec._nvidia()), [])
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
