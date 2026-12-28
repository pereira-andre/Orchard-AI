"""Inventário LocalMaxxer em perfis temporários, com ficheiros sintéticos mínimos."""
import json
import os
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lmx_catalog as lmx


class Catalogue(unittest.TestCase):
    def test_sizes_and_platform(self):
        with patch.object(lmx.sys, 'platform', 'win32'), patch.object(Path, 'home', side_effect=AssertionError):
            data = lmx.scan()
        self.assertEqual(data['exe'], '')
        self.assertEqual(data['items'], {})
        self.assertEqual([o['size'] for o in data['options']],
                         [5_155_564_768, 23_396_782_368, 32_897_838_496, 42_378_167_072, 49_003_965_856])
        self.assertEqual([o['ram'] for o in data['options']], [8, 16, 24, 32, 64])
        self.assertFalse(any(o['installed'] for o in data['options']))


@unittest.skipUnless(os.name == 'posix' and hasattr(os, 'O_NOFOLLOW'), 'Requer descritores POSIX.')
class Mac(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.dist = self.home / 'Aplicações do sistema'
        self.profile = self.home / 'Library/Application Support/LocalMaxxer'
        self.root = self.profile / 'models'
        self.settings = self.profile / 'settings.json'
        self.profile.mkdir(parents=True)
        self.enterContext(patch.object(Path, 'home', return_value=self.home))
        self.enterContext(patch.object(lmx, '_DIST', self.dist))
        self.enterContext(patch.object(lmx.sys, 'platform', 'darwin'))
        self.enterContext(patch('subprocess.Popen', side_effect=AssertionError('Arranque inesperado')))
        self.specs = [v._replace(files=tuple((name, 32, sha) for name, _, sha in v.files))
                      for v in lmx._VARIANTS]
        self.enterContext(patch.object(lmx, '_VARIANTS', self.specs))

    def bundle(self, system=False, version='0.3.0', identity='org.localmaxxer.app'):
        base = self.dist if system else self.home / 'Applications'
        contents = base / 'LocalMaxxer.app/Contents'
        location = contents / 'Resources/engine'
        location.mkdir(parents=True, exist_ok=True)
        (contents / 'Info.plist').write_bytes(plistlib.dumps({
            'CFBundleIdentifier': identity, 'CFBundleShortVersionString': version
        }))
        self.exe = location / 'lmx-engine'
        self.library = location / 'libMoltenVK.dylib'
        for path, kind in ((self.exe, 2), (self.library, 6)):
            path.write_bytes(bytes.fromhex('cffaedfe0c00000100000000') + kind.to_bytes(4, 'little') + b'ensaio')
            path.chmod(0o755)
        return contents

    def model(self, index=0, root=None):
        spec = self.specs[index]
        folder = (root or self.root) / spec.model / spec.folder
        folder.mkdir(parents=True)
        parts = []
        for name, size, sha in spec.files:
            (folder / name).write_bytes(b'GGUF\x03\0\0\0'.ljust(size))
            parts.append(dict(file=name, bytes=size, sha256=sha))
        (folder / 'manifest.json').write_text(json.dumps(dict(files=parts)))
        return folder

    def assert_disabled(self):
        state = lmx.scan()
        self.assertEqual(state['items'], {})
        self.assertEqual(state['exe'], '')
        self.assertEqual(state['fingerprint'], '')
        self.assertTrue(state['notice'])

    def test_no_engine_no_models(self):
        self.assert_disabled()
        self.bundle()
        state = lmx.scan()
        self.assertTrue(state['exe'])
        self.assertTrue(state['notice'])
        self.assertFalse(state['items'])

    def test_bundles_versions_and_invalid_headers(self):
        self.bundle(system=True, version='0.4.0')
        self.assert_disabled()
        contents = self.bundle(identity='org.clone')
        self.assert_disabled()
        (contents / 'Info.plist').write_bytes(b'bad')
        self.assert_disabled()
        self.bundle()
        self.assertEqual(lmx.scan()['exe'], str(self.exe))
        self.exe.write_bytes(b'#!/bin/sh')
        self.assert_disabled()
        self.bundle()
        self.exe.chmod(0o644)
        self.assert_disabled()
        self.bundle()
        self.library.unlink()
        self.assert_disabled()

    def test_binaries_and_root_bound_to_approval(self):
        self.bundle(system=True)
        self.model()
        first = lmx.scan()['fingerprint']
        self.assertEqual(len(first), 64)
        self.assertEqual(lmx.scan()['fingerprint'], first)
        self.library.write_bytes(self.library.read_bytes()[:-1] + b'!')
        second = lmx.scan()['fingerprint']
        self.assertNotEqual(first, second)
        self.exe.write_bytes(self.exe.read_bytes()[:-1] + b'?')
        third = lmx.scan()['fingerprint']
        self.assertNotEqual(second, third)
        new = self.home / 'Outro SSD'
        self.settings.write_text(json.dumps({'modelsDir': str(new)}))
        self.model(root=new)
        state = lmx.scan()
        self.assertNotEqual(state['fingerprint'], third)
        self.assertEqual(state['root'], str(new))
        self.assertTrue(state['items'])

    def test_settings_rejected(self):
        self.bundle()
        self.model()
        for bad in ('[', '[]', '{}'+(' ' * 1_048_576), '{"modelsDir":2}', '{"modelsDir":"relative"}',
                    '{"modelsDir":"/x/../y"}', '{"modelsDir":"/"}', '{"modelsDir":"//share"}'):
            self.settings.write_text(bad)
            self.assert_disabled()
        self.settings.unlink()
        os.mkfifo(self.settings)
        self.assert_disabled()
        self.settings.unlink()
        alias = self.home / 'link'
        alias.symlink_to(self.root)
        self.settings.write_text(json.dumps({'modelsDir': str(alias)}))
        self.assert_disabled()

    def test_no_redirect_for_settings_engine_or_model(self):
        self.bundle()
        folder = self.model()
        for path in (self.library, self.exe.parent, folder / self.specs[0].files[0][0], folder):
            other = path.with_suffix('.other')
            path.rename(other)
            path.symlink_to(other)
            self.assertEqual(lmx.scan()['items'], {})
            path.unlink()
            other.rename(path)
        self.settings.symlink_to(folder / 'manifest.json')
        self.assert_disabled()

    def test_inventory_all_supported_models(self):
        self.bundle()
        for i in range(len(self.specs)):
            self.model(i)
        data = lmx.scan()
        self.assertEqual(data['version'], '0.3.0')
        self.assertEqual(data['notice'], '')
        self.assertEqual(len(data['items']), 5)
        self.assertTrue(all(o['installed'] for o in data['options']))
        self.assertEqual(data['items']['lmx:lfm2.5-8b-a1b']['variant'], '')
        compact = data['items']['lmx:qwen4-35b-a3b:ud_iq2_xxs']
        self.assertEqual((compact['variant'], compact['size']), ('ud_iq2_xxs', 64))
        self.assertEqual(compact['model'], 'qwen4-35b-a3b')

    def test_partial_wrong_or_shadowed_model(self):
        self.bundle()
        self.model()
        spec = self.specs[1]
        folder = self.model(1)
        file = folder / spec.files[-1][0]
        manifest = folder / 'manifest.json'
        intact = file.read_bytes()
        original = manifest.read_bytes()
        file.unlink()
        self.assertEqual(set(lmx.scan()['items']), {'lmx:lfm2.5-8b-a1b'})
        for damaged in (intact[:-1], b'x' * len(intact)):
            file.write_bytes(damaged)
            self.assertFalse(lmx.scan()['options'][1]['installed'])
        file.write_bytes(intact)
        for damaged in (b'{}', b'[]', b'junk', original.replace(spec.files[0][2].encode(), b'no')):
            manifest.write_bytes(damaged)
            self.assertFalse(lmx.scan()['options'][1]['installed'])
        manifest.write_bytes(original)
        self.assertTrue(lmx.scan()['options'][1]['installed'])
        (folder / 'extra.gguf').write_bytes(intact)
        self.assertFalse(lmx.scan()['options'][1]['installed'])
        (folder / 'extra.gguf').unlink()
        (folder.parent / spec.variant).mkdir()
        self.assertFalse(lmx.scan()['options'][1]['installed'])

    def test_digest_changes_after_replacing_one_shard_or_engine(self):
        self.bundle()
        folder = self.model(1)
        file = folder / self.specs[1].files[-1][0]

        def digest():
            return lmx.scan()['items']['lmx:qwen4-35b-a3b:ud_iq2_xxs']['digest']

        initial = digest()
        self.assertEqual(len(initial), 64)
        (folder / 'expert-usage.bin').write_bytes(b'metricas')
        self.assertEqual(initial, digest())
        replacement = folder / 'nova'
        replacement.write_bytes(file.read_bytes())
        replacement.replace(file)
        next_digest = digest()
        self.assertNotEqual(initial, next_digest)
        self.library.write_bytes(self.library.read_bytes() + b'!')
        self.assertNotEqual(next_digest, digest())

    def test_usage_files_cannot_redirect_writes(self):
        self.bundle()
        folder = self.model()
        for name in ('expert-usage.tmp', 'expert-usage.bin'):
            target = folder / name
            target.symlink_to(self.home / 'fora')
            self.assertEqual(lmx.scan()['items'], {})
            target.unlink()
            os.mkfifo(target)
            self.assertEqual(lmx.scan()['items'], {})
            target.unlink()
            target.write_bytes(b'metricas')
            self.assertTrue(lmx.scan()['items'])
