"""Proteção opcional do ficheiro Orchard.sqlite, com libsodium e SQLite em RAM.

Formato v1: o cabeçalho autenticado contém a versão, o sal e o nonce fresco.
Argon2id 1.3 (3 passagens, 64 MiB) deriva a chave de XChaCha20-Poly1305.
Só a imagem SQLite completa e autenticada é publicada em disco em cada commit.
As cópias de segurança e os ficheiros exportados não fazem parte deste cofre.
"""
import ctypes as c
import functools
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import weakref

from orchard_language import tr

ENABLE_LIMIT = 128 * 1024**2
LIMIT = ENABLE_LIMIT + 32 * 1024**2
_MAGIC = b"OrchardVault\0\x01"
_SQLITE = b"SQLite format 3\0"
_SALT, _NONCE, _TAG, _KEY = 16, 24, 16, 32
_HEADER = len(_MAGIC) + _SALT + _NONCE
_UNAVAILABLE = "A proteção requer libsodium e uma instalação de Python com serialização de SQLite."
_BAD = "Palavra-passe incorreta ou base de dados danificada. O original foi mantido."
_CHANGED = "O ficheiro do histórico mudou. Fecha o Orchard e verifica a base de dados."
_BUSY = "Fecha a outra sessão do Orchard antes de abrir o histórico."
_LARGE = "A ativação da proteção requer uma base de dados até 128 MiB."
_WRITE = "Não foi possível guardar a alteração no cofre. Verifica o espaço disponível."

_EN = {
    _UNAVAILABLE: 'Protection requires libsodium and a Python installation with SQLite serialization.',
    _BAD: 'Incorrect password or damaged database. The original was preserved.',
    _CHANGED: 'The history file changed. Quit Orchard and check the database.',
    _BUSY: 'Close the other Orchard session before opening your history.',
    _LARGE: 'Enabling protection requires a database of 128 MiB or less.',
    _WRITE: 'Could not save your change in the vault. Check free disk space.',
}


def message(code):
    return tr(code, _EN[code])


@functools.lru_cache(maxsize=1)
def _sodium():
    try:
        if not all(hasattr(sqlite3.Connection, op) for op in ('serialize', 'deserialize')):
            raise AttributeError()
        lib = c.CDLL('/opt/homebrew/opt/libsodium/lib/libsodium.dylib')
        p, n = c.c_void_p, c.c_ulonglong
        lib.crypto_pwhash.argtypes = [p, n, p, n, p, n, c.c_size_t, c.c_int]
        lib.crypto_aead_xchacha20poly1305_ietf_encrypt.argtypes = [p, p, p, n, p, n, p, p, p]
        lib.crypto_aead_xchacha20poly1305_ietf_decrypt.argtypes = [p, p, p, p, n, p, n, p, p]
        lib.sodium_memzero.argtypes = [p, c.c_size_t]
        lib.sodium_memzero.restype = None
        lib.crypto_pwhash_alg_argon2id13.argtypes = []
        if lib.sodium_init() < 0:
            raise OSError()
        return lib
    except (OSError, AttributeError):
        raise ValueError(message(_UNAVAILABLE)) from None


def available():
    try:
        _sodium()
        return True
    except ValueError:
        return False


def _derive(password, salt, *, new=False):
    if not isinstance(password, str) or not password.strip() or '\0' in password:
        raise ValueError(tr("Introduz uma palavra-passe válida.", 'Enter a valid password.'))
    if new and len(password) < 12:
        raise ValueError(tr("Escolhe uma palavra-passe com pelo menos 12 caracteres.",
                            'Choose a password with at least 12 characters.'))
    try:
        encoded = password.encode('utf-8')
    except UnicodeError:
        raise ValueError(tr("Palavra-passe inválida.", 'Invalid password.')) from None
    if len(encoded) > 1024:
        raise ValueError(tr("A palavra-passe não pode ultrapassar 1024 bytes em UTF-8.",
                            'The password must not exceed 1,024 UTF-8 bytes.'))
    lib = _sodium()
    key = c.create_string_buffer(_KEY)
    if lib.crypto_pwhash(key, _KEY, encoded, len(encoded), salt, 3, 64 * 1024**2,
                         lib.crypto_pwhash_alg_argon2id13()) != 0:
        lib.sodium_memzero(key, _KEY)
        raise ValueError(tr("Memória insuficiente para abrir o cofre.", 'Not enough memory to open the vault.'))
    return key


