"""Apenas bases de dados descartáveis. Não usa o histórico do utilizador."""
from pathlib import Path
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vault

PASS = "Três girassóis no jardim 🌻"
OTHER = "Outra frase longa para o ensaio"
TEXT = "Memória local de ensaio 76532"


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.path = self.base / "Orchard.sqlite"
        self.db = vault.connect(self.base)
        self.addCleanup(lambda: self.db.close())
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE chats(id INTEGER PRIMARY KEY, title TEXT);
            CREATE TABLE photos(chat INTEGER REFERENCES chats ON DELETE CASCADE, picture BLOB);
        """)
        with self.db:
            self.db.execute('INSERT INTO chats VALUES(1,?)', (TEXT,))
            self.db.execute('INSERT INTO photos VALUES(1,?)', (bytes(range(256)),))

    def reopen(self, password=None):
        self.db.close()
        self.db = vault.connect(self.base, password)


class History(Fixture):
    def test_normal_no_sodium(self):
        with patch.object(vault, '_sodium', side_effect=ValueError("indisponível")):
            self.assertFalse(vault.available())
            self.reopen()
            self.assertFalse(vault.is_locked(self.base))
            self.assertFalse(vault.is_encrypted(self.db))
            self.assertRaises(ValueError, vault.enable, self.db, self.base, PASS)
            self.assertEqual(self.db.execute("SELECT title FROM chats").fetchone()[0], TEXT)

    def test_exclusive_session(self):
        self.assertRaises(ValueError, vault.connect, self.base)
        self.reopen()
        self.assertRaises(ValueError, vault.connect, self.base)

    def test_plain_file_replaced(self):
        other = self.base / "outra.sqlite"
        other.write_bytes(b"outra base, a preservar")
        os.replace(other, self.path)
        self.assertRaises(ValueError, vault.enable, self.db, self.base, PASS)
        self.assertEqual(self.path.read_bytes(), b"outra base, a preservar")

    def test_unsafe_targets(self):
        self.db.close()
        source = self.base / "original"
        self.path.rename(source)
        self.path.symlink_to(source)
        self.assertRaises(ValueError, vault.connect, self.base)
        self.path.unlink()
        source.rename(self.path)
        journal = self.base / "Orchard.sqlite-journal"
        journal.symlink_to(self.path)
        self.assertRaises(ValueError, vault.connect, self.base)

    def test_enable_limits(self):
        snapshot = self.path.read_bytes()
        for bad in (None, '', 'curta', ' ' * 14, 'x' * 1025, 'a' * 15 + '\x00'):
            self.assertRaises(ValueError, vault.enable, self.db, self.base, bad)
        with patch.object(vault, 'ENABLE_LIMIT', 1024):
            self.assertRaises(ValueError, vault.enable, self.db, self.base, PASS)
        self.assertEqual(self.path.read_bytes(), snapshot)
        self.assertFalse(self.db.in_transaction)
        self.assertFalse(vault.is_locked(self.base))


@unittest.skipUnless(vault.available(), "A instalação não inclui libsodium e serialização SQLite")
class Encrypted(Fixture):
    def protect(self):
        self.db = vault.enable(self.db, self.base, PASS)
        self.assertTrue(vault.is_locked(self.base))
        self.assertTrue(vault.is_encrypted(self.db))

    def rows(self):
        return [r[0] for r in self.db.execute("SELECT title FROM chats ORDER BY id")]

    def test_round_trip(self):
        self.protect()
        self.assertIs(self.db.row_factory, sqlite3.Row)
        self.assertEqual(self.db.execute("PRAGMA database_list").fetchone()[2], '')
        self.assertEqual(self.db.execute("PRAGMA temp_store").fetchone()[0], 2)
        self.assertEqual(self.db.execute("PRAGMA secure_delete").fetchone()[0], 1)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        raw = self.path.read_bytes()
        for secret in (b'SQLite format', PASS.encode(), TEXT.encode(), bytes(range(256))):
            self.assertNotIn(secret, raw)
        self.assertEqual(list(self.base.iterdir()), [self.path])
        self.assertRaises(ValueError, vault.connect, self.base, PASS)
        self.reopen(PASS)
        self.assertEqual(self.rows(), [TEXT])
        self.assertEqual(self.db.execute("SELECT picture FROM photos").fetchone()[0], bytes(range(256)))
        with self.db:
            self.db.execute("DELETE FROM chats")
        self.assertFalse(self.db.execute("SELECT * FROM photos").fetchall())
        self.db = vault.disable(self.db, self.base, PASS)
        self.assertFalse(vault.is_locked(self.base))
        self.assertFalse(vault.is_encrypted(self.db))
        with self.db:
            self.db.execute("INSERT INTO chats VALUES(2,?)", (TEXT,))
        self.reopen()
        self.assertEqual(self.rows(), [TEXT])

    def test_changes_and_rollback(self):
        self.protect()
        raw = self.path.read_bytes()
        with self.db:
            self.assertEqual(self.rows(), [TEXT])
        self.assertEqual(self.path.read_bytes(), raw)
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.db.execute("DELETE FROM chats")
            self.db.execute("INSERT INTO photos VALUES(5,NULL)")
        with self.db:
            self.assertEqual(self.rows(), [TEXT])
        self.assertEqual(self.path.read_bytes(), raw)
        self.db.execute("INSERT INTO chats VALUES (2,'segunda')")
        self.db.commit()
        self.assertNotEqual(self.path.read_bytes(), raw)
        self.db.executescript("CREATE TABLE new_data(id); INSERT INTO new_data VALUES(123);")
        with self.db:
            self.db.execute("PRAGMA user_version=15")
        self.reopen(PASS)
        self.assertEqual(self.rows(), [TEXT, 'segunda'])
        self.assertEqual(self.db.execute("SELECT * FROM new_data").fetchone()[0], 123)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 15)

    def test_wrong_password_tampering_and_missing_library(self):
        self.protect()
        self.db.close()
        raw = self.path.read_bytes()
        for wrong in (None, OTHER):
            self.assertRaises(ValueError, vault.connect, self.base, wrong)
        with patch.object(vault, '_sodium', side_effect=ValueError("indisponível")):
            self.assertRaises(ValueError, vault.connect, self.base, PASS)
        self.assertEqual(self.path.read_bytes(), raw)
        for damaged in (b'', raw[:50], raw[:-1], raw[:22] + bytes([raw[22] ^ 1]) + raw[23:],
                        raw[:-1] + bytes([raw[-1] ^ 1])):
            self.path.write_bytes(damaged)
            self.assertTrue(vault.is_locked(self.base))
            self.assertRaises(ValueError, vault.connect, self.base, PASS)
            self.assertEqual(self.path.read_bytes(), damaged)

    def test_change_password(self):
        self.protect()
        original = self.path.read_bytes()
        self.assertRaises(ValueError, vault.disable, self.db, self.base, OTHER)
        self.assertRaises(ValueError, vault.change, self.db, self.base, OTHER, PASS)
        self.assertRaises(ValueError, vault.change, self.db, self.base, PASS, '')
        self.assertEqual(self.path.read_bytes(), original)
        self.db = vault.change(self.db, self.base, PASS, OTHER)
        self.assertIs(self.db.row_factory, sqlite3.Row)
        self.db.close()
        self.assertRaises(ValueError, vault.connect, self.base, PASS)
        self.reopen(OTHER)
        self.assertEqual(self.rows(), [TEXT])

    def test_atomic_failure(self):
        before = self.path.read_bytes()
        with patch.object(os, 'replace', side_effect=OSError("sem espaço")):
            self.assertRaises(OSError, vault.enable, self.db, self.base, PASS)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.rows(), [TEXT])
        self.protect()
        protected = self.path.read_bytes()
        with patch.object(os, 'replace', side_effect=OSError("sem espaço")):
            self.assertRaises(OSError, vault.change, self.db, self.base, PASS, OTHER)
            self.assertRaises(OSError, vault.disable, self.db, self.base, PASS)
            with self.assertRaises(ValueError), self.db:
                self.db.execute("DELETE FROM chats")
        self.assertEqual(self.path.read_bytes(), protected)
        self.assertEqual(list(self.base.iterdir()), [self.path])
        self.assertEqual(self.rows(), [TEXT])
        with self.db:
            self.db.execute("INSERT INTO chats VALUES(2, 'outra')")
        self.reopen(PASS)
        self.assertEqual(self.rows(), [TEXT, 'outra'])

    def test_failure_after_disable(self):
        self.protect()
        raw = self.path.read_bytes()
        with patch.object(vault, '_plain', side_effect=sqlite3.OperationalError()):
            self.assertRaises(sqlite3.OperationalError, vault.disable, self.db, self.base, PASS)
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(self.rows(), [TEXT])
        self.reopen(PASS)
        self.assertEqual(self.rows(), [TEXT])

    def test_refuse_external_change(self):
        self.protect()
        stolen = self.base / "trocado"
        stolen.write_bytes(b"outro ficheiro")
        os.replace(stolen, self.path)
        with self.assertRaises(ValueError), self.db:
            self.db.execute("DELETE FROM chats")
        self.assertEqual(self.path.read_bytes(), b"outro ficheiro")

    def test_limit_no_data_loss(self):
        with patch.object(vault, 'LIMIT', 65536):
            self.protect()
            old = self.path.read_bytes()
            with self.assertRaises(sqlite3.OperationalError), self.db:
                self.db.execute("INSERT INTO photos VALUES(1,zeroblob(131072))")
            self.assertEqual(self.rows(), [TEXT])
            self.assertEqual(self.path.read_bytes(), old)
            self.db = vault.disable(self.db, self.base, PASS)
            self.assertEqual(self.rows(), [TEXT])


@unittest.skipUnless(vault.available(), "A instalação não inclui libsodium e serialização SQLite")
class VaultService(unittest.TestCase):
    def test_locked_gate_and_restart(self):
        import service
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        app = service.Orchard(base)
        self.addCleanup(lambda: app.db is not None and app.db.close())
        with app.db:
            app.action(dict(action='saveMemory', pid='personal', text=TEXT))
        request = dict(action='vaultEnable', newPassword=PASS)
        self.assertRaises(ValueError, app.action, request)
        self.assertNotIn('newPassword', request)
        app.action(dict(action='vaultEnable', newPassword=PASS, confirmed=True))
        self.assertRaises(ValueError, app.action, dict(action='restoreApp'))
        self.assertIn('active', app.action(dict(action='routineList'))['summary'])
        with app.db:
            app.action(dict(action='prefs', prefs={'instructions': 'Jardim de ensaio'}))
        app.action(dict(action='vaultLock'))
        self.assertIsNone(app.db)
        self.assertIsNone(app.scheduler)
        self.assertFalse(app.prefs)
        app = service.Orchard(base)
        status = app.action(dict(action='init', newWindow=True))
        self.assertTrue(status['vault']['locked'])
        self.assertNotIn('projects', status)
        self.assertNotIn('prefs', status)
        for action in ('memories', 'routineList', 'gallery', 'search', 'project', 'turns'):
            with self.subTest(action=action):
                self.assertRaises(ValueError, app.action, dict(action=action, pid='personal'))
        self.assertRaises(ValueError, app.action, dict(action='vaultUnlock', password=OTHER))
        self.assertIsNone(app.db)
        state = app.action(dict(action='vaultUnlock', password=PASS))
        self.assertEqual(state['prefs']['instructions'], 'Jardim de ensaio')
        self.assertEqual(app.action(dict(action='memories', pid='personal'))[0]['text'], TEXT)
        app.action(dict(action='vaultDisable', password=PASS, confirmed=True))
        self.assertFalse(vault.is_locked(base))
