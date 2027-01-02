"""Canvas side effects in the real service with a disposable project."""
import base64
import io
from pathlib import Path
import struct
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import zlib

import bookshelf
import mesa_delivery
import mesa_images
import mesa_run
import service
import test_mesa_run as harness
from test_mesa_run import TEXT, OUT, chain, node


def sample_png():
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag+data))
    header = struct.pack('>IIBBBBB', 64, 64, 8, 2, 0, 0, 0)
    data = zlib.compress((b'\0'+b'\xff\0\0'*64)*64)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', header)+chunk(b'IDAT', data)+chunk(b'IEND', b'')


ALERT = node('notify', 'notify', title='New status')
MEMORY = dict(id='m', type='memory', config=dict(op='remember', key='progress'))
DOC = node('d', 'document', format='pdf', name='Delivery')
WAIT = node('w', 'wait', mode='alert', seconds='45')


class Deliveries(unittest.TestCase):
    def setUp(self):
        self.runner = harness.MesaRun()
        self.addCleanup(self.runner.doCleanups)
        self.runner.setUp()
        self.app, self.call = self.runner.app, self.runner.call
        self.db = self.app.db

    def start(self, *nodes):
        graph = chain(*nodes)
        token = self.call('mesaReview', graph=graph)['token']
        return self.call('mesaRun', graph=graph, token=token)['job']

    def items(self):
        return self.call('mesaInboxList')['items']

    def test_documents_and_notifications_are_private_and_not_formulae(self):
        source = node('input', 'text', text='["Porto","=1+1"]')
        md = node('md', 'document', format='md', name='Plan.md')
        table = node('sheet', 'document', format='xlsx', name='Orders')
        with self.assertRaises(ValueError):
            self.call('mesaRun', graph=chain(source, DOC, OUT))
        self.start(source, DOC, md, table, ALERT, OUT)
        result = self.runner.complete()
        self.assertEqual(result['state'], 'done')
        self.assertEqual(result['deliveries'], 4)
        self.assertEqual(result['text'], source['config']['text'])
        self.assertFalse(self.call('mesaInboxList', pid='personal')['items'])
        self.assertEqual(mesa_delivery.unread(self.db), [dict(pid='teste', count=1)])
        entries = self.items()
        self.assertEqual([x['format'] for x in entries], ['alert','xlsx','md','pdf'])
        self.assertNotIn('Porto', str(entries))
        alert, xlsx, md, pdf = entries
        with self.assertRaises(ValueError):
            self.call('mesaInboxOpen', entry=pdf['id'], pid='personal')
        def read(row):
            data = self.call('mesaInboxOpen', entry=row['id'])
            if row['format'] != 'alert':
                self.assertEqual(data['message'], 'Porto\n=1+1')
            return base64.b64decode(data['bytes'], validate=True)
        self.assertFalse(read(alert))
        self.assertFalse(mesa_delivery.unread(self.db))
        with ZipFile(io.BytesIO(read(xlsx))) as book:
            cells = book.read('xl/worksheets/sheet1.xml')
            self.assertNotIn(b'<f>', cells)
            self.assertIn(b'=1+1', cells)
        self.assertTrue(read(pdf).startswith(b'%PDF-'))
        self.assertEqual(read(md).decode().strip(), 'Porto\n=1+1')
        preview = self.call('mesaInboxDelete', entry=md['id'])
        self.assertIn('Plan.md', preview['detail'])
        with self.assertRaises(ValueError):
            self.call('mesaInboxDelete', entry=pdf['id'], token=preview['token'])
        self.assertEqual(len(self.items()), 4)
        token = self.call('mesaInboxDelete', entry=pdf['id'])['token']
        self.call('mesaInboxDelete', entry=pdf['id'], token=token)
        self.assertEqual(len(self.items()), 3)
        with self.assertRaises(ValueError):
            self.call('mesaInboxOpen', entry=pdf['id'])

    def test_library_citations_use_active_project(self):
        with self.db:
            for pid, name in [('personal','orchard.pdf'),('teste','notes.pdf')]:
                bookshelf.add(self.db, pid, name, [dict(page=3, text='As framboesas são frutos silvestres.', ocr=False)])
        self.start(node('t','text', text='framboesas'), node('l','library',limit='1'), OUT)
        result = self.runner.complete()
        self.assertEqual(result['state'], 'done')
        self.assertIn('[1] notes.pdf', result['text'])
        self.assertIn(' 3\n', result['text'])
        self.assertIn('silvestres', result['text'])
        self.assertNotIn('orchard.pdf', result['text'])

    def test_commit_failure_rolls_back_both_outputs_and_memory(self):
        self.start(TEXT, MEMORY, ALERT, OUT)
        with self.db:
            self.db.execute("""CREATE TRIGGER stop_write BEFORE INSERT ON orchard_mesa_inbox
                             BEGIN SELECT RAISE(ABORT, 'internal DB error'); END""")
        result = self.runner.complete()
        self.assertEqual(result['state'], 'error')
        self.assertNotIn('internal DB error', result['error'])
        self.assertFalse(result['retry'])
        self.assertFalse(self.call('mesaDataList')['items'])
        self.assertFalse(self.items())

    def waiting(self):
        job = self.start(TEXT, MEMORY, ALERT, WAIT, OUT)
        for _ in range(8):
            if self.app.mesa_job.alert_until:
                return job
            self.runner.step()
        self.fail('Wait not reached')

    def test_only_new_same_project_alerts_release_wait(self):
        with self.db:
            for pid in ('personal', 'teste'):
                self.db.execute("INSERT INTO routines(rid,pid,config,revision,enabled,due) VALUES(?,?,'{}','r',0,0)",(pid,pid))
        def signal(rid):
            self.app.routine_event(dict(alert=dict(rid=rid, message='do not forward')))
        signal('teste')
        self.waiting()
        signal('personal')
        self.assertTrue(self.app.mesa_job.alert_until)
        self.assertFalse(self.items())
        signal('teste')
        signal('teste')
        result = self.runner.complete()
        self.assertEqual(result['state'], 'done')
        self.assertNotIn('do not forward', result['text'])
        self.assertEqual(len(self.call('mesaDataList')['items']), 1)
        self.assertEqual(len(self.items()), 1)
        self.assertTrue(self.app.inbox.empty())

    def test_timeout_and_stop_discard_staged_values(self):
        self.waiting()
        self.app.mesa_job.alert_until = 1
        mesa_run.tick(self.app, service.catalog)
        self.assertEqual(self.runner.events()[-1]['state'], 'error')
        job = self.waiting()
        self.call('mesaStop', job=job)
        self.assertEqual(self.runner.events()[-1]['state'], 'stopped')
        self.assertFalse(self.items())
        self.assertFalse(self.call('mesaDataList')['items'])

    def test_mark_all_includes_canvas_only_alerts(self):
        self.start(TEXT, ALERT, OUT)
        self.runner.complete()
        self.assertEqual(self.app.scheduler.summary()['unread'], 1)
        self.assertEqual(self.app.scheduler.summary()['canvas'], [dict(pid='teste',count=1)])
        self.call('routineReadAll')
        self.assertEqual(self.app.scheduler.summary()['unread'], 0)
        self.assertNotIn('canvas', self.app.scheduler.summary())
        self.assertFalse(self.items()[0]['unread'])

    def test_scheduled_commit(self):
        graph = chain(TEXT, MEMORY, DOC, ALERT, OUT)
        row = self.call('mesaSave', graph=graph, name='Delivery')['item']
        options = dict(circuit=row['id'], revision=row['revision'], minutes=60)
        token = self.call('mesaSchedule', **options)['token']
        self.call('mesaSchedule', **options, token=token)
        with self.db:
            self.db.execute('UPDATE orchard_circuits SET due=0')
        mesa_run.tick(self.app, service.catalog)
        self.assertEqual(self.runner.complete()['state'], 'scheduled')
        self.assertEqual(len(self.items()), 2)
        self.assertEqual(len(self.call('mesaDataList')['items']), 1)
        self.assertNotIn('Bom dia', str(self.runner.events()))

    def test_batch_and_project_limits(self):
        with patch.object(mesa_delivery,'MAX_BATCH',1):
            with self.assertRaises(ValueError):
                mesa_delivery.Outbox().add(DOC, 'abc')
        with self.db:
            for i in range(2):
                out = mesa_delivery.Outbox()
                for j in range(30):
                    out.add(ALERT, str(i)+'x'*1200)
                with self.assertRaises(ValueError):
                    out.add(ALERT, 'no room')
                out.commit(self.db, 'teste')
        entries = self.items()
        self.assertEqual(len(entries), 30)
        self.assertTrue(all(x['unread'] for x in entries))
        msg = self.call('mesaInboxOpen',entry=entries[-1]['id'])['message']
        self.assertEqual(msg, '1'+'x'*998+'…')

    def test_real_image_handling(self):
        with self.assertRaises(ValueError):
            mesa_images.prepare(b'broken file')
        pic = mesa_images.prepare(sample_png())
        self.assertGreater(pic['width'], 0)
        self.assertEqual(pic['width'], pic['height'])
        self.assertEqual(mesa_images.for_model(pic,'ollama:test',service.catalog),[pic['encoded']])
        with self.assertRaises(ValueError):
            mesa_images.for_model(pic,'local-b',service.catalog)
        (Path(self.runner.folder)/'bad.png').write_bytes(b'invalid')
        self.start(node('pic','image',path='bad.png'),OUT)
        self.assertEqual(self.runner.complete()['state'], 'error')
