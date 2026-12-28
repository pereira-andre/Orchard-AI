"""Cópias de ensaio. Sem pedidos de rede, instalações ou acesso ao perfil do utilizador."""
from pathlib import Path
import hashlib
import io
import json
import os
import sqlite3
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import continuity as care
import continuity_update as up
import service
import vault


PASSWORD='Frase de ensaio local 001'
OTHER='Outro cofre de ensaio 002'


class Base(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.app=service.Orchard(self.base)
        self.addCleanup(self.close)

    def close(self):
        care.close(self.app)
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def call(self,op,**kw):
        result=care.action(self.app,dict(action='continuity'+op,**{'confirmed':True,**kw}))
        if self.app.db is not None:
            self.app.db.commit()
        return result

    def wait(self):
        self.app._continuity_worker.join(6)
        self.assertFalse(care._running(self.app))


@unittest.skipUnless(vault.available(),'A proteção precisa da libsodium')
class Backup(Base):
    def test_backup_restore_and_recovery(self):
        with self.app.db as db:
            db.execute("INSERT INTO projects VALUES('project','Férias','/pasta/muito/privada','Notas')")
            db.execute("INSERT INTO chats VALUES ('c','project','Reserva de julho',1)")
            db.execute("INSERT INTO turns VALUES ('t','c','user','Mensagem de ensaio','{}')")
            db.execute("INSERT INTO docs VALUES ('d','t','anexo.md','Conteúdo do anexo')")
            db.execute("INSERT INTO memories VALUES ('m','project','Preferência de teste')")
            self.app.preferences(theme='dark',project='project',pcLaunch='system',routineBackground=True)
        preview=self.app.action(dict(action='routinePreview',id='p',item=dict(kind='reminder',name='Lembrete',
                                pid='project',note='Ensaiar',schedule='interval',minutes=45)))
        self.app.action(dict(action='routineApprove',id='q',token=preview['token']))
        item=self.call('Backup',password=PASSWORD)
        data=care._path(self.base,item['name']).read_bytes()
        self.assertTrue(data.startswith(vault._MAGIC))
        for text in ('Reserva de julho',PASSWORD,'Conteúdo do anexo'):
            self.assertNotIn(text.encode(),data)
        with self.app.db as db:
            db.execute("DELETE FROM projects WHERE id='project'")
        with self.assertRaises(ValueError):
            self.call('Preview',name=item['name'],password=OTHER)
        self.assertFalse(vault.is_encrypted(self.app.db))
        preview=self.call('Preview',name=item['name'],password=PASSWORD)
        self.assertEqual(preview['counts'],dict(projects=2,chats=1,routines=1))
        self.assertTrue(self.call('Restore',token=preview['token'],password=PASSWORD)['vault']['locked'])
        self.assertTrue(vault.is_locked(self.base))
        self.assertIsNone(self.app.db)
        self.app._open(PASSWORD)
        self.assertEqual(self.app.get('docs','d')['content'],'Conteúdo do anexo')
        self.assertEqual(self.app.get('projects','project')['folder'],'')
        self.assertFalse(self.app.prefs.get('pcLaunch'))
        self.assertFalse(self.app.prefs['routineBackground'])
        self.assertEqual(self.app.prefs['theme'],'dark')
        self.assertEqual(self.app.scheduler.summary()['active'],0)
        self.assertEqual(len([r for r in care._list(self.base) if r['name'].startswith('Anterior-')]),1)

    def test_vault_keeps_destination_key_and_stale_request_refused(self):
        item=self.call('Backup',password=PASSWORD)
        self.app.db=vault.enable(self.app.db,self.base,OTHER)
        plan=self.call('Preview',name=item['name'],password=PASSWORD)
        original=(self.base/'Orchard.sqlite').read_bytes()
        path=care._path(self.base,item['name'])
        tmp=path.with_suffix('.tmp')
        tmp.write_bytes(path.read_bytes())
        tmp.replace(path)
        with self.assertRaises(ValueError):
            self.call('Restore',token=plan['token'],password=PASSWORD)
        self.assertEqual((self.base/'Orchard.sqlite').read_bytes(),original)
        plan=self.call('Preview',name=item['name'],password=PASSWORD)
        self.call('Restore',token=plan['token'],password=PASSWORD)
        with self.assertRaises(ValueError):
            self.app._open(PASSWORD)
        self.app._open(OTHER)
        self.assertTrue(vault.is_encrypted(self.app.db))

    def test_session_schedule_and_no_password_on_disk(self):
        care.tick(self.app)
        self.assertFalse(care._list(self.base))
        self.call('Schedule',hours=1,password=PASSWORD)
        care.tick(self.app)
        self.wait()
        rows=care._list(self.base)
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]['auto'])
        self.assertEqual(self.call('Info')['hours'],1)
        care.tick(self.app)
        self.assertEqual(len(care._list(self.base)),1)
        care.close(self.app)
        self.assertEqual(care._auto_hours(self.app),0)
        self.assertIsNone(self.app._copy_key)
        self.assertNotIn(PASSWORD.encode(),(self.base/'Orchard.sqlite').read_bytes())

    def test_interrupted_restore_reverts_plain_profile(self):
        copy=self.call('Backup',password=PASSWORD)
        plan=self.call('Preview',name=copy['name'],password=PASSWORD)
        with self.app.db as db:
            db.execute("INSERT INTO chats VALUES ('last','personal','Histórico atual',1)")
        publish=vault._publish
        calls=[]
        def guarded(*a,**kw):
            calls.append(True)
            if len(calls)==2:
                raise OSError('Simular falha de escrita')
            return publish(*a,**kw)
        with patch.object(vault,'_publish',side_effect=guarded):
            with self.assertRaises(OSError):
                self.call('Restore',token=plan['token'],password=PASSWORD)
        self.assertFalse(vault.is_encrypted(self.app.db))
        self.assertEqual(self.app.get('chats','last')['title'],'Histórico atual')

    def test_rotation_retains_manual_and_imported(self):
        self.app.db=vault.enable(self.app.db,self.base,PASSWORD)
        self.call('Schedule',hours=24)
        care.tick(self.app)
        self.wait()
        first=care._list(self.base)[0]['name']
        manual=self.call('Backup')['name']
        blob=(self.base/'Orchard.sqlite').read_bytes()
        imported=care._save(self.base,blob,'Auto')
        for _ in range(8):
            care._auto_save(self.app,blob)
        rows=[row['name'] for row in care._list(self.base)]
        self.assertNotIn(first,rows)
        self.assertIn(imported,rows)
        self.assertIn(manual,rows)
        self.assertEqual(len(rows),9)
        self.call('Schedule',hours=0)
        self.assertFalse(care._auto_hours(self.app))

    def test_explicit_delete_prevents_wrong_copy(self):
        self.call('Backup',password=PASSWORD)
        item=care._list(self.base)[0]
        self.assertRaises(ValueError,self.call,'Remove',**dict(item,date=0))
        self.assertRaises(ValueError,self.call,'Remove',confirmed=False,**item)
        self.call('Remove',**item)
        self.assertEqual(care._list(self.base),[])


