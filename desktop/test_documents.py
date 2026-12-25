"""Uploads sintéticos. Nenhum documento, processo ou acesso à rede externo."""
from base64 import b64encode
from io import BytesIO
import sqlite3
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.constants import UserAccessPermissions
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

import bookshelf
import citations
import documents
import files
import pc_media

SYNTHETIC_SECRET = 'password=' + 'x' * 15


def upload(name, raw=b'Exemplo', **extra):
    return dict(name=name, data=b64encode(raw).decode('ascii'), **extra)


def archive(path, xml):
    buf = BytesIO()
    with ZipFile(buf, 'w') as doc:
        doc.writestr(path, xml)
    return buf.getvalue()


def pdf(*lines, restricted=False):
    writer = PdfWriter()
    for line in lines:
        page = writer.add_blank_page(220, 210)
        if not line:
            continue
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                                 NameObject('/Subtype'): NameObject('/Type1'),
                                 NameObject('/BaseFont'): NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({
            NameObject('/Font'): DictionaryObject({NameObject('/F1'): font})})
        stream = DecodedStreamObject()
        stream.set_data(f'BT /F1 14 Tf 50 100 Td ({line}) Tj ET'.encode('ascii'))
        page.replace_contents(stream)
    if restricted:
        writer.encrypt('', owner_password='teste', permissions_flag=UserAccessPermissions.PRINT)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


