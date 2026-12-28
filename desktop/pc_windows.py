"""Primitivas para os projetos no Windows. Requer Python 3.12 e uma unidade local.

O Windows não aceita dir_fd. Mantemos cada pasta aberta sem partilha de
eliminação enquanto usamos caminhos absolutos sob a pasta autorizada.
"""
from orchard_language import tr
from contextlib import contextmanager, ExitStack
import ctypes
from ctypes import wintypes as wt
import msvcrt
import os
from pathlib import Path
import re
import secrets
import stat

import files
import recycle


_kernel = ctypes.WinDLL('kernel32', use_last_error=True)
_shell = ctypes.WinDLL('shell32', use_last_error=True)


def _api(dll, name, result, *args):
    function = getattr(dll, name)
    function.argtypes = args
    function.restype = result
    return function


_open = _api(_kernel, 'CreateFileW', wt.HANDLE, wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID,
             wt.DWORD, wt.DWORD, wt.HANDLE)
_close = _api(_kernel, 'CloseHandle', wt.BOOL, wt.HANDLE)
_info = _api(_kernel, 'GetFileInformationByHandleEx', wt.BOOL, wt.HANDLE, wt.INT, wt.LPVOID, wt.DWORD)
_drive = _api(_kernel, 'GetDriveTypeW', wt.UINT, wt.LPCWSTR)
_copy = _api(_kernel, 'CopyFileW', wt.BOOL, wt.LPCWSTR, wt.LPCWSTR, wt.BOOL)
_replace = _api(_kernel, 'ReplaceFileW', wt.BOOL, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                wt.LPVOID, wt.LPVOID)
_INVALID_HANDLE = wt.HANDLE(-1).value
_OPEN_REPARSE_POINT = 0x00200000
_BACKUP_SEMANTICS = 0x02000000
_FILE_ATTRIBUTE_TAG_INFO = 9
_READ_ATTRIBUTES = 0x80
_GENERIC_READ = 0x80000000
_OPEN_EXISTING = 3
_SHARE_READ = 1
_SHARE_WRITE = 2


def local_path(path):
    if (not re.fullmatch('[a-zA-Z]:', path.drive) or not path.is_absolute()
            or any(p in ('.', '..') or p.endswith(('.', ' ')) or any(c in p for c in ':*?"<>|')
                   for p in path.parts[1:])
            or _drive(path.anchor) not in (2, 3)):  # unidade amovível ou fixa
        raise ValueError(tr('Escolhe uma pasta numa unidade local.', 'Choose a folder on a local drive.'))


def _handle(path, *, folder):
    flags = _OPEN_REPARSE_POINT | (_BACKUP_SEMANTICS if folder else 0)
    access = _READ_ATTRIBUTES if folder else _GENERIC_READ
    share = _SHARE_READ | (_SHARE_WRITE if folder else 0)
    handle = _open(str(path), access, share, None, _OPEN_EXISTING, flags, None)
    if handle == _INVALID_HANDLE:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # Consultar o próprio objeto aberto, incluindo pontos de reanálise
        # que os.stat() por vezes segue mesmo com follow_symlinks=False.
        attrs = (wt.DWORD * 2)()
        if not _info(handle, _FILE_ATTRIBUTE_TAG_INFO, attrs, ctypes.sizeof(attrs)):
            raise ctypes.WinError(ctypes.get_last_error())
        if (attrs[0] & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or bool(attrs[0] & stat.FILE_ATTRIBUTE_DIRECTORY) != folder):
            raise ValueError(tr('O caminho contém uma ligação, junção ou outro tipo de objeto inválido.', 'The path contains a link, junction or other invalid object.'))
        return handle
    except BaseException:
        _close(handle)
        raise


def _check_path(path):
    if path.resolve(strict=True) != path:
        raise ValueError(tr('Escolhe o caminho completo, sem atalhos nem abreviaturas.', 'Choose the full path without shortcuts or abbreviations.'))


