"""Regras e histórico num projeto descartável, sem rede nem acesso ao Lixo."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import ZipFile

import files
import operations
import orchard_flows as flows
import orchard_hub as hub
import recycle
import service


class Rules(unittest.TestCase):
    def setUp(self):
        home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root=home/'Projeto'
        self.incoming=self.root/'Entrada'
        self.incoming.mkdir(parents=True)
        self.enterContext(patch.object(files,'BACKUPS',home/'Perfil'/'Backups'))
        self.trash=self.enterContext(patch.object(recycle,'apply_trash',side_effect=AssertionError))
        self.search=self.enterContext(patch.object(flows.websearch,'search',side_effect=AssertionError))
        self.enterContext(patch.object(flows.monitor,'fetch',side_effect=AssertionError))
        self.enterContext(patch.object(service,'catalog',SimpleNamespace(
            CATALOG={'tiny':dict(size=2**20,digest='abc')},installed=lambda key:True,available=lambda:['tiny'])))
        self.emit=self.enterContext(patch.object(service,'emit'))
        self.app=service.Orchard(home/'Perfil')
        self.addCleanup(self.app.db.close)
        self.addCleanup(self.app.scheduler.close)
        self.project(self.root)

    def call(self,op,**kwargs):
        with self.app.db:
            return self.app.action(dict(action=op,pid='personal',**kwargs))

    def project(self,path):
        self.call('project',name='Ensaio',folder=str(path),notes='')

    def review(self,kind='folder',**kwargs):
        config=dict(kind=kind,schedule='interval',minutes=30,format='notice',path='Entrada',onlyNew=True)
        return self.call('flowReview',**{**config,**kwargs})

    def approve(self,preview):
        return self.call('hubApply',token=preview['token'],confirmed=True)

    def create(self,*args,**kwargs):
        return self.approve(self.review(*args,**kwargs))['rid']

    def read(self):
        flows.tick(self.app)
        message=self.app.inbox.get(timeout=5)
        self.assertEqual(message[0],'flow')
        self.assertTrue(self.call('flowList')[0]['running'])
        return message[1:]

    def step(self,rid=None):
        if rid:self.call('flowRun',rid=rid,confirmed=True)
        flows.completed(self.app,*self.read())
        return self.call('flowList')[0]['history'][0]['report']

    def test_explicit_single_use_consent(self):
        self.assertRaises(ValueError,self.review,minutes=14)
        self.assertRaises(ValueError,self.review,path='../Outra')
        review=self.review('news',query='mares')
        self.assertIn('mares',review['detail'])
        self.assertRaises(ValueError,self.call,'hubApply',token=review['token'])
        self.assertRaises(ValueError,self.approve,review)
        review=self.review('news',query='mares')
        self.call('hubDiscard')
        self.assertRaises(ValueError,self.approve,review)
        with patch.object(hub.time,'monotonic',return_value=1):
            review=self.review()
        with patch.object(hub.time,'monotonic',return_value=182):
            self.assertRaises(ValueError,self.approve,review)
        self.assertFalse(self.call('flowList'))
        flows.tick(self.app)
        self.search.assert_not_called()
        review=self.review()
        self.approve(review)
        self.assertRaises(ValueError,self.approve,review)
        self.assertEqual(len(self.call('flowList')),1)

    def test_invoices_xlsx_and_archive(self):
        original=self.incoming/'marco.txt'
        original.write_text('Fatura de 21/03/2026\nTotal a pagar: 1.240,53 EUR\n',encoding='utf-8')
        (self.incoming/'abril.txt').write_text('Recibo 2026-04-04\nTotal: 7,00 €',encoding='utf-8')
        (self.incoming/'erro.txt').write_text('Fatura 31/02/2026',encoding='utf-8')
        preview=self.review('invoices',format='xlsx',organize=True)
        self.assertIn('XLSX',preview['detail'])
        self.assertIn('Faturas-',preview['detail'])
        self.assertEqual(list(self.root.iterdir()),[self.incoming])
        rid=self.approve(preview)['rid']
        report=self.step()
        self.assertIn('Faturas-2026-03/marco.txt',report)
        self.assertIn('erro.txt · Confirmar',report)
        archived=self.root/'Faturas-2026-03'/'marco.txt'
        self.assertEqual(archived.read_bytes(),original.read_bytes())
        self.assertTrue((self.root/'Faturas-2026-04'/'abril.txt').is_file())
        self.assertFalse((self.root/'Faturas-2026-02').exists())
        workbook,=self.root.glob('*.xlsx')
        with ZipFile(workbook) as z:
            sheet=ElementTree.fromstring(z.read('xl/worksheets/sheet1.xml'))
        rows=[[ ''.join(cell.itertext()) for cell in row] for row in sheet.findall('.//{*}row')]
        self.assertIn(['marco.txt','2026-03-21','1240.53'],rows)
        self.assertIsNone(sheet.find('.//{*}f'))
        self.assertIn('Sem novidades',self.step(rid))
        self.assertEqual(list(self.root.glob('*.xlsx')),[workbook])
        saved=archived.read_bytes()
        original.write_text('Fatura de 22/03/2026\nTotal: 10,00 EUR',encoding='utf-8')
        self.assertIn('Sem cópia',self.step(rid))
        self.assertEqual(archived.read_bytes(),saved)

    def test_document_filter_changed_and_read(self):
        item=self.incoming/'um.md'
        item.write_text('Tema azul',encoding='utf-8')
        (self.incoming/'dois.txt').write_text('Tema verde',encoding='utf-8')
        rid=self.create(condition='AZUL')
        report=self.step()
        self.assertIn('um.md · Novo',report)
        self.assertNotIn('dois.txt',report)
        self.assertTrue(self.call('flowList')[0]['history'][0]['unread'])
        self.call('flowRead',rid=rid,confirmed=True)
        self.assertFalse(self.call('flowList')[0]['history'][0]['unread'])
        self.assertIn('Sem novidades',self.step(rid))
        item.write_text('Tema azul e laranja',encoding='utf-8')
        self.assertIn('um.md · Alterado',self.step(rid))

    def test_windows_path_entries_are_read_without_following_links(self):
        from contextlib import nullcontext
        item=self.incoming/'Origem.txt'
        item.write_text('Teste local',encoding='utf-8')
        link=self.incoming/'Atalho.txt'
        link.symlink_to(item)
        directory=self.incoming/'Subpasta.txt'
        directory.mkdir()
        # The Windows adapter yields paths, unlike POSIX DirEntry objects.
        entries=[SimpleNamespace(name=p.name,stat=p.stat) for p in (item,link,directory)]
        self.create(condition='Teste local')
        with patch.object(flows.files.os,'scandir',return_value=nullcontext(entries)):
            report=self.step()
        self.assertIn('Origem.txt',report)
        self.assertNotIn('Atalho.txt',report)
        self.assertNotIn('Subpasta.txt',report)

    def test_unmodified_document_label(self):
        (self.incoming/'fixo.txt').write_text('Texto',encoding='utf-8')
        rid=self.create(onlyNew=False)
        self.step()
        self.assertIn('fixo.txt · Igual',self.step(rid))

    def test_duplicates_by_content(self):
        for name,value in [('a.txt','123'),('b.md','123'),('c.txt','124')]:
            (self.incoming/name).write_text(value,encoding='utf-8')
        rid=self.create('duplicates')
        report=self.step()
        self.assertIn('b.md · a.txt · 3 bytes',report)
        self.assertNotIn('c.txt',report)
        self.assertIn('Sem novidades',self.step(rid))
        (self.incoming/'c.txt').write_text('123',encoding='utf-8')
        self.assertIn('c.txt',self.step(rid))

    def test_search_changes_and_disappearance(self):
        one=dict(url='https://example.test/a',title='Mar',snippet='Ondas')
        two=dict(url='https://example.test/b',title='Lua',snippet='Fases')
        updated=dict(one,snippet='Ondas altas')
        self.search.side_effect=[[one,two],[updated,two],[updated],[updated]]
        rid=self.create('news',query='previsão')
        self.assertIn('Novo · '+one['url'],self.step())
        self.assertEqual(self.search.call_args.args[0]['query'],'previsão')
        self.assertIn('Alterado · '+one['url'],self.step(rid))
        self.assertIn('Saiu dos resultados · '+two['url'],self.step(rid))
        self.assertIn('Sem novidades',self.step(rid))

    def test_pause_after_three_failures(self):
        self.search.side_effect=ValueError('Indisponível')
        rid=self.create('news',query='previsão')
        for n in range(3):
            self.assertIn('Falha · Indisponível',self.step(rid if n else None))
            self.assertEqual(self.call('flowList')[0]['enabled'],n<2)
        self.assertRaises(ValueError,self.call,'flowRun',rid=rid,confirmed=True)
        flows.tick(self.app)
        self.assertEqual(self.search.call_count,3)

    def test_revocation_disallows_pending_report(self):
        (self.incoming/'nota.txt').write_text('Olá',encoding='utf-8')
        rid=self.create(format='md')
        reply=self.read()
        self.assertRaises(ValueError,self.call,'flowPause',rid=rid,confirmed=False)
        self.call('flowPause',rid=rid,confirmed=True)
        self.assertTrue(reply[1].is_set())
        flows.completed(self.app,*reply)
        self.assertFalse(self.call('flowList')[0]['history'])
        self.assertFalse(list(self.root.glob('*.md')))
        self.call('flowRemove',rid=rid,confirmed=True)
        self.assertFalse(self.call('flowList'))

    def test_replaced_folder_and_changed_project(self):
        preview=self.review()
        self.incoming.rename(self.root/'Antes')
        self.incoming.mkdir()
        self.assertRaises(ValueError,self.approve,preview)
        self.create()
        self.incoming.rename(self.root/'Depois')
        self.incoming.mkdir()
        flows.tick(self.app)
        self.assertFalse(self.call('flowList')[0]['enabled'])
        self.assertTrue(self.app.inbox.empty())
        self.create()
        self.project(self.incoming)
        self.assertFalse(any(row['enabled'] for row in self.call('flowList')))

    def change(self,**params):
        active=dict(pid='personal',root=str(self.root))
        action=operations.MANAGE if 'operation' in params else operations.WRITE
        proposal=operations.proposal(active['root'],action,params)
        with self.app.db:
            hub.apply_local(self.app,active,proposal)
        entry=self.call('hubList')[0]
        self.assertTrue(entry['reversible'])
        return self.call('hubReview',kind='undo',event=entry['id'])

    def test_reverse_edit_move_and_create_folder(self):
        source=self.root/'nota.txt'
        source.write_bytes(b'Antes\n')
        self.approve(self.change(path='nota.txt',content='Depois\n'))
        self.assertEqual(source.read_bytes(),b'Antes\n')
        self.approve(self.change(operation='move',path='nota.txt',destination='outra.txt'))
        self.assertEqual(source.read_bytes(),b'Antes\n')
        self.assertFalse((self.root/'outra.txt').exists())
        self.approve(self.change(operation='mkdir',path='Vazia'))
        self.assertFalse((self.root/'Vazia').exists())
        self.assertFalse(any(r['reversible'] for r in self.call('hubList')))
        self.trash.assert_not_called()

    def test_refuse_undo_after_change(self):
        source=self.root/'nota.txt'
        source.write_bytes(b'Antes\n')
        review=self.change(path='nota.txt',content='Depois\n')
        source.write_bytes(b'Terceira versao\n')
        self.assertRaises(ValueError,self.approve,review)
        self.assertEqual(source.read_bytes(),b'Terceira versao\n')
        self.trash.assert_not_called()

    def test_export_undo_to_mock_trash(self):
        self.approve(self.call('hubReview',format='txt',name='saida.txt',text='Teste'))
        ident=self.call('hubList')[0]['id']
        review=self.call('hubReview',kind='undo',event=ident)
        self.trash.assert_not_called()
        self.trash.side_effect=None
        self.approve(review)
        self.trash.assert_called_once()
        self.assertEqual(self.trash.call_args.args[0]['absolute'],str(self.root/'saida.txt'))
        self.assertRaises(ValueError,self.call,'hubReview',kind='undo',event=ident)
