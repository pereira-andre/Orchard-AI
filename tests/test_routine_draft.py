"""Interpretação local, consentimento e suspensão do agendador com dados descartáveis."""
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import routine_draft
import service


class Draft(unittest.TestCase):
    now = datetime(2026, 12, 27, 13, 30)

    def draft(self, text):
        return routine_draft.parse(text, 'personal', now=self.now)

    def test_examples(self):
        item = self.draft('Lembra-me de rever as despesas amanhã às 09:00')
        self.assertEqual((item['kind'],item['note'],item['schedule']),('reminder','Rever as despesas','once'))
        self.assertEqual(datetime.fromtimestamp(item['at']/1000),datetime(2026,12,28,9))
        item = self.draft('Vigia o ficheiro «Notas/agenda.md» a cada 30 minutos')
        self.assertEqual((item['kind'], item['path'], item['minutes']), ('file','Notas/agenda.md',30))
        self.assertFalse(item['keepDiff'])
        item = self.draft('Resumo semanal à sexta-feira às 18:00')
        self.assertEqual((item['kind'], item['schedule']),('digest','weekly'))
        self.assertEqual(datetime.fromtimestamp(item['at']/1000),datetime(2027,1,1,18))
        self.assertEqual(self.draft('Resumo diário às 20h')['schedule'],'daily')

    def test_dates(self):
        for day in ('28/12/2026','2026-12-28'):
            item = self.draft('Recorda-me de sair a '+day+' às 09h30')
            self.assertEqual(datetime.fromtimestamp(item['at']/1000),datetime(2026,12,28,9,30))
        item = self.draft('Lembra-me de testar daqui a 30 minutos')
        self.assertEqual(datetime.fromtimestamp(item['at']/1000),self.now+timedelta(minutes=30))

    def test_site_without_network(self):
        with patch('socket.getaddrinfo', side_effect=AssertionError):
            for value, cents in [('300 €',30000),('1 299,99 €',129999),('1.299,99 EUR',129999),('99,5 euros',9950)]:
                item = self.draft('Vigia https://exemplo.pt/produto todos os dias às 10:00 e avisa-me se o preço baixar dos '+value)
                self.assertEqual((item['priceBelow'],item['schedule']),(cents,'daily'))
                self.assertEqual(item['url'],'https://exemplo.pt/produto')
            item = self.draft('Avisa-me se aparecer «Inscrições abertas» em https://exemplo.pt a cada hora')
            self.assertEqual((item['term'],item['minutes']),('Inscrições abertas',60))

    def test_refuse_ambiguous_or_invalid(self):
        for bad in ('Resumo semanal', 'Resumo diário amanhã às 09:00','Lembra-me de ler hoje às 10:00',
                    'Lembra-me de ler às 25:00','Lembra-me de ler às 10:00 e às 11:00',
                    'Vigia http://exemplo.pt', 'Vigia https://127.0.0.1/', 'Vigia o ficheiro «../fora.md»',
                    'Vigia https://exemplo.pt abaixo de 1 29,99 €','Vigia https://exemplo.pt abaixo de -10 €',
                    'Vigia https://exemplo.pt abaixo de 500 $','Vigia https://exemplo.pt a cada minuto',
                    'Abre o terminal e executa um comando'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.draft(bad)


class Gate(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(service,'emit'))
        self.app=service.Orchard(root)
        self.addCleanup(self.close)
        self.clock=1800000000
        self.app.scheduler.clock=lambda:self.clock

    def close(self):
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def call(self,op,**kw):
        result=self.app.action(dict(action=op,**kw))
        if self.app.db is not None:
            self.app.db.commit()
        return result

    def arm(self):
        item=self.call('routineDraft',pid='personal',text='Lembra-me de sair amanhã às 12:00')
        item['at']=(self.clock+60)*1000
        token=self.call('routinePreview',item=item)['token']
        self.assertFalse(self.call('routineList')['items'])
        self.call('routineApprove',token=token)
        self.assertRaises(ValueError,self.call,'routineApprove',token=token)

    def test_suspended_until_reopen(self):
        self.arm()
        self.call('routineWindow',visible=False)
        self.clock+=120
        self.app._schedule()
        self.assertEqual(self.call('routineList')['summary']['unread'],0)
        self.call('routineWindow',visible=True)
        self.app._schedule()
        self.assertEqual(self.call('routineList')['summary']['unread'],1)

    def test_explicit_background(self):
        self.arm()
        for key in ('routineNotifications','routineBackground'):
            self.assertIs(self.app.prefs[key],False)
            self.assertRaises(ValueError,self.call,'prefs',prefs={key:1})
        self.call('prefs',prefs=dict(routineBackground=True))
        self.call('routineWindow',visible=False)
        self.assertRaises(ValueError,self.call,'prefs',prefs=dict(routineNotifications=True))
        self.assertRaises(ValueError,self.call,'routinePreview',item={})
        self.clock+=120
        self.app._schedule()
        self.assertEqual(self.call('routineList')['summary']['unread'],1)

    @unittest.skipUnless(service.vault.available(),'Sem suporte para o cofre local')
    def test_vault_suspends_even_with_background(self):
        self.arm()
        self.call('prefs',prefs=dict(routineBackground=True))
        password='Cofre descartável para ensaio'
        with patch.object(self.app,'snapshot',return_value={}):
            self.call('vaultEnable',confirmed=True,newPassword=password)
            self.call('vaultLock')
            self.call('routineWindow',visible=False)
            self.clock+=120
            self.app._schedule()
            self.assertIsNone(self.app.scheduler)
            self.assertRaises(ValueError,self.call,'routineList')
            self.call('vaultUnlock',password=password)
        self.assertTrue(self.app.prefs['routineBackground'])
        self.assertEqual(self.call('routineList')['summary']['unread'],0)
        self.app.scheduler.clock=lambda:self.clock
        self.app._schedule()
        self.assertEqual(self.call('routineList')['summary']['unread'],1)
