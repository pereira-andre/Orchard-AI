"""Project isolation, opt-in and safety checks for workspace recovery."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import service


class Workspace(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(service,'emit'))
        self.enterContext(patch.object(service.model_manager.Manager,'startup'))
        self.app=service.Orchard(self.home)
        self.addCleanup(self.close)
        self.draft=dict(name='Document',format='md',body=' Edited text\n',original='Original')

    def close(self):
        self.app.suspend_extensions()
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def call(self,op,**kw):
        with self.app.db:
            return self.app.action(dict(action=op,**kw))

    def save(self,pid='personal',**changes):
        return self.call('smartSaveWorkspace',pid=pid,**(self.draft|changes))['saved']

    def read(self,pid='personal'):
        return self.call('smartWorkspace',pid=pid)

    def test_scoped_recovery_and_deletion(self):
        self.assertIsNone(self.read())
        self.assertRaises(ValueError,self.save)
        self.call('prefs',prefs={'saveDrafts':True})
        self.assertTrue(self.save())
        other=self.call('project',name='Beta',folder='',notes='')['prefs']['project']
        self.assertIsNone(self.read(other))
        self.assertTrue(self.save(other,body='Beta'))
        self.assertRaises(ValueError,self.save,cid='volatile-example')
        self.close()
        self.app=service.Orchard(self.home)
        self.assertEqual(self.read(),self.draft)
        self.assertEqual(self.read(other)['body'],'Beta')
        self.call('smartSaveWorkspace',pid='personal',discard=True)
        self.assertIsNone(self.read())
        self.assertEqual(self.read(other)['body'],'Beta')
        with self.app.db:
            self.app.db.execute('DELETE FROM projects WHERE id=?',(other,))
        self.assertFalse(self.app.db.execute('SELECT * FROM smart_workspace').fetchall())

    def test_both_ways_to_disable_clear_all_drafts(self):
        for op,params in [('prefs',dict(prefs={'saveDrafts':False})),('smartForget',{})]:
            with self.subTest(op=op):
                self.call('prefs',prefs={'saveDrafts':True})
                self.assertTrue(self.save())
                self.call('smartSaveSession',pid='personal',body='Other draft')
                self.call(op,**params)
                self.assertIsNone(self.read())
                self.assertRaises(ValueError,self.save)
                self.call('prefs',prefs={'saveDrafts':True})
                self.assertIsNone(self.read())
                self.assertFalse(self.call('smartResume')['drafts'])

    def test_exclusions_and_limits(self):
        self.call('prefs',prefs={'saveDrafts':True})
        for change in (dict(name='api_key = short'),dict(original='Paragraph\n /TERMINAL pwd'),
                       dict(body='token: demo'),dict(body='Header\n/web query')):
            with self.subTest(field=next(iter(change))):
                self.assertTrue(self.save())
                self.assertFalse(self.save(**change))
                self.assertIsNone(self.read())
        self.assertTrue(self.save(body='x'*120000))
        for change in (dict(format='exe'),dict(body='x'*120001),dict(name='x'*126)):
            self.assertRaises(ValueError,self.save,**change)

    @unittest.skipUnless(service.vault.available(),'Vault unavailable')
    def test_workspace_respects_vault(self):
        password='Temporary sample password'
        with patch.object(self.app,'snapshot',return_value={}):
            self.app.action(dict(action='vaultEnable',confirmed=True,newPassword=password))
            self.call('prefs',prefs={'saveDrafts':True})
            self.assertTrue(self.save())
            self.app.action(dict(action='vaultLock'))
            self.assertRaises(ValueError,self.app.action,dict(action='smartWorkspace',pid='personal'))
            self.assertNotIn(self.draft['body'].encode(),(self.home/'Orchard.sqlite').read_bytes())
            self.app.action(dict(action='vaultUnlock',password=password))
            self.assertEqual(self.read(),self.draft)