@contextmanager
def directory(root, folders, *, private=False):
    local_path(root)
    try:
        with ExitStack() as stack:
            path = Path(root.anchor)
            for part in root.parts[1:]:
                path /= part
                stack.callback(_close, _handle(path, folder=True))
            chain = []
            for part in ('', *folders):
                if part:
                    path /= part
                    stack.callback(_close, _handle(path, folder=True))
                info = path.lstat()
                if not stat.S_ISDIR(info.st_mode) or not info.st_ino or not private and files._hidden(info):
                    raise ValueError(tr('Escolhe uma pasta local visível, sem atalhos.', 'Choose a visible local folder without shortcuts.'))
                chain.append([info.st_dev, info.st_ino])
            _check_path(path)
            yield path, chain
    except FileNotFoundError:
        raise ValueError(tr('O ficheiro ou a pasta não existe.', 'The file or folder does not exist.')) from None
    except PermissionError:
        raise ValueError(tr('O Orchard AI não tem acesso a este ficheiro ou pasta.', 'Orchard AI cannot access this file or folder.')) from None
    except OSError:
        raise ValueError(tr('Não foi possível aceder ao caminho em segurança. Verifica a pasta e os atalhos.', 'Could not safely access this path. Check the folder and shortcuts.')) from None


@contextmanager
def _reader(path):
    handle = _handle(path, folder=False)
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        _close(handle)
        raise
    try:
        _check_path(path)
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or files._hidden(info) or not info.st_ino
                or info.st_nlink != 1 or info.st_dev != path.parent.lstat().st_dev):
            raise ValueError(tr('Escolhe um único ficheiro normal e visível, sem ligações adicionais.', 'Choose a single regular, visible file with no additional links.'))
        yield fd, files._stamp(info)
    finally:
        os.close(fd)  # open_osfhandle transferiu a propriedade para o descritor.


def read(folder, name, limit):
    path = folder / name
    try:
        with _reader(path) as (fd, stamp):
            raw = files._read(fd, limit)
            if files._stamp(path.lstat()) != stamp:
                raise ValueError(files.CHANGED)
            return raw, stamp
    except FileNotFoundError:
        if os.path.lexists(path):
            raise ValueError(files.CHANGED) from None
        return None, None


def extract(path):
    path = Path(path)
    if not files._permitted(path.name):
        raise ValueError(tr('Escolhe um documento visível sem credenciais nem dados secretos.', 'Choose a visible document without credentials or secret data.'))
    with directory(path.parent, [], private=True) as (parent, _):
        data, _ = read(parent, path.name, files.MAX_INPUT)
        if data is None:
            raise ValueError(tr('Não encontrei esse ficheiro.', 'File not found.'))
        return files._extract(data, files._kind(path.name))


def create(folder, name, data, mode=0o600):
    path = folder / name
    # O novo ficheiro herda as permissões da pasta. Na edição, ReplaceFileW
    # conserva a lista de controlo de acesso e os fluxos do destino original.
    with path.open('xb') as out:
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            out.close()
            path.unlink(missing_ok=True)
            raise


def move(sf, source, df, target):
    # No Windows rename falha se o caminho de destino já existir.
    os.rename(sf / source, df / target)


def copy(sf, source, df, target, proposal):
    temp = df / ('.orchard-copy-' + secrets.token_hex(16))
    with _reader(sf / source) as (_, stamp):
        if stamp != proposal['stamp']:
            raise ValueError(recycle._CHANGED)
        # Preservar os fluxos adicionais, incluindo a zona de origem da Internet.
        if not _copy(str(sf / source), str(temp), True):
            raise ctypes.WinError(ctypes.get_last_error())
        info = temp.lstat()
        try:
            if info.st_size != proposal['size'] or info.st_nlink != 1 or files._hidden(info):
                raise ValueError(recycle._CHANGED)
            with recycle._approved(proposal, ('copy',)):
                if files._stamp(info) != files._stamp(temp.lstat()):
                    raise ValueError(recycle._CHANGED)
                recycle._exclusive_move(df, temp.name, df, target)
                temp = None
        finally:
            if temp and os.path.samestat(info, temp.lstat()) and not files._hidden(info):
                temp.chmod(stat.S_IWRITE)
                temp.unlink()


