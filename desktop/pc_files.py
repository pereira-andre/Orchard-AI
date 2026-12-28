"""Acesso local a projetos no Windows e no Linux.

Mantém as propostas, a validação antes de gravar, o diário e a cópia isolada do
Programador do serviço comum. Só instala os adaptadores no processo de PC.
"""
from orchard_language import tr
from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import sys
import time

import code_history
import files
import recycle
import routines
import worktree

if os.name == 'nt':
    import pc_windows


_original_permitted = files._permitted
_original_parts = files._parts
_original_hidden = files._hidden
_posix_directory = files._directory
_RESERVED = re.compile(r'(?:con|nul|prn|aux|conin\$|conout\$|com[0-9]|lpt[0-9])')
def _invalid_root():
    return tr('Escolhe uma pasta de projeto local, visível e sem atalhos.', 'Choose a visible local project folder without shortcuts.')


def _permitted(name):
    if not _original_permitted(name):
        return False
    if os.name == 'nt':
        # As abreviaturas DOS podem contornar a exclusão de nomes privados.
        folded = files._fold(name)
        if (any(c in folded for c in '*?"<>|') or _RESERVED.fullmatch(folded.split('.')[0].rstrip())
                or re.search(r'~[0-9]+(?:\.|$)', folded)):
            return False
    return True


def _parts(path, folder=False):
    if os.name == 'nt' and isinstance(path, str):
        path = path.replace('\\', '/')
    return _original_parts(path, folder)


def _hidden(info):
    # Inclui os pontos de reanálise do Windows, como junções e links.
    return _original_hidden(info) or bool(getattr(info, 'st_file_attributes', 0) & (
        stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_REPARSE_POINT))


def _project_path(root):
    if not isinstance(root, (str, Path)) or not Path(root).is_absolute():
        raise ValueError(_invalid_root())
    path = Path(root)
    if sys.platform == 'darwin' and str(path).startswith(('/tmp/', '/var/')):
        path = Path('/private') / path.relative_to('/')
    home = Path.home()
    if (str(path) != str(path).strip() or path == Path(path.anchor) or path in (home, home / 'Library', *home.parents)
            or path.is_relative_to(files.BACKUPS.parent)
            or any(p.startswith('.') or not p.isprintable() for p in path.parts[1:])):
        raise ValueError(_invalid_root())
    if os.name == 'nt':
        pc_windows.local_path(path)
    return path


def project_root(folder):
    """Validar antes de resolver o caminho, inclusive os diretórios intermédios."""
    root = _project_path(folder)
    with _directory(root, []):
        resolved = root.resolve(strict=True)
        if resolved != root:
            raise ValueError(_invalid_root())
    return str(resolved)


def _open_dir(root):
    # No Linux O_NOFOLLOW só protege o último elemento de cada chamada.
    root = _project_path(root)
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(root.anchor, flags)
    try:
        for folder in root.parts[1:]:
            child = os.open(folder, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


@contextmanager
def _directory(root, folders):
    root = _project_path(root)
    if (any(not _permitted(name) or not name or name.strip() != name for name in folders)
            or root.joinpath(*folders).is_relative_to(files.BACKUPS.parent)):
        raise ValueError(tr('Escolhe uma subpasta válida do projeto.', 'Choose a valid subfolder of the project.'))
    open_folder = pc_windows.directory if os.name == 'nt' else _posix_directory
    with open_folder(root, folders) as (fd, chain):
        if any(link[0] != chain[0][0] for link in chain):
            raise ValueError(tr('As pastas têm de estar no volume do projeto.', 'Folders must be on the project volume.'))
        yield fd, chain


def _backup(name, original):
    folder = files.BACKUPS
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with pc_windows.directory(folder, [], private=True) as (fd, _):
        saved = f'{time.strftime("%Y%m%d-%H%M%S")}-{secrets.token_hex(5)}-{name[-50:]}'
        files._create(fd, saved, original)
        return saved


def _trash(path):
    if os.name == 'nt':
        pc_windows.trash(path)
    else:
        from send2trash import send2trash
        send2trash(path)


def _apply_trash(proposal):
    with recycle._approved(proposal, ('trash',)) as (sf, source, _, _):
        if recycle._source(sf, source) != proposal['stamp']:
            raise ValueError(recycle._CHANGED)
        try:
            _trash(proposal['absolute'])
        except ValueError:
            raise
        except Exception:
            raise ValueError(tr('O sistema não confirmou a operação. Verifica as permissões e o Lixo.', 'The system did not confirm the operation. Check permissions and the trash.')) from None
        try:
            recycle.os.stat(source, dir_fd=sf, follow_symlinks=False)
        except FileNotFoundError:
            return tr(f"Movi «{proposal['path']}» para o Lixo.", f"Moved “{proposal['path']}” to the trash.")
        raise ValueError(tr('O caminho ainda existe. Confirma o resultado no gestor de ficheiros.', 'The path still exists. Check the result in your file manager.'))


def _linux_move(sf, source, df, target):
    """Não substituir destinos que surjam mesmo depois da validação."""
    try:
        rename = ctypes.CDLL(None, use_errno=True).renameat2
    except AttributeError:
        raise ValueError(tr('Este sistema não permite mover sem substituir o destino.', 'This system does not support moving without replacing the destination.')) from None
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(sf, os.fsencode(source), df, os.fsencode(target), 1):  # RENAME_NOREPLACE
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))


