"""Galeria SQLite com amostras de um píxel e sem gerador, rede ou modelos."""
from pathlib import Path
import base64
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import service


PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
JPEG = ('/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP////////////////////////////////////////////////////////'
        '//////////////////////////////2wBDAf////////////////////////////////////////////////////////'
        '//////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAf/xAAU'
        'EAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAP/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwE'
        'AAhEDEQA/AIAAD//Z')


class Gallery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.app = service.Orchard(self.root)
        self.addCleanup(lambda: self.app.db.close())
        self.pid = self.call('project', name='Desenhos', notes='', folder='')['prefs']['project']

    def call(self, action, **args):
        with self.app.db:
            return self.app.action(dict(action=action, **args))

    def create(self, **args):
        params = dict(pid=self.pid, cid=None, prompt='Um pomar', image=PNG, thumb=JPEG,
                      style='Pintura', width=1, height=1)
        return self.call('addArt', **(params | args))

    def test_create_open_and_delete(self):
        res = self.create()
        cid = res['cid']
        self.assertEqual(res['state']['chats'][0]['title'], 'Um pomar')
        user, assistant = res['turns']
        self.assertEqual(user['text'], 'Um pomar')
        self.assertTrue(assistant['meta']['written'])
        art = assistant['meta']['art']
        self.assertEqual(art['thumb'], JPEG)
        self.assertNotIn(PNG, str(res))
        self.assertNotIn(JPEG, str(res['state']))
        self.assertEqual(self.call('search', query='pomar')[0]['mid'], user['id'])
        self.app.db.close()
        self.app = service.Orchard(self.root)
        self.assertEqual(self.call('gallery'), [dict(art, prompt='Um pomar', pid=self.pid, cid=cid)])
        self.assertEqual(self.call('art', artId=art['id'])['image'], PNG)
        self.assertRaises(ValueError, self.call, 'deleteArt', artId=user['id'])
        self.assertEqual(self.call('turns', cid=cid), res['turns'])
        self.call('deleteArt', artId=art['id'])
        self.assertEqual(self.call('gallery'), [])
        self.assertRaises(ValueError, self.call, 'art', artId=art['id'])
        turns = self.call('turns', cid=cid)
        self.assertEqual(turns[0], user)
        self.assertTrue(turns[1]['meta']['artDeleted'])
        self.assertNotIn(JPEG, str(turns))
        self.assertNotIn('art', turns[1]['meta'])

    def test_paging_and_cascaded_delete(self):
        first = self.create()
        second = self.create(cid=first['cid'], prompt='Flores')
        third = self.create(prompt='Montanhas')
        self.assertEqual(len(second['turns']), 4)
        self.assertEqual([x['prompt'] for x in self.call('gallery', offset=1, limit=2)], ['Flores', 'Um pomar'])
        self.assertRaises(ValueError, self.call, 'gallery', limit=-2)
        self.assertRaises(ValueError, self.call, 'gallery', offset=True)
        self.assertRaises(ValueError, self.create, cid=third['cid'], pid='personal')
        self.call('delete', cid=first['cid'])
        self.assertEqual(len(self.call('gallery')), 1)
        self.assertEqual(self.app.rows('SELECT id FROM generated_art'), [{'id': third['turns'][-1]['id']}])
        self.call('deleteProject', pid=self.pid)
        self.assertEqual(self.app.rows('SELECT id FROM generated_art'), [])
        self.assertEqual(self.app.rows('SELECT id FROM turns'), [])

    def test_invalid_images_do_not_create_chat(self):
        for bad in (dict(image='?'), dict(image=JPEG), dict(image=PNG[:-9]),
                    dict(image=base64.b64encode(b'a'*88).decode()), dict(thumb=PNG),
                    dict(thumb='A'*131073), dict(prompt=' '), dict(style=None),
                    dict(width=True), dict(height=3), dict(height=7680)):
            with self.assertRaises(ValueError):
                self.create(**bad)
        self.assertEqual(self.call('init')['chats'], [])
        self.assertEqual(self.call('gallery'), [])
