"""Inventários simulados. O ensaio nunca chama um gestor de pacotes real."""
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import pc_extras as extras


class Extras(unittest.TestCase):
    def setUp(self):
        self.cancel = threading.Event()
        self.progress = Mock()
        self.run = self.enterContext(patch.object(subprocess, 'run', return_value=Mock(returncode=0)))
        self.enterContext(patch.object(extras.pc_media, '_tesseract', return_value=None))
        self.enterContext(patch.object(extras.pc_media, '_art_paths', return_value=None))
        self.enterContext(patch.object(os, 'access', return_value=False))
        self.enterContext(patch.object(extras.sys, 'platform', 'linux'))
        self.manager = self.enterContext(patch.object(extras, '_linux_manager', return_value='APT'))
        self.winget = self.enterContext(patch.object(extras, '_winget', return_value=None))

    def test_inventory_is_offline_and_manual_items_are_explicit(self):
        with patch.object(subprocess, 'Popen', side_effect=AssertionError):
            for platform in ('linux', 'win32'):
                extras.sys.platform = platform
                rows = {r['id']:r for r in extras.inventory()}
                self.assertFalse(rows['art']['available'])
                self.assertFalse(rows['docker']['available'])
                self.assertTrue(all(r['method'] and r['description'] and r['title'] for r in rows.values()))
                if platform == 'linux':
                    self.assertTrue(all(rows[key]['available'] for key in ('ocr','sandbox','voice')))
                else:
                    self.assertFalse(rows['ocr']['available'])
                    self.assertNotIn('voice',rows)
        self.run.assert_not_called()

    def test_deny_unknown_or_unavailable_before_installing_anything(self):
        for ids in (['voice', 'art'], ['ocr','unknown'], ['voice','voice'], ['voice;cmd'],
                    ['ocr','--all'], [['voice']], 'voice', None):
            self.assertRaises(ValueError, extras.install, ids, self.cancel, self.progress)
        self.manager.return_value = None
        self.assertRaises(ValueError, extras.install, ['voice'], self.cancel, self.progress)
        self.assertFalse(any(row['available'] for row in extras.inventory()))
        extras.sys.platform = 'darwin'
        self.assertEqual(extras.inventory(), [])
        self.assertRaises(ValueError, extras.install, ['ocr'], self.cancel, self.progress)
        self.run.assert_not_called()

    def test_cancel_before_or_during_confirmation(self):
        self.cancel.set()
        self.assertRaises(ValueError, extras.install, ['ocr'], self.cancel, self.progress)
        self.cancel.clear()
        self.assertRaises(ValueError, extras.install, ['voice'], self.cancel, lambda _: self.cancel.set())
        self.run.assert_not_called()

    def test_skip_installed(self):
        with patch.object(os, 'access', return_value=True):
            extras.install(['voice','sandbox'], self.cancel, self.progress)
        self.run.assert_not_called()

    def test_select_only_the_approved_packages(self):
        for manager, exe, args, data in (
            ('APT', '/usr/bin/apt-get', ['-y','--no-remove','--no-upgrade','--no-install-recommends','install'],
             ['tesseract-ocr','tesseract-ocr-por','tesseract-ocr-eng']),
            ('DNF', '/usr/bin/dnf', ['-y','install'], ['tesseract','tesseract-langpack-por','tesseract-langpack-eng']),
            ('pacman','/usr/bin/pacman',['-S','--needed','--noconfirm'],
             ['tesseract','tesseract-data-por','tesseract-data-eng'])):
            with self.subTest(manager=manager):
                self.manager.return_value = manager
                self.run.reset_mock()
                selected = ['ocr','voice']
                with patch.object(extras,'inventory',return_value=[dict(id=k,installed=True) for k in selected]):
                    extras.install(selected,self.cancel,self.progress)
                self.run.assert_called_once()
                self.assertEqual(self.run.call_args.args[0],
                                 ['/usr/bin/pkexec','--disable-internal-agent',exe,*args,*data,'espeak-ng'])
                kwargs = self.run.call_args.kwargs
                self.assertFalse(kwargs['shell'])
                self.assertEqual(kwargs['stdin'],subprocess.DEVNULL)
                self.assertNotIn('LD_LIBRARY_PATH',kwargs['env'])

    def test_cancel_during_transaction_does_not_kill_system_installer(self):
        def finish(*args, **kwargs):
            self.cancel.set()
            return Mock(returncode=0)
        self.run.side_effect = finish
        with patch.object(extras,'inventory',return_value=[dict(id='sandbox',installed=True)]):
            self.assertRaisesRegex(ValueError, 'terminou antes', extras.install,
                                   ['sandbox'],self.cancel,self.progress)
        self.assertEqual(self.run.call_args.args[0][-2:], ['bubblewrap','bash'])

    def test_installer_errors_and_missing_result(self):
        self.run.return_value.returncode = 126
        self.assertRaisesRegex(ValueError,'polkit',extras.install,['sandbox'],self.cancel,self.progress)
        self.run.return_value.returncode = 1
        self.assertRaisesRegex(ValueError,'não concluiu',extras.install,['voice'],self.cancel,self.progress)
        self.run.return_value.returncode = 0
        self.assertRaisesRegex(ValueError,'confirmar',extras.install,['voice'],self.cancel,self.progress)
        self.run.side_effect = OSError()
        self.assertRaisesRegex(ValueError,'iniciar',extras.install,['voice'],self.cancel,self.progress)

    def test_windows_uses_exact_manifest(self):
        extras.sys.platform = 'win32'
        self.winget.return_value = str(Path.cwd() / 'app' / 'winget.exe')
        with patch.object(extras,'inventory',return_value=[dict(id='ocr',installed=True)]):
            extras.install(['ocr'],self.cancel,self.progress)
        self.run.assert_called_once()
        cmd = self.run.call_args.args[0]
        self.assertEqual(cmd[:7], [self.winget.return_value,'install','--source','winget',
                                    '--exact','--id','tesseract-ocr.tesseract'])
        self.assertIn('--no-upgrade',cmd)
        self.assertIn('--disable-interactivity',cmd)
        self.assertNotIn('--ignore-security-hash',cmd)
        self.assertIn('/LANGUAGES=por',cmd)
        self.assertEqual(cmd[cmd.index('--version')+1],'5.5.6')
        self.assertFalse(self.run.call_args.kwargs['shell'])

    def test_no_second_ocr_binary_when_existing_lacks_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'tessdata').mkdir()
            with patch.object(extras.pc_media, '_tesseract', return_value=root/'tesseract'):
                ocr = next(item for item in extras.inventory() if item['id']=='ocr')
                self.assertFalse(ocr['available'] or ocr['installed'])
                self.assertRaises(ValueError,extras.install,['ocr'],self.cancel,self.progress)
                (root/'tessdata'/'por.traineddata').write_bytes(b'Test')
                self.assertTrue(next(item for item in extras.inventory() if item['id']=='ocr')['installed'])
                extras.install(['ocr'],self.cancel,self.progress)
        self.run.assert_not_called()


