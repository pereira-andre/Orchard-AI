"""Migração de uma base legada, incluindo o percurso de substituição no Windows."""
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import pc_vault
import vault


class Vault(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.base / 'Orchard.sqlite'
        self.password = 'amêndoas e peras 2026'
        self.enterContext(patch.object(vault,'_sodium',pc_vault._sodium))
        if os.name == 'nt':
            self.enterContext(patch.object(vault,'_Lease',pc_vault.WindowsLease))
        self.enterContext(patch.object(vault,'_seal_plain',pc_vault.seal_windows))
        with sqlite3.connect(self.path) as db:
            db.execute('CREATE TABLE legado(valor)')
            db.execute("INSERT INTO legado VALUES ('caderno laranja')")
        db.close()

    def test_roundtrip(self):
        db = vault.connect(self.base)
        self.addCleanup(db.close)
        self.assertTrue(vault.available())
        db.execute("INSERT INTO legado VALUES ('azul')")
        db.commit()
        self.assertRaises(ValueError,vault.enable,db,self.base,'curta')
        self.assertEqual(db.execute('SELECT count(*) FROM legado').fetchone()[0],2)
        db = vault.enable(db,self.base,self.password)
        self.addCleanup(db.close)
        self.assertRaises(ValueError,vault.connect,self.base,self.password)
        db.execute("INSERT INTO legado VALUES ('verde')")
        db.commit()
        db.close()
        self.assertNotIn(b'caderno laranja',self.path.read_bytes())
        self.assertRaises(ValueError,vault.connect,self.base,'errada')
        db = vault.connect(self.base,self.password)
        db = vault.change(db,self.base,self.password,self.password+'!')
        db = vault.disable(db,self.base,self.password+'!')
        self.addCleanup(db.close)
        self.assertEqual([r[0] for r in db.execute('SELECT valor FROM legado')],
                         ['caderno laranja','azul','verde'])

    def test_failed_replace(self):
        db = vault.connect(self.base)
        self.addCleanup(db.close)
        before = self.path.read_bytes()
        with patch.object(vault.os,'replace',side_effect=PermissionError()):
            self.assertRaises(PermissionError,vault.enable,db,self.base,self.password)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(db.execute('SELECT valor FROM legado').fetchone()[0],'caderno laranja')
