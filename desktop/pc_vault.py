"""Usar o mesmo formato do Mac com a libsodium incluída pelo PyNaCl."""
import ctypes
import os
import sqlite3
import weakref

from nacl._sodium import ffi, lib
import vault


def _ptr(value):
    if value is None:
        return ffi.NULL
    if isinstance(value, bytes):
        return ffi.from_buffer('unsigned char[]', value)
    return ffi.cast('unsigned char *', ctypes.addressof(value))


class Sodium:
    crypto_pwhash_alg_argon2id13 = staticmethod(lib.crypto_pwhash_alg_argon2id13)

    @staticmethod
    def crypto_pwhash(key, n, password, length, salt, ops, memory, alg):
        return lib.crypto_pwhash(_ptr(key), n, password, length, _ptr(salt), ops, memory, alg)

    @staticmethod
    def sodium_memzero(buf, size):
        lib.sodium_memzero(_ptr(buf), size)

    @staticmethod
    def crypto_aead_xchacha20poly1305_ietf_encrypt(out, length, data, n, ad, m, secret, nonce, key):
        return lib.crypto_aead_xchacha20poly1305_ietf_encrypt(
            _ptr(out), _ptr(length), _ptr(data), n, _ptr(ad), m, _ptr(secret), _ptr(nonce), _ptr(key))

    @staticmethod
    def crypto_aead_xchacha20poly1305_ietf_decrypt(out, length, secret, data, n, ad, m, nonce, key):
        return lib.crypto_aead_xchacha20poly1305_ietf_decrypt(
            _ptr(out), _ptr(length), _ptr(secret), _ptr(data), n, _ptr(ad), m, _ptr(nonce), _ptr(key))


def _sodium():
    if lib.sodium_init() < 0 or not hasattr(sqlite3.Connection, 'serialize') or not hasattr(sqlite3.Connection, 'deserialize'):
        raise ValueError(vault.message(vault._UNAVAILABLE))
    return Sodium


class WindowsLease:
    def __init__(self, path):
        import msvcrt
        self.path = path
        self.parent = path.parent.lstat()
        self.lock = path.parent / '.vault-session'
        if os.path.lexists(self.lock):
            vault._stamp(self.lock.lstat())
        self.fd = os.open(self.lock, os.O_CREAT | os.O_RDWR | os.O_BINARY, 0o600)
        self.close = weakref.finalize(self, os.close, self.fd)
        try:
            self.verify()
            msvcrt.locking(self.fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            self.close()
            raise ValueError(vault.message(vault._BUSY)) from None

    def verify(self):
        if (not os.path.samestat(self.path.parent.lstat(), self.parent)
                or not os.path.samestat(os.fstat(self.fd), self.lock.lstat())):
            raise ValueError(vault.message(vault._CHANGED))


def seal_windows(db, password, stamp):
    """O Windows não substitui a base SQLite aberta. Manter a sessão bloqueada."""
    mirror = sqlite3.connect(':memory:', factory=vault._Connection)
    try:
        mirror.deserialize(db.serialize())
        mirror.row_factory = db.row_factory
        mirror._lease = db._lease
        lease = db._lease
        sqlite3.Connection.close(db)
        try:
            # O NTFS pode atualizar a data de escrita ao fechar o último
            # descritor. Só aceitar a nova data após comparar todos os bytes.
            closed = vault._stamp(lease.path.lstat())
            if closed != stamp:
                if closed[:3] != stamp[:3] or lease.path.read_bytes() != mirror.serialize():
                    raise ValueError(vault.message(vault._CHANGED))
                stamp = closed
            result = vault._seal(mirror, password, stamp)
            db._lease = None
            return result
        except Exception:
            # O original só é substituído depois de verificação e autenticação.
            path = lease.path
            if vault._stamp(path.lstat()) == stamp:
                sqlite3.Connection.__init__(db, path)
                db._lease = lease
                db._identity = stamp[:2]
                vault._setup(db)
                db.row_factory = mirror.row_factory
            raise
        finally:
            mirror._lease = None
    finally:
        mirror.close()


def install():
    vault._sodium = _sodium
    if os.name == 'nt':
        vault._Lease = WindowsLease
        vault._seal_plain = seal_windows