class Discovery(unittest.TestCase):
    def test_trust_checks(self):
        file = Mock(parents=(), is_file=Mock(return_value=True))
        st = file.stat.return_value
        st.st_uid = 0
        st.st_mode = stat.S_IFREG | 0o755
        with patch.object(Path,'resolve',return_value=file), patch.object(os,'access',return_value=True):
            self.assertTrue(extras._trusted('test'))
            st.st_uid = 100
            self.assertFalse(extras._trusted('test'))
            st.st_uid = 0
            st.st_mode |= stat.S_IWGRP
            self.assertFalse(extras._trusted('test'))

    def test_linux_discovery(self):
        with patch.object(extras.sys,'platform','linux'), patch.object(os,'geteuid',create=True,return_value=1000) as uid, \
                patch.object(extras,'_trusted') as trusted:
            trusted.side_effect = lambda name: name in ('/usr/bin/pkexec','/usr/bin/dnf')
            self.assertEqual(extras._linux_manager(),'DNF')
            uid.return_value = 0
            self.assertIsNone(extras._linux_manager())
            uid.return_value = 1000
            trusted.side_effect = lambda name: name == '/usr/bin/apt-get'
            self.assertIsNone(extras._linux_manager())

    def test_windows_requires_registered_package(self):
        with patch.object(extras.sys,'platform','win32'), patch.object(extras.ctypes,'WinDLL',create=True) as dll:
            api = dll.return_value
            api.GetPackagesByPackageFamily.return_value = 0
            self.assertIsNone(extras._winget())
            api.GetPackagePathByFullName.assert_not_called()
            name = 'Microsoft.DesktopAppInstaller_1.2.3.4_x64__8wekyb3d8bbwe'
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / name
                folder.mkdir()
                (folder / 'winget.exe').write_bytes(b'Test')

                def family(key, count, names, size, buf):
                    self.assertEqual(key,extras._FAMILY)
                    count.value, size.value = 1,len(name)+1
                    if buf is None:
                        return 122
                    names[0] = name
                    return 0

                def locate(key, size, buf):
                    self.assertEqual(key,name)
                    size.value = len(str(folder))+1
                    if buf is None:
                        return 122
                    buf.value = str(folder)
                    return 0
                api.GetPackagesByPackageFamily.side_effect = family
                api.GetPackagePathByFullName.side_effect = locate
                self.assertEqual(extras._winget(),str(folder/'winget.exe'))