class LocalOS:
    """Implementar só o subconjunto de dir_fd que usa o serviço comum."""

    def __getattr__(self, name):
        return getattr(os, name)

    @staticmethod
    def stat(name, *, dir_fd=None, follow_symlinks=True):
        if dir_fd is None:
            return os.stat(name, follow_symlinks=follow_symlinks)
        path = dir_fd / name
        info = path.lstat()
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(tr('Escolhe um ficheiro sem ligações nem atalhos.', 'Choose a file without links or shortcuts.'))
        _check_path(path)
        return info

    @staticmethod
    def fstat(fd):
        return fd.lstat() if isinstance(fd, Path) else os.fstat(fd)

    @staticmethod
    @contextmanager
    def scandir(fd):
        # DirEntry.stat no Windows pode reportar 0 para ligação, volume e inode.
        with os.scandir(fd) as entries:
            yield (Path(entry.path) for entry in entries
                   if not files._hidden(entry.stat(follow_symlinks=False)))

    @staticmethod
    def mkdir(name, mode, *, dir_fd):
        os.mkdir(dir_fd / name, mode)

    @staticmethod
    def unlink(name, *, dir_fd):
        os.unlink(dir_fd / name)

    @staticmethod
    def replace(src, dst, *, src_dir_fd, dst_dir_fd):
        if not _replace(str(dst_dir_fd / dst), str(src_dir_fd / src), None, 0, None, None):
            raise ctypes.WinError(ctypes.get_last_error())

    @staticmethod
    def link(src, dst, *, src_dir_fd, dst_dir_fd, follow_symlinks):
        # Utilizado apenas para publicar um novo ficheiro sem substituir.
        move(src_dir_fd, src, dst_dir_fd, dst)

    @staticmethod
    def fchmod(fd, mode):
        # Os temporários privados do Programador e do diário herdam a ACL da
        # pasta do perfil, que o Windows usa em vez dos bits de acesso POSIX.
        if mode not in (0o600, 0o700):
            raise ValueError(tr('Permissões indisponíveis nesta plataforma.', 'Permissions unavailable on this platform.'))


class _FileOperation(ctypes.Structure):
    _fields_ = [('hwnd', wt.HWND), ('wFunc', wt.UINT), ('pFrom', wt.LPCWSTR), ('pTo', wt.LPCWSTR),
                ('fFlags', wt.WORD), ('fAnyOperationsAborted', wt.BOOL), ('hNameMappings', wt.LPVOID),
                ('lpszProgressTitle', wt.LPCWSTR)]


def _recycle(path):
    operation = _api(_shell, 'SHFileOperationW', ctypes.c_int, ctypes.POINTER(_FileOperation))
    args = _FileOperation()
    args.wFunc = 3  # FO_DELETE
    source = ctypes.create_unicode_buffer(path + '\0')  # lista de um caminho com NUL duplo
    args.pFrom = ctypes.cast(source, wt.LPCWSTR)
    # FOF_ALLOWUNDO | FOF_NO_CONNECTED_ELEMENTS | FOF_SILENT |
    # FOF_NOCONFIRMATION | FOF_NOERRORUI. Uma autorização, um ficheiro.
    args.fFlags = 0x0040 | 0x2000 | 0x0004 | 0x0010 | 0x0400
    if operation(ctypes.byref(args)) or args.fAnyOperationsAborted:
        raise ValueError(tr('O Windows não confirmou o envio para a Reciclagem.', 'Windows did not confirm the move to the Recycle Bin.'))


def trash(path):
    """Em NTFS a Reciclagem move a entrada para outra pasta do mesmo volume.

    Se a Reciclagem estiver desativada ou o ficheiro exceder a quota, o Windows
    pode ignorar FOF_ALLOWUNDO. Conservar uma segunda ligação ao original até
    confirmar que existe outra entrada. Sem ligações seguras, recusar a operação.
    """
    source = Path(path)
    if _drive(source.anchor) != 3 or len(path.encode('utf-16-le')) >= 520:
        raise ValueError(tr('A Reciclagem requer um caminho curto numa unidade local fixa.', 'The Recycle Bin requires a short path on a fixed local drive.'))
    guard = source.with_name('.orchard-recycle-' + secrets.token_hex(16))
    info = source.lstat()
    if (files._hidden(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY):
        raise ValueError(tr('Não foi possível proteger o original.', 'Could not protect the original.'))
    os.link(source, guard, follow_symlinks=False)
    try:
        protected = guard.lstat()
        if (protected.st_nlink != 2 or not os.path.samestat(info, protected)
                or not os.path.samestat(info, source.lstat())):
            raise ValueError(recycle._CHANGED)
        _recycle(path)
    finally:
        remaining = guard.lstat()
        if not os.path.samestat(info, remaining):
            raise ValueError(recycle._CHANGED)
        if remaining.st_nlink > 1:
            guard.unlink()
        else:
            # rename no Windows nunca substitui um novo ficheiro do utilizador.
            guard.rename(source)
            raise ValueError(tr('A Reciclagem não está disponível. Mantive o original.', 'The Recycle Bin is unavailable. The original was preserved.'))
