"""Pesquisa, arquivo e memória explícita em bases temporárias, sem carregar o modelo."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import service


class Library(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.app = service.Orchard(self.root)
        self.addCleanup(lambda: self.app.db.close())
        self.pid = self.call('project', name='Álbum', notes='', folder='')['prefs']['project']
        with self.app.db as db:
            db.executemany("INSERT INTO chats VALUES(?,?,?,?)", [
                ('a', self.pid, 'Exemplo antigo', 1),
                ('b', 'personal', 'Viagem', 3),
                ('c', self.pid, 'Exemplo mais recente', 2)
            ])
            db.executemany("INSERT INTO turns VALUES(?,?,?,?,?)", [
                ('1', 'a', 'user', 'Já visitei a ilha.', '{}'),
                ('2', 'a', 'assistant', 'AÇORES\n' + 'x' * 480 + ' A ilha do Pico ' + 'y' * 380, '{}'),
                ('3', 'b', 'user', 'Férias na ilha Grande', '{}'),
                ('4', 'c', 'user', 'O coração da casa', '{}')
            ])

    def call(self, action, **args):
        with self.app.db:
            return self.app.action(dict(action=action, **args))

    def reopen(self):
        self.app.db.close()
        self.app = service.Orchard(self.root)

    def test_existing_database(self):
        # Reproduzir uma base anterior à criação das tabelas complementares.
        with self.app.db as db:
            for table in ('memories', 'generated_art', 'chat_flags'):
                db.execute('DROP TABLE ' + table)
        self.reopen()
        self.assertEqual(self.call('turns', cid='c')[0]['text'], 'O coração da casa')
        for chat in self.call('init')['chats']:
            self.assertIs(chat['pinned'], False)
            self.assertIs(chat['archived'], False)
        self.assertEqual(self.call('memories', pid=self.pid), [])

    def test_search(self):
        hits = self.call('search', query='ILHA')
        self.assertEqual([x['id'] for x in hits], ['b', 'a'])
        self.assertEqual([x['mid'] for x in hits], ['3', '2'])
        self.assertIn('ilha do Pico', hits[1]['snippet'])
        self.assertLess(len(hits[1]['snippet']), 180)
        self.assertEqual(self.call('search', query='ilha', pid=self.pid), hits[1:])
        self.assertEqual(self.call('search', query='acores')[0]['mid'], '2')
        self.assertEqual(self.call('search', query='coracao')[0]['mid'], '4')
        title = self.call('search', query='Viagem')[0]
        self.assertIsNone(title['mid'])
        self.assertEqual(title['snippet'], '')
        self.assertEqual(self.call('search', query="' OR 1=1 --"), [])
        self.assertEqual(len(self.call('search', query='')), 3)

    def test_pin_archive_and_restore(self):
        chats = self.call('chatFlags', cid='a', pinned=True)['chats']
        self.assertEqual([c['id'] for c in chats], ['a', 'b', 'c'])
        self.call('chatFlags', cid='a', archived=True)
        self.reopen()
        self.assertEqual(len(self.call('search', query='ilha')), 2)
        hit, = self.call('search', query='ilha', archived=True)
        self.assertTrue(hit['archived'] and hit['pinned'])
        self.assertEqual(self.call('search', query='ilha', archived=False)[0]['id'], 'b')
        restored = self.call('chatFlags', cid='a', archived=False)['chats'][0]
        self.assertTrue(restored['pinned'])
        self.assertFalse(restored['archived'])
        self.assertEqual(len(self.call('turns', cid='a')), 2)
        self.assertRaises(ValueError, self.call, 'chatFlags', cid='a', pinned='false')
        self.assertRaises(ValueError, self.call, 'chatFlags', cid='unknown', archived=True)
        self.call('delete', cid='a')
        self.assertEqual(self.app.rows('SELECT * FROM chat_flags'), [])

    def memory(self, text, is_global=False, **args):
        return self.call('saveMemory', pid=self.pid, text=text, **{'global': is_global}, **args)

    def system(self, pid, cid):
        project = self.app.get('projects', pid)
        return self.app.build_context(project, cid, True, 'Olá')[0][0]['content']

    def test_memories_in_model_context(self):
        global_note, = self.memory('Uso o Mac M1', True)
        _, local_note = self.memory('Gosto do Pico')
        self.assertEqual(self.call('memories', pid='personal'), [global_note])
        self.assertIsNone(global_note['pid'])
        self.assertEqual(local_note['pid'], self.pid)
        self.assertIn('Gosto do Pico', self.system(self.pid, 'a'))
        self.assertIn('Uso o Mac M1', self.system('personal', 'b'))
        self.assertNotIn('Gosto do Pico', self.system('personal', 'b'))
        self.assertRaises(ValueError, self.call, 'prefs', prefs={'memoryEnabled': 'false'})
        self.call('prefs', prefs={'memoryEnabled': False})
        self.reopen()
        self.assertNotIn('Gosto do Pico', self.system(self.pid, 'a'))
        self.assertNotIn('Uso o Mac M1', self.system(self.pid, 'a'))
        self.assertEqual(len(self.call('memories', pid=self.pid)), 2)
        self.call('prefs', prefs={'memoryEnabled': True})
        self.memory('Gosto das Flores', memoryId=local_note['id'])
        self.assertIn('Gosto das Flores', self.system(self.pid, 'a'))
        self.assertNotIn('Gosto do Pico', self.system(self.pid, 'a'))
        self.call('deleteProject', pid=self.pid)
        self.assertEqual(self.app.rows('SELECT * FROM memories'), [global_note])
        self.call('deleteMemory', pid='personal', memoryId=global_note['id'])
        self.assertEqual(self.call('memories', pid='personal'), [])

    def test_memory_scope_and_limits(self):
        for text in ('', ' ', 'a' * 321, 'A\x01B', 'password='+'x' * 32):
            with self.assertRaises(ValueError):
                self.memory(text)
        one, = self.memory('A' * 320)
        self.assertRaises(ValueError, self.call, 'deleteMemory', pid='personal', memoryId=one['id'])
        self.assertRaises(ValueError, self.call, 'saveMemory', pid='personal', memoryId=one['id'], text='B')
        for _ in range(4):
            self.memory('B' * 320)
        self.assertRaises(ValueError, self.memory, 'excedeu')
        self.memory('C' * 320, memoryId=one['id'])
        self.memory('agora para todos', True, memoryId=one['id'])
        self.assertEqual(self.call('memories', pid='personal')[0]['text'], 'agora para todos')
        for _ in range(20):
            self.memory('e')
        self.assertRaises(ValueError, self.memory, 'outra')
