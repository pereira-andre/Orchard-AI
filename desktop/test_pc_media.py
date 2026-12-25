"""Fotografias, Tesseract, criação e galeria com dados sintéticos e sem rede."""
from base64 import b64decode, b64encode
from io import BytesIO
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

from PIL import Image, PngImagePlugin

import generation
import media_local
import ollama_local
import pc_media


def picture(fmt='PNG', **kwargs):
    data = BytesIO()
    Image.new('RGB', (110, 125), 'blue').save(data, format=fmt, **kwargs)
    return data.getvalue()


class Photos(unittest.TestCase):
    def test_formats_and_validation(self):
        for kind in ('png', 'jpe', 'webp', 'heic', 'gif', 'tif', 'bmp', 'ico', 'avif', 'icns'):
            with self.subTest(kind=kind):
                raw = picture(pc_media.FORMATS[kind])
                image = pc_media.decode(raw, kind)
                self.assertEqual(image.mode, 'RGB')
                self.assertLessEqual(max(image.size), pc_media.MAX_EDGE)
        self.assertRaises(ValueError, pc_media.decode, picture('JPEG'), 'bmp')
        with patch.object(pc_media, 'MAX_PIXELS', 1200):
            self.assertRaises(ValueError, pc_media.decode, picture(), 'png')

    def test_orientation_no_metadata_and_valid_grid(self):
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = 'Descricao sensivel'
        image = pc_media.decode(picture('JPEG', exif=exif), 'jpeg')
        self.assertEqual(image.size, (125, 110))
        result = pc_media.attach('Foto.jpeg', image, '')
        preview, compressed, w, h = result['picture']
        self.assertFalse(Image.open(BytesIO(preview)).getexif())
        self.assertFalse(Image.open(BytesIO(b64decode(result['thumb']))).getexif())
        self.assertEqual((w % 32, h % 32), (0, 0))
        self.assertEqual(len(zlib.decompress(compressed)), w * h * 3)
        self.assertNotIn('picture', media_local.public(result))

    def test_transparency(self):
        data = BytesIO()
        Image.new('RGBA', (2, 1), (10, 10, 10, 0)).save(data, format='PNG')
        self.assertEqual(pc_media.decode(data.getvalue(), 'png').getpixel((0, 0)), (255, 255, 255))

    def test_ocr_language_selection_and_input(self):
        program = Path('tesseract')
        with patch.object(pc_media, '_tesseract', return_value=program):
            for installed, expected in [('por\neng', 'por+eng'), ('eng', 'eng'), ('osd\npor', 'por')]:
                with patch.object(subprocess, 'run', side_effect=[
                    SimpleNamespace(stdout=installed.encode()), SimpleNamespace(stdout=b'ORCHARD\n')
                ]) as run:
                    self.assertEqual(pc_media.ocr(Image.new('RGB', (10, 10))), 'ORCHARD')
                    call = run.call_args
                    self.assertEqual(call.args[0], [str(program), 'stdin', 'stdout', '-l', expected])
                    self.assertTrue(call.kwargs['input'].startswith(b'\x89PNG'))
                    self.assertFalse(call.kwargs.get('shell'))
                    self.assertFalse(Path(call.kwargs['cwd']).exists())
            for error in [OSError('private'), subprocess.TimeoutExpired('private', 5)]:
                with patch.object(subprocess, 'run', side_effect=error):
                    with self.assertRaises(pc_media.OCRError) as context:
                        pc_media.ocr(Image.new('RGB', (10, 10)))
                    self.assertNotIn('private', str(context.exception))


