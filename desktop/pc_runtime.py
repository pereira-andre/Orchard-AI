"""Instalação privada de Ollama. Só install() usa a rede, após a autorização da janela."""
from orchard_language import tr
from contextlib import contextmanager
import hashlib
import http.client
import os
from pathlib import Path
import platform
import shutil
import socket
import stat
import sys
import tarfile
import tempfile
import threading
import time
from urllib.parse import urlsplit
import zipfile


VERSION = '0.40.26'
_RELEASE = f'https://github.com/ollama/ollama/releases/download/v{VERSION}/'
# Fixados a partir da release oficial. Nunca obter checksums através da transferência.
_ASSETS = {
    'win32': ('ollama-windows-amd64.zip', 1812044673,
              '29af00634c3e9122d0c48bc4973b96b5a1fd62ce359b0a25043c36c522bfc891'),
    'linux': ('ollama-linux-amd64.tar.zst', 1757318934,
              'af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d'),
}
_CDN = {'release-assets.githubusercontent.com', 'objects.githubusercontent.com',
        'github-releases.githubusercontent.com'}
_SPACE = 6 * 1024**3
_CHUNK = 1024**2
_MARKER = '.orchard-sha256'


def _invalid():
    return tr('O pacote do Ollama não corresponde à versão verificada.', 'The Ollama package does not match the verified version.')


def _unsafe():
    return tr('O pacote contém um caminho ou um tipo de ficheiro não permitido.', 'The package contains an unauthorized path or file type.')


def _cancelled():
    return tr('Instalação do Ollama cancelada.', 'Ollama installation canceled.')


def _existing():
    return tr('A pasta privada do Ollama já existe e não pôde ser validada. Mantive os ficheiros originais.', 'The private Ollama folder already exists and could not be verified. Your original files were preserved.')


def package():
    if sys.platform not in _ASSETS or platform.machine().lower() not in ('amd64', 'x86_64'):
        raise ValueError(tr('A instalação automática requer Windows ou Linux x64.', 'Automatic installation requires Windows or Linux x64.'))
    name, size, digest = _ASSETS[sys.platform]
    return dict(name=name, url=_RELEASE + name, bytes=size, requiredBytes=size + _SPACE, sha256=digest)


def _check(cancel):
    if cancel.is_set():
        raise ValueError(_cancelled())


@contextmanager
def _response(url, cancel):
    """Ligação direta, sem cookies, credenciais ou proxies. Seguir apenas o CDN de releases."""
    for redirects in range(4):
        _check(cancel)
        target = urlsplit(url)
        hosts = _CDN if redirects else {'github.com'}
        if (target.scheme != 'https' or target.netloc not in hosts or target.fragment
                or not target.path.startswith('/') or target.path.startswith('//')
                or '\\' in url or any(ord(c) <= 32 or ord(c) >= 127 for c in url)):
            raise ValueError(tr('O endereço de transferência do Ollama não foi reconhecido.', 'Unrecognized Ollama download URL.'))
        path = target.path + ('?' + target.query if target.query else '')
        conn = http.client.HTTPSConnection(target.netloc, timeout=30)
        done = threading.Event()
        try:
            conn.connect()
            sock = conn.sock

            def interrupt(active, finished):
                while not finished.wait(.2):
                    if cancel.is_set():
                        try:
                            active.shutdown(socket.SHUT_RDWR)
                        except OSError:
                            pass
                        return

            threading.Thread(target=interrupt, args=(sock, done), daemon=True).start()
            conn.request('GET', path, headers={'User-Agent':'Orchard-AI', 'Accept-Encoding':'identity'})
            with conn.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308):
                    url = response.getheader('Location', '')
                    continue
                if response.status != 200:
                    raise ValueError(tr('O GitHub não disponibilizou o pacote do Ollama. Tenta novamente mais tarde.', 'GitHub did not provide the Ollama package. Try again later.'))
                yield response
                return
        finally:
            done.set()
            conn.close()
    raise ValueError(tr('Redirecionamentos a mais na transferência do Ollama.', 'Too many redirects while downloading Ollama.'))