def _encrypt(data, key, salt):
    if not data.startswith(_SQLITE) or len(data) > LIMIT:
        raise ValueError(tr("A proteção admite até 160 MiB. Desativa-a antes de guardar mais dados.",
                            'The vault supports up to 160 MiB. Disable it before saving more data.'))
    nonce = os.urandom(_NONCE)
    header = _MAGIC + salt + nonce
    out = c.create_string_buffer(len(data) + _TAG)
    if _sodium().crypto_aead_xchacha20poly1305_ietf_encrypt(
            out, None, data, len(data), header, len(header), None, nonce, key):
        raise ValueError(message(_WRITE))
    return header + out.raw


def _decrypt(blob, key):
    header = blob[:_HEADER]
    ciphertext = blob[_HEADER:]
    if not header.startswith(_MAGIC) or not _TAG < len(ciphertext) <= LIMIT + _TAG:
        raise ValueError(message(_BAD))
    out = c.create_string_buffer(len(ciphertext) - _TAG)
    try:
        if _sodium().crypto_aead_xchacha20poly1305_ietf_decrypt(
                out, None, None, ciphertext, len(ciphertext), header, _HEADER,
                header[-_NONCE:], key):
            raise ValueError(message(_BAD))
        return out.raw
    finally:
        _sodium().sodium_memzero(out, len(out))


def _path(base):
    base = Path(base)
    if base.is_symlink() or not base.is_dir():
        raise ValueError(message(_CHANGED))
    return base.resolve(strict=True) / 'Orchard.sqlite'


class _Lease:
    """O bloqueio acompanha a sessão, mesmo ao substituir o inode do histórico."""
    def __init__(self, path):
        import fcntl
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            raise ValueError(message(_BUSY)) from None
        self.fd = fd
        self.path = path
        self.close = weakref.finalize(self, os.close, fd)

    def verify(self):
        if not os.path.samestat(os.fstat(self.fd), self.path.parent.lstat()):
            raise ValueError(message(_CHANGED))


def _stamp(info):
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or (os.name != 'nt' and info.st_uid != os.getuid())
            or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(message(_CHANGED))
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _sidecars(path, *, plain=False):
    for suffix in ('-wal', '-journal', '-shm'):
        extra = path.with_name(path.name + suffix)
        if os.path.lexists(extra):
            _stamp(extra.lstat())
            if not plain:
                raise ValueError(tr("O histórico tem ficheiros SQLite pendentes. Fecha as outras sessões.",
                                    'SQLite has pending history files. Close other sessions.'))


def _read(path, *, header=False):
    before = _stamp(path.lstat())
    with open(path, 'rb', opener=lambda p, f: os.open(p, f | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))) as src:
        if _stamp(os.fstat(src.fileno())) != before:
            raise ValueError(message(_CHANGED))
        if header:
            return src.read(len(_SQLITE))
        if not _HEADER + _TAG < before[2] <= LIMIT + _HEADER + _TAG:
            raise ValueError(message(_BAD))
        blob = src.read(before[2])
        if _stamp(os.fstat(src.fileno())) != before or not blob.startswith(_MAGIC):
            raise ValueError(message(_BAD))
    return blob, before


def is_locked(base):
    """Só um ficheiro inexistente ou um cabeçalho SQLite são candidatos a abrir sem chave."""
    path = _path(base)
    return os.path.lexists(path) and _read(path, header=True) != _SQLITE


