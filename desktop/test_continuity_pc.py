"""Cópia portátil em perfis temporários usando o adaptador real do sistema."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

import continuity
import pc_vault
import service
import vault


class Migration(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(vault,'_sodium',pc_vault._sodium))
        if os.name=='nt':
            self.enterContext(patch.object(vault,'_Lease',pc_vault.WindowsLease))
            self.enterContext(patch.object(vault,'_seal_plain',pc_vault.seal_windows))

    def test_move_between_fresh_profiles(self):
        secret='Só para esta migração de teste'
        source=service.Orchard(self.base/'source')
        try:
            with source.db as db:
                db.execute("INSERT INTO chats VALUES ('new','personal','Portabilidade',20)")
                db.execute("INSERT INTO turns VALUES ('text','new','user','Mensagem de ensaio','{}')")
                source.preferences(pcLaunch='system',routineNotifications=True)
            blob=continuity._snapshot(source,secret)
            self.assertNotIn(b'Portabilidade',blob)
        finally:
            source.scheduler.close()
            source.db.close()
        target=service.Orchard(self.base/'target')
        def request(operation,**kwargs):
            return continuity.action(target,dict(action='continuity'+operation,confirmed=True,**kwargs))
        try:
            copy=continuity._save(target.base,blob,'Manual')
            plan=request('Preview',name=copy,password=secret)
            self.assertEqual(plan['counts']['chats'],1)
            self.assertTrue(request('Restore',token=plan['token'],password=secret)['vault']['locked'])
            self.assertTrue(vault.is_locked(target.base))
            target._open(secret)
            self.assertEqual(target.get('turns','text')['text'],'Mensagem de ensaio')
            self.assertFalse(target.prefs['routineNotifications'])
            self.assertFalse(target.prefs.get('pcLaunch'))
            self.assertEqual(len(continuity._list(target.base)),2)
        finally:
            continuity.close(target)
            if target.scheduler:
                target.scheduler.close()
            if target.db is not None:
                target.db.close()