class DesktopDocuments(unittest.TestCase):
    def test_text_uploads(self):
        for name in ('Notas.md', 'dados.CSV', 'LEMBRETE.TXT', 'codigo.py', 'README'):
            with self.subTest(name=name):
                doc = upload(name, 'Olá\r\nLisboa'.encode(), id='3', action='attach')
                result = documents.extract(doc, library=False)
                self.assertEqual(result, dict(name=name, content='Olá\nLisboa', chars=10))
                doc.update(pid='p', action='shelfImport')
                self.assertEqual(documents.extract(doc, library=True),
                                 citations.Import('p', name, [dict(page=0, text=result['content'], ocr=False)]))

    def test_office(self):
        with patch.object(files, '_convert', side_effect=AssertionError):
            for name, path, body in (
                ('A.docx', 'word/document.xml', '<doc><p><t>Lisboa</t></p></doc>'),
                ('A.xlsx', 'xl/worksheets/sheet1.xml', '<s><row><c r="A1"><v>Lisboa</v></c></row></s>'),
                ('A.pptx', 'ppt/slides/slide1.xml', '<s><p><t>Lisboa</t></p></s>'),
                ('A.odt', 'content.xml', '<body><p>Lisboa</p></body>'),
            ):
                with self.subTest(name=name):
                    doc = upload(name, archive(path, body))
                    self.assertIn('Lisboa', documents.extract(doc, library=False)['content'])

    def test_physical_pdf_page_numbers(self):
        doc = upload('Manual.pdf', pdf('Inicio', '', 'A garantia termina em 2029.'), pid='p')
        with patch.object(files, '_convert', side_effect=AssertionError):
            result = documents.extract(doc, library=True)
            self.assertEqual(result.pages, [dict(page=1, text='Inicio', ocr=False),
                                            dict(page=3, text='A garantia termina em 2029.', ocr=False)])
            attachment = documents.extract(doc, library=False)
            self.assertEqual(attachment['content'], '[Página 1]\nInicio\n\n[Página 3]\nA garantia termina em 2029.')
            self.assertEqual(attachment['chars'], len(attachment['content']))

    def test_library_import_to_search(self):
        doc = upload('Manual.pdf', pdf('Inicio', '', 'A garantia termina em 2029.'), pid='p')
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("CREATE TABLE projects(id TEXT PRIMARY KEY);"
                         "INSERT INTO projects VALUES('p'),('q');" + bookshelf.SCHEMA)
        with db:
            bookshelf.add(db, *documents.extract(doc, library=True))
        hits = bookshelf.retrieve(db, 'p', 'Quando termina a garantia?')
        self.assertEqual([(h['name'], h['page']) for h in hits], [('Manual.pdf', 3)])
        self.assertFalse(bookshelf.retrieve(db, 'q', 'garantia'))

    def test_text_formats_and_notebook(self):
        sample = b'{"cells":[{"cell_type":"code","source":"x=123","outputs":["ignorar"]}]}'
        notebook = documents.extract(upload('Notas.ipynb', sample), library=False)
        self.assertEqual(notebook['content'].strip(), '[code]\nx=123')
        mail = b'Subject: Reuniao\nContent-Type: text/html\n\n<p>Quinta</p><script>ignorar()</script>'
        message = documents.extract(upload('Agenda.eml', mail), library=False)
        self.assertIn('Quinta', message['content'])
        self.assertNotIn('ignorar', message['content'])

    def test_pdf_restrictions_and_limits(self):
        for raw, message in ((pdf('reservado', restricted=True), 'cópia'), (pdf(''), 'OCR'),
                             (b'invalid', 'PDF'), (pdf(*([''] * 601)), '600')):
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    documents.extract(upload('Manual.pdf', raw, pid='p'), library=True)
        with patch.object(files, 'MAX_TEXT', 8):
            doc = upload('Manual.pdf', pdf('12345', '67890'), pid='p')
            self.assertRaisesRegex(ValueError, '600 000', documents.extract, doc, library=True)
            short = upload('Manual.pdf', pdf('12'), pid='p')
            self.assertEqual(len(documents.extract(short, library=True).pages), 1)
            self.assertRaisesRegex(ValueError, '600 000', documents.extract, short, library=False)

    def test_metadata_validation_before_decoding(self):
        bad = ('../abc.txt', 'x/y.md', r'C:\abc.txt', '.nota.txt', 'credenciais.txt', 'x\u202etxt.md',
               'a' * 255 + '.txt', None, '', 1, 'sub\n.txt', 'a.rtf', 'imagem.png', 'dados.zip')
        docs = [upload(name, pid='p') for name in bad]
        docs.extend([upload('a.md', pid='p', path='p'), upload('a.md', pid='p', nativePages=[]),
                     upload('a.md', pid='p', nativeText='a'), upload('a.md'), upload('a.md', pid=1)])
        with patch.object(documents.base64, 'b64decode', side_effect=AssertionError):
            for doc in docs:
                with self.subTest(doc=doc):
                    self.assertRaises(ValueError, documents.extract, doc, library=True)

    def test_payload_validation(self):
        for data in (None, '', '%00%', 'Zm9v\n', 'éÀÀé', 123, []):
            self.assertRaises(ValueError, documents.extract, dict(name='a.txt', data=data), library=False)
        with patch.object(files, 'MAX_INPUT', 2):
            self.assertRaisesRegex(ValueError, '20 MiB', documents.extract, upload('a.md', b'abc'), library=False)
            with patch.object(documents.base64, 'b64decode', side_effect=AssertionError):
                self.assertRaisesRegex(ValueError, '20 MiB', documents.extract, upload('a.md'), library=False)

    def test_unsafe_content_blocked(self):
        secret = 'pass' + 'word=' + 'x' * 15
        docs = [upload('a.txt', b'\x00', pid='p'), upload('a.md', '\u202eab'.encode(), pid='p'),
                upload('a.txt', secret.encode(), pid='p'), upload('a.pdf', pdf(secret), pid='p')]
        for doc in docs:
            for library in (False, True):
                self.assertRaises(ValueError, documents.extract, doc, library=library)


def mixed_pdf(scans=1):
    image = BytesIO()
    Image.new('RGB', (110, 125), 'blue').save(image, format='PDF')
    writer = PdfWriter()
    writer.append(PdfReader(BytesIO(pdf('Inicio', ''))))
    page = PdfReader(BytesIO(image.getvalue())).pages[0]
    for _ in range(scans):
        writer.add_page(page)
    writer.append(PdfReader(BytesIO(pdf('Fim'))))
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