class Maintenance(Base):
    def test_consent_and_no_arbitrary_path(self):
        for op in ('Schedule','Restore','Remove','Check','Download','Compact','Prune','Repair','Dependencies'):
            with self.subTest(op=op),self.assertRaises(ValueError):
                self.call(op,confirmed=False)
        self.assertRaises(ValueError,self.call,'Schedule',hours=True)
        self.assertRaises(ValueError,self.call,'Preview',name='../Orchard.sqlite')
        self.assertRaises(ValueError,self.call,'Remove',name='../../data.orchardbak')
        self.assertRaises(ValueError,self.call,'Dependencies',commands=['malformed'])
        self.app.window_visible=False
        self.assertRaises(ValueError,self.call,'Backup',password=PASSWORD)

    def test_storage_and_safe_prune(self):
        old=self.base/'.atualizar-1234abcd'
        recent=self.base/'.atualizar-1111abcd'
        another=self.base/'exemplo.txt'
        for file in (old,recent,another):
            file.write_bytes(b'old')
        for file in (old,another):
            os.utime(file,(1000,1000))
        with patch.object(up,'_api',side_effect=AssertionError):
            info=self.call('Info')
            self.assertEqual(info['usage']['temporary'],3)
            self.call('Prune')
            self.call('Repair')
            self.call('Compact')
            self.assertFalse(old.exists())
            self.assertTrue(recent.exists() and another.exists())
            self.assertEqual(self.app.db.execute('pragma integrity_check').fetchone()[0],'ok')

    def test_link_does_not_replace_storage(self):
        if os.name=='nt':
            self.skipTest('A ligação depende dos privilégios do sistema')
        vaultdir=self.base/'Outro'
        vaultdir.mkdir()
        (self.base/'Cópias').symlink_to(vaultdir)
        with self.assertRaises(ValueError):
            self.call('Folder')

    def test_update_requires_two_distinct_authorizations(self):
        payload=b'local release'
        plan=dict(name='Orchard.zip',version='10.1.1',id=4,size=len(payload),sha=hashlib.sha256(payload).hexdigest())
        with patch.object(up,'latest',return_value=plan):
            self.call('Check')
            self.wait()
        self.assertRaises(ValueError,self.call,'Install',token=plan['token'])
        self.assertRaises(ValueError,self.call,'Download',token='stale')
        with patch.object(up,'_api',side_effect=lambda path,credential,out,limit:out.write(payload)):
            self.call('Download',token=plan['token'])
            self.wait()
        self.assertTrue(self.call('Info')['release']['ready'])
        self.assertRaises(ValueError,self.call,'Install',token=plan['token'],confirmed=False)
        with patch.object(up,'install',return_value='OK') as install:
            self.assertEqual(self.call('Install',token=plan['token'])['message'],'OK')
            install.assert_called_once()
            self.assertRaises(ValueError,self.call,'Install',token=plan['token'])