class Generator(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.cli = self.base / 'Art' / ('sd-cli' + pc_media._EXE)
        self.cli.parent.mkdir()
        self.cli.write_bytes(b'fake')
        self.cli.chmod(0o700)
        self.model = self.cli.parent / 'model.safetensors'
        self.model.write_bytes(b'fake')
        for obj, key in [(pc_media, '_BASE'), (media_local, 'generate'), (media_local, 'for_turn')]:
            self.addCleanup(setattr, obj, key, getattr(obj, key))
        pc_media.install(self.base)
        self.request = dict(text='Aldeia à noite', style='Fotografia', shape='landscape')
        self.stop = threading.Event()

    def test_fixed_locations_and_missing_model(self):
        self.assertTrue(pc_media.support()['available'])
        self.assertIs(media_local.generate, pc_media.generate)
        self.assertIs(media_local.for_turn, pc_media.for_turn)
        self.model.unlink()
        self.assertFalse(pc_media.support()['available'])
        self.assertRaises(ValueError, pc_media.generate, self.request, self.stop)
        if os.name == 'posix':
            self.model.symlink_to(self.cli)
            self.assertFalse(pc_media.support()['available'])

    def test_reject_unsafe_prompt_before_launch(self):
        with patch.object(pc_media, '_run', side_effect=AssertionError):
            for fields in (dict(text=''), dict(text='a' * 1201), dict(text='<lora:a:1>'),
                           dict(text='a\u202eb'), dict(text='password=' + 'x' * 15),
                           dict(style='invalid'), dict(shape=[])):
                self.assertRaises(ValueError, pc_media.generate, {**self.request, **fields}, self.stop)
            self.stop.set()
            self.assertRaises(InterruptedError, pc_media.generate, self.request, self.stop)

    def test_isolated_translation_and_generation(self):
        def translate(model, request, emit, stop):
            self.assertEqual(model, 'modelo:local')
            self.assertEqual(list(request), ['messages'])
            self.assertEqual(len(request['messages']), 2)
            self.assertEqual(request['messages'][1]['content'], self.request['text'])
            emit(dict(type='delta', text='Village at night'))

        def create(args, work, cancel):
            self.assertEqual(args[:3], [self.cli, '-m', self.model])
            self.assertNotIn('Village at night', str(args))
            self.assertNotIn(self.request['text'], str(args))
            description = work / args[args.index('--prompt-file') + 1]
            self.assertIn('Village at night', description.read_text(encoding='utf-8'))
            self.assertIn('photograph', description.read_text(encoding='utf-8'))
            metadata = PngImagePlugin.PngInfo()
            metadata.add_text('parameters', 'Do not keep prompts or device details')
            size = tuple(int(args[args.index(flag) + 1]) for flag in ('--width', '--height'))
            Image.new('RGB', size, 'blue').save(work / args[args.index('-o') + 1], pnginfo=metadata)

        with patch.object(ollama_local, 'stream', side_effect=translate), patch.object(pc_media, '_run', side_effect=create) as run:
            art = pc_media.generate(dict(self.request, translate=True, model='modelo:local'), self.stop)
        self.assertFalse(run.call_args.args[1].exists())
        self.assertEqual((art['width'], art['height']), (640, 448))
        with Image.open(BytesIO(b64decode(art['image']))) as full:
            self.assertEqual(full.size, (640, 448))
            self.assertNotIn('parameters', full.info)
        with Image.open(BytesIO(b64decode(art['thumb']))) as thumb:
            self.assertLessEqual(max(thumb.size), 180)
            self.assertEqual(thumb.format, 'JPEG')

    def test_bad_output(self):
        path = self.base / 'imagem.png'
        for data in (b'invalid', picture('PNG'), picture('JPEG')):
            path.write_bytes(data)
            self.assertRaises(ValueError, pc_media._result, path, (512, 512))

    def test_cancellation_stops_process(self):
        with patch.object(subprocess, 'Popen') as launch:
            proc = launch.return_value.__enter__.return_value
            proc.poll.return_value = None
            with patch.object(self.stop, 'wait', return_value=True):
                self.assertRaises(InterruptedError, pc_media._run, [self.cli], self.base, self.stop)
            proc.kill.assert_called_once()
            self.assertFalse(launch.call_args.kwargs.get('shell'))
            self.assertEqual(launch.call_args.kwargs['stdin'], subprocess.DEVNULL)


class Gallery(unittest.TestCase):
    def test_gallery_and_ollama_context(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE chats(id TEXT PRIMARY KEY, pid, title, updated);
            CREATE TABLE turns(id TEXT PRIMARY KEY, cid, role, text, meta);
            CREATE TABLE docs(id TEXT PRIMARY KEY, mid);
            INSERT INTO chats VALUES('c','p','Título',1);
            INSERT INTO turns VALUES('a','c','user','Foto','{}');
            INSERT INTO docs VALUES('doc','a');
        """ + media_local.SCHEMA + generation.SCHEMA)
        def get(table, key):
            if table == 'turns':
                return db.execute('SELECT * FROM turns WHERE id=?', (key,)).fetchone()
            return dict(pid='p', cid='c')

        app = SimpleNamespace(db=db, active=None, get=get, snapshot=lambda: {}, turns=lambda cid: [])
        photo = pc_media.attach('foto.jpg', Image.new('RGB', (300, 240)), '')
        db.execute('INSERT INTO pictures VALUES(?,?,?,?,?)', ('doc', *photo['picture']))
        self.assertEqual(pc_media.for_turn(db, 'c'), [media_local.view(db, 'doc')])
        self.assertFalse(pc_media.for_turn(db, 'other'))
        image = b64encode(picture()).decode('ascii')
        generation.action(app, dict(action='addArt', prompt='Pomar', style='Natural', width=110, height=125,
                                    pid='p', cid='c', image=image, thumb=photo['thumb']))
        self.assertEqual(pc_media.for_turn(db, 'c'), [image])
        gallery = generation.action(app, dict(action='gallery'))
        self.assertEqual(len(gallery), 1)
        self.assertEqual(gallery[0]['prompt'], 'Pomar')
        art_id = gallery[0]['id']
        self.assertEqual(generation.action(app, dict(action='art', artId=art_id))['image'], image)
        generation.action(app, dict(action='deleteArt', artId=art_id))
        self.assertEqual(generation.action(app, dict(action='gallery')), [])
        self.assertEqual(pc_media.for_turn(db, 'c'), [])


if __name__ == '__main__':
    unittest.main()