def _publish(lease, data, expected, *, verify=False):
    lease.verify()
    path = lease.path
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.orchard-')
    try:
        with os.fdopen(fd, 'w+b') as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            if verify:
                out.seek(0)
                if out.read() != data:
                    raise ValueError(message(_WRITE))
            new = _stamp(os.fstat(out.fileno()))
        if os.name == 'nt':
            closed = _stamp(os.lstat(name))
            if closed[:3] != new[:3]:
                raise ValueError(message(_CHANGED))
            new = closed  # NTFS actualiza a data só ao fechar o último descritor.
        lease.verify()
        _sidecars(path)
        if _stamp(path.lstat()) != expected or _stamp(os.lstat(name)) != new:
            raise ValueError(message(_CHANGED))
        os.replace(name, path)
        name = None
        try:
            os.fsync(lease.fd)
        except OSError:  # Alguns sistemas não suportam fsync de pastas.
            pass
        return new
    finally:
        if name is not None:
            Path(name).unlink(missing_ok=True)


def size(db):
    return db.execute('PRAGMA page_size').fetchone()[0] * db.execute('PRAGMA page_count').fetchone()[0]


def _setup(db):
    db.execute('PRAGMA temp_store=MEMORY')
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA secure_delete=ON')
    db.execute('PRAGMA trusted_schema=OFF')


def _check(db):
    if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
        raise ValueError(message(_BAD))


class _Connection(sqlite3.Connection):
    _lease = None

    def close(self):
        super().close()
        if self._lease:
            self._lease.close()
            self._lease = None


class _Protected(_Connection):
    _key = None

    def close(self):
        super().close()
        if self._key is not None:
            _sodium().sodium_memzero(self._key, _KEY)
            self._key = None

    def _mark(self):
        return (self.total_changes, self.execute('PRAGMA schema_version').fetchone()[0],
                self.execute('PRAGMA user_version').fetchone()[0])

    def _load(self, data):
        if not data.startswith(_SQLITE):
            raise ValueError(message(_BAD))
        self.deserialize(data)
        _setup(self)
        self.execute('PRAGMA journal_mode=MEMORY')
        page = self.execute('PRAGMA page_size').fetchone()[0]
        self.execute(f'PRAGMA max_page_count={LIMIT // page}')
        _check(self)
        self._saved = self._mark()

    def rollback(self):
        super().rollback()
        # total_changes conta também as escritas revertidas. Uma leitura
        # seguinte não deve voltar a encriptar o ficheiro por esse motivo.
        self._saved = (self.total_changes, *self._saved[1:])

    def commit(self):
        try:
            super().commit()
        except sqlite3.Error:
            self.rollback()
            raise
        if self._saved == self._mark():
            return
        # A serialização de SQLite só reflete as páginas sujas após o commit.
        # Se a publicação falhar, restaurar a última versão autenticada.
        try:
            data = _encrypt(self.serialize(), self._key, self._salt)
            self._stamp = _publish(self._lease, data, self._stamp)
            self._saved = self._mark()
        except Exception as exc:
            try:
                blob, stamp = _read(self._lease.path)
                if stamp != self._stamp:
                    raise ValueError(message(_CHANGED))
                self._load(_decrypt(blob, self._key))
            except Exception:
                self.close()
                raise ValueError(message(_CHANGED)) from None
            if isinstance(exc, ValueError):
                raise
            raise ValueError(message(_WRITE)) from None

    def __exit__(self, typ, value, traceback):
        if typ is None:
            self.commit()
        elif self._lease is not None:
            self.rollback()
        return False

    def executescript(self, sql, /):
        # O arranque usa scripts idempotentes, fora de outras transações.
        self.commit()
        result = super().executescript(sql)
        if not self.in_transaction:
            self.commit()
        return result


def _plain(lease):
    path = lease.path
    _sidecars(path, plain=True)
    created = not os.path.lexists(path)
    if created:
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0), 0o600))
    original = _stamp(path.lstat())
    db = sqlite3.connect(path, factory=_Connection)
    try:
        if _stamp(path.lstat()) != original:
            raise ValueError(message(_CHANGED))
        if created:
            db.execute('PRAGMA user_version=0')
        _setup(db)
        db._identity = original[:2]
        db._lease = lease
        return db
    except Exception:
        db.close()
        raise