class Release(unittest.TestCase):
    def test_matching_asset(self):
        row=dict(name='Orchard-AI-3.1.0-Windows-x64.zip',state='uploaded',id=14,size=40,digest='sha256:'+'1'*64)
        data=dict(tag_name='v3.1.0',draft=False,prerelease=False,assets=[row])
        with patch.object(up.sys,'platform','win32'), patch.object(up,'CURRENT','3.0.1'):
            self.assertEqual(up._descriptor(data)['name'],row['name'])
            self.assertIsNone(up._descriptor(dict(data,tag_name='v3.0.1')))
            self.assertIsNone(up._descriptor(dict(data,tag_name='v3.0.0')))
            self.assertRaises(ValueError,up._descriptor,dict(data,prerelease=True))
            self.assertRaises(ValueError,up._descriptor,dict(data,assets=[dict(row,digest='')]))
            self.assertRaises(ValueError,up._descriptor,dict(data,tag_name='v3.1.0-post'))

    def test_digest_and_redirect_guards(self):
        fake=unittest.mock.MagicMock()
        response=fake.getresponse.return_value.__enter__.return_value
        response.status=302
        response.headers={'Location':'https://example.test/no'}
        with patch.object(up.http.client,'HTTPSConnection',return_value=fake) as connect:
            with self.assertRaises(ValueError):
                up._api('assets/4','A'*30,io.BytesIO(),200)
            self.assertEqual(connect.call_count,1)
        with tempfile.TemporaryFile() as f:
            f.write(b'abc')
            f.flush()
            self.assertRaises(ValueError,up._verify,f,dict(size=3,sha='0'*64))

    def test_unsafe_archive_paths(self):
        for bad in ('../OrchardAI','OrchardAI/../../tmp','OrchardAI/C:','OrchardAI/nul.txt','OrchardAI/a\\b'):
            self.assertRaises(ValueError,up._name,bad,'OrchardAI')

    def test_portable_package_extraction(self):
        with tempfile.TemporaryDirectory() as d:
            for platform in ('linux','win32'):
                stage=Path(d)/platform
                stage.mkdir()
                ext='.exe' if platform=='win32' else ''
                files=['OrchardAI/OrchardAI'+ext,'OrchardAI/resources/backend/OrchardService'+ext,
                       'OrchardAI/resources/app/package.json']
                src=io.BytesIO()
                if platform=='win32':
                    with zipfile.ZipFile(src,'w') as archive:
                        for f in files:
                            archive.writestr(f,'abc')
                else:
                    with tarfile.open(fileobj=src,mode='w:gz') as archive:
                        for f in files:
                            entry=tarfile.TarInfo(f)
                            entry.size=3
                            archive.addfile(entry,io.BytesIO(b'abc'))
                src.seek(0)
                with patch.object(up.sys,'platform',platform):
                    self.assertTrue(up._pc_extract(src,stage.resolve()).is_dir())
