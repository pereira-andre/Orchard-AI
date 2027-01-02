"""Private roster permissions and run-scoped memory with disposable SQLite projects."""
from contextlib import closing
import sqlite3
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import continuity
import mesa_team as team
import service
import test_mesa_store as harness
import vault


def profile(**changes):
    return dict(dict(name='Inês', job='Research', instructions='Cite the sources.', projects=['p1']), **changes)


def ref(item):
    return dict(member=item['id'], revision=item['revision'])


class Profiles(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(':memory:')))
        self.app = SimpleNamespace(db=self.db, _schema=service.Orchard._schema)
        self.catalog = SimpleNamespace(installed=lambda name: name in ('local:a', 'local:b'))
        self.app._schema(self.db)
        with self.db:
            self.db.executemany("INSERT INTO projects VALUES (?,?,'','')", [('p1', 'Green'), ('p2', 'Blue')])

    def call(self, operation, pid='p1', **kw):
        with self.db:
            return team.handle(self.app, dict(pid=pid, action='mesaTeam'+operation, **kw), self.catalog)

    def approved(self, operation, **kw):
        preview = self.call(operation, **kw)
        return self.call(operation, token=preview['token'], **kw)

    def save(self, data):
        return self.approved('Save', profile=data)['item']

    def remember(self, member, value, pid='p1'):
        run = team.Session(self.app, pid)
        run.begin(member, 'request')
        run.remember(member, value)
        with self.db:
            run.commit()

    def test_creation_requires_review_of_exact_settings_and_scope(self):
        data = profile(memory=True, library=True, vision=True, model='local:b', maxInput=348, maxCalls=17)
        with patch('orchard_language._language', 'en'):
            review = self.call('Save', profile=data)
            for value in ('Inês','Research','Cite the sources.','Green','local:b','348','17','library','images','2,000'):
                self.assertIn(value, review['detail'])
        self.assertFalse(self.call('List', all=True)['items'])
        for changes in (dict(projects=['p2']), dict(instructions='Revised.'), dict(model='local:a'), dict(memory=False),
                        dict(maxCalls=18), dict(maxInput=349), dict(vision=False), dict(library=False)):
            token = self.call('Save', profile=data)['token']
            with self.assertRaises(ValueError):
                self.call('Save', profile=dict(data, **changes), token=token)
            with self.assertRaises(ValueError):
                self.call('Save', profile=data, token=token)
        self.assertFalse(self.call('List', all=True)['items'])
        token = self.call('Save', profile=data)['token']
        item = self.call('Save', profile=data, token=token)['item']
        self.assertRegex(item['id'], '^[a-f0-9]{32}$')
        self.assertRegex(item['revision'], '^[a-f0-9]{32}$')
        self.assertEqual(self.call('List')['items'], [item])
        self.assertEqual(team.get(self.app, 'p1', item['id']), item)
        with self.assertRaises(ValueError):
            self.call('Save', profile=data, token=token)

    def test_access_review_expires_and_tracks_project_renames(self):
        with patch('mesa_store.time.monotonic', return_value=0):
            token = self.call('Save', profile=profile())['token']
        with patch('mesa_store.time.monotonic', return_value=181), self.assertRaises(ValueError):
            self.call('Save', profile=profile(), token=token)
        token = self.call('Save', profile=profile())['token']
        self.db.execute("UPDATE projects SET name='Blue' WHERE id='p1'")
        with self.assertRaises(ValueError):
            self.call('Save', profile=profile(), token=token)
        labels = {p['id']:p['name'] for p in self.call('List')['projects']}
        self.assertNotEqual(labels['p1'], labels['p2'])
        review = self.call('Save', profile=profile())['detail']
        self.assertIn(labels['p1'], review)
        self.assertNotIn(labels['p2'], review)

    def test_default_permissions_validation_and_bounded_roster(self):
        item = self.save(profile())
        self.assertEqual((item['model'],item['maxInput'],item['maxCalls']), ('',12000,4))
        for key in ('library', 'vision', 'memory'):
            self.assertIs(item[key], False)
        for key, invalid in (
            ('name', [None,' ','a'*81,'A\nB','A\u202eB']),
            ('job', ['','B'*161,'A\tB']),
            ('instructions', ['',None,'A'*2001,'\0','\ud800']),
            ('model',['remote','local:b\n']),
            ('projects', [None,True,[],['missing'],['p1','p1'],[{}],'p1']),
            ('maxInput', [0,-5,12001,1.0,True,'3']),
            ('maxCalls', [0,33,True,{},'8']),
            ('memory', [1,None,'no']), ('library', [0]), ('vision', ['false']),
            ('id', ['new',None]), ('revision', ['stale']), ('terminal',[True])
        ):
            for value in invalid:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.call('Save', profile=profile(**{key:value}))
        with patch.object(team,'MAX_MEMBERS',1):
            with self.assertRaises(ValueError):
                self.call('Save',profile=profile(name='New'))
            self.assertEqual(self.save(dict(item,name='Renamed'))['name'],'Renamed')

    def test_lists_are_scoped_and_cross_project_admin_never_reads_memory(self):
        one, two = self.save(profile()), self.save(profile(name='Ana',projects=['p2'],memory=True))
        self.remember(two['id'], 'Hidden response', 'p2')
        self.assertEqual(self.call('List')['items'], [one])
        self.assertEqual(self.call('List',pid='p2')['items'], [two])
        response = self.call('List',all=True)
        self.assertEqual(response['items'], [two,one])
        self.assertNotIn('Hidden response', str(response))
        self.assertEqual({p['id'] for p in response['projects']}, {'personal','p1','p2'})
        for op in ('Forget', 'Recall'):
            with self.assertRaises(ValueError):
                self.call(op, **ref(two))
        with self.assertRaises(ValueError):
            team.get(self.app,'p1',two['id'])
        with self.assertRaises(ValueError):
            self.call('List',all='true')
        with self.assertRaises(ValueError):
            self.call('List',pid='missing',all=True)

    def test_unchanged_profile_preserves_revision_and_schedule_access(self):
        item = self.save(profile(memory=True, projects=['p1', 'p2']))
        self.remember(item['id'], 'Note')
        modified = dict(item, projects=['p2', 'p1'], instructions=item['instructions']+' ')
        writes = self.db.total_changes
        self.assertEqual(self.save(modified), item)
        self.assertEqual(self.db.total_changes, writes)
        self.assertEqual(self.call('Recall', **ref(item))['text'], 'Note')

    def test_profile_edit_changes_revision_and_blocks_old_authorizations(self):
        first = self.save(profile(memory=True))
        self.remember(first['id'], 'Note')
        run = team.Session(self.app,'p1')
        run.begin(first['id'],'x')
        run.remember(first['id'],'replace')
        current = self.save(dict(first,job='Review'))
        self.assertEqual(first['id'],current['id'])
        self.assertNotEqual(first['revision'],current['revision'])
        for op in ('Delete', 'Forget', 'Recall'):
            with self.assertRaises(ValueError):
                self.call(op,**ref(first))
        with self.assertRaises(ValueError):
            self.call('Save',profile=first)
        with self.assertRaises(ValueError):
            run.commit()
        self.assertEqual(self.call('Recall',**ref(current))['text'],'Note')

    def test_project_deletion_erases_its_grant_and_memory_without_transferring_ownership(self):
        item = self.save(profile(memory=True))
        self.remember(item['id'], 'Green only')
        self.db.execute("DELETE FROM projects WHERE id='p1'")
        self.db.execute("INSERT INTO projects VALUES ('p1','Green','','')")
        self.assertFalse(self.call('List')['items'])
        self.assertFalse(self.call('List',pid='personal')['items'])
        orphan, = self.call('List',pid='personal',all=True)['items']
        self.assertEqual(orphan['projects'], [])
        recovered = self.save(dict(orphan,projects=['p1']))
        self.assertEqual(self.call('Recall',**ref(recovered))['text'],'')
        self.assertFalse(self.db.execute('PRAGMA foreign_key_check').fetchall())

    def test_revoke_then_regrant_does_not_restore_memory_and_switch_off_erases_all(self):
        item = self.save(profile(memory=True,projects=['p1','p2']))
        self.remember(item['id'],'red')
        self.remember(item['id'],'blue','p2')
        removed = self.save(dict(item,projects=['p1']))
        self.assertEqual(self.call('Recall',**ref(removed))['text'],'red')
        with self.assertRaises(ValueError):
            self.call('Recall',pid='p2',**ref(removed))
        both = self.save(dict(removed,projects=['p1','p2']))
        self.assertEqual(self.call('Recall',pid='p2',**ref(both))['text'],'')
        self.remember(item['id'],'blue','p2')
        disabled = self.save(dict(both,memory=False))
        self.remember(item['id'],'ignored')
        enabled = self.save(dict(disabled,memory=True))
        for pid in ('p1','p2'):
            self.assertEqual(self.call('Recall',pid=pid,**ref(enabled))['text'],'')

    def test_forget_requires_unchanged_memory_and_exclusive_token(self):
        item = self.save(profile(projects=['p1','p2'],memory=True))
        member = item['id']
        self.remember(member,'red')
        self.remember(member,'blue','p2')
        review = self.call('Forget',**ref(item))
        self.assertNotIn('red', review['detail'])
        with self.assertRaises(ValueError):
            self.call('Forget',pid='p2',token=review['token'],**ref(item))
        preview = self.call('Forget',**ref(item))
        self.remember(member,'purple')
        with self.assertRaises(ValueError):
            self.call('Forget',token=preview['token'],**ref(item))
        self.assertEqual(team.recall(self.db,'p1',member),'purple')
        self.assertTrue(self.approved('Forget',**ref(item))['deleted'])
        self.assertEqual(team.recall(self.db,'p1',member),'')
        self.assertEqual(team.recall(self.db,'p2',member),'blue')
        preview = self.call('Delete',**ref(item))
        with self.assertRaises(ValueError):
            self.call('Forget',pid='p2',token=preview['token'],**ref(item))
        self.assertTrue(self.approved('Delete',**ref(item))['deleted'])
        self.assertFalse(self.call('List',all=True)['items'])
        self.assertFalse(self.db.execute('SELECT * FROM orchard_mesa_grants').fetchall())

    def test_run_shares_its_budget_and_separates_members(self):
        first = self.save(profile(maxCalls=2,maxInput=4,memory=True))['id']
        other = self.save(profile(name='Tomás',memory=True))['id']
        run = team.Session(self.app,'p1')
        with self.assertRaises(ValueError):
            run.begin(first,'12345')
        run.begin(first,'1234')
        run.remember(first,'abc')
        run.begin(first,'1234')
        self.assertEqual(run.recall(first),'abc')
        self.assertEqual(team.recall(self.db,'p1',first),'')
        with self.assertRaises(ValueError):
            run.begin(first,'next')
        run.begin(other,'data')
        self.assertEqual(run.recall(other),'')
        self.assertTrue(run.dirty)
        with self.db:
            run.commit()
        self.assertFalse(run.dirty)
        self.assertEqual(team.recall(self.db,'p1',first),'abc')
        next_run = team.Session(self.app,'p1')
        next_run.begin(first,'new')
        self.assertEqual(next_run.recall(first),'abc')

    def test_atomic_memory_rollback_clipping_and_stale_run(self):
        member = self.save(profile(memory=True))['id']
        value = 'Á'*2000+'! 🧭'
        self.remember(member,value)
        self.assertEqual(team.recall(self.db,'p1',member),value[-2000:])
        run = team.Session(self.app,'p1')
        run.begin(member,'next')
        run.remember(member,'new response')
        with self.assertRaises(RuntimeError), self.db:
            run.commit()
            raise RuntimeError('simulated downstream failure')
        self.assertEqual(team.recall(self.db,'p1',member),value[-2000:])
        run = team.Session(self.app,'p1')
        run.begin(member,'next')
        run.remember(member,'stale')
        self.remember(member,'fresh')
        with self.assertRaises(ValueError):
            run.commit()
        self.assertEqual(team.recall(self.db,'p1',member),'fresh')

    def test_no_active_mutation_and_no_writes_after_vault_change(self):
        item = self.save(profile(memory=True))
        self.remember(item['id'],'keep')
        run = team.Session(self.app,'p1')
        run.begin(item['id'],'data')
        run.remember(item['id'],'overwrite')
        for attr in ('mesa_job','mesa_running'):
            with patch.object(self.app,attr,True,create=True):
                for op in ('Delete','Forget'):
                    with self.assertRaises(ValueError):
                        self.call(op,**ref(item))
                with self.assertRaises(ValueError):
                    self.call('Save',profile=item)
        with patch.object(self.app,'db',None), self.assertRaises(ValueError):
            run.commit()
        self.assertEqual(team.recall(self.db,'p1',item['id']),'keep')

    def test_portable_restore_never_inherits_profiles_grants_or_memory(self):
        item = self.save(profile(memory=True, library=True))
        self.remember(item['id'],'secret')
        snapshot, _ = continuity._portable(self.db.serialize(),self.app)
        with closing(sqlite3.connect(':memory:')) as db:
            db.deserialize(snapshot)
            for table in ('orchard_mesa_team','orchard_mesa_grants'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0],0)