def _linux_copy(sf, source, df, target, proposal):
    """Copiar primeiro para um ficheiro privado e publicar sem substituir."""
    temp = '.orchard-copy-' + secrets.token_hex(16)
    with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=sf), 'rb') as src:
        if files._stamp(os.fstat(src.fileno())) != proposal['stamp']:
            raise ValueError(recycle._CHANGED)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        with os.fdopen(os.open(temp, flags, 0o600, dir_fd=df), 'wb') as out:
            fd = out.fileno()
            try:
                shutil.copyfileobj(src, out)
                out.flush()
                # Preservar os atributos de utilizador, incluindo a origem de transferências.
                for key in os.listxattr(src.fileno()):
                    if key.startswith('user.'):
                        os.setxattr(fd, key, os.getxattr(src.fileno(), key))
                os.fchmod(fd, proposal['stamp'][2] & 0o777)
                os.fsync(fd)
                if (os.fstat(fd).st_size != proposal['size']
                        or files._stamp(os.fstat(src.fileno())) != proposal['stamp']):
                    raise ValueError(recycle._CHANGED)
                with recycle._approved(proposal, ('copy',)):
                    if files._stamp(os.stat(temp, dir_fd=df, follow_symlinks=False)) != files._stamp(os.fstat(fd)):
                        raise ValueError(recycle._CHANGED)
                    recycle._exclusive_move(df, temp, df, target)
                    temp = None
            finally:
                if temp and os.path.samestat(os.stat(temp, dir_fd=df, follow_symlinks=False), os.fstat(fd)):
                    os.unlink(temp, dir_fd=df)


def _pdf(data):
    import documents
    return documents.pdf_text(data)


def _rtf(data):
    import documents
    return documents.rtf_text(data)


def install(base):
    """Ativar no arranque, antes de criar a sessão ou lançar outros threads."""
    files.BACKUPS = Path(base).resolve() / 'Backups'
    files._permitted = _permitted
    files._parts = _parts
    files._hidden = _hidden
    files._directory = _directory
    files._pdf = _pdf
    files._rtf = _rtf
    recycle._root = project_root
    recycle.apply_trash = _apply_trash
    # A compilação e a instalação de um pacote .app são exclusivas do Mac.
    worktree.is_orchard = lambda root: False
    worktree.orchard_source = lambda: ''
    if os.name == 'nt':
        # Estes módulos usam dir_fd da biblioteca POSIX. Manter a adaptação
        # local, sem alterar os nem pathlib para o resto do processo.
        for module in (files, recycle, code_history, worktree, routines):
            module.os = pc_windows.LocalOS()
        files._file = pc_windows.read
        files._create = pc_windows.create
        files._backup = _backup
        files.extract = pc_windows.extract
        recycle._exclusive_move = pc_windows.move
        recycle._exclusive_copy = pc_windows.copy
    else:
        files._open_dir = _open_dir
        if sys.platform == 'linux':
            recycle._exclusive_move = _linux_move
            recycle._exclusive_copy = _linux_copy
