"""Verificações dos documentos, do destino e da pesquisa por projeto."""
import base64
import io
from pathlib import Path
import posixpath
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from xml.etree import ElementTree as XML
from zipfile import ZipFile

import orchard_docs as docs
import orchard_hub as hub


class Documents(unittest.TestCase):
    def test_office(self):
        for fmt,part in [('docx','word/document.xml'),('pptx','ppt/slides/slide1.xml'),
                         ('xlsx','xl/worksheets/sheet1.xml')]:
            with self.subTest(fmt=fmt), ZipFile(io.BytesIO(docs.export(fmt,'# A & B\nC < D'))) as f:
                self.assertIsNone(f.testzip())
                self.assertIn('[Content_Types].xml',f.namelist())
                self.assertIn('A & B',''.join(XML.fromstring(f.read(part)).itertext()))
                for name in f.namelist():
                    node=XML.fromstring(f.read(name))
                    if name.endswith('.rels'):
                        for link in node:
                            self.assertNotEqual(link.get('TargetMode'),'External')
                            folder=posixpath.dirname(posixpath.dirname(name))
                            self.assertIn(posixpath.normpath(posixpath.join(folder,link.get('Target'))),f.namelist())

    def test_values(self):
        text='Registo;Valor\n=1+2;2,25\n007;-23'
        with ZipFile(io.BytesIO(docs.export('xlsx',text))) as f:
            table=XML.fromstring(f.read('xl/worksheets/sheet1.xml'))
            self.assertFalse(table.findall('.//{*}f'))
            self.assertEqual(['Registo','Valor','=1+2','2.25','007','-23'],list(table.itertext()))
        self.assertIn("'=1+2;",docs.export('csv',text).decode('utf-8-sig'))
        self.assertEqual([['A','B'],['x','y']],docs.cells('| A | B |\n|---|---|\n|x|y|'))

    def test_pdf(self):
        output=docs.export('pdf','Revisão 1 €\n'*51)
        self.assertTrue(output.startswith(b'%PDF-1.4'))
        self.assertIn(b'/Count 2',output)
        self.assertIn('Revisão 1 €'.encode('cp1252').hex().encode(),output)
        pos=int(output.split(b'startxref\n')[1].splitlines()[0])
        self.assertTrue(output[pos:].startswith(b'xref\n'))
        with self.assertRaises(ValueError):docs.export('pdf','🍏')

    def test_limits(self):
        for fmt,text in [('xlsx',';'.join(['1']*129)),('docx','a\0b'),('txt',' '),
                         ('pdf','x'*120001),('exe','abc')]:
            with self.assertRaises(ValueError):docs.export(fmt,text)


class Review(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory=sqlite3.Row
        db.executescript('''PRAGMA foreign_keys=ON;
            CREATE TABLE projects(id TEXT PRIMARY KEY);
            INSERT INTO projects VALUES('p'),('q');
            CREATE TABLE chats(id,pid,title);
            CREATE TABLE turns(id,cid);
            CREATE TABLE docs(mid,name,content);
            INSERT INTO chats VALUES('1','p','Um'),('2','q','Dois');
            INSERT INTO turns VALUES('a','1'),('b','2');
            INSERT INTO docs VALUES('a','A.txt','Maçã verde'),('b','B.txt','Maçã vermelha');
            '''+hub.SCHEMA)
        self.app=SimpleNamespace(db=db,get=lambda *_:dict(folder=str(self.home)))
        self.options=dict(action='hubReview',pid='p',name='Notas.md',format='md',text='Revisão')

    def review(self,**kwargs):
        return hub.action(self.app,{**self.options,**kwargs})['token']

    def apply(self,token,**kwargs):
        return hub.action(self.app,dict(action='hubApply',pid='p',token=token,confirmed=True)|kwargs)

    def test_search(self):
        result=hub.action(self.app,dict(action='hubSearch',pid='p',term='MAÇÃ'))
        self.assertEqual([x['name'] for x in result],['A.txt'])

    def test_picker(self):
        for name in ['../Nota.md','a/b.md','nota.py','/tmp/nota.md']:
            with self.assertRaises(ValueError):self.review(choose=True,name=name)
        with self.assertRaises(ValueError):self.apply(self.review(choose=True),pid='q')
        with self.assertRaises(ValueError):self.apply(self.review(choose=True),confirmed=False)
        token=self.review(choose=True)
        self.assertEqual(base64.b64decode(self.apply(token)['bytes']).decode(),'Revisão')
        self.assertFalse(list(self.home.iterdir()))
        with self.assertRaises(ValueError):self.apply(token)

    def test_no_overwrite(self):
        token=self.review()
        target=self.home/'Notas.md'
        self.assertFalse(target.exists())
        target.write_text('Original')
        with self.assertRaises(ValueError):self.apply(token)
        self.assertEqual(target.read_text(),'Original')
        with self.assertRaises(ValueError):self.review()