class TeamVault(unittest.TestCase):
    def setUp(self):
        fixture = harness.Mesa()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.app, self.call = fixture.app, fixture.call

    def add(self):
        data = profile(projects=['personal'], memory=True)
        proof = self.call('TeamSave', profile=data)
        return self.call('TeamSave', profile=data, token=proof['token'])['item']

    def test_service_requires_visible_window_and_forgets_consent(self):
        item = self.add()
        token = self.call('TeamDelete', **ref(item))['token']
        self.app.action(dict(action='routineWindow', visible=False))
        with self.assertRaises(ValueError):
            self.call('TeamList')
        self.app.action(dict(action='routineWindow', visible=True))
        with self.assertRaises(ValueError):
            self.call('TeamDelete', token=token, **ref(item))
        self.assertEqual(self.call('TeamList')['items'], [item])

    @unittest.skipUnless(vault.available(), 'Vault requires libsodium')
    def test_encrypted_reopen_keeps_local_profile_and_memory(self):
        key = 'Disposable Orchard profile test'
        secret = 'INTERNAL ARCHIVE SAMPLE'
        self.app.db = vault.enable(self.app.db, self.app.base, key)
        item = self.add()
        session = team.Session(self.app,'personal')
        session.begin(item['id'],'sample')
        session.remember(item['id'],secret)
        with self.app.db:
            session.commit()
        self.app.action(dict(action='vaultLock'))
        with self.assertRaises(ValueError):
            self.app.action(dict(action='mesaTeamList',pid='personal'))
        raw = (self.app.base / 'Orchard.sqlite').read_bytes()
        for value in (secret, item['instructions'], item['id']):
            self.assertNotIn(value.encode(), raw)
        self.app._open(key)
        self.assertEqual(self.call('TeamList')['items'], [item])
        self.assertEqual(self.call('TeamRecall', **ref(item))['text'],secret)
        self.assertFalse(self.app.db.execute('SELECT * FROM chats').fetchall())