def _download(info, archive, cancel, progress):
    total = info['bytes']
    count = 0
    digest = hashlib.sha256()
    tick = time.monotonic()
    progress(0, total)
    try:
        with _response(info['url'], cancel) as response:
            if response.getheader('Content-Length', str(total)) != str(total):
                raise ValueError(_invalid())
            while True:
                _check(cancel)
                data = response.read(_CHUNK)
                if not data:
                    break
                count += len(data)
                if count > total:
                    raise ValueError(_invalid())
                digest.update(data)
                archive.write(data)
                if count < total and time.monotonic() - tick >= .2:
                    tick = time.monotonic()
                    progress(count, total)
    except (OSError, http.client.HTTPException):
        _check(cancel)
        raise ValueError(tr('Não foi possível descarregar o Ollama. Verifica a ligação e o espaço livre.', 'Could not download Ollama. Check your connection and available disk space.')) from None
    _check(cancel)
    if count != total or digest.hexdigest() != info['sha256']:
        raise ValueError(_invalid())
    archive.seek(0)
    progress(total, total)


def _member(root, name, *, relative=None):
    """Caminho relativo no arquivo. Só alvos de ligações podem subir até à raiz."""
    if not name or not name.isprintable() or name.startswith(('/', '\\')) or '\\' in name or ':' in name:
        raise ValueError(_unsafe())
    parts = [] if relative is None else list(relative.relative_to(root).parts)
    for part in name.split('/'):
        if part in ('', '.'):
            continue
        if part == '..':
            if relative is None or not parts:
                raise ValueError(_unsafe())
            parts.pop()
            continue
        if os.name == 'nt' and (part.endswith((' ', '.')) or Path(part).is_reserved()):
            raise ValueError(_unsafe())
        parts.append(part)
    return root.joinpath(*parts)


def _copy(src, path, size, remaining, cancel, execute=False):
    if size < 0 or size > remaining:
        raise ValueError(_invalid())
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('xb') as out:
        count = 0
        while True:
            _check(cancel)
            data = src.read(_CHUNK)
            if not data:
                break
            count += len(data)
            if count > size:
                raise ValueError(_invalid())
            out.write(data)
        if count != size:
            raise ValueError(_invalid())
    if execute:
        path.chmod(0o700)
    return remaining - size


def _unzip(archive, root, cancel):
    remaining = _SPACE
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            _check(cancel)
            path = _member(root, entry.orig_filename.replace('\\', '/'))
            if stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFDIR, stat.S_IFREG):
                raise ValueError(_unsafe())
            if entry.is_dir():
                path.mkdir(mode=0o700, parents=True, exist_ok=True)
            else:
                with z.open(entry) as src:
                    remaining = _copy(src, path, entry.file_size, remaining, cancel)


def _untar(reader, root, cancel):
    remaining = _SPACE
    links = {}
    with tarfile.open(fileobj=reader, mode='r|', bufsize=_CHUNK) as tar:
        for entry in tar:
            _check(cancel)
            path = _member(root, entry.name)
            if entry.isdir():
                path.mkdir(mode=0o700, parents=True, exist_ok=True)
            elif entry.isreg():
                with tar.extractfile(entry) as src:
                    remaining = _copy(src, path, entry.size, remaining, cancel, bool(entry.mode & 0o111))
            elif entry.issym() or entry.islnk():
                # Nenhum ficheiro extraído posteriormente pode atravessar uma ligação.
                if path in links:
                    raise ValueError(_unsafe())
                target = _member(root, entry.linkname, relative=path.parent if entry.issym() else None)
                links[path] = (target, entry.issym())
            else:
                raise ValueError(_unsafe())
    for path, (target, symbolic) in links.items():
        _check(cancel)
        seen = {path}
        while target in links:
            if target in seen:
                raise ValueError(_unsafe())
            seen.add(target)
            target = links[target][0]
        if not target.is_file() or target.is_symlink():
            raise ValueError(_unsafe())
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if symbolic:
            path.symlink_to(os.path.relpath(target, path.parent))
        else:
            os.link(target, path)