def _protected(lease, data, key, salt, stamp):
    db = sqlite3.connect(':memory:', factory=_Protected)
    try:
        db._key, db._salt, db._stamp = key, salt, stamp
        db._load(data)
        db._lease = lease
        return db
    except Exception:
        db.close()
        raise


def connect(base, password=None):
    lease = _Lease(_path(base))
    try:
        return _open(lease, base, password)
    except Exception:
        lease.close()
        raise


def _open(lease, base, password):
    if not is_locked(base):
        if password is not None:
            raise ValueError(message(_CHANGED))
        return _plain(lease)
    _sidecars(lease.path)
    blob, stamp = _read(lease.path)
    salt = blob[len(_MAGIC):len(_MAGIC) + _SALT]
    key = _derive(password, salt)
    try:
        return _protected(lease, _decrypt(blob, key), key, salt, stamp)
    except Exception:
        _sodium().sodium_memzero(key, _KEY)
        raise


def is_encrypted(db):
    return isinstance(db, _Protected)


def _ready(db, base, *, encrypted):
    if not isinstance(db, _Connection) or not db._lease or db._lease.path != _path(base):
        raise ValueError(message(_CHANGED))
    if is_encrypted(db) != encrypted or db.in_transaction:
        raise ValueError(tr("Conclui as alterações em curso antes de modificar a proteção.",
                            'Finish pending changes before changing vault protection.'))
    db._lease.verify()
    if not encrypted and _stamp(db._lease.path.lstat())[:2] != db._identity:
        raise ValueError(message(_CHANGED))
    _sidecars(db._lease.path)


def _seal(db, password, stamp):
    data = db.serialize()
    salt = os.urandom(_SALT)
    key = _derive(password, salt, new=True)
    try:
        encrypted = _encrypt(data, key, salt)
        if _decrypt(encrypted, key) != data:
            raise ValueError(message(_WRITE))
        new = _protected(db._lease, data, key, salt, stamp)
        try:
            new.row_factory = db.row_factory
            new._stamp = _publish(db._lease, encrypted, stamp, verify=True)
        except Exception:
            new._lease = None
            new.close()
            raise
    except Exception:
        _sodium().sodium_memzero(key, _KEY)
        raise
    db._lease = None  # A nova ligação passa a deter o bloqueio.
    db.close()
    return new


_seal_plain = _seal


def enable(db, base, password):
    _ready(db, base, encrypted=False)
    _sodium()
    if db.execute('PRAGMA journal_mode').fetchone()[0] != 'delete':
        raise ValueError(tr("A base de dados tem um modo de registo incompatível com a migração.",
                            'The database uses a journaling mode incompatible with migration.'))
    db.execute('BEGIN EXCLUSIVE')
    try:
        if size(db) > ENABLE_LIMIT:
            raise ValueError(message(_LARGE))
        _check(db)
        stamp = _stamp(db._lease.path.lstat())
        if stamp[:2] != db._identity:
            raise ValueError(message(_CHANGED))
        return _seal_plain(db, password, stamp)
    except Exception:
        db.rollback()
        raise


def _authenticate(db, base, password):
    _ready(db, base, encrypted=True)
    blob, stamp = _read(db._lease.path)
    if stamp != db._stamp:
        raise ValueError(message(_CHANGED))
    key = _derive(password, db._salt)
    try:
        _decrypt(blob, key)
    finally:
        _sodium().sodium_memzero(key, _KEY)
    return blob


def change(db, base, old, new):
    _authenticate(db, base, old)
    return _seal(db, new, db._stamp)


def disable(db, base, password):
    original = _authenticate(db, base, password)
    _check(db)
    stamp = _publish(db._lease, db.serialize(), db._stamp, verify=True)
    try:
        new = _plain(db._lease)
    except Exception:
        db._stamp = _publish(db._lease, original, stamp, verify=True)
        raise
    new.row_factory = db.row_factory
    db._lease = None  # A nova ligação passa a deter o bloqueio.
    db.close()
    return new
