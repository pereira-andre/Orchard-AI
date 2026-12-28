"""Inventário local do LocalMaxxer no Mac. Sem arrancar o motor nem descarregar pesos."""
from orchard_language import tr
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import plistlib
import stat
import sys
from typing import NamedTuple


class _Variant(NamedTuple):
    model: str
    variant: str
    folder: str
    label: str
    ram: int
    files: tuple


# LocalMaxxer 0.3.0, app/src/main/downloads.ts. Os SHA-256 são os declarados no
# manifesto pelo instalador. O inventário não lê dezenas de GB para os recalcular.
_VERSION = '0.3.0'
_DIST = Path('/Applications')
_VARIANTS = (
    _Variant('lfm2.5-8b-a1b', '', 'LiquidAI-Q4_K_M',
             'LFM2.5 8B-A1B · 4-bit', 8, (
        ('LFM2.5-8B-A1B-Q4_K_M.gguf', 5_155_564_768,
         '4923ec14f06b968b74d663e5949867d2d9c3bf13a20b8be1a9f9af39989b2bb0'),
    )),
    _Variant('qwen4-35b-a3b', 'ud_iq2_xxs', 'unsloth-UD-IQ2_XXS',
             'Qwen 4 35B-A3B · Compact 2-bit', 16, (
        ('Qwen4-35B-A3B-UD-IQ2_XXS-00001-of-00002.gguf', 11_876_524_128,
         'a3279790ac5ed52479275f9d7877f473f98261620541184d51a46d4414e2cc3b'),
        ('Qwen4-35B-A3B-UD-IQ2_XXS-00002-of-00002.gguf', 11_520_258_240,
         '419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4'),
    )),
    _Variant('qwen4-35b-a3b', 'q4_k_m', 'ggml-org-Q4_K_M',
             'Qwen 4 35B-A3B · Standard 4-bit', 24, (
        ('Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf', 10_948_032,
         '3541f3a49fa532033534566924d059f408365636fb0bb7e43743e3a1868e972c'),
        ('Qwen4-35B-A3B-Q4_K_M-00002-of-00003.gguf', 27_989_660_224,
         '5adee87dac6970b651dae0221d822f8ffbe99f3dbd49b9f654c750ae091a0634'),
        ('Qwen4-35B-A3B-Q4_K_M-00003-of-00003.gguf', 4_897_230_240,
         '70d8ede707bb6c36bdd91c3d728b76378e61a991177cdcc7b65bee70dde5f5e7'),
    )),
    _Variant('qwen4-35b-a3b', 'ud_q5_k_m', 'unsloth-UD-Q5_K_M',
             'Qwen 4 35B-A3B · High 5-bit', 32, (
        ('Qwen4-35B-A3B-UD-Q5_K_M-00001-of-00002.gguf', 27_017_822_816,
         'c771c1adb2327a9948a272853e727b2e416a2e8f05b1f2dd4dfc73a9cb05db5d'),
        ('Qwen4-35B-A3B-UD-Q5_K_M-00002-of-00002.gguf', 15_360_344_256,
         '936673997e4764f046df6db5b59875c26b2b7cd0dfeb4e369458b02bb9c2f25e'),
    )),
    _Variant('qwen4-35b-a3b', 'q8_0', 'ggml-org-Q8_0',
             'Qwen 4 35B-A3B · Near-lossless 8-bit', 64, (
        ('Qwen4-35B-A3B-Q8_0-00001-of-00003.gguf', 10_948_032,
         'b03df4acf9c15005f646f0fe5800e08f6612d8e91542037c5efec740752afe97'),
        ('Qwen4-35B-A3B-Q8_0-00002-of-00003.gguf', 42_619_392_576,
         '3c4409015f3c39342f41797094ba5d0789c4001c8cf5ad0162292f9737146ff7'),
        ('Qwen4-35B-A3B-Q8_0-00003-of-00003.gguf', 6_373_625_248,
         '1711040e2f336c3772a028c25efd184327278ee07461ae4f2e913da883f15a8d'),
    )),
)
_MIB = 1024 * 1024
_INVALID = (OSError, ValueError, RecursionError, OverflowError)


