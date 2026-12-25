"""Pacotes de ensaio sem rede, instalação do sistema ou execução de binários."""
import hashlib
from io import BytesIO
import os
from pathlib import Path
import stat
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
import zipfile

import pc_runtime as runtime


class Response(BytesIO):
    def __init__(self, data=b'', *, status=200, location=None, length=None):
        super().__init__(data)
        self.status = status
        self.headers = {}
        if location is not None:
            self.headers['Location'] = location
        if length is not None:
            self.headers['Content-Length'] = str(length)

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


def windows(executable=b'MZexample', extra=None):
    raw = BytesIO()
    with zipfile.ZipFile(raw, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('ollama.exe', executable)
        z.writestr('lib/ollama/llama-server.exe', b'MZserver')
        if extra:
            z.writestr(extra, b'No')
    return raw.getvalue()


def linux(*more):
    raw = BytesIO()
    with tarfile.open(fileobj=raw, mode='w') as archive:
        for name, kind, value in [('.', tarfile.DIRTYPE, b''),
                                  ('./bin/ollama', tarfile.REGTYPE, b'\x7fELFexample'),
                                  ('./lib/ollama/test.so.1', tarfile.REGTYPE, b'lib'), *more]:
            item = tarfile.TarInfo(name)
            item.type = kind
            item.mode = 0o755
            content = None
            if item.isreg():
                item.size = len(value)
                content = BytesIO(value)
            elif item.islnk() or item.issym():
                item.linkname = value
            archive.addfile(item, fileobj=content)
    return raw.getvalue()


class Runtime(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = self.home / 'Orchard AI'
        self.base.mkdir(mode=0o700)
        self.dest = self.base / ('Ollama-v' + runtime.VERSION)
        self.request = self.enterContext(patch.object(runtime.http.client, 'HTTPSConnection'))
        self.responses = []
        self.request.return_value.getresponse.side_effect = lambda: self.responses.pop(0)
        self.cancel = threading.Event()
        self.progress = []

    def fixture(self, data, ext='.zip'):
        info = dict(name='fixture' + ext, url=runtime._RELEASE + 'fixture' + ext, bytes=len(data),
                    requiredBytes=len(data) * 2, sha256=hashlib.sha256(data).hexdigest())
        self.enterContext(patch.object(runtime, 'package', return_value=info))
        return info

    def install(self):
        return runtime.install(self.base, self.cancel, lambda n, total:self.progress.append((n,total)))

    def test_inventory_offline(self):
        for system in ('linux', 'win32'):
            with patch.object(runtime.sys, 'platform', system), patch.object(runtime.platform,'machine',return_value='AMD64'):
                info = runtime.package()
                self.assertTrue(info['url'].startswith('https://github.com/ollama/ollama/releases/download/v'))
                self.assertEqual(len(bytes.fromhex(info['sha256'])), 32)
                self.assertGreater(info['requiredBytes'], info['bytes'])
                self.assertIsNone(runtime.installed(self.base))
        with patch.object(runtime.sys,'platform','darwin'):
            self.assertRaises(ValueError,self.install)
            self.assertIsNone(runtime.installed(self.base))
        self.request.assert_not_called()

    def test_integrity_redirect_and_reuse(self):
        data = windows()
        self.fixture(data)
        self.responses = [Response(status=302, location='https://release-assets.githubusercontent.com/download?sig=ok'),
                          Response(data, length=len(data))]
        binary = self.install()
        self.assertEqual([call.args[0] for call in self.request.call_args_list],
                         ['github.com','release-assets.githubusercontent.com'])
        self.assertEqual(binary,self.dest/'ollama.exe')
        self.assertEqual(self.progress, [(0,len(data)),(len(data),len(data))])
        self.assertEqual(binary.read_bytes(), b'MZexample')
        self.assertEqual((self.dest/'lib/ollama/llama-server.exe').read_bytes(), b'MZserver')
        self.assertEqual(self.install(),binary)
        binary.write_bytes(b'MZaltered')
        self.assertIsNone(runtime.installed(self.base))
        self.assertRaisesRegex(ValueError, 'originais', self.install)
        self.assertEqual(binary.read_bytes(), b'MZaltered')
        self.assertEqual(self.request.call_count,2)

    @unittest.skipIf(os.name=='nt', 'Apenas o pacote Linux usa zstandard e ligações simbólicas')
    def test_linux_zstandard_and_internal_links(self):
        import zstandard
        raw = linux(('lib/ollama/test.so',tarfile.SYMTYPE,'test.so.1'),
                    ('lib/alias.so',tarfile.SYMTYPE,'ollama/test.so'),
                    ('lib/ollama/hard.so',tarfile.LNKTYPE,'./lib/ollama/test.so.1'))
        data = zstandard.ZstdCompressor().compress(raw)
        self.fixture(data,'.tar.zst')
        self.responses = [Response(data)]
        binary = self.install()
        self.assertEqual(runtime.installed(self.base),binary)
        self.assertTrue(os.access(binary,os.X_OK))
        self.assertEqual((self.dest/'lib/alias.so').read_bytes(),b'lib')
        self.assertTrue((self.dest/'lib/ollama/hard.so').samefile(self.dest/'lib/ollama/test.so.1'))

    def test_invalid_tar_entries(self):
        for extra in [('lib/bad', tarfile.SYMTYPE, '../../external'),
                      ('lib/bad',tarfile.LNKTYPE, '/external'),
                      ('../external',tarfile.REGTYPE,b'bad'),
                      ('lib/cycle',tarfile.SYMTYPE,'cycle'),
                      ('lib/bad',tarfile.FIFOTYPE,b'')]:
            with self.subTest(extra=extra), tempfile.TemporaryDirectory(dir=self.base) as tmp:
                self.assertRaises(ValueError,runtime._untar,BytesIO(linux(extra)),Path(tmp),self.cancel)
        self.assertFalse((self.base/'external').exists())

    def test_fail_closed_before_unpacking(self):
        data = windows()
        self.fixture(data)
        with patch.object(runtime,'_extract') as extract:
            for response in [Response(data,length=1), Response(data[:-1]), Response(data+b'...'),
                             Response(data[1:]+b'x'), Response(status=404)]:
                self.responses = [response]
                self.assertRaises(ValueError,self.install)
                self.assertEqual(list(self.base.iterdir()),[])
            extract.assert_not_called()

    def test_unsafe_zip_and_missing_executable(self):
        link = zipfile.ZipInfo('lib/alias')
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for data in [windows(extra=link), windows(extra='../bad'), windows(extra='C:/bad'),
                     windows(extra=r'lib\..\..\bad'), windows(executable=b'bad')]:
            self.fixture(data)
            self.responses = [Response(data)]
            self.assertRaises(ValueError,self.install)
            self.assertEqual(list(self.base.iterdir()),[])

    def test_untrusted_redirects(self):
        self.fixture(windows())
        for loc in ('https://github.com.bad/download','http://objects.githubusercontent.com/file',
                    'https://user@release-assets.githubusercontent.com/file', 'https://localhost/a',
                    'https://release-assets.githubusercontent.com:8888/a','file:///file'):
            self.responses = [Response(status=302,location=loc)]
            self.request.reset_mock()
            self.assertRaisesRegex(ValueError,'endereço',self.install)
            self.request.assert_called_once()
            self.assertEqual(list(self.base.iterdir()),[])

    def test_space_and_cancellation(self):
        data = windows()
        self.fixture(data)
        with patch.object(runtime.shutil,'disk_usage',return_value=Mock(free=0)):
            self.assertRaisesRegex(ValueError,'Espaço',self.install)
        self.cancel.set()
        self.assertRaisesRegex(ValueError,'cancelada',self.install)
        self.request.assert_not_called()
        self.cancel.clear()
        self.responses = [Response(data)]
        self.assertRaisesRegex(ValueError,'cancelada',runtime.install,self.base,self.cancel,
                               lambda n,total:self.cancel.set() if n==total else None)
        self.assertEqual(list(self.base.iterdir()),[])

    def test_do_not_overwrite_user_data(self):
        data = windows()
        self.fixture(data)
        self.responses = [Response(data)]

        def publish_other(n,total):
            if n==total:
                self.dest.mkdir()
                (self.dest/'data').write_bytes(b'original')

        self.assertRaisesRegex(ValueError,'originais',runtime.install,self.base,self.cancel,publish_other)
        self.assertEqual((self.dest/'data').read_bytes(),b'original')
        self.assertFalse((self.dest/'ollama.exe').exists())
        self.assertEqual(list(self.base.iterdir()),[self.dest])
