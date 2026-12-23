"""Corpus sintético, sem dependências de rede, modelos ou pastas do utilizador."""
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bookshelf as books
import files
import vault


def page(text, n=0, ocr=False):
    return dict(text=text,page=n,ocr=ocr)


class Shelf(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.db = vault.connect(self.root)
        self.addCleanup(lambda: self.db.close())
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys=ON;
            PRAGMA trusted_schema=OFF;
            CREATE TABLE projects(id TEXT PRIMARY KEY);
            INSERT INTO projects VALUES('casa'),('trabalho');
        """ + books.SCHEMA)

    def call(self,op,pid='casa',**kw):
        with self.db:
            return books.action(self.db,dict(action='shelf'+op,pid=pid,**kw))

    def add(self,name,text,pid='casa'):
        pages = [page(text)] if isinstance(text,str) else text
        with self.db:
            return books.add(self.db,pid,name,pages)

    def sources(self,query,pid='casa',book=None):
        return books.retrieve(self.db,pid,query,book)

    def test_existing_database_reopen_and_cascade(self):
        item = self.add('Agenda.md','Resolver a questão do autocarro.')
        self.db.close()
        self.db = vault.connect(self.root)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(books.SCHEMA)
        self.assertEqual(self.call('List')['items'],[item])
        self.assertEqual(self.sources('Questão do autocarro')[0]['book'],item['id'])
        with self.db:
            self.db.execute("DELETE FROM projects WHERE id='casa'")
        for table in ('shelf_books','shelf_parts'):
            self.assertEqual(self.db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0],0)
        self.assertEqual(self.db.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_real_pages_not_user_supplied_labels(self):
        text = '[Página 99]\nA máquina de lavar loiça tem garantia até setembro de 2027.'
        row = self.add('Manual.pdf', [page('Índice',1),page(' ',3),page(text,8,True)])
        self.assertEqual((row['parts'],row['pages'],row['ocr']),(2,2,True))
        result = self.sources('Quando termina a garantia da maquina de lavar?')
        self.assertEqual(result,[dict(book=row['id'],name=row['name'],part=2,
                                   parts=2,page=8,ocr=True,text=text)])
        self.assertEqual(self.call('Read',book=row['id'],part=2),result[0])
        self.assertEqual(self.call('Search',query='LOICA'),result)
        self.assertEqual(self.sources('Resume a pág. 8',book=row['id']),result)
        self.assertFalse(self.sources('O que diz a página 99?',book=row['id']))
        self.assertFalse(self.call('Read',book=row['id'],part=1)['ocr'])
        textfile = self.add('Nota.txt','[Página 7]\nLâmpadas na garagem')
        self.assertEqual(self.call('Read',book=textfile['id'],part=1)['page'],0)

    def test_compare_documents_plurals_and_numbers(self):
        bills = [self.add('Fatura de '+month+'.csv','Consumo de eletricidade '+energy+' kWh')
                 for month,energy in [('junho','3241'),('julho','2839')]]
        self.add('Receitas.txt','Para fazer pão, ligar o forno.')
        expected = {b['id'] for b in bills}
        for query in ('Compara as faturas','Quanto gastei em eletricidade?'):
            self.assertEqual({r['book'] for r in self.sources(query)},expected)
        self.assertEqual(self.sources('2839')[0]['name'],'Fatura de julho.csv')
        self.assertFalse(self.sources('283'))
        self.assertFalse(self.sources('Olá, podes ajudar?'))
        self.assertFalse(self.sources('Rubis e esmeraldas'))
        self.assertFalse(self.call('Search',query=''))
        self.assertEqual(self.call('Search',query='fatura de JUlhO.csv')[0]['book'],bills[1]['id'])

    def test_manual_search_keeps_common_words(self):
        item=self.add('Pomar.txt','Biblioteca municipal no projeto. A fonte de energia.')
        for word in ('biblioteca','projeto','fonte'):
            self.assertEqual(self.call('Search',query=word)[0]['book'],item['id'])
            self.assertEqual(self.sources(word),[])

    def test_phrase_and_specificity(self):
        right = self.add('Correspondência.md','O prémio anual é de 250 euros.')
        self.add('Reunião.txt','O prémio, se aprovado, será comunicado no encontro anual.')
        self.add('Lembretes.txt','Reunião anual de condomínio.')
        self.assertEqual(self.call('Search',query='premio anual')[0]['book'],right['id'])
        self.assertEqual(self.sources('premio anual')[0]['book'],right['id'])

    def test_large_book_and_multiple_sources(self):
        parts = [page(f'Despesas permanentes. Linha {i}. '+'conteúdo '*220,i) for i in range(1,76)]
        parts[-1]['text'] += " A apólice cobre incêndios rurais."
        original = self.add('Condições.pdf',parts)
        other = self.add('Orçamento.md','Despesas permanentes do pomar')
        query = self.sources('Quais as despesas permanentes?')
        self.assertEqual({r['book'] for r in query[:2]},{original['id'], other['id']})
        self.assertLessEqual(len(query),4)
        self.assertLessEqual(sum(len(r['text']) for r in query),4200)
        found = self.sources('apolice')
        self.assertEqual(found[0]['page'],75)
        self.assertIn('incêndios',found[0]['text'])
        self.assertEqual(len(self.call('Search',query='conteudo')),30)
        sample = self.sources('Resume o documento',book=original['id'])
        self.assertEqual(sample[0]['page'],1)
        self.assertEqual(sample[-1]['page'],75)
        self.assertEqual(len(sample),4)
        self.assertEqual(self.sources('Dá uma visão global',book=original['id']),sample)
        self.assertEqual({r['book'] for r in sample},{original['id']})

    def test_project_boundary_and_toggle(self):
        item = self.add('Recibo.txt','Chapéus amarelos')
        bid = item['id']
        self.assertEqual(books.counts(self.db),{'casa':1})
        self.assertFalse(self.sources('Chapéus',pid='trabalho'))
        self.assertRaises(ValueError,self.sources,'Chapéus','trabalho',bid)
        for op,kw in [('Read',dict(part=1)),('Toggle',dict(enabled=False)),('Delete',{})]:
            with self.subTest(op=op):
                self.assertRaises(ValueError,self.call,op,pid='trabalho',book=bid,**kw)
        self.assertFalse(self.call('Toggle',book=bid,enabled=False)['items'][0]['enabled'])
        self.assertEqual(books.counts(self.db)['casa'],0)
        self.assertFalse(self.sources('Chapéus'))
        self.assertRaises(ValueError,self.sources,'Chapéus','casa',bid)
        self.assertEqual(self.call('Search',query='chapeus')[0]['book'],bid)
        self.assertFalse(self.call('List')['items'][0]['enabled'])
        self.assertEqual(self.call('Delete',book=bid)['items'],[])
        self.assertRaises(ValueError,self.call,'Read',book=bid,part=1)
        self.assertFalse(self.call('Search',query='chapeus'))

    def test_duplicates_and_limits(self):
        self.add('Agenda.txt','Férias')
        self.assertRaises(ValueError,self.add,'Outro.txt','Fe\u0301rias')
        self.assertRaises(ValueError,self.add,'AGENDA.TXT','Outra coisa')
        self.assertNotEqual(self.add('Agenda.txt','Férias','trabalho')['id'],self.call('List')['items'][0]['id'])
        for key in ('MAX_CHARS','MAX_BOOKS','MAX_INDEX','MAX_PARTS'):
            with self.subTest(key=key),patch.object(books,key,1):
                self.assertRaises(ValueError,self.add,'ensaio.txt','x'*1900)
        self.assertEqual(len(self.call('List')['items']),1)
        self.assertRaises(ValueError,self.add,'grande.txt','a'*(files.MAX_TEXT+1))

    def test_validation(self):
        self.assertRaises(ValueError,self.add,'x.txt','abc','desconhecido')
        secret = 'pass'+'word='+'a'*15
        for name,value in [('x.pdf',[page('abc',2),page('xyz',1)]),
                           ('x.pdf',[page('abc',True)]),('x.pdf',[page('abc',601)]),
                           ('x.pdf',[page('abc',1,1)]),('x.pdf',[page('',1)]),
                           ('x.pdf',[page('a',0),page('b',1)]),('x.pdf',[None]),
                           ('x.txt',[page('a',2)]),('x.jpg',[page('a',0,False)]),
                           ('x.txt',secret),('x.txt','\x00'),('x.txt','\u202etxt'),
                           ('.hidden','abc'),('../file.txt','aaa'),('nome.zip','aaa')]:
            with self.subTest(name=name):
                self.assertRaises(ValueError,self.add,name,value)
        self.assertFalse(self.call('List')['items'])
        item = self.add('Foto.jpg',[page('Texto de imagem',ocr=True)])
        for part in (0,-1,2,True,'1',9**80):
            self.assertRaises(ValueError,self.call,'Read',book=item['id'],part=part)
        self.assertRaises(ValueError,self.call,'Toggle',book=item['id'],enabled=1)
        self.assertRaises(ValueError,self.call,'Search',query='a'*251)
        self.assertRaises(ValueError,self.call,'Exec')
        self.assertEqual(self.call('List')['items'],[item])

    def test_index_integrity(self):
        self.add('Exemplo.txt','abc')
        with self.db:
            self.db.execute("UPDATE shelf_books SET terms=x'0001'")
        self.assertRaises(ValueError,self.sources,'abc')
        self.assertTrue(self.call('List')['items'])

    @unittest.skipUnless(vault.available(),'Sem suporte para o cofre')
    def test_encrypted_library(self):
        phrase = 'Exemplo de ensaio local'
        self.db = vault.enable(self.db,self.root,phrase)
        item = self.add('Pomar.txt','Variedade reineta')
        self.db.close()
        raw = (self.root/'Orchard.sqlite').read_bytes()
        self.assertNotIn(b'Pomar.txt',raw)
        self.assertNotIn(b'reineta',raw)
        self.assertEqual(len(list(self.root.iterdir())),1)
        self.db = vault.connect(self.root,phrase)
        self.db.row_factory = sqlite3.Row
        self.assertEqual(self.sources('reineta')[0]['book'],item['id'])
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