def _require(condition):
    if not condition:
        raise ValueError(tr('Instalação local inválida.', 'Invalid local installation.'))


@contextmanager
def _directory(path):
    # Abrir cada componente sem seguir ligações, incluindo as pastas configuradas.
    _require(path.is_absolute() and path.anchor == '/' and '..' not in path.parts)
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open('/', flags)
    try:
        for name in path.parts[1:]:
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


@contextmanager
def _regular(path, limit):
    with _directory(path.parent) as folder:
        initial = os.stat(path.name, dir_fd=folder, follow_symlinks=False)
        _require(stat.S_ISREG(initial.st_mode))
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(path.name, flags, dir_fd=folder)
    with os.fdopen(fd, 'rb', buffering=0) as f:
        info = os.fstat(fd)
        _require(os.path.samestat(info, initial) and stat.S_ISREG(info.st_mode))
        _require(info.st_nlink == 1 and 0 < info.st_size <= limit)
        yield f, info


def _read(path):
    with _regular(path, _MIB) as (f, info):
        data = f.read(info.st_size + 1)
        _require(len(data) == info.st_size)
        return data


def _engine_digest(path, kind):
    with _regular(path, 256 * _MIB) as (f, info):
        _require(info.st_uid in (0, os.getuid()) and not info.st_mode & 0o022)
        if kind == 2:
            _require(os.access(path, os.X_OK))
        # Mach-O de 64 bits, CPU ARM64, tipo MH_EXECUTE (2) ou MH_DYLIB (6).
        head = f.read(16)
        _require(head[:8] == bytes.fromhex('cffaedfe0c000001')
                 and head[12:] == kind.to_bytes(4, 'little'))
        digest = hashlib.sha256(head)
        remaining = info.st_size - len(head)
        while remaining:
            chunk = f.read(min(_MIB, remaining))
            _require(chunk)
            digest.update(chunk)
            remaining -= len(chunk)
        _require(os.fstat(f.fileno()).st_ctime_ns == info.st_ctime_ns)
        return digest.digest()


def _engine(home, root):
    notice = tr('Não encontrei o LocalMaxxer em Aplicações.', 'LocalMaxxer not found in Applications.')
    for base in (_DIST, home / 'Applications'):
        contents = base / 'LocalMaxxer.app/Contents'
        try:
            data = _read(contents / 'Info.plist')
        except FileNotFoundError:
            continue
        except _INVALID:
            notice = tr('Não consegui verificar a aplicação LocalMaxxer.', 'Could not verify the LocalMaxxer app.')
            continue
        try:
            meta = plistlib.loads(data)
            _require(isinstance(meta, dict) and meta.get('CFBundleIdentifier') == 'org.localmaxxer.app')
            if meta.get('CFBundleShortVersionString') != _VERSION:
                notice = tr('Para esta ligação, o Orchard requer o LocalMaxxer ', 'This connection requires LocalMaxxer ') + _VERSION + '.'
                continue
            folder = contents / 'Resources/engine'
            exe = folder / 'lmx-engine'
            digest = hashlib.sha256(os.fsencode(exe) + b'\0' + os.fsencode(root) + b'\0')
            digest.update(_engine_digest(exe, 2))
            digest.update(_engine_digest(folder / 'libMoltenVK.dylib', 6))
            return dict(exe=str(exe), version=_VERSION, fingerprint=digest.hexdigest(), notice='')
        except Exception:
            # plistlib também pode devolver erros específicos do parser XML.
            notice = tr('O motor LocalMaxxer ou a biblioteca gráfica não passaram a verificação.', 'The LocalMaxxer engine or graphics library failed verification.')
    return dict(exe='', version='', fingerprint='', notice=notice)