class DesktopMediaDocuments(unittest.TestCase):
    def test_rtf_text_unicode_and_formatting(self):
        raw = br"{\rtf1\ansi Ol\'e1\par {\b Lisboa!}\u-10179?\u-8704?}"
        doc = upload('Texto.RTF', raw, pid='p')
        with patch.object(files, '_convert', side_effect=AssertionError):
            for result in (documents.rtf_text(raw),
                           documents.extract(doc, library=False)['content'],
                           documents.extract(doc, library=True).pages[0]['text']):
                self.assertEqual(result, 'Olá\nLisboa!😀')

    def test_rtf_rejects_malformed_and_unsafe(self):
        for raw in (br'{\rtf1', br'{\rtf1}', br'{\rtf1\ansi \u8238?}',
                    br'{\rtf1\ansi ' + SYNTHETIC_SECRET.encode() + b'}'):
            with self.subTest(raw=raw):
                self.assertRaises(ValueError, documents.extract, upload('Teste.rtf', raw), library=False)

    def test_mixed_pdf_physical_numbers_and_page_raster(self):
        doc = upload('Capitulo.pdf', mixed_pdf(), pid='p')
        with patch.object(pc_media, 'ocr', return_value='ORCHARD [Página 21]') as ocr:
            imported = documents.extract(doc, library=True)
            self.assertEqual(imported.pages, [
                dict(page=1, text='Inicio', ocr=False), dict(page=3, text='ORCHARD [Página 21]', ocr=True),
                dict(page=4, text='Fim', ocr=False)])
            ocr.assert_called_once()
            self.assertLessEqual(max(ocr.call_args.args[0].size), 2001)
            attachment = documents.extract(doc, library=False)
            self.assertTrue(attachment['ocr'])
            self.assertEqual(attachment['content'], '[Página 1]\nInicio\n\n[Página 3]\nORCHARD [Página 21]\n\n[Página 4]\nFim')
            self.assertEqual(documents.pdf_text(mixed_pdf()), attachment['content'])

    def test_scans_require_ocr_and_enforce_text_safety(self):
        doc = upload('Manual.pdf', mixed_pdf(), pid='p')
        with patch.object(pc_media, '_tesseract', return_value=None):
            self.assertRaisesRegex(ValueError, 'Tesseract', documents.extract, doc, library=True)
        for text in ('\u202e', SYNTHETIC_SECRET, 'X' * (files.MAX_TEXT + 1)):
            with patch.object(pc_media, 'ocr', return_value=text):
                self.assertRaises(ValueError, documents.extract, doc, library=True)
                self.assertRaises(ValueError, documents.extract, doc, library=False)
        with patch.object(pc_media, 'ocr', side_effect=AssertionError):
            self.assertRaisesRegex(ValueError, '32 páginas', documents.pdf_text, mixed_pdf(33))

    def test_ocr_image_only_text_on_shelf(self):
        data = BytesIO()
        Image.new('RGBA', (80, 90), 'green').save(data, format='PNG')
        doc = upload('Exemplo.PNG', data.getvalue(), pid='p')
        with patch.object(pc_media, 'ocr', return_value='Texto no cartaz'):
            self.assertEqual(documents.extract(doc, library=True),
                             citations.Import('p', 'Exemplo.PNG', [dict(page=0, text='Texto no cartaz', ocr=True)]))
            attachment = documents.extract(doc, library=False)
            self.assertTrue(attachment['ocr'])
            self.assertIn('Texto no cartaz', attachment['content'])
            self.assertIn('thumb', attachment)
            self.assertIn('picture', attachment)
        with patch.object(pc_media, '_tesseract', return_value=None):
            self.assertRaisesRegex(ValueError, 'Tesseract', documents.extract, doc, library=True)
            attachment = documents.extract(doc, library=False)
            self.assertFalse(attachment['ocr'])
            self.assertIn('picture', attachment)
        with patch.object(pc_media, 'ocr', return_value=SYNTHETIC_SECRET):
            for library in (False, True):
                self.assertRaisesRegex(ValueError, 'credenciais', documents.extract, doc, library=library)

    def test_unsupported_image_data_or_client_fields(self):
        for doc in (upload('Exemplo.png', b'\x89PNG\r\n\x1a\n'),
                    upload('Exemplo.jpg', b'\xff\xd8\xff'),
                    upload('Exemplo.png', b'wrong', nativeText='fake'),
                    upload('Exemplo.heic', b'wrong', rgbWidth=32)):
            self.assertRaises(ValueError, documents.extract, doc, library=False)


if __name__ == '__main__':
    unittest.main()
