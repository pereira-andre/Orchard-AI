"""Operações individuais aprovadas no Finder. As propostas ficam no serviço Python."""
from orchard_language import tr
import ctypes
import os
from pathlib import Path
import secrets
import stat
import subprocess
import sys
from contextlib import contextmanager, ExitStack

import files

_TRASH = "/usr/bin/trash"
_KEYS = {".pem", ".p12", ".pfx", ".jks", ".gpg", ".keychain-db", ".kdbx", ".ovpn", ".ppk"}


def _changed_message():
    return tr('O ficheiro ou a pasta mudou desde a confirmação. Volta a pedir a operação.',
              'The file or folder changed after confirmation. Request the operation again.')


def _exists_message():
    return tr('O destino já existe. Escolhe outro nome para evitar substituir ficheiros.',
              'The destination already exists. Choose another name to avoid replacing files.')


def __getattr__(name):
    """Keep existing callers in sync with live language changes."""
    if name == '_CHANGED':
        return _changed_message()
    raise AttributeError(name)


def _parts(path):
    parts = files._parts(path)
    if any(Path(name).suffix.casefold() in _KEYS for name in parts):
        raise ValueError(tr("Não posso usar um caminho que pareça conter chaves ou credenciais.", "This path appears to contain keys or credentials and cannot be used."))
    return parts


def _root(root):
    if not isinstance(root, (str, Path)) or not Path(root).is_absolute():
        raise ValueError(tr("Escolhe primeiro a pasta do projeto.", "Choose a project folder first."))
    base = Path(root)
    if sys.platform == "darwin" and str(base).startswith(("/tmp/", "/var/")):
        base = Path("/private") / base.relative_to("/")
    if (any(p.startswith(".") or not p.isprintable() for p in base.parts)
            or base in (Path.home(), Path.home() / "Library", Path("/"))):
        raise ValueError(tr("Escolhe uma pasta de trabalho visível.", "Choose a visible working folder."))
    return str(base)


def _source(fd, name):
    """Consultar metadados sem abrir arquivos, dispositivos ou canais."""
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        raise ValueError(tr("Não encontrei esse ficheiro na pasta do projeto.", "File not found in the project folder.")) from None
    if not stat.S_ISREG(info.st_mode) or files._hidden(info):
        raise ValueError(tr("Escolhe um único ficheiro normal e visível, sem atalhos.", "Choose a single visible regular file without shortcuts."))
    if info.st_nlink != 1 or info.st_dev != os.fstat(fd).st_dev:
        raise ValueError(tr("Não posso usar ficheiros com ligações adicionais ou noutro volume.", "Files with additional links or on a different volume cannot be used."))
    return files._stamp(info)


def _vacant(fd, name):
    try:
        os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise ValueError(_exists_message())


@contextmanager
def _inspect(root, operation, path, destination):
    base = _root(root)
    src = _parts(path)
    if operation in ("copy", "move"):
        dst = _parts(destination)
    elif operation in ("mkdir", "trash") and destination == "":
        dst = src
    else:
        raise ValueError(tr("Operação ou destino inválido.", "Invalid operation or destination."))
    with ExitStack() as stack:
        sf, chain = stack.enter_context(files._directory(base, src[:-1]))
        df, other = (sf, chain) if dst[:-1] == src[:-1] else stack.enter_context(
            files._directory(base, dst[:-1]))
        if any(link[0] != chain[0][0] for link in chain + other):
            raise ValueError(tr("As pastas têm de estar no volume do projeto.", "Folders must be on the project volume."))
        stamp = None if operation == "mkdir" else _source(sf, src[-1])
        if operation != "trash":
            _vacant(df, dst[-1])
        proposal = dict(
            operation=operation, path="/".join(src), absolute=os.path.join(base, *src),
            destination="/".join(dst) if destination else "", target=os.path.join(base, *dst),
            size=stamp[3] if stamp else 0, root=base, chain=chain, target_chain=other, stamp=stamp,
        )
        yield proposal, sf, src[-1], df, dst[-1]


def prepare_trash(root: str, path: str) -> dict:
    """Não move nada. A interface mostra absolute e size antes de autorizar."""
    with _inspect(root, "trash", path, "") as result:
        return result[0]


def prepare_manage(root: str, operation: str, path: str, destination: str = "") -> dict:
    if operation not in ("copy", "move", "mkdir"):
        raise ValueError(tr("Escolhe criar pasta, copiar ou mover um ficheiro.", "Choose to create a folder, copy a file or move a file."))
    with _inspect(root, operation, path, destination) as result:
        return result[0]