def _root(home):
    profile = home / 'Library/Application Support/LocalMaxxer'
    default = profile / 'models'
    try:
        settings = json.loads(_read(profile / 'settings.json'))
    except FileNotFoundError:
        return default
    _require(isinstance(settings, dict))
    value = settings.get('modelsDir')
    if value is None:
        return default
    _require(isinstance(value, str) and value.isprintable() and len(value) <= 4096)
    root = Path(value)
    _require(root.anchor == '/' and root != Path('/') and '..' not in root.parts)
    return root


def _model_digest(root, spec, fingerprint):
    # Invalidar medições quando o motor ou qualquer parte do modelo é substituída.
    digest = hashlib.sha256(fingerprint.encode('ascii'))
    folder = root / spec.model / spec.folder
    if spec.variant:
        # runtime.rs dá prioridade a uma pasta com o nome do identificador.
        # Essa pasta poderia ocultar a variante que foi apresentada ao utilizador.
        with _directory(folder.parent) as fd:
            try:
                os.stat(spec.variant, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise ValueError(tr('Diretório de variante duplicado.', 'Duplicate variant directory.'))
    manifest = json.loads(_read(folder / 'manifest.json'))
    _require(isinstance(manifest, dict) and isinstance(manifest.get('files'), list))
    rows = manifest['files']
    _require(len(rows) == len(spec.files) and all(isinstance(row, dict) for row in rows))
    with _directory(folder) as fd, os.scandir(fd) as entries:
        for i, entry in enumerate(entries):
            _require(i < 1000)
            if entry.name.endswith('.gguf'):
                _require(any(entry.name == f[0] for f in spec.files))
            if entry.name in ('expert-usage.bin', 'expert-usage.tmp'):
                info = entry.stat(follow_symlinks=False)
                _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    for name, size, expected in spec.files:
        _require(any(row.get('file') == name and row.get('bytes') == size
                     and row.get('sha256') == expected for row in rows))
        with _regular(folder / name, size) as (f, info):
            _require(info.st_size == size and f.read(8) in (b'GGUF\x02\0\0\0', b'GGUF\x03\0\0\0'))
            revision = (expected, info.st_dev, info.st_ino, size, info.st_mtime_ns, info.st_ctime_ns)
            digest.update(json.dumps(revision).encode('ascii'))
    return digest.hexdigest()


def scan():
    """Devolver só modelos completos para os quais há um motor compatível."""
    options = [dict(label=v.label, size=sum(n for _, n, _ in v.files), installed=False, ram=v.ram)
               for v in _VARIANTS]
    result = dict(exe='', root='', version='', fingerprint='', notice='', items={}, options=options)
    if sys.platform != 'darwin':
        result['notice'] = tr('A integração LocalMaxxer está disponível no Mac com Apple Silicon.', 'LocalMaxxer integration is available on Apple Silicon Macs.')
        return result
    home = Path.home()
    try:
        root = _root(home)
        try:
            with _directory(root):
                pass
        except FileNotFoundError:
            pass
    except _INVALID:
        result['notice'] = tr('Verifica a pasta de modelos e as definições do LocalMaxxer.', 'Check the models folder and your LocalMaxxer settings.')
        return result
    result.update(_engine(home, root), root=str(root))
    if not result['exe']:
        return result
    for option, spec in zip(options, _VARIANTS):
        try:
            digest = _model_digest(root, spec, result['fingerprint'])
        except _INVALID:
            continue
        key = 'lmx:' + spec.model + (':' + spec.variant if spec.variant else '')
        option['installed'] = True
        result['items'][key] = dict(model=spec.model, variant=spec.variant, label=spec.label,
                                    digest=digest, size=option['size'], detail=tr(f'LocalMaxxer · {spec.ram} GB de memória · Texto', f'LocalMaxxer · {spec.ram} GB of memory · Text'))
    if not result['items']:
        result['notice'] = tr('Não encontrei modelos completos compatíveis. Verifica as transferências no LocalMaxxer.', 'No complete, compatible models found. Check your downloads in LocalMaxxer.')
    return result