def _extract(info, archive, root, cancel):
    _check(cancel)
    if info['name'].endswith('.zip'):
        _unzip(archive, root, cancel)
    else:
        import zstandard
        with zstandard.ZstdDecompressor().stream_reader(archive, closefd=False) as reader:
            _untar(reader, root, cancel)


def _safe(path, directory=False):
    st = path.lstat()
    if getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    if os.name != 'nt' and (st.st_uid != os.getuid() or st.st_mode & 0o022):
        return False
    return stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink == 1


def _binary(root, info):
    if info['name'].endswith('.zip'):
        path = root / 'ollama.exe'
    else:
        if not _safe(root / 'bin', directory=True):
            raise ValueError(_unsafe())
        path = root / 'bin' / 'ollama'
    windows = info['name'].endswith('.zip')
    if not _safe(path) or (not windows and not os.access(path, os.X_OK)):
        raise ValueError(_invalid())
    magic = b'MZ' if windows else b'\x7fELF'
    with path.open('rb') as current:
        if current.read(len(magic)) != magic:
            raise ValueError(_invalid())
    return path


def _checksum(path, info):
    with path.open('rb') as binary:
        digest = hashlib.file_digest(binary, 'sha256').hexdigest()
    return (info['sha256'] + '\n' + digest + '\n').encode('ascii')


def installed(base):
    """Validar o CLI privado mesmo em modo offline e sem executar o binário."""
    try:
        info = package()
        base = Path(base)
        root = base / ('Ollama-v' + VERSION)
        if not _safe(base, True) or not _safe(root, True):
            return None
        marker = root / _MARKER
        if not _safe(marker) or marker.stat().st_size != 130:
            return None
        binary = _binary(root, info)
        if marker.read_bytes() == _checksum(binary, info):
            return binary.resolve(strict=True)
    except (OSError, ValueError):
        pass
    return None


def install(base, cancel, progress):
    """Verificar primeiro e publicar a pasta completa, sem substituir outras instalações."""
    _check(cancel)
    info = package()
    try:
        base = Path(base)
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not _safe(base, True):
            raise ValueError(tr('Escolhe uma pasta de dados local privada.', 'Choose a private local data folder.'))
        base = base.resolve(strict=True)
        dest = base / ('Ollama-v' + VERSION)
        if os.path.lexists(dest):
            existing = installed(base)
            if existing is None:
                raise ValueError(_existing())
            return existing
        if shutil.disk_usage(base).free < info['requiredBytes']:
            raise ValueError(tr('Espaço insuficiente para transferir e instalar o Ollama.', 'Not enough space to download and install Ollama.'))
        with tempfile.TemporaryDirectory(prefix='.ollama-', dir=base) as tmp:
            root = Path(tmp) / 'runtime'
            root.mkdir(mode=0o700)
            with tempfile.TemporaryFile(dir=tmp) as archive:
                _download(info, archive, cancel, progress)
                _extract(info, archive, root, cancel)
            binary = _binary(root, info)
            with (root / _MARKER).open('xb') as marker:
                marker.write(_checksum(binary, info))
            _check(cancel)
            if os.path.lexists(dest):
                raise ValueError(_existing())
            if sys.platform == 'linux':
                from pc_files import _linux_move
                _linux_move(-100, root, -100, dest)  # AT_FDCWD, RENAME_NOREPLACE
            else:
                root.rename(dest)
            return dest / binary.relative_to(root)
    except ValueError:
        raise
    except Exception:
        _check(cancel)
        raise ValueError(tr('Não foi possível instalar o Ollama. Verifica o espaço e as permissões na pasta de dados.', 'Could not install Ollama. Check free space and data folder permissions.')) from None