@contextmanager
def _approved(proposal, allowed):
    if not isinstance(proposal, dict) or proposal.get("operation") not in allowed:
        raise ValueError(tr("A proposta já não é válida.", "This proposal is no longer valid."))
    with _inspect(proposal.get("root"), proposal["operation"], proposal.get("path"),
                  proposal.get("destination")) as (current, sf, source, df, target):
        if current != proposal:
            raise ValueError(_changed_message())
        yield sf, source, df, target


def apply_trash(proposal: dict) -> str:
    """Usa exclusivamente a ferramenta do macOS, com um único caminho absoluto."""
    with _approved(proposal, ("trash",)) as (sf, name, _, _):
        if _source(sf, name) != proposal["stamp"]:
            raise ValueError(_changed_message())
        try:
            proc = subprocess.run([_TRASH, "-s", proposal["absolute"]], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        except subprocess.TimeoutExpired:
            raise ValueError(tr("O macOS demorou a responder. Confirma no Finder se o ficheiro foi movido.", "macOS took too long to respond. Check Finder to see whether the file moved.")) from None
        except OSError:
            raise ValueError(tr("Não consegui iniciar a ferramenta do Lixo do macOS.", "Unable to start the macOS Trash utility.")) from None
        if proc.returncode:
            raise ValueError(tr("O macOS não confirmou a operação. Verifica as permissões e o Lixo.", "macOS did not confirm the operation. Check permissions and the Trash."))
        try:
            os.stat(name, dir_fd=sf, follow_symlinks=False)
        except FileNotFoundError:
            return tr(f"Movi «{proposal['path']}» para o Lixo.", f"Moved “{proposal['path']}” to the Trash.")
        raise ValueError(tr("O caminho ainda existe. Confirma o resultado no Finder.", "This path still exists. Check the result in Finder."))


def _exclusive_move(sf, source, df, target):
    # A operação exclusiva do macOS recusa o destino mesmo que este tenha
    # surgido entre a confirmação e a chamada ao sistema de ficheiros.
    rename = ctypes.CDLL(None, use_errno=True).renameatx_np
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    rename_excl = 0x00000004  # sys/stdio.h
    if rename(sf, os.fsencode(source), df, os.fsencode(target), rename_excl):
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))


def _exclusive_copy(sf, source, df, target, proposal):
    """Copiar dados e atributos (incluindo quarentena) antes de publicar o destino."""
    copy = ctypes.CDLL(None, use_errno=True).fcopyfile
    copy.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    copy.restype = ctypes.c_int
    copy_data_xattr = (1 << 3) | (1 << 2)  # copyfile.h
    temp = ".orchard-copy-" + secrets.token_hex(16)
    src = os.open(source, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=sf)
    try:
        if files._stamp(os.fstat(src)) != proposal["stamp"]:
            raise ValueError(_changed_message())
        out = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=df)
        try:
            if copy(src, out, None, copy_data_xattr):
                err = ctypes.get_errno()
                raise OSError(err, os.strerror(err))
            os.fchmod(out, proposal["stamp"][2] & 0o777)
            os.fsync(out)
            if (os.fstat(out).st_size != proposal["size"]
                    or files._stamp(os.fstat(src)) != proposal["stamp"]):
                raise ValueError(_changed_message())
            with _approved(proposal, ("copy",)):
                if files._stamp(os.stat(temp, dir_fd=df, follow_symlinks=False)) != files._stamp(os.fstat(out)):
                    raise ValueError(_changed_message())
                _exclusive_move(df, temp, df, target)
                temp = None
        finally:
            try:
                if temp:
                    info = os.stat(temp, dir_fd=df, follow_symlinks=False)
                    if os.path.samestat(info, os.fstat(out)):
                        os.unlink(temp, dir_fd=df)
            finally:
                os.close(out)
    finally:
        os.close(src)


def apply_manage(proposal: dict) -> str:
    with _approved(proposal, ("mkdir", "copy", "move")) as (sf, name, df, target):
        try:
            operation = proposal["operation"]
            if operation == "mkdir":
                os.mkdir(name, 0o700, dir_fd=sf)
                return tr(f"Criei a pasta «{proposal['path']}».", f"Created the folder “{proposal['path']}”.")
            if operation == "move":
                if _source(sf, name) != proposal["stamp"]:
                    raise ValueError(_changed_message())
                _exclusive_move(sf, name, df, target)
                action = tr("Movi", "Moved")
            else:
                _exclusive_copy(sf, name, df, target, proposal)
                action = tr("Copiei", "Copied")
            return tr(f"{action} «{proposal['path']}» para «{proposal['destination']}».", f"{action} “{proposal['path']}” to “{proposal['destination']}”.")
        except FileExistsError:
            raise ValueError(_exists_message()) from None
        except OSError:
            raise ValueError(tr("Não consegui concluir a operação. Verifica as permissões e o espaço disponível.", "Unable to complete the operation. Check permissions and available disk space.")) from None
